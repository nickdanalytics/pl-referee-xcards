"""Stage 3: can machine learning predict a match's cards before kick-off?

Question for a fan: before a ball is kicked, how well can we predict how many cards
a match will have, and what drives that number: the two teams, the occasion, the
betting odds, the league table, tiredness, or the referee?

Reads the QA-approved Alteryx output ``data/processed/matches_xcards.csv``.

Run from the repository root:

    python src/analysis/rf_cards.py            # print the report (takes a few minutes)
    python src/analysis/rf_cards.py --save     # ...and save tables to results/rf/
                                               #    and the report to docs/rf_report.txt
    python src/analysis/rf_cards.py --quick    # fewer trees and repeats (a test run)

How it works, in plain terms
----------------------------
1. Target: Total_Cards in a match (yellows + reds, the number xCards is built on).
2. Only pre-kick-off information goes in (FEATURE GROUPS below). Fouls, goals, the
   half-time score and the blowout flag all happen DURING the match: using them is
   data leakage, and the model would look far better than it really is. The report
   shows what that cheating looks like (a forest given the match's fouls), but that
   model is never a result. check_no_leakage() refuses any banned input.
3. Referee strictness comes from each referee's EARLIER matches only: cards / xCards
   in all their previous matches, shrunk towards 1.0 (average) as if they had
   REF_SHRINK_K extra average matches. A new referee starts at exactly 1.0.
   Rest days, last-5 card form and the league table (match_context.py) also use
   earlier dates only.
4. Walk-forward test on four seasons, never shuffled. For each test season T:
       train  2015/16 ... T-2      fit candidate models
       tune   T-1                  choose each model's settings here
       test   T                    refit on train + tune, predict T once
   T = 2022/23, 2023/24, 2024/25, 2025/26 (1,520 test matches in all). One season of
   380 matches is too few to tell close models apart; four also show whether a model
   copes with a rule change it has never seen (2023/24, the dissent crackdown).
5. Contenders, all predicting the same number:
       Training average           one number for every match (the floor)
       xCards                     the project baseline, unchanged
       Poisson (core)             count model, Stage 1's family, core inputs
       Poisson (all inputs)       ... plus rest, league table and form
       Random Forest (core)       many decision trees averaged, core inputs
       Random Forest (all inputs) the headline machine-learning model
       Gradient boosting (all)    trees built one after another, each fixing the
                                  last one's errors (HistGradientBoosting, Poisson loss)
   "core" vs "all inputs" answers: do the new inputs help at all?
6. Scores: average miss in cards (MAE), RMSE, and mean Poisson deviance (the fair
   score for counts), per season and pooled. Differences come with a bootstrap
   interval that resamples whole matchdays.
7. The luck ceiling: cards are partly chance, so even a perfect model misses.
   Simulating cards from the Poisson model's own predictions (with the extra spread
   the data shows) gives the miss a perfect model would still have.
8. Probabilities: chance of a card-fest (CARDFEST or more cards), from each model's
   prediction and a negative binomial spread estimated on the tune season; and the
   chance of at least one red, from separate classifiers. Checked by the Brier score
   and a calibration table ("when it said 60 %, did it happen about 60 % of the time?").
9. What matters: grouped permutation importance on the test seasons (shuffle one
   group of inputs and see how much worse the score gets). Grouped, because
   correlated inputs (the xCards parts) would otherwise share the credit.
10. Tipping points: partial dependence (the average prediction as one input moves
   while the rest stay as they were), forest next to the Poisson model.
11. Single-match explanations: SHAP values for the 2025/26 forest, summed by group,
   so every prediction splits into "average match + derby + referee + ...".
12. Home side vs away side: the same walk-forward with two rows per match (cards
   each side received). Does the forest find the home/away gap on its own, and did
   it notice that the gap vanished in empty stadiums?

Decisions fixed before running on the real data: see docs/decisions.md (2026-12-21).
"""

from __future__ import annotations

import argparse
import sys
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression, LogisticRegression, PoissonRegressor
from sklearn.metrics import mean_absolute_error, mean_poisson_deviance, mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

try:  # run as a script (python src/analysis/rf_cards.py) or imported by the tests
    from analysis.match_context import add_match_context
    from analysis.var_its import season_month
except ImportError:  # pragma: no cover
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from analysis.match_context import add_match_context
    from analysis.var_its import season_month

REPO_ROOT = Path(__file__).resolve().parents[2]
INPUT_FILE = REPO_ROOT / "data" / "processed" / "matches_xcards.csv"
RESULTS_DIR = REPO_ROOT / "results" / "rf"
REPORT_FILE = REPO_ROOT / "docs" / "rf_report.txt"

TARGET = "Total_Cards"
TEST_SEASONS = ["2022/23", "2023/24", "2024/25", "2025/26"]
CARDFEST = 5                 # "card-fest" = 5 or more cards (over 4.5)
REF_SHRINK_K = 10            # referee strictness: pseudo-matches at average (as xCards' K)
SEED = 20261221


@dataclass
class Settings:
    n_trees: int = 500
    n_trees_tune: int = 300
    n_boot: int = 2000
    n_perm: int = 10          # per test season (x 4 seasons)
    n_luck: int = 200
    pd_grid: int = 20


QUICK = Settings(n_trees=80, n_trees_tune=50, n_boot=200, n_perm=3, n_luck=50, pd_grid=8)

# Settings tried on each tune season (small grids, fixed in advance)
RF_GRID = [{"min_samples_leaf": leaf, "max_features": mf}
           for leaf in (10, 30, 100) for mf in (0.33, 0.6)]
GB_GRID = [{"learning_rate": 0.05, "max_iter": it, "max_leaf_nodes": nodes, "min_samples_leaf": leaf}
           for it in (100, 300) for nodes in (7, 15) for leaf in (20, 50)]

