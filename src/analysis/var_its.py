"""Stage 2 VAR analysis: interrupted time series (ITS) on cards, fouls and home advantage.

Question: did refereeing change when VAR arrived in August 2019, once we allow for
the trend that was already under way, and can we tell the VAR change apart from the
Covid months when stadiums were empty?

Reads the QA-approved Alteryx output ``data/processed/matches_xcards.csv`` (all 12
seasons, 2014/15 included: this analysis does not need xCards).

Run from the repository root:

    python src/analysis/var_its.py            # print the report
    python src/analysis/var_its.py --save     # ...and save tables to results/var/
                                              #    and the report to docs/var_report.txt

How it works, in plain terms
----------------------------
1. Interrupted time series. Fit one long-run trend line through all twelve
   seasons and ask whether the data JUMPS at August 2019 (a "step") on top of it.
   The trend line without the jump is the "counterfactual": what we would have
   expected with no VAR.
2. Separate the overlapping changes. Three things switch on at known dates and
   each gets its own step, so they are not blamed on each other:
     - VAR (from 1 Aug 2019)
     - empty stadiums (VAR_Period == "VAR without crowds", Jun 2020 - May 2021)
     - the 2023/24 dissent crackdown (Rule_DissentCrackdown)
   The 2019/20 manager-cards rule and the 2019 handball law start on the same day
   as VAR, so they cannot be separated: the VAR terms mean "the VAR era".
3. Raw counts, NOT xCards. The xCards baseline is built from each team's previous
   20 matches, so it catches up with any league-wide change within half a season
   and would hide the very shift we want to measure. Season effects are left out
   for the same reason: they would soak up the VAR change.
4. Count models, one row per match: negative binomial for yellows and fouls,
   Poisson for reds (about 0.1 per team per match, too rare to estimate the extra
   spread). Month-of-season effects (cards rise as the season goes on) and the
   fixture controls from Stage 1 (Is_Derby, Is_Top6, betting-odds strength gap)
   stop a change in the mix of games looking like a change in refereeing.
5. Home advantage. Cards: two rows per match (home side, away side); every ITS
   term is interacted with Is_Home, so we measure how the home/away card GAP
   changed. Goals: home goal margin (home minus away goals) with a linear model.
   Betting odds are NOT used here, because the odds themselves price in home
   advantage and would absorb the effect we are measuring.
6. Honest errors. Matches in the same month share shocks (refereeing directives,
   fixture pile-ups), so standard errors are clustered by calendar month.
7. Checks. (a) Slope-change model: lets the trend BEND after VAR as well as jump,
   and reports the net change over the VAR-with-crowds matches. Not the headline,
   because it extends a line fitted to only five pre-VAR seasons for seven more
   years, and with rare events (reds) that extrapolation is fragile.
   (b) Placebo breaks: the main model on PRE-VAR data only, with a fake VAR date
   in Aug 2016 and Aug 2017. These should find nothing; if they do, the ITS is
   picking up noise or curvature.
   (c) Summer ranking (added after the first real-data run, when check (b) failed for
   yellows and fouls): season-by-season levels, and how the VAR summer's jump ranks
   against the jumps across ordinary summers. See summer_jumps().
8. Benjamini-Hochberg (q = 0.05) across the 10 headline terms of the main models
   (VAR jump and empty stadiums, for yellows, reds, fouls, home/away gap, home goals).

Decisions fixed before running on the real data: see docs/decisions.md (2026-12-18).
"""

from __future__ import annotations

import argparse
import sys
import warnings
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

try:  # run as a script (python src/analysis/var_its.py) or imported by the tests
    from analysis.bias_analysis import bh_qvalues
except ImportError:  # pragma: no cover
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from analysis.bias_analysis import bh_qvalues

REPO_ROOT = Path(__file__).resolve().parents[2]
INPUT_FILE = REPO_ROOT / "data" / "processed" / "matches_xcards.csv"
RESULTS_DIR = REPO_ROOT / "results" / "var"
REPORT_FILE = REPO_ROOT / "docs" / "var_report.txt"