# ---------------------------------------------------------------------------
# Inputs, by group. Every one is known before kick-off.
# ---------------------------------------------------------------------------
CORE_GROUPS = {
    "Team card history (xCards)": [
        "xCards", "xCards_Home", "xCards_Away",
        "Home_Rate_Committed", "Home_Rate_Conceded", "Away_Rate_Committed", "Away_Rate_Conceded",
        "League_Rate", "Home_Prior_n", "Away_Prior_n",
    ],
    "Betting odds": ["P_Home", "P_Away", "P_Draw", "Strength_Gap_Abs"],
    "Referee strictness": ["Ref_Strictness", "Ref_Prior_n"],
    "Derby / Big Six": ["Is_Derby", "Is_Derby_Core", "Is_Top6"],
    "Time of season": ["Season_Month"],
    "Era (VAR, empty stadiums, dissent rule)": ["VAR", "No_Crowd", "Dissent_Rule"],
}
NEW_GROUPS = {
    "Rest days": ["Home_Rest_Days", "Away_Rest_Days", "Rest_Min"],
    "League table and stakes": [
        "Home_Position", "Away_Position", "Position_Gap", "Home_Pts_From_Top", "Away_Pts_From_Top",
        "Home_Pts_Above_Drop", "Away_Pts_Above_Drop", "Games_Left_Min",
        "Any_Title_Race", "Any_Relegation_Fight", "Both_Midtable_Late",
    ],
    "Recent card form (last 5)": ["Home_Form5", "Away_Form5", "Home_Form5_Diff", "Away_Form5_Diff"],
}
ALL_GROUPS = {**CORE_GROUPS, **NEW_GROUPS}
CORE_FEATURES = [f for cols in CORE_GROUPS.values() for f in cols]
ALL_FEATURES = [f for cols in ALL_GROUPS.values() for f in cols]

# Never allowed as inputs: they happen during (or are caused by) the match itself.
BANNED = {
    "Total_Cards", "Total_Yellows", "Total_Reds", "HY", "AY", "HR", "AR", "Any_Red",
    "Total_Fouls", "HF", "AF", "Cards_per_Foul",
    "FTHG", "FTAG", "HTHG", "HTAG", "Goal_Margin", "HT_Margin", "Is_Blowout",
    "Delta_Home", "Delta_Away", "Delta_Discipline", "Side_Cards",
}

# Poisson models: the same information, in the shape a log-linear model needs
GLM_LOG = ["xCards", "Ref_Strictness"]   # rates: logged, so effects multiply
GLM_CORE = ["xCards_Home", "Strength_Gap_Abs", "P_Draw", "Ref_Prior_n",
            "Is_Derby", "Is_Derby_Core", "Is_Top6", "VAR", "No_Crowd", "Dissent_Rule"]
GLM_NEW = ["Rest_Min", "Position_Gap", "Games_Left_Min", "Any_Title_Race", "Any_Relegation_Fight",
           "Both_Midtable_Late", "Home_Form5_Diff", "Away_Form5_Diff"]
GLM_CATEGORICAL = ["Season_Month"]

PD_FEATURES = ["xCards", "Strength_Gap_Abs", "Ref_Strictness", "Season_Month",
               "Rest_Min", "Games_Left_Min", "Position_Gap", "Home_Form5_Diff"]

HEADLINE = "Random Forest (all inputs)"
LINEAR = "Linear Regression (all inputs)"   # Stage 4: the project brief's LR-vs-RF comparison
GLM_MAIN = "Poisson (all inputs)"
GBM = "Gradient boosting (all inputs)"


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------

def referee_strictness(df: pd.DataFrame, k: float = REF_SHRINK_K) -> pd.DataFrame:
    """Each referee's cards / xCards in their EARLIER matches, shrunk towards 1.0.

    strictness = (n * ratio + k) / (n + k), ratio = prior cards / prior xCards,
    n = prior matches. The current match is excluded (cumulative sums minus the
    current row), so this is known before kick-off. df must be sorted by date.
    """
    g = df.groupby("Referee", sort=False)
    prior_cards = g[TARGET].cumsum() - df[TARGET]
    prior_x = g["xCards"].cumsum() - df["xCards"]
    prior_n = g.cumcount()
    ratio = np.where(prior_x > 0, prior_cards / prior_x.where(prior_x > 0, 1), 1.0)
    return pd.DataFrame({"Ref_Prior_n": prior_n.astype(float),
                         "Ref_Strictness": (prior_n * ratio + k) / (prior_n + k)}, index=df.index)