START = pd.Timestamp("2014-08-01")
VAR_START = pd.Timestamp("2019-08-01")
PLACEBO_BREAKS = ["2016-08-01", "2017-08-01"]
FDR_Q = 0.05
N_SIM = 2000              # simulation draws for the "net VAR-era change" interval
SEED = 20261218

CONTROLS = "Is_Derby + Is_Top6 + Strength_Gap_Abs"
MAIN_TERMS = "Years + VAR + No_Crowd + Dissent_Rule"                     # steps + one trend
SLOPE_TERMS = "Years + VAR + Years_Since_VAR + No_Crowd + Dissent_Rule"  # + trend change
SEASONALITY = "C(Season_Month)"

# (model name, outcome column, family, terms)
MATCH_MODELS = [
    ("Yellows", "Total_Yellows", "nb"),
    ("Reds", "Total_Reds", "poisson"),
    ("Fouls", "Total_Fouls", "nb"),
]
# Terms whose p-values go into the BH family (the VAR-era answers)
HEADLINE_TERMS = ["VAR", "No_Crowd", "Is_Home:VAR", "Is_Home:No_Crowd"]

TERM_LABELS = {
    "Years": "Long-run trend, per season",
    "VAR": "Jump when VAR arrived (Aug 2019)",
    "Years_Since_VAR": "Change in trend after VAR, per season",
    "No_Crowd": "Empty stadiums (Jun 2020 - May 2021)",
    "Dissent_Rule": "2023/24 dissent crackdown",
    "Is_Home": "Home side vs away side (Aug 2014, before VAR)",
    "Is_Home:Years": "Home/away gap: long-run trend",
    "Is_Home:VAR": "Home/away gap: jump when VAR arrived",
    "Is_Home:Years_Since_VAR": "Home/away gap: trend change after VAR",
    "Is_Home:No_Crowd": "Home/away gap: empty stadiums",
    "Is_Home:Dissent_Rule": "Home/away gap: dissent crackdown",
    "Fake_Break": "Fake jump (placebo)",
    "Is_Home:Fake_Break": "Home/away gap: fake jump (placebo)",
}


# ---------------------------------------------------------------------------
# Loading and reshaping
# ---------------------------------------------------------------------------

def season_month(dates: pd.Series) -> pd.Series:
    """Month of the season: Aug = 1 ... May = 10. June/July (only the 2020 restart) join May."""
    m = (dates.dt.month - 8) % 12 + 1
    return m.clip(upper=10)


def prepare(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Analysis table: ITS time terms, seasonality, controls. No burn-in exclusion needed."""
    df = raw.copy()
    df["MatchDate"] = pd.to_datetime(df["MatchDate"])
    notes = {"matches_in_file": len(df)}
    needed = ["Total_Yellows", "Total_Reds", "Total_Fouls", "HY", "AY", "HR", "AR",
              "FTHG", "FTAG", "VAR_Period", "MktAvgH", "MktAvgD", "MktAvgA"]
    df = df.dropna(subset=needed)
    notes["analysed"] = len(df)
    notes["pre_var"] = int((df["MatchDate"] < VAR_START).sum())
    notes["no_crowd"] = int((df["VAR_Period"] == "VAR without crowds").sum())
    notes["var_crowds"] = int((df["VAR_Period"] == "VAR with crowds").sum())
    df["Years"] = (df["MatchDate"] - START).dt.days / 365.25
    df["VAR"] = (df["MatchDate"] >= VAR_START).astype(int)
    df["Years_Since_VAR"] = np.maximum(0.0, (df["MatchDate"] - VAR_START).dt.days / 365.25)
    df["No_Crowd"] = (df["VAR_Period"] == "VAR without crowds").astype(int)
    if "Rule_DissentCrackdown" in df:
        df["Dissent_Rule"] = df["Rule_DissentCrackdown"].astype(int)
    else:
        df["Dissent_Rule"] = (df["MatchDate"] >= "2023-08-01").astype(int)
    df["Season_Month"] = season_month(df["MatchDate"])
    df["Year_Month"] = df["MatchDate"].dt.to_period("M").astype(str)
    inv = 1 / df[["MktAvgH", "MktAvgD", "MktAvgA"]]
    total = inv.sum(axis=1)
    df["Strength_Gap_Abs"] = ((inv["MktAvgH"] - inv["MktAvgA"]) / total).abs()
    df["Home_Goal_Margin"] = df["FTHG"] - df["FTAG"]
    return df.sort_values("MatchDate").reset_index(drop=True), notes


def to_sides(df: pd.DataFrame) -> pd.DataFrame:
    """Two rows per match: cards received by the home side and by the away side."""
    keep = ["Match_ID", "Season", "MatchDate", "Year_Month", "Season_Month", "Years", "VAR",
            "Years_Since_VAR", "No_Crowd", "Dissent_Rule", "Is_Derby", "Is_Top6"]
    home = df[keep].assign(Is_Home=1, Cards=df["HY"] + df["HR"])
    away = df[keep].assign(Is_Home=0, Cards=df["AY"] + df["AR"])
    return pd.concat([home, away], ignore_index=True)


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

@dataclass
class Fit:
    name: str
    family: str
    result: object
    data: pd.DataFrame


def _drop_constant(rhs: str, data: pd.DataFrame) -> str:
    """Remove terms that never vary in this data (e.g. no dissent rule in a short test league)."""
    kept = []
    for term in (t.strip() for t in rhs.split("+")):
        cols = [c for c in term.split(":") if c in data.columns]
        if cols and data[cols].prod(axis=1).nunique() <= 1:
            continue
        kept.append(term)
    return " + ".join(kept)


def fit_model(name: str, outcome: str, family: str, rhs: str, data: pd.DataFrame) -> Fit:
    """Fit one ITS model with standard errors clustered by calendar month."""
    formula = f"{outcome} ~ {_drop_constant(rhs, data)}"
    groups = pd.factorize(data["Year_Month"])[0]
    cov = {"cov_type": "cluster", "cov_kwds": {"groups": groups}}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if family == "nb":
            res = smf.negativebinomial(formula, data).fit(disp=0, maxiter=300, method="bfgs", **cov)
        elif family == "poisson":
            res = smf.poisson(formula, data).fit(disp=0, maxiter=300, **cov)
        else:
            res = smf.ols(formula, data).fit(**cov)
    return Fit(name, family, res, data)


def effect_table(fit: Fit, model_label: str | None = None) -> pd.DataFrame:
    """One row per ITS term. Count models: % change in the rate. Linear model: goals."""
    res = fit.result
    ci = res.conf_int()
    rows = []
    for term in res.params.index:
        if term in ("Intercept", "alpha") or term.startswith("C(") or term in CONTROLS.split(" + "):
            continue
        est, lo, hi = res.params[term], ci.loc[term, 0], ci.loc[term, 1]
        row = {"model": model_label or fit.name, "term": term,
               "meaning": TERM_LABELS.get(term, term), "p_value": res.pvalues[term],
               "n_obs": int(res.nobs)}
        if fit.family == "ols":
            row.update(scale="goals per match", estimate=est, CI_low=lo, CI_high=hi)
        else:
            row.update(scale="% change", estimate=100 * (np.exp(est) - 1),
                       CI_low=100 * (np.exp(lo) - 1), CI_high=100 * (np.exp(hi) - 1))
        rows.append(row)
    return pd.DataFrame(rows)


def counterfactual_frame(data: pd.DataFrame) -> pd.DataFrame:
    """Same matches with VAR and empty stadiums switched off (the dissent rule stays on:
    it is a separate rule change, not part of the question "what did VAR do?")."""
    return data.assign(VAR=0, Years_Since_VAR=0.0, No_Crowd=0)


def design_matrix(res, data: pd.DataFrame) -> np.ndarray:
    """The model's right-hand-side matrix for new rows (works for patsy and formulaic,
    i.e. statsmodels 0.14 and 0.15)."""
    spec = getattr(res.model.data, "model_spec", None) or getattr(res.model.data, "design_info")
    if hasattr(spec, "get_model_matrix"):
        return np.asarray(spec.get_model_matrix(data), dtype=float)
    import patsy  # statsmodels dependency
    return np.asarray(patsy.build_design_matrices([spec], data)[0], dtype=float)


def net_var_effect(fit: Fit, n_sim: int = N_SIM, seed: int = SEED) -> dict[str, float]:
    """Average change over all VAR-with-crowds matches: fitted vs no-VAR counterfactual.

    Combines the step and the slope change into one number ("across the VAR era, X %
    more/fewer than the old trend predicts"). Interval by simulating the coefficients
    from their estimated (clustered) covariance.
    """
    res = fit.result
    era = fit.data[(fit.data["VAR"] == 1) & (fit.data["No_Crowd"] == 0)]
    if era.empty:
        return {}
    names = [n for n in res.params.index if n != "alpha"]
    beta = res.params[names].to_numpy()
    cov = res.cov_params().loc[names, names].to_numpy()
    x_act, x_cf = design_matrix(res, era), design_matrix(res, counterfactual_frame(era))
    draws = np.random.default_rng(seed).multivariate_normal(beta, cov, size=n_sim)

    def change(b: np.ndarray) -> np.ndarray:
        if fit.family == "ols":
            return (x_act @ b.T - x_cf @ b.T).mean(axis=0)
        return 100 * (np.exp(x_act @ b.T).sum(axis=0) / np.exp(x_cf @ b.T).sum(axis=0) - 1)

    point = float(np.atleast_1d(change(beta[None, :]))[0])
    sims = change(draws)
    return {"model": fit.name, "term": "Net VAR-era change",
            "meaning": "VAR-with-crowds matches vs the extended pre-VAR trend",
            "scale": "goals per match" if fit.family == "ols" else "% change",
            "estimate": point, "CI_low": float(np.percentile(sims, 2.5)),
            "CI_high": float(np.percentile(sims, 97.5)),
            "p_value": float(2 * min((sims <= 0).mean(), (sims >= 0).mean())),
            "n_obs": len(era)}


# ---------------------------------------------------------------------------
# Descriptive tables (also the Tableau inputs)
# ---------------------------------------------------------------------------

def period_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Plain averages per season and VAR period: what actually happened, no model."""
    g = df.assign(Home_Cards=df["HY"] + df["HR"], Away_Cards=df["AY"] + df["AR"],
                  Home_Win=(df["FTHG"] > df["FTAG"]).astype(int))
    out = g.groupby(["Season", "VAR_Period"], sort=False).agg(
        Matches=("Match_ID", "size"), First=("MatchDate", "min"),
        Yellows=("Total_Yellows", "mean"), Reds=("Total_Reds", "mean"),
        Fouls=("Total_Fouls", "mean"), Home_Cards=("Home_Cards", "mean"),
        Away_Cards=("Away_Cards", "mean"), Home_Goal_Margin=("Home_Goal_Margin", "mean"),
        Home_Win_Rate=("Home_Win", "mean")).reset_index()
    out["Away_minus_Home_Cards"] = out["Away_Cards"] - out["Home_Cards"]
    out["Cards_per_Foul"] = (out["Yellows"] + out["Reds"]) / out["Fouls"]
    return out.sort_values("First").drop(columns="First").reset_index(drop=True)


def monthly_series(df: pd.DataFrame, fits: dict[str, Fit]) -> pd.DataFrame:
    """Per calendar month: observed averages, model fit and no-VAR counterfactual."""
    d = df.copy()
    for name, fit in fits.items():
        if fit.family == "ols" or name not in ("Yellows", "Reds", "Fouls"):
            continue
        d[f"{name}_Fitted"] = fit.result.predict(d)
        d[f"{name}_No_VAR"] = fit.result.predict(counterfactual_frame(d))
    hg = fits.get("Home goal margin")
    if hg is not None:
        d["Home_Goal_Margin_Fitted"] = hg.result.predict(d)
        d["Home_Goal_Margin_No_VAR"] = hg.result.predict(counterfactual_frame(d))
    d["Home_Cards"] = d["HY"] + d["HR"]
    d["Away_Cards"] = d["AY"] + d["AR"]
    value_cols = ["Total_Yellows", "Total_Reds", "Total_Fouls", "Home_Cards", "Away_Cards",
                  "Home_Goal_Margin"] + [c for c in d.columns if c.endswith(("_Fitted", "_No_VAR"))]
    out = d.groupby("Year_Month").agg(
        Month_Start=("MatchDate", "min"), Season=("Season", "first"),
        VAR_Period=("VAR_Period", "first"), Matches=("Match_ID", "size"),
        **{c: (c, "mean") for c in value_cols}).reset_index()
    out["Month_Start"] = out["Month_Start"].dt.to_period("M").dt.start_time.dt.strftime("%Y-%m-%d")
    return out.rename(columns={"Total_Yellows": "Yellows", "Total_Reds": "Reds",
                               "Total_Fouls": "Fouls"})


# ---------------------------------------------------------------------------
# Run everything
# ---------------------------------------------------------------------------

@dataclass
class Results:
    effects: pd.DataFrame
    slope_check: pd.DataFrame
    placebo: pd.DataFrame
    summers: pd.DataFrame
    periods: pd.DataFrame
    monthly: pd.DataFrame
    notes: dict = field(default_factory=dict)


BOUNDARY_TYPES = {2019: "VAR arrives", 2020: "Crowds leave", 2021: "Crowds return",
                  2023: "Dissent crackdown"}


def summer_jumps(df: pd.DataFrame, sides: pd.DataFrame) -> pd.DataFrame:
    """CHECK 3 (added 18 Dec 2026 AFTER the first real-data run; see docs/decisions.md).

    The placebo dates showed that ordinary summers can move yellows and fouls by 10-20 %
    (new refereeing guidance every season), and month-clustered errors do not know that.
    So: give every season its own level (season effects), measure the jump across each
    summer, and ask how the VAR summer ranks against the "normal" summers, i.e. those with
    no known change (not 2019, 2020, 2021 or 2023). With 7 normal summers, even the
    biggest jump of all can only reach p = 1/8 = 0.125: twelve seasons cannot prove a
    one-off jump that is no bigger than the league's usual summer swings.

    The 92 empty-stadium restart matches of 2019/20 are left out here, so 2019/20 is its
    with-crowds part and 2020/21 is a whole season without crowds.
    """
    df = df[~((df["No_Crowd"] == 1) & (df["Season"] == "2019/20"))]
    sides = sides[~((sides["No_Crowd"] == 1) & (sides["Season"] == "2019/20"))]
    specs = [(name, y, fam, f"C(Season) + {SEASONALITY} + {CONTROLS}", df, "C(Season)[T.")
             for name, y, fam in MATCH_MODELS]
    specs.append(("Home/away cards", "Cards", "nb",
                  f"Is_Home * C(Season) + {SEASONALITY} + Is_Derby + Is_Top6",
                  sides, "Is_Home:C(Season)[T."))
    specs.append(("Home goal margin", "Home_Goal_Margin", "ols",
                  f"C(Season) + {SEASONALITY}", df, "C(Season)[T."))
    seasons = sorted(df["Season"].unique())
    rows = []
    for name, y, fam, rhs, data, prefix in specs:
        res = fit_model(name, y, fam, rhs, data).result
        level = np.array([0.0] + [res.params.get(f"{prefix}{s}]", np.nan) for s in seasons[1:]])
        for prev, cur, a, b in zip(seasons[:-1], seasons[1:], level[:-1], level[1:]):
            year = int(cur[:4])
            jump = (b - a) if fam == "ols" else 100 * (np.exp(b - a) - 1)
            rows.append({"model": name, "summer": f"Summer {year}", "from_season": prev,
                         "to_season": cur, "boundary": BOUNDARY_TYPES.get(year, "Normal summer"),
                         "jump": jump, "scale": "goals per match" if fam == "ols" else "% change"})
    out = pd.DataFrame(rows)
    out["abs_jump"] = out["jump"].abs()
    out["rank_among_normal_plus_this"] = np.nan
    out["empirical_p"] = np.nan
    for name, g in out.groupby("model"):
        normal = g.loc[g["boundary"] == "Normal summer", "abs_jump"].to_numpy()
        for idx, row in g.iterrows():
            others = normal if row["boundary"] != "Normal summer" else normal[normal != row["abs_jump"]]
            bigger = int((others >= row["abs_jump"]).sum())
            out.loc[idx, "rank_among_normal_plus_this"] = bigger + 1
            out.loc[idx, "empirical_p"] = (bigger + 1) / (len(others) + 1)
    return out.drop(columns="abs_jump")


def placebo_fits(df: pd.DataFrame, sides: pd.DataFrame) -> pd.DataFrame:
    """Fake VAR dates inside the pre-VAR seasons. Should show nothing."""
    pre = df[df["VAR"] == 0]
    pre_sides = sides[sides["VAR"] == 0]
    rows = []
    for brk in PLACEBO_BREAKS:
        t0 = pd.Timestamp(brk)

        def add_fake(d: pd.DataFrame) -> pd.DataFrame:
            return d.assign(Fake_Break=(d["MatchDate"] >= t0).astype(int))

        rhs = f"Years + Fake_Break + {SEASONALITY} + {CONTROLS}"
        fits = [fit_model(name, y, fam, rhs, add_fake(pre)) for name, y, fam in MATCH_MODELS]
        side_rhs = ("Is_Home * (Years + Fake_Break) + "
                    f"{SEASONALITY} + Is_Derby + Is_Top6")
        fits.append(fit_model("Home/away cards", "Cards", "nb", side_rhs, add_fake(pre_sides)))
        fits.append(fit_model("Home goal margin", "Home_Goal_Margin", "ols",
                              f"Years + Fake_Break + {SEASONALITY}", add_fake(pre)))
        for f in fits:
            t = effect_table(f)
            wanted = ["Is_Home:Fake_Break"] if f.name == "Home/away cards" else ["Fake_Break"]
            t = t[t["term"].isin(wanted)].assign(fake_break=brk)
            rows.append(t)
    return pd.concat(rows, ignore_index=True)


def fit_all(df: pd.DataFrame, sides: pd.DataFrame, terms: str) -> dict[str, Fit]:
    """The five ITS models (yellows, reds, fouls, home/away card gap, home goal margin)."""
    fits = {name: fit_model(name, outcome, family, f"{terms} + {SEASONALITY} + {CONTROLS}", df)
            for name, outcome, family in MATCH_MODELS}
    fits["Home/away cards"] = fit_model(
        "Home/away cards", "Cards", "nb",
        f"Is_Home * ({terms}) + {SEASONALITY} + Is_Derby + Is_Top6", sides)
    fits["Home goal margin"] = fit_model(
        "Home goal margin", "Home_Goal_Margin", "ols", f"{terms} + {SEASONALITY}", df)
    return fits


def effects_of(fits: dict[str, Fit], with_net: bool) -> pd.DataFrame:
    tables = []
    for name, fit in fits.items():
        t = effect_table(fit)
        if name == "Home/away cards":   # keep the gap terms; plain terms describe away sides
            t = t[t["term"].str.startswith("Is_Home")]
        tables.append(t)
        if with_net and name != "Home/away cards":
            tables.append(pd.DataFrame([net_var_effect(fit)]))
    return pd.concat(tables, ignore_index=True)


def run(raw: pd.DataFrame, with_placebo: bool = True) -> Results:
    df, notes = prepare(raw)
    sides = to_sides(df)

    main_fits = fit_all(df, sides, MAIN_TERMS)
    effects = effects_of(main_fits, with_net=False)
    headline = effects["term"].isin(HEADLINE_TERMS)
    effects["q_value"] = np.nan
    effects.loc[headline, "q_value"] = bh_qvalues(effects.loc[headline, "p_value"].to_numpy())

    slope_check = effects_of(fit_all(df, sides, SLOPE_TERMS), with_net=True)
    placebo = placebo_fits(df, sides) if with_placebo else pd.DataFrame()
    summers = summer_jumps(df, sides)
    return Results(effects, slope_check, placebo, summers, period_summary(df),
                   monthly_series(df, main_fits), notes)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def _fmt(row: pd.Series) -> str:
    unit = "%" if row["scale"] == "% change" else " goals"
    sign = "+" if row["estimate"] >= 0 else ""
    q = f", q = {row['q_value']:.3f}" if "q_value" in row and pd.notna(row.get("q_value")) else ""
    return (f"   {row['meaning']:<55} {sign}{row['estimate']:.1f}{unit} "
            f"(95% CI {row['CI_low']:.1f} to {row['CI_high']:.1f}; p = {row['p_value']:.3f}{q})"
            if unit == "%" else
            f"   {row['meaning']:<55} {sign}{row['estimate']:.3f}{unit} "
            f"(95% CI {row['CI_low']:.3f} to {row['CI_high']:.3f}; p = {row['p_value']:.3f}{q})")


def format_report(r: Results) -> str:
    n = r.notes
    out = ["STAGE 2: HOW VAR CHANGED REFEREEING (interrupted time series)",
           "=" * 66,
           f"Matches analysed: {n['analysed']} of {n['matches_in_file']} "
           f"(pre-VAR {n['pre_var']}, VAR with crowds {n['var_crowds']}, "
           f"VAR without crowds {n['no_crowd']})",
           "Count models: % change in the rate. Home goal margin: goals per match.",
           "q = Benjamini-Hochberg adjusted p across the headline VAR and crowd terms.", ""]
    for model in r.effects["model"].unique():
        out.append(f"{model}:")
        for _, row in r.effects[r.effects["model"] == model].iterrows():
            out.append(_fmt(row))
        out.append("")
    out.append("CHECK 1: trend allowed to bend after VAR (slope-change model)")
    keep = ["VAR", "Years_Since_VAR", "Net VAR-era change", "Is_Home:VAR", "Is_Home:Years_Since_VAR"]
    for _, row in r.slope_check[r.slope_check["term"].isin(keep)].iterrows():
        out.append(f"  {row['model']:<17}{_fmt(row).strip()}")
    if not r.placebo.empty:
        out.append("")
        out.append("CHECK 2: placebo VAR dates inside the pre-VAR seasons (should be nothing)")
        for _, row in r.placebo.iterrows():
            out.append(f"  {row['fake_break']} {row['model']:<17}{_fmt(row).strip()}")
        n_sig = int((r.placebo["p_value"] < 0.05).sum())
        out.append(f"  Placebo terms with p < 0.05: {n_sig} of {len(r.placebo)} "
                   f"(about {0.05 * len(r.placebo):.1f} expected by chance)")
    s = r.summers
    out += ["", "CHECK 3 (added after the first real-data run): how does each known change",
            "rank against the jumps across the normal summers (no known rule change)?",
            "rank 1 = bigger than every normal summer; p = (rank) / (normal summers + 1)"]
    for model in s["model"].unique():
        g = s[s["model"] == model]
        normal = g[g["boundary"] == "Normal summer"]["jump"]
        unit = "" if g["scale"].iloc[0] == "goals per match" else "%"
        out.append(f"  {model}: normal summers range {normal.min():+.2f}{unit} to {normal.max():+.2f}{unit}")
        for _, row in g[g["boundary"] != "Normal summer"].iterrows():
            out.append(f"     {row['boundary']:<18} {row['jump']:+.2f}{unit}  rank "
                       f"{int(row['rank_among_normal_plus_this'])} of {len(normal) + 1}, "
                       f"p = {row['empirical_p']:.3f}")
    out += ["", "Season averages (no model):",
            r.periods[["Season", "VAR_Period", "Matches", "Yellows", "Reds", "Fouls",
                       "Away_minus_Home_Cards", "Home_Goal_Margin"]]
            .to_string(index=False, float_format=lambda x: f"{x:.2f}")]
    return "\n".join(out)


def save(r: Results, results_dir: Path = RESULTS_DIR) -> None:
    results_dir.mkdir(parents=True, exist_ok=True)
    r.effects.to_csv(results_dir / "its_effects.csv", index=False)
    r.slope_check.to_csv(results_dir / "its_slope_check.csv", index=False)
    if not r.placebo.empty:
        r.placebo.to_csv(results_dir / "its_placebo.csv", index=False)
    r.summers.to_csv(results_dir / "summer_jumps.csv", index=False)
    r.periods.to_csv(results_dir / "season_period_summary.csv", index=False)
    r.monthly.to_csv(results_dir / "monthly_series.csv", index=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Stage 2 VAR interrupted time series")
    parser.add_argument("--input", type=Path, default=INPUT_FILE)
    parser.add_argument("--save", action="store_true",
                        help="save tables to results/var/ and the report to docs/var_report.txt")
    args = parser.parse_args(argv)
    if not args.input.exists():
        print(f"No file at {args.input}. Run the Alteryx workflows (or build_xcards.py) first.")
        return 1
    results = run(pd.read_csv(args.input))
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