def prepare(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Analysis table: context added on ALL seasons, then burn-in out; sorted by date."""
    df = add_match_context(raw)   # needs 2014/15 too, for rest days at the start of 2015/16
    notes = {"matches_in_file": len(df)}
    df = df[df["Is_Burn_In"] == 0]
    needed = [TARGET, "xCards", "xCards_Home", "xCards_Away", "MktAvgH", "MktAvgD", "MktAvgA",
              "Referee", "VAR_Period"]
    df = df.dropna(subset=needed)
    df = df[(df["xCards_Home"] > 0) & (df["xCards_Away"] > 0)]
    df = df.sort_values(["MatchDate", "Match_ID"]).reset_index(drop=True)
    notes["analysed"] = len(df)

    inv = 1 / df[["MktAvgH", "MktAvgD", "MktAvgA"]]
    total = inv.sum(axis=1)
    df["P_Home"] = inv["MktAvgH"] / total
    df["P_Draw"] = inv["MktAvgD"] / total
    df["P_Away"] = inv["MktAvgA"] / total
    df["Strength_Gap_Abs"] = (df["P_Home"] - df["P_Away"]).abs()
    df["Season_Month"] = season_month(df["MatchDate"])
    df["VAR"] = (df["MatchDate"] >= "2019-08-01").astype(int)
    df["No_Crowd"] = (df["VAR_Period"] == "VAR without crowds").astype(int)
    df["Dissent_Rule"] = (df["MatchDate"] >= "2023-08-01").astype(int)
    df[["Ref_Prior_n", "Ref_Strictness"]] = referee_strictness(df)
    df["Any_Red"] = (df["Total_Reds"] > 0).astype(int)
    for col in ALL_FEATURES:
        df[col] = df[col].astype(float)
    missing = df[ALL_FEATURES].isna().sum()
    if missing.any():
        raise ValueError(f"Blank inputs after preparation: {missing[missing > 0].to_dict()}")
    return df, notes


@dataclass
class Fold:
    test_season: str
    train: pd.DataFrame
    tune: pd.DataFrame
    test: pd.DataFrame

    @property
    def train_tune(self) -> pd.DataFrame:
        return pd.concat([self.train, self.tune], ignore_index=True)


def walk_forward_folds(df: pd.DataFrame, test_seasons: list[str] = TEST_SEASONS) -> list[Fold]:
    seasons = sorted(df["Season"].unique())
    folds = []
    for t in test_seasons:
        if t not in seasons or seasons.index(t) < 2:
            raise ValueError(f"Test season {t} needs a tune season and a training season before it")
        tune_season = seasons[seasons.index(t) - 1]
        fold = Fold(t, df[df["Season"] < tune_season].reset_index(drop=True),
                    df[df["Season"] == tune_season].reset_index(drop=True),
                    df[df["Season"] == t].reset_index(drop=True))
        # Every training match comes before every tune match, which come before every test match
        assert fold.train["MatchDate"].max() < fold.tune["MatchDate"].min()
        assert fold.tune["MatchDate"].max() < fold.test["MatchDate"].min()
        folds.append(fold)
    return folds


def check_no_leakage(features: list[str]) -> None:
    bad = sorted(set(features) & BANNED)
    if bad:
        raise ValueError(f"In-match information used as an input (leakage): {bad}")


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class TrainingAverage:
    def fit(self, X, y):
        self.mean_ = float(np.mean(y))
        return self

    def predict(self, X):
        return np.full(len(X), self.mean_)


class ColumnAsPrediction:
    """A baseline used as is (no refitting), e.g. xCards."""
    def __init__(self, column: str):
        self.column = column

    def fit(self, X, y):
        return self

    def predict(self, X):
        return np.asarray(X[self.column], dtype=float)


def make_glm(linear: list[str], log: list[str] = GLM_LOG) -> Pipeline:
    pre = ColumnTransformer([
        ("log", Pipeline([("log", FunctionTransformer(np.log)), ("scale", StandardScaler())]), log),
        ("lin", StandardScaler(), linear),
        ("cat", OneHotEncoder(drop="first", handle_unknown="ignore", sparse_output=False),
         GLM_CATEGORICAL),
    ])
    return Pipeline([("prep", pre), ("poisson", PoissonRegressor(alpha=1e-4, max_iter=1000))])


def make_linear(linear: list[str]) -> Pipeline:
    """Ordinary least squares on the same inputs as the Poisson model, but unlogged and
    additive: each input adds a fixed number of cards. The model the brief asked to compare
    with the forest; it can predict below zero, so predictions are floored by safe_pred."""
    pre = ColumnTransformer([
        ("lin", StandardScaler(), GLM_LOG + linear),
        ("cat", OneHotEncoder(drop="first", handle_unknown="ignore", sparse_output=False),
         GLM_CATEGORICAL),
    ])
    return Pipeline([("prep", pre), ("ols", LinearRegression())])


def make_forest(n_trees: int, **params) -> RandomForestRegressor:
    return RandomForestRegressor(n_estimators=n_trees, random_state=SEED, n_jobs=-1, **params)


@dataclass
class Spec:
    name: str
    features: list[str]
    build: Callable[..., object]       # build(**params) -> unfitted model
    grid: list[dict] | None = None     # tuned on the tune season if given
    build_tune: Callable[..., object] | None = None   # cheaper version for tuning


def model_specs(s: Settings) -> list[Spec]:
    def gb(**p):
        return HistGradientBoostingRegressor(loss="poisson", random_state=SEED, early_stopping=False, **p)

    def rf(**p):
        return make_forest(s.n_trees, **p)

    def rf_tune(**p):
        return make_forest(s.n_trees_tune, **p)

    return [
        Spec("Training average", CORE_FEATURES, TrainingAverage),
        Spec("xCards", CORE_FEATURES, lambda: ColumnAsPrediction("xCards")),
        Spec("Poisson (core)", CORE_FEATURES, lambda: make_glm(GLM_CORE)),
        Spec(GLM_MAIN, ALL_FEATURES, lambda: make_glm(GLM_CORE + GLM_NEW)),
        Spec(LINEAR, ALL_FEATURES, lambda: make_linear(GLM_CORE + GLM_NEW)),
        Spec("Random Forest (core)", CORE_FEATURES, rf, RF_GRID, rf_tune),
        Spec(HEADLINE, ALL_FEATURES, rf, RF_GRID, rf_tune),
        Spec(GBM, ALL_FEATURES, gb, GB_GRID),
    ]


def safe_pred(model, X) -> np.ndarray:
    with warnings.catch_warnings():   # e.g. a month never seen in training: treated as the first month
        warnings.simplefilter("ignore")
        return np.clip(model.predict(X), 0.05, None)   # Poisson deviance needs predictions > 0


def fit_quiet(model, X, y):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return model.fit(X, y)


def tune(spec: Spec, fold: Fold) -> tuple[dict, pd.DataFrame, np.ndarray | None]:
    """Score every grid setting on the tune season (fitted on train only).

    Returns the best settings, the grid scores, and the best setting's tune-season
    predictions (used to measure the spread for probabilities)."""
    if not spec.grid:
        return {}, pd.DataFrame(), None
    rows, preds = [], []
    for params in spec.grid:
        model = (spec.build_tune or spec.build)(**params)
        fit_quiet(model, fold.train[spec.features], fold.train[TARGET])
        pred = safe_pred(model, fold.tune[spec.features])
        preds.append(pred)
        rows.append({"model": spec.name, "test_season": fold.test_season, **params,
                     "tune_poisson_deviance": mean_poisson_deviance(fold.tune[TARGET], pred)})
    grid = pd.DataFrame(rows)
    i = int(grid["tune_poisson_deviance"].idxmin())
    return dict(spec.grid[i]), grid, preds[i]


def overdispersion(y: np.ndarray, mu: np.ndarray) -> float:
    """Negative binomial alpha by moments: Var = mu + alpha * mu^2 (0 = pure Poisson)."""
    return max(0.0, float(np.sum((y - mu) ** 2 - y) / np.sum(mu ** 2)))


def prob_at_least(mu: np.ndarray, alpha: float, k: int) -> np.ndarray:
    """P(cards >= k) for a negative binomial with mean mu and spread alpha."""
    if alpha <= 1e-9:
        return stats.poisson.sf(k - 1, mu)
    n = 1 / alpha
    return stats.nbinom.sf(k - 1, n, n / (n + mu))


def scores(y: np.ndarray, pred: np.ndarray) -> dict[str, float]:
    return {"MAE": mean_absolute_error(y, pred),
            "RMSE": float(np.sqrt(mean_squared_error(y, pred))),
            "poisson_deviance": mean_poisson_deviance(y, pred),
            "mean_prediction": float(np.mean(pred)), "mean_actual": float(np.mean(y)), "n": len(y)}


def unit_deviance(y: np.ndarray, p: np.ndarray) -> np.ndarray:
    y = np.asarray(y, dtype=float)
    safe_y = np.where(y > 0, y, 1.0)
    return 2 * (np.where(y > 0, y * np.log(safe_y / p), 0.0) - (y - p))


def bootstrap_difference(loss_a: np.ndarray, loss_b: np.ndarray, days: np.ndarray,
                         n_boot: int, seed: int = SEED) -> dict[str, float]:
    """Mean of (loss_a - loss_b) with a 95 % interval, resampling whole matchdays.

    Negative = a is better. Matchdays are resampled because matches on the same day
    share conditions (refereeing directives, weather, fixture congestion).
    """
    d = np.asarray(loss_a, dtype=float) - np.asarray(loss_b, dtype=float)
    codes, uniq = pd.factorize(days)
    n_days = len(uniq)
    sums = np.bincount(codes, d, n_days)
    counts = np.bincount(codes, minlength=n_days)
    rng = np.random.default_rng(seed)
    w = np.zeros((n_boot, n_days))
    for b in range(n_boot):
        w[b] = np.bincount(rng.integers(0, n_days, n_days), minlength=n_days)
    boot = (w @ sums) / (w @ counts)
    return {"diff": float(d.mean()), "low": float(np.percentile(boot, 2.5)),
            "high": float(np.percentile(boot, 97.5))}


def luck_ceiling(mu: np.ndarray, alpha: np.ndarray, n_sims: int, seed: int = SEED) -> dict[str, float]:
    """Scores a PERFECT model would get if the Poisson model's predictions were the truth:
    cards simulated from a negative binomial with mean mu and spread alpha, and the
    perfect model predicts mu exactly."""
    rng = np.random.default_rng(seed)
    alpha = np.broadcast_to(np.asarray(alpha, dtype=float), mu.shape)
    mae, dev = [], []
    for _ in range(n_sims):
        lam = np.where(alpha > 0, rng.gamma(1 / np.maximum(alpha, 1e-9), mu * alpha), mu)
        y = rng.poisson(lam)
        mae.append(mean_absolute_error(y, mu))
        dev.append(mean_poisson_deviance(y, mu))
    return {"MAE": float(np.mean(mae)), "poisson_deviance": float(np.mean(dev))}


def brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def calibration_table(y: np.ndarray, p: np.ndarray, label: str, bins: int = 5) -> pd.DataFrame:
    """Matches in equal-sized groups by predicted chance: predicted vs what happened."""
    q = pd.qcut(pd.Series(p).rank(method="first"), bins, labels=False)
    t = pd.DataFrame({"bin": q, "p": p, "y": y}).groupby("bin").agg(
        matches=("y", "size"), predicted=("p", "mean"), happened=("y", "mean"),
        p_min=("p", "min"), p_max=("p", "max")).reset_index()
    return t.assign(outcome=label)


def grouped_permutation(model, X: pd.DataFrame, y: np.ndarray, groups: dict[str, list[str]],
                        n_repeats: int, rng: np.random.Generator) -> dict[str, float]:
    """Increase in mean Poisson deviance when a whole group of inputs is shuffled together
    (one shared row order, so the inputs inside a group stay consistent with each other)."""
    base = mean_poisson_deviance(y, safe_pred(model, X))
    out = {}
    for name, cols in groups.items():
        cols = [c for c in cols if c in X.columns]
        if not cols:
            continue
        losses = []
        for _ in range(n_repeats):
            Xp = X.copy()
            Xp[cols] = X[cols].to_numpy()[rng.permutation(len(X))]
            losses.append(mean_poisson_deviance(y, safe_pred(model, Xp)) - base)
        out[name] = float(np.mean(losses))
    return out


def partial_dependence(model, X: pd.DataFrame, feature: str, grid_points: int) -> pd.DataFrame:
    values = X[feature]
    if values.nunique() <= grid_points:
        grid = np.sort(values.unique())
    else:
        grid = np.unique(np.quantile(values, np.linspace(0.05, 0.95, grid_points)))
    rows = []
    for v in grid:
        Xv = X.copy()
        Xv[feature] = v
        rows.append({"feature": feature, "value": float(v),
                     "avg_prediction": float(safe_pred(model, Xv).mean())})
    return pd.DataFrame(rows)


def biggest_step(curve: pd.DataFrame) -> dict[str, float]:
    """Where the curve rises or falls most between neighbouring grid points."""
    c = curve.sort_values("value").reset_index(drop=True)
    if len(c) < 2:
        return {"from": np.nan, "to": np.nan, "step": 0.0, "total_change": 0.0, "range": 0.0}
    steps = c["avg_prediction"].diff()
    i = int(steps.abs().idxmax())
    return {"from": c["value"].iloc[i - 1], "to": c["value"].iloc[i], "step": float(steps.iloc[i]),
            "total_change": float(c["avg_prediction"].iloc[-1] - c["avg_prediction"].iloc[0]),
            "range": float(c["avg_prediction"].max() - c["avg_prediction"].min())}


def shap_by_group(model, X: pd.DataFrame, groups: dict[str, list[str]]) -> tuple[pd.DataFrame, float]:
    """SHAP values of a tree model, summed within each input group (in cards).

    For each match: average prediction + sum of all group values = this match's
    prediction, so the groups say how far each kind of information pushed it."""
    import shap   # imported here so the rest of the script works without it
    explainer = shap.TreeExplainer(model)
    values = explainer.shap_values(X, check_additivity=False)
    sv = pd.DataFrame(values, columns=X.columns, index=X.index)
    grouped = pd.DataFrame({g: sv[[c for c in cols if c in sv]].sum(axis=1) for g, cols in groups.items()})
    return grouped, float(np.ravel(explainer.expected_value)[0])


# ---------------------------------------------------------------------------
# Home side vs away side (two rows per match)
# ---------------------------------------------------------------------------

SIDE_FEATURES = [
    "Is_Home", "xCards_Side", "Side_Rate_Committed", "Opp_Rate_Conceded", "League_Rate",
    "P_Win_Side", "P_Win_Opp", "P_Draw", "Strength_Gap_Abs",
    "Side_Rest_Days", "Opp_Rest_Days", "Side_Form5_Diff", "Opp_Form5_Diff",
    "Side_Position", "Opp_Position", "Side_Title_Race", "Side_Relegation_Fight",
    "Ref_Strictness", "Ref_Prior_n", "Is_Derby", "Is_Derby_Core", "Is_Top6",
    "Season_Month", "VAR", "No_Crowd", "Dissent_Rule",
]
SIDE_GLM_LINEAR = ["Is_Home", "Strength_Gap_Abs", "P_Win_Side", "Side_Rest_Days", "Side_Form5_Diff",
                   "Opp_Form5_Diff", "Side_Relegation_Fight", "Side_Title_Race", "Ref_Prior_n",
                   "Is_Derby", "Is_Derby_Core", "Is_Top6", "VAR", "No_Crowd", "Dissent_Rule"]
SIDE_RF = {"min_samples_leaf": 30, "max_features": 0.33}   # fixed in advance, not tuned


def to_sides(df: pd.DataFrame) -> pd.DataFrame:
    """Two rows per match: the cards received by the home side and by the away side."""
    common = ["Match_ID", "Season", "MatchDate", "League_Rate", "P_Draw", "Strength_Gap_Abs",
              "Ref_Strictness", "Ref_Prior_n", "Is_Derby", "Is_Derby_Core", "Is_Top6",
              "Season_Month", "VAR", "No_Crowd", "Dissent_Rule"]
    sides = []
    for side, opp, me in (("Home", "Away", "H"), ("Away", "Home", "A")):
        s = df[common].copy()
        s["Is_Home"] = float(side == "Home")
        s["Side_Cards"] = df[f"{me}Y"] + df[f"{me}R"]
        s["xCards_Side"] = df[f"xCards_{side}"]
        s["Side_Rate_Committed"] = df[f"{side}_Rate_Committed"]
        s["Opp_Rate_Conceded"] = df[f"{opp}_Rate_Conceded"]
        s["P_Win_Side"], s["P_Win_Opp"] = df[f"P_{side}"], df[f"P_{opp}"]
        for col in ("Rest_Days", "Form5_Diff", "Position"):
            s[f"Side_{col}"], s[f"Opp_{col}"] = df[f"{side}_{col}"], df[f"{opp}_{col}"]
        s["Side_Title_Race"] = df[f"{side}_Title_Race"]
        s["Side_Relegation_Fight"] = df[f"{side}_Relegation_Fight"]
        sides.append(s)
    out = pd.concat(sides, ignore_index=True)
    out[SIDE_FEATURES] = out[SIDE_FEATURES].astype(float)
    return out


def away_gap_pct(sides: pd.DataFrame, values: np.ndarray | pd.Series) -> float:
    v = pd.Series(np.asarray(values, dtype=float), index=sides.index)
    return 100 * (v[sides["Is_Home"] == 0].mean() / v[sides["Is_Home"] == 1].mean() - 1)


def side_analysis(df: pd.DataFrame, folds: list[Fold], s: Settings) -> dict:
    """Walk-forward on team-match rows, then the home/away gap each model has learned."""
    check_no_leakage(SIDE_FEATURES)
    sides = to_sides(df)
    preds, gaps = [], []
    for fold in folds:
        tr = sides[sides["Season"] < fold.test_season]
        te = sides[sides["Season"] == fold.test_season]
        models = {
            "xCards (side)": ColumnAsPrediction("xCards_Side"),
            "Poisson (side)": make_glm(SIDE_GLM_LINEAR, log=["xCards_Side", "Ref_Strictness"]),
            "Random Forest (side)": make_forest(s.n_trees, **SIDE_RF),
        }
        for name, m in models.items():
            fit_quiet(m, tr[SIDE_FEATURES], tr["Side_Cards"])
            preds.append(pd.DataFrame({"model": name, "y": te["Side_Cards"].to_numpy(),
                                       "pred": safe_pred(m, te[SIDE_FEATURES])}))
            if name != "xCards (side)":
                # the gap the model has learned, all else equal: every row as home, then as away
                home = safe_pred(m, te[SIDE_FEATURES].assign(Is_Home=1.0)).mean()
                away = safe_pred(m, te[SIDE_FEATURES].assign(Is_Home=0.0)).mean()
                gaps.append({"model": name, "test_season": fold.test_season, "home_pred": home,
                             "away_pred": away, "away_vs_home_pct": 100 * (away / home - 1)})
    p = pd.concat(preds, ignore_index=True)
    score_tab = pd.DataFrame([{"model": m, **scores(g["y"].to_numpy(), g["pred"].to_numpy())}
                              for m, g in p.groupby("model", sort=False)])
    tested = sides[sides["Season"].isin([f.test_season for f in folds])]

    # Did the forest notice the empty stadiums? Fitted on every season (descriptive,
    # in-sample), then the gap it predicts for the empty-stadium matches as played,
    # and for the same matches with the No_Crowd flag switched off.
    crowd = {}
    empty = sides[sides["No_Crowd"] == 1]
    if len(empty):
        rf_all = fit_quiet(make_forest(s.n_trees, **SIDE_RF), sides[SIDE_FEATURES], sides["Side_Cards"])
        for flag, label in ((1.0, "as played"), (0.0, "crowd flag switched on")):
            h = safe_pred(rf_all, empty[SIDE_FEATURES].assign(Is_Home=1.0, No_Crowd=flag)).mean()
            a = safe_pred(rf_all, empty[SIDE_FEATURES].assign(Is_Home=0.0, No_Crowd=flag)).mean()
            crowd[label] = 100 * (a / h - 1)
        crowd["actual"] = away_gap_pct(empty, empty["Side_Cards"])
    return {"scores": score_tab, "gaps": pd.DataFrame(gaps),
            "actual_gap_pct": away_gap_pct(tested, tested["Side_Cards"]), "crowd": crowd}


# ---------------------------------------------------------------------------
# Run everything
# ---------------------------------------------------------------------------

@dataclass
class Results:
    notes: dict
    tuning: pd.DataFrame
    best_params: pd.DataFrame
    scores: pd.DataFrame
    season_scores: pd.DataFrame
    comparisons: pd.DataFrame
    luck: dict
    probs: pd.DataFrame
    calibration: pd.DataFrame
    importance: pd.DataFrame
    pd_curves: pd.DataFrame
    tipping: pd.DataFrame
    shap_global: pd.DataFrame
    explanations: pd.DataFrame
    sides: dict
    leakage_demo: dict


COMPARISONS = [
    (HEADLINE, "xCards"), (HEADLINE, GLM_MAIN), (GBM, HEADLINE), (HEADLINE, "Random Forest (core)"),
    (GLM_MAIN, "Poisson (core)"), ("Poisson (core)", "xCards"), ("xCards", "Training average"),
    (HEADLINE, LINEAR), (LINEAR, "xCards"), (GLM_MAIN, LINEAR),
]
IMPORTANCE_MODELS = (HEADLINE, GBM, GLM_MAIN, LINEAR)


def run(raw: pd.DataFrame, s: Settings | None = None, test_seasons: list[str] = TEST_SEASONS) -> Results:
    s = s or Settings()
    check_no_leakage(ALL_FEATURES)
    df, notes = prepare(raw)
    folds = walk_forward_folds(df, test_seasons)
    notes.update(test_seasons=", ".join(test_seasons), n_test=sum(len(f.test) for f in folds),
                 first_train=f"{folds[0].train['Season'].min()} - {folds[0].train['Season'].max()}")
    specs = model_specs(s)
    names = [sp.name for sp in specs]
    rng = np.random.default_rng(SEED)

    pred_rows, tuning, best_rows, imp = [], [], [], []
    last_models: dict[str, object] = {}
    for fold in folds:
        fit_data = fold.train_tune
        y_fit, y_test = fit_data[TARGET].to_numpy(), fold.test[TARGET].to_numpy()
        out = fold.test[["Match_ID", "Season", "MatchDate", TARGET, "Any_Red"]].copy()
        for spec in specs:
            best, grid, tune_pred = tune(spec, fold)
            if not grid.empty:
                tuning.append(grid)
            best_rows.append({"model": spec.name, "test_season": fold.test_season, **best})
            if tune_pred is None:   # untuned model: its own train-only fit, scored on the tune season
                m_tune = fit_quiet(spec.build(**best), fold.train[spec.features], fold.train[TARGET])
                tune_pred = safe_pred(m_tune, fold.tune[spec.features])
            # spread for probabilities, measured out of sample on the tune season
            alpha = overdispersion(fold.tune[TARGET].to_numpy(), tune_pred)
            model = fit_quiet(spec.build(**best), fit_data[spec.features], y_fit)
            p = safe_pred(model, fold.test[spec.features])
            out[spec.name] = p
            out[f"{spec.name} | alpha"] = alpha
            out[f"{spec.name} | P{CARDFEST}+"] = prob_at_least(p, alpha, CARDFEST)
            if spec.name in IMPORTANCE_MODELS:
                for g, inc in grouped_permutation(model, fold.test[spec.features], y_test,
                                                  ALL_GROUPS, s.n_perm, rng).items():
                    imp.append({"model": spec.name, "test_season": fold.test_season, "group": g,
                                "n": len(y_test), "increase": inc})
            if fold is folds[-1]:
                last_models[spec.name] = model
        # Chance of at least one red: separate classifiers (settings fixed in advance)
        Xr_fit, Xr_test, red_fit = fit_data[ALL_FEATURES], fold.test[ALL_FEATURES], fit_data["Any_Red"]
        out["Red | base rate"] = red_fit.mean()
        logit = Pipeline([("scale", StandardScaler()), ("lr", LogisticRegression(C=0.1, max_iter=2000))])
        out["Red | logistic"] = fit_quiet(logit, Xr_fit, red_fit).predict_proba(Xr_test)[:, 1]
        rfc = RandomForestClassifier(n_estimators=s.n_trees, min_samples_leaf=50, max_features=0.33,
                                     random_state=SEED, n_jobs=-1)
        out["Red | Random Forest"] = fit_quiet(rfc, Xr_fit, red_fit).predict_proba(Xr_test)[:, 1]
        out["Cardfest | base rate"] = (fit_data[TARGET] >= CARDFEST).mean()
        pred_rows.append(out)

    P = pd.concat(pred_rows, ignore_index=True)
    y = P[TARGET].to_numpy()
    days = P["MatchDate"].dt.strftime("%Y-%m-%d").to_numpy()

    # 1. Scores
    score_tab = pd.DataFrame([{"model": n, **scores(y, P[n].to_numpy())} for n in names])
    score_tab["skill_vs_average_pct"] = 100 * (1 - score_tab["poisson_deviance"]
                                               / score_tab.loc[0, "poisson_deviance"])
    season_scores = pd.DataFrame([{"test_season": t, "model": n, **scores(g[TARGET].to_numpy(), g[n].to_numpy())}
                                  for t, g in P.groupby("Season") for n in names])

    # 2. Paired differences
    comps = []
    for a, b in COMPARISONS:
        dev = bootstrap_difference(unit_deviance(y, P[a].to_numpy()), unit_deviance(y, P[b].to_numpy()),
                                   days, s.n_boot)
        mae = bootstrap_difference(np.abs(y - P[a].to_numpy()), np.abs(y - P[b].to_numpy()), days, s.n_boot)
        comps.append({"model_a": a, "model_b": b, "dev_diff": dev["diff"], "dev_low": dev["low"],
                      "dev_high": dev["high"], "MAE_diff": mae["diff"], "MAE_low": mae["low"],
                      "MAE_high": mae["high"]})
    comparisons = pd.DataFrame(comps)

    # 3. Luck ceiling
    luck = luck_ceiling(P[GLM_MAIN].to_numpy(), P[f"{GLM_MAIN} | alpha"].to_numpy(), s.n_luck)
    luck["alpha"] = float(P[f"{GLM_MAIN} | alpha"].mean())

    # 4. Probabilities
    is_fest = (y >= CARDFEST).astype(float)
    any_red = P["Any_Red"].to_numpy().astype(float)
    b_fest = brier(is_fest, P["Cardfest | base rate"])
    b_red = brier(any_red, P["Red | base rate"])
    prob_rows = [{"outcome": f"{CARDFEST}+ cards", "model": "Base rate", "brier": b_fest,
                  "brier_skill_pct": 0.0, "mean_predicted": P["Cardfest | base rate"].mean(),
                  "happened": is_fest.mean()}]
    for n in names:
        col = f"{n} | P{CARDFEST}+"
        b = brier(is_fest, P[col])
        prob_rows.append({"outcome": f"{CARDFEST}+ cards", "model": n, "brier": b,
                          "brier_skill_pct": 100 * (1 - b / b_fest), "mean_predicted": P[col].mean(),
                          "happened": is_fest.mean()})
    for n in ("base rate", "logistic", "Random Forest"):
        b = brier(any_red, P[f"Red | {n}"])
        prob_rows.append({"outcome": "at least one red", "model": n.capitalize() if n == "base rate" else n,
                          "brier": b, "brier_skill_pct": 100 * (1 - b / b_red),
                          "mean_predicted": P[f"Red | {n}"].mean(), "happened": any_red.mean()})
    probs = pd.DataFrame(prob_rows)
    calibration = pd.concat([
        calibration_table(is_fest, P[f"{HEADLINE} | P{CARDFEST}+"].to_numpy(), f"{CARDFEST}+ cards, {HEADLINE}"),
        calibration_table(is_fest, P[f"{GLM_MAIN} | P{CARDFEST}+"].to_numpy(), f"{CARDFEST}+ cards, {GLM_MAIN}"),
        calibration_table(any_red, P["Red | logistic"].to_numpy(), "at least one red, logistic"),
    ], ignore_index=True)

    # 5. Importance, pooled over the test seasons (weighted by matches)
    I = pd.DataFrame(imp)
    base_dev = score_tab.set_index("model")["poisson_deviance"]
    importance = (I.assign(w=I["increase"] * I["n"]).groupby(["model", "group"], sort=False)
                  .agg(w=("w", "sum"), n=("n", "sum"),
                       seasons_worse=("increase", lambda v: int((v > 0).sum())))
                  .reset_index())
    importance["deviance_increase"] = importance["w"] / importance["n"]
    importance["pct_of_deviance"] = 100 * importance["deviance_increase"] / importance["model"].map(base_dev)
    importance["n_seasons"] = len(folds)
    order = {m: i for i, m in enumerate(IMPORTANCE_MODELS)}
    importance = (importance.drop(columns=["w", "n"])
                  .assign(_o=importance["model"].map(order))
                  .sort_values(["_o", "deviance_increase"], ascending=[True, False])
                  .drop(columns="_o").reset_index(drop=True))

    # 6. Tipping points and 7. explanations, on the last test season
    last = folds[-1]
    X_last = last.test[ALL_FEATURES]
    curves, tips = [], []
    for feat in PD_FEATURES:
        for n in (HEADLINE, GLM_MAIN):
            c = partial_dependence(last_models[n], X_last, feat, s.pd_grid).assign(model=n)
            curves.append(c)
            tips.append({"feature": feat, "model": n, **biggest_step(c)})
    pd_curves, tipping = pd.concat(curves, ignore_index=True), pd.DataFrame(tips)

    grouped, base_value = shap_by_group(last_models[HEADLINE], X_last, ALL_GROUPS)
    shap_global = (grouped.abs().mean().rename("mean_abs_cards").sort_values(ascending=False)
                   .rename_axis("group").reset_index())
    lp = P[P["Season"] == last.test_season].set_index("Match_ID")
    expl = last.test[["Match_ID", "Season", "MatchDate", "HomeTeam", "AwayTeam", "Referee"]].copy()
    expl["predicted_cards"] = lp.loc[expl["Match_ID"], HEADLINE].to_numpy()
    expl[f"chance_{CARDFEST}plus"] = lp.loc[expl["Match_ID"], f"{HEADLINE} | P{CARDFEST}+"].to_numpy()
    expl["average_match"] = base_value
    explanations = pd.concat([expl, grouped.round(3)], axis=1)
    explanations["actual_cards"] = last.test[TARGET].to_numpy()   # for the report only; not saved

    # 8. Home side vs away side
    sides = side_analysis(df, folds, s)

    # 9. Leakage demonstration on the last fold: the headline forest also given the match's fouls
    best_last = next(b for b in best_rows if b["model"] == HEADLINE and b["test_season"] == last.test_season)
    best_last = {k: v for k, v in best_last.items() if k not in ("model", "test_season")}
    leak_feats = ALL_FEATURES + ["Total_Fouls"]
    leak = fit_quiet(make_forest(s.n_trees, **best_last), last.train_tune[leak_feats], last.train_tune[TARGET])
    y_last = last.test[TARGET].to_numpy()
    leakage_demo = {"season": last.test_season, "honest_MAE": scores(y_last, lp.loc[last.test["Match_ID"], HEADLINE].to_numpy())["MAE"],
                    **scores(y_last, safe_pred(leak, last.test[leak_feats]))}

    return Results(notes, pd.concat(tuning, ignore_index=True), pd.DataFrame(best_rows), score_tab,
                   season_scores, comparisons, luck, probs, calibration, importance, pd_curves, tipping,
                   shap_global, explanations, sides, leakage_demo)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def format_report(r: Results) -> str:
    n = r.notes
    lines = [
        "STAGE 3: PREDICTING A MATCH'S CARDS BEFORE KICK-OFF (MACHINE LEARNING)",
        "=" * 72,
        f"Matches analysed: {n['analysed']} (2014/15 burn-in excluded)",
        f"Walk-forward test seasons: {n['test_seasons']} ({n['n_test']} matches). Each is predicted by",
        f"models fitted only on earlier seasons (first fold trains on {n['first_train']}).",
        "",
        "1. SCORES, ALL TEST SEASONS POOLED",
        f"   {'model':<32}{'avg miss':>9}{'RMSE':>7}{'Poisson dev.':>13}{'skill':>8}{'mean pred':>10}",
    ]
    for _, row in r.scores.iterrows():
        lines.append(f"   {row['model']:<32}{row['MAE']:>9.3f}{row['RMSE']:>7.3f}{row['poisson_deviance']:>13.3f}"
                     f"{row['skill_vs_average_pct']:>7.1f}%{row['mean_prediction']:>10.2f}")
    lines += [f"   Actual mean cards per match: {r.scores['mean_actual'].iloc[0]:.2f}. "
              "skill = % of the training-average deviance removed.", "",
              "   Per season (Poisson deviance; lower is better):"]
    piv = r.season_scores.pivot(index="model", columns="test_season", values="poisson_deviance")
    piv = piv.loc[r.scores["model"]]
    lines.append(f"   {'':<32}" + "".join(f"{c:>9}" for c in piv.columns))
    for m, row in piv.iterrows():
        lines.append(f"   {m:<32}" + "".join(f"{v:>9.3f}" for v in row))
    act = r.season_scores.groupby("test_season")["mean_actual"].first()
    lines.append(f"   {'(actual mean cards)':<32}" + "".join(f"{v:>9.2f}" for v in act))

    lines += ["", "2. IS THE DIFFERENCE REAL? (a minus b; negative = a is better; 95% interval,",
              "   resampling whole matchdays)"]
    for _, c in r.comparisons.iterrows():
        lines.append(f"   {c['model_a']} vs {c['model_b']}:")
        lines.append(f"      deviance {c['dev_diff']:+.4f} [{c['dev_low']:+.4f}, {c['dev_high']:+.4f}]   "
                     f"avg miss {c['MAE_diff']:+.3f} [{c['MAE_low']:+.3f}, {c['MAE_high']:+.3f}]")

    lines += ["", "3. THE LUCK CEILING",
              f"   If the Poisson model's predictions were exactly right, cards would still vary by chance "
              f"(extra spread alpha ~ {r.luck['alpha']:.3f}).",
              f"   A perfect model would still miss by {r.luck['MAE']:.3f} cards a match on average "
              f"(Poisson deviance {r.luck['poisson_deviance']:.3f}).",
              "", "4. PROBABILITIES (Brier score: lower is better; skill vs always saying the base rate)"]
    for _, p in r.probs.iterrows():
        lines.append(f"   {p['outcome']:<17} {p['model']:<32} Brier {p['brier']:.4f}  skill {p['brier_skill_pct']:+5.1f}%"
                     f"  (said {p['mean_predicted']:.1%} on average, happened {p['happened']:.1%})")
    lines.append("   Calibration (test matches in five equal groups by predicted chance):")
    for label, t in r.calibration.groupby("outcome", sort=False):
        lines.append(f"     {label}: " + "; ".join(f"said {a:.0%}, happened {b:.0%}"
                                                    for a, b in zip(t["predicted"], t["happened"])))

    lines += ["", "5. WHAT MATTERS (shuffle a group of inputs in the test seasons; how much worse does it get?)"]
    for model, t in r.importance.groupby("model", sort=False):
        lines.append(f"   {model}:")
        for _, row in t.iterrows():
            lines.append(f"     {row['group']:<42} {row['deviance_increase']:+.4f} ({row['pct_of_deviance']:+.2f}% "
                         f"of deviance; worse in {row['seasons_worse']}/{row['n_seasons']} seasons)")
    lines += ["", f"   SHAP, {HEADLINE}, last test season: average size of each group's push (cards)"]
    for _, row in r.shap_global.iterrows():
        lines.append(f"     {row['group']:<42} {row['mean_abs_cards']:.3f}")

    lines += ["", "6. TIPPING POINTS (partial dependence, last test season; biggest jump between neighbours)"]
    for _, t in r.tipping.iterrows():
        lines.append(f"   {t['feature']:<17} {t['model']:<27} step {t['step']:+.3f} between {t['from']:.3f} "
                     f"and {t['to']:.3f}; low-to-high {t['total_change']:+.3f}; range {t['range']:.3f}")

    e = r.explanations
    groups = [g for g in ALL_GROUPS if g in e.columns]
    lines += ["", f"7. SINGLE-MATCH EXPLANATIONS ({HEADLINE}, {e['Season'].iloc[0]})",
              f"   Average match: {e['average_match'].iloc[0]:.2f} cards. The five matches it expected most cards in:"]
    for _, row in e.sort_values("predicted_cards", ascending=False).head(5).iterrows():
        top = sorted(((row[g], g) for g in groups), key=lambda x: -abs(x[0]))[:3]
        why = ", ".join(f"{g} {v:+.2f}" for v, g in top)
        lines.append(f"   {row['MatchDate']:%d %b %Y} {row['HomeTeam']} v {row['AwayTeam']} ({row['Referee']}): "
                     f"predicted {row['predicted_cards']:.2f} ({row[f'chance_{CARDFEST}plus']:.0%} chance of "
                     f"{CARDFEST}+), actual {int(row['actual_cards'])}.")
        lines.append(f"      Biggest pushes: {why}")

    sd = r.sides
    lines += ["", "8. HOME SIDE vs AWAY SIDE (two rows per match, same test seasons)"]
    for _, row in sd["scores"].iterrows():
        lines.append(f"   {row['model']:<22} avg miss {row['MAE']:.3f}, Poisson deviance {row['poisson_deviance']:.3f}")
    lines.append(f"   Away sides' extra cards, actual in the test seasons: {sd['actual_gap_pct']:+.1f}%")
    for m, v in sd["gaps"].groupby("model", sort=False)["away_vs_home_pct"].mean().items():
        lines.append(f"   ... as learned by {m}, all else equal: {v:+.1f}%")
    if sd["crowd"]:
        c = sd["crowd"]
        lines.append(f"   Empty-stadium matches (forest fitted on all seasons; descriptive): away extra cards "
                     f"{c['as played']:+.1f}% as played,")
        lines.append(f"   {c['crowd flag switched on']:+.1f}% with the crowd flag switched back on "
                     f"(actual gap in those matches {c['actual']:+.1f}%)")

    d = r.leakage_demo
    lines += ["", "9. WHY LEAKAGE MATTERS (demonstration only, never a result)",
              f"   {d['season']}: the honest forest misses by {d['honest_MAE']:.3f} cards a match. Given the "
              f"match's fouls as well, it 'improves' to {d['MAE']:.3f}",
              f"   (Poisson deviance {d['poisson_deviance']:.3f}). That gain comes from knowing part of the answer.",
              "", "10. SETTINGS CHOSEN ON EACH TUNE SEASON"]
    for _, b in r.best_params.iterrows():
        params = {k: v for k, v in b.items() if k not in ("model", "test_season") and pd.notna(v)}
        if params:
            lines.append(f"   {b['test_season']} {b['model']:<32} " + ", ".join(f"{k}={v:g}" for k, v in params.items()))
    return "\n".join(lines)


def save(r: Results, results_dir: Path = RESULTS_DIR) -> None:
    results_dir.mkdir(parents=True, exist_ok=True)
    r.scores.to_csv(results_dir / "model_scores.csv", index=False)
    r.season_scores.to_csv(results_dir / "model_scores_by_season.csv", index=False)
    r.comparisons.to_csv(results_dir / "model_comparisons.csv", index=False)
    r.probs.to_csv(results_dir / "probability_scores.csv", index=False)
    r.calibration.to_csv(results_dir / "calibration.csv", index=False)
    r.importance.to_csv(results_dir / "feature_importance.csv", index=False)
    r.shap_global.to_csv(results_dir / "shap_by_group.csv", index=False)
    r.pd_curves.to_csv(results_dir / "partial_dependence.csv", index=False)
    r.tipping.to_csv(results_dir / "tipping_points.csv", index=False)
    r.tuning.to_csv(results_dir / "tuning_grid.csv", index=False)
    r.best_params.to_csv(results_dir / "chosen_settings.csv", index=False)
    r.sides["scores"].to_csv(results_dir / "side_model_scores.csv", index=False)
    r.sides["gaps"].to_csv(results_dir / "side_home_away_gap.csv", index=False)
    # Model outputs only: no actual cards, so Football-Data's match data is not republished
    r.explanations.drop(columns="actual_cards").to_csv(results_dir / "match_explanations_2025_26.csv", index=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Stage 3 machine-learning card model")
    parser.add_argument("--input", type=Path, default=INPUT_FILE)
    parser.add_argument("--save", action="store_true",
                        help="save tables to results/rf/ and the report to docs/rf_report.txt")
    parser.add_argument("--quick", action="store_true", help="fewer trees and repeats (a test run)")
    args = parser.parse_args(argv)
    if not args.input.exists():
        print(f"No file at {args.input}. Run the Alteryx workflows (or build_xcards.py) first.")
        return 1
    results = run(pd.read_csv(args.input), QUICK if args.quick else Settings())
    text = format_report(results)
    print(text)
    if args.save:
        save(results)
        REPORT_FILE.write_text(text + "\n", encoding="utf-8")
        print(f"\nSaved tables to {RESULTS_DIR.relative_to(REPO_ROOT)}/ and the report to "
              f"{REPORT_FILE.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
