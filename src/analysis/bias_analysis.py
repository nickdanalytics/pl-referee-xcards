"""Stage 1 bias analysis: home advantage, fixture context, referees, referee-vs-club.

Reads the QA-approved Alteryx output ``data/processed/matches_xcards.csv`` and
answers four questions, always against the leakage-safe xCards baseline rather
than raw card counts:

  A. Home vs away: do away teams get more cards than their baseline says?
  B. Fixture context: derbies, Big Six meetings, mismatches, blowouts.
  C. Referees: which referees (N >= 30 matches) show more or fewer cards than
     expected, after shrinkage, and do any treat home and away sides differently?
  D. Referee vs club: does any referee card a particular club (N >= 8 fixtures)
     more or less than expected, given the club's baseline AND that referee's
     usual strictness?

Run from the repository root:

    python src/analysis/bias_analysis.py            # print the report
    python src/analysis/bias_analysis.py --save     # ...and save tables to results/bias/
                                                    #    and the report to docs/bias_report.txt

How it works, in plain terms
----------------------------
1. Count models. Cards are counts (0, 1, 2, ...), so we use a NEGATIVE BINOMIAL
   regression: like a Poisson model but allowing more spread than Poisson
   (some matches boil over). The xCards baseline enters as an OFFSET, so every
   coefficient reads as "cards relative to expected". Results are reported as
   incidence rate ratios (IRR): 1.05 = 5 % more cards than expected.
2. Controls. Season effects (absorb league-wide shifts such as VAR, manager
   cards, the 2023/24 dissent crackdown and the baseline's lag), Is_Derby,
   Is_Top6, and the betting-odds strength gap. Controls matter because
   referees are NOT randomly assigned: senior referees get the big, feisty games.
3. Referees, in two stages. Stage 1 fits the model WITHOUT referees and gives
   every match an expected card count. Stage 2 compares each referee's observed
   cards with the sum of those expectations (observed / expected = "card ratio").
4. Shrinkage (empirical Bayes, the textbook way of fitting a random-intercept
   "mixed-effects" model by hand). A referee with 35 matches has a noisy ratio, so
   it is pulled towards the league average, by more when the referee has few matches
   and when referees genuinely differ little. Same idea as the K = 10 shrinkage in xCards.
5. Multiple testing. Testing 30+ referees and 200+ referee-club pairs at the 5 %
   level guarantees false alarms. Benjamini-Hochberg (BH) controls the
   false discovery rate: among results flagged at q < 0.05, at most ~5 % are expected
   to be flukes. BH is applied within each family of tests (listed in FAMILIES).
6. Placebo. Referee names are shuffled within each season many times and the
   whole referee analysis is re-run. If the real data does not beat the shuffled
   data, the "referee effects" are noise.

Decisions fixed before seeing results: see docs/decisions.md (2026-12-17).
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
from scipy import stats

REPO_ROOT = Path(__file__).resolve().parents[2]
INPUT_FILE = REPO_ROOT / "data" / "processed" / "matches_xcards.csv"
RESULTS_DIR = REPO_ROOT / "results" / "bias"
REPORT_FILE = REPO_ROOT / "docs" / "bias_report.txt"

MIN_REF_MATCHES = 30      # project rule: referee baselines need N >= 30
MIN_PAIR_MATCHES = 8      # project rule: referee-vs-club pairs need N >= 8
FDR_Q = 0.05              # Benjamini-Hochberg false discovery rate
HT_BLOWOUT = 3            # half-time margin used as the less circular blowout check
N_PLACEBO = 500           # referee shuffles
SEED = 20261217

FAMILIES = {
    "referee_cards": "each referee's card ratio vs 1 (N >= 30)",
    "referee_reds": "each referee's red-card ratio vs 1 (N >= 30)",
    "referee_home_away": "each referee's away-vs-home gap vs the league's (N >= 30)",
    "referee_team": "each referee-club pair vs expected (N >= 8, referee N >= 30)",
}

BASE_TERMS = "Is_Derby + Is_Top6 + Strength_Gap_Abs + C(Season)"


# ---------------------------------------------------------------------------
# Loading and reshaping
# ---------------------------------------------------------------------------

def implied_probs(df: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Home and away win probabilities from market-average odds, margin removed."""
    inv = 1 / df[["MktAvgH", "MktAvgD", "MktAvgA"]]
    total = inv.sum(axis=1)
    return inv["MktAvgH"] / total, inv["MktAvgA"] / total


def prepare(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Analysis table: burn-in season out, odds-based strength gap, half-time blowout flag."""
    df = raw.copy()
    df["MatchDate"] = pd.to_datetime(df["MatchDate"])
    notes = {"matches_in_file": len(df)}
    df = df[df["Is_Burn_In"] == 0]
    notes["after_burn_in"] = len(df)
    needed = ["Total_Cards", "Total_Reds", "xCards", "xCards_Home", "xCards_Away",
              "MktAvgH", "MktAvgD", "MktAvgA", "Referee"]
    df = df.dropna(subset=needed)
    df = df[(df["xCards_Home"] > 0) & (df["xCards_Away"] > 0)]
    notes["analysed"] = len(df)
    p_home, p_away = implied_probs(df)
    df["P_Home"], df["P_Away"] = p_home, p_away
    df["Strength_Gap_Abs"] = (p_home - p_away).abs()   # how one-sided the match looked
    df["Is_HT_Blowout"] = (df["HT_Margin"].abs() >= HT_BLOWOUT).astype(int)
    df["Is_Crowdless"] = (df["VAR_Period"] == "VAR without crowds").astype(int)
    return df.reset_index(drop=True), notes


def to_sides(df: pd.DataFrame) -> pd.DataFrame:
    """Two rows per match ("team-match" rows): one for the cards each side received."""
    common = ["Match_ID", "Season", "MatchDate", "Referee", "VAR_Period", "Is_Crowdless",
              "Is_Derby", "Is_Top6"]
    home = df[common].assign(
        Team=df["HomeTeam"], Opponent=df["AwayTeam"], Is_Home=1,
        Yellows=df["HY"], Reds=df["HR"], Fouls=df["HF"], xCards_Side=df["xCards_Home"],
        Strength_Gap=df["P_Home"] - df["P_Away"])
    away = df[common].assign(
        Team=df["AwayTeam"], Opponent=df["HomeTeam"], Is_Home=0,
        Yellows=df["AY"], Reds=df["AR"], Fouls=df["AF"], xCards_Side=df["xCards_Away"],
        Strength_Gap=df["P_Away"] - df["P_Home"])
    sides = pd.concat([home, away], ignore_index=True)
    sides["Cards"] = sides["Yellows"] + sides["Reds"]
    sides["Match_Code"] = pd.factorize(sides["Match_ID"])[0]
    return sides


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

@dataclass
class Fit:
    name: str
    result: object
    alpha: float  # NB dispersion (0 for Poisson)

    @property
    def mu(self) -> np.ndarray:
        """Expected count for every row of the data the model was fitted on."""
        return np.asarray(self.result.predict())


def drop_constant_terms(formula: str, data: pd.DataFrame) -> str:
    """Remove plain 0/1 or numeric terms that never vary (e.g. no derbies in a test league):
    a column that is always 0 cannot be estimated and breaks the fit."""
    lhs, rhs = formula.split("~")
    terms = [t.strip() for t in rhs.split("+")]
    kept = [t for t in terms if t not in data.columns or data[t].nunique() > 1]
    return f"{lhs.strip()} ~ {' + '.join(kept)}"


def fit_nb(name: str, formula: str, data: pd.DataFrame, offset: np.ndarray,
           cluster: np.ndarray | None = None) -> Fit:
    """Negative binomial (NB2) count model with a log offset; robust or clustered errors."""
    formula = drop_constant_terms(formula, data)
    kwargs = {"cov_type": "cluster", "cov_kwds": {"groups": cluster}} if cluster is not None \
        else {"cov_type": "HC0"}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = smf.negativebinomial(formula, data, offset=offset).fit(
            disp=0, maxiter=300, method="bfgs", **kwargs)
    return Fit(name, res, float(res.params["alpha"]))


def fit_poisson(name: str, formula: str, data: pd.DataFrame,
                cluster: np.ndarray | None = None) -> Fit:
    formula = drop_constant_terms(formula, data)
    kwargs = {"cov_type": "cluster", "cov_kwds": {"groups": cluster}} if cluster is not None \
        else {"cov_type": "HC0"}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = smf.poisson(formula, data).fit(disp=0, maxiter=300, **kwargs)
    return Fit(name, res, 0.0)


def irr_table(fit: Fit, terms: list[str] | None = None) -> pd.DataFrame:
    """Incidence rate ratios with 95 % confidence intervals, season dummies left out."""
    res = fit.result
    with np.errstate(over="ignore"):  # a term with almost no events can have a huge CI
        ci = np.exp(res.conf_int())
    rows = []
    for term in res.params.index:
        if term in ("Intercept", "alpha") or term.startswith("C(Season)"):
            continue
        if terms is not None and term not in terms:
            continue
        rows.append({"model": fit.name, "term": term, "IRR": np.exp(res.params[term]),
                     "CI_low": ci.loc[term, 0], "CI_high": ci.loc[term, 1],
                     "p_value": res.pvalues[term], "n_obs": int(res.nobs), "nb_alpha": fit.alpha})
    return pd.DataFrame(rows)


def nb_variance(mu: np.ndarray, alpha: float) -> np.ndarray:
    return mu + alpha * mu ** 2


# ---------------------------------------------------------------------------
# Statistics helpers
# ---------------------------------------------------------------------------

def bh_qvalues(p: pd.Series | np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg adjusted p-values (q-values)."""
    p = np.asarray(p, dtype=float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.minimum(q, 1.0)
    return out


def two_sided_p(z: np.ndarray) -> np.ndarray:
    return 2 * stats.norm.sf(np.abs(z))


def eb_shrink(ratio: np.ndarray, s2: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    """Empirical Bayes (normal-normal) shrinkage of ratios towards their weighted mean.

    tau2 = how much referees TRULY differ (between-referee variance), estimated by the
    DerSimonian-Laird method of moments. Each ratio keeps the share B = tau2 / (tau2 + s2)
    of its distance from the mean, where s2 is its own sampling noise.
    Returns (shrunk ratio, posterior SD, tau2).
    """
    w = 1 / s2
    centre = np.sum(w * ratio) / np.sum(w)
    q_stat = np.sum(w * (ratio - centre) ** 2)
    denom = np.sum(w) - np.sum(w ** 2) / np.sum(w)
    tau2 = max(0.0, (q_stat - (len(ratio) - 1)) / denom) if denom > 0 else 0.0
    b = tau2 / (tau2 + s2)
    return centre + b * (ratio - centre), np.sqrt(b * s2), tau2


# ---------------------------------------------------------------------------
# C. Referees
# ---------------------------------------------------------------------------

def referee_table(matches: pd.DataFrame, mu: np.ndarray, alpha: float,
                  mu_reds: np.ndarray, min_n: int = MIN_REF_MATCHES) -> pd.DataFrame:
    """Observed vs expected cards (and reds) per referee with N >= min_n, shrunk, BH-tested."""
    d = matches.assign(_mu=mu, _var=nb_variance(mu, alpha), _mu_r=mu_reds)
    g = d.groupby("Referee").agg(
        Matches=("Match_ID", "size"), First=("MatchDate", "min"), Last=("MatchDate", "max"),
        Cards=("Total_Cards", "sum"), Expected=("_mu", "sum"), Var=("_var", "sum"),
        xCards=("xCards", "sum"), Yellows=("Total_Yellows", "sum"), Reds=("Total_Reds", "sum"),
        Expected_Reds=("_mu_r", "sum"), Fouls=("Total_Fouls", "sum"))
    g = g[g["Matches"] >= min_n].copy()
    if g.empty:
        return g
    g["Cards_per_Match"] = g["Cards"] / g["Matches"]
    g["Expected_per_Match"] = g["Expected"] / g["Matches"]
    g["Raw_Delta_per_Match"] = (g["Cards"] - g["xCards"]) / g["Matches"]  # vs xCards only
    g["Fouls_per_Match"] = g["Fouls"] / g["Matches"]
    g["Cards_per_Foul"] = g["Cards"] / g["Fouls"]
    g["Reds_per_Match"] = g["Reds"] / g["Matches"]
    g["Card_Ratio"] = g["Cards"] / g["Expected"]
    s2 = g["Var"] / g["Expected"] ** 2
    g["z"] = (g["Cards"] - g["Expected"]) / np.sqrt(g["Var"])
    g["p_value"] = two_sided_p(g["z"])
    g["q_value"] = bh_qvalues(g["p_value"])
    shrunk, sd, tau2 = eb_shrink(g["Card_Ratio"].to_numpy(), s2.to_numpy())
    g["Shrunk_Ratio"], g["Shrunk_CI_low"], g["Shrunk_CI_high"] = shrunk, shrunk - 1.96 * sd, shrunk + 1.96 * sd
    g["Shrunk_Extra_Cards_per_Match"] = (shrunk - 1) * g["Expected_per_Match"]
    g.attrs["tau2"] = tau2
    # Reds: Poisson test (reds are rare; overdispersion negligible)
    g["Red_Ratio"] = g["Reds"] / g["Expected_Reds"]
    g["Red_z"] = (g["Reds"] - g["Expected_Reds"]) / np.sqrt(g["Expected_Reds"])
    g["Red_p_value"] = two_sided_p(g["Red_z"])
    g["Red_q_value"] = bh_qvalues(g["Red_p_value"])
    return g.sort_values("Shrunk_Ratio", ascending=False)


def referee_home_away(sides: pd.DataFrame, mu: np.ndarray, alpha: float,
                      refs: pd.Index) -> pd.DataFrame:
    """Per referee: is the away-vs-home card gap bigger or smaller than the league's?

    The side model already contains the league-wide home effect, so a referee with
    the league-typical gap has ratio_away / ratio_home = 1.
    """
    d = sides.assign(_mu=mu, _var=nb_variance(mu, alpha))
    d = d[d["Referee"].isin(refs)]
    g = d.groupby(["Referee", "Is_Home"]).agg(O=("Cards", "sum"), E=("_mu", "sum"),
                                               V=("_var", "sum")).unstack("Is_Home")
    out = pd.DataFrame(index=g.index)
    out["Home_Ratio"] = g[("O", 1)] / g[("E", 1)]
    out["Away_Ratio"] = g[("O", 0)] / g[("E", 0)]
    log_gap = np.log((g[("O", 0)] + 0.5) / g[("E", 0)]) - np.log((g[("O", 1)] + 0.5) / g[("E", 1)])
    se = np.sqrt(g[("V", 0)] / g[("E", 0)] ** 2 + g[("V", 1)] / g[("E", 1)] ** 2)
    out["Away_vs_Home_Gap"] = np.exp(log_gap)  # > 1: harder on away sides than the league norm
    out["z"] = log_gap / se
    out["p_value"] = two_sided_p(out["z"])
    out["q_value"] = bh_qvalues(out["p_value"])
    return out.sort_values("Away_vs_Home_Gap", ascending=False)


# ---------------------------------------------------------------------------
# D. Referee vs club
# ---------------------------------------------------------------------------

def referee_team_pairs(sides: pd.DataFrame, mu: np.ndarray, alpha: float, refs: pd.Index,
                       min_n: int = MIN_PAIR_MATCHES) -> pd.DataFrame:
    """Cards a club received from one referee vs expected.

    Expected = side model expectation
               x the referee's usual strictness, from the referee's matches with OTHER clubs
               x the club's usual excess over its baseline, from its matches with OTHER referees.
    Both yardsticks leave the pair's own matches out, so a pair cannot inflate the
    yardstick it is measured against. The club adjustment matters: xCards is shrunk
    towards the league average, so a genuinely rough club sits a little above its
    baseline with EVERY referee, which is not a referee-club effect.
    """
    d = sides.assign(_mu=mu, _var=nb_variance(mu, alpha))
    d = d[d["Referee"].isin(refs)]
    ref_tot = d.groupby("Referee").agg(O_ref=("Cards", "sum"), E_ref=("_mu", "sum"), V_ref=("_var", "sum"))
    team_tot = d.groupby("Team").agg(O_team=("Cards", "sum"), E_team=("_mu", "sum"), V_team=("_var", "sum"))
    pair = d.groupby(["Referee", "Team"]).agg(
        Matches=("Match_ID", "size"), Cards=("Cards", "sum"), E_raw=("_mu", "sum"),
        Mu2=("_mu", lambda m: np.sum(m ** 2)), V_raw=("_var", "sum"),
        Home_Games=("Is_Home", "sum"), Yellows=("Yellows", "sum"), Reds=("Reds", "sum"),
        Fouls=("Fouls", "sum"), Last_Match=("MatchDate", "max")).reset_index()
    pair = pair.merge(ref_tot, on="Referee").merge(team_tot, on="Team")
    pair = pair[pair["Matches"] >= min_n].copy()
    if pair.empty:
        return pair
    ref_ratio = (pair["O_ref"] - pair["Cards"]) / (pair["E_ref"] - pair["E_raw"])
    team_ratio = (pair["O_team"] - pair["Cards"]) / (pair["E_team"] - pair["E_raw"])
    pair["Referee_Strictness_Elsewhere"] = ref_ratio
    pair["Club_Excess_Elsewhere"] = team_ratio
    scale = ref_ratio * team_ratio
    pair["Expected"] = pair["E_raw"] * scale
    # Noise in the pair's own count, PLUS noise in the two yardsticks (they are estimates
    # too; ignoring that makes the test too eager when a referee or club has few other matches)
    yardstick_var = ((pair["V_ref"] - pair["V_raw"]) / (pair["E_ref"] - pair["E_raw"]) ** 2
                     + (pair["V_team"] - pair["V_raw"]) / (pair["E_team"] - pair["E_raw"]) ** 2)
    var = pair["Expected"] + alpha * pair["Mu2"] * scale ** 2 + pair["Expected"] ** 2 * yardstick_var
    pair["Cards_per_Match"] = pair["Cards"] / pair["Matches"]
    pair["Expected_per_Match"] = pair["Expected"] / pair["Matches"]
    pair["Pair_Ratio"] = pair["Cards"] / pair["Expected"]
    pair["Expected_SD"] = np.sqrt(var)
    pair["z"] = (pair["Cards"] - pair["Expected"]) / pair["Expected_SD"]
    pair["p_value"] = two_sided_p(pair["z"])
    pair["q_value"] = bh_qvalues(pair["p_value"])
    keep = ["Referee", "Team", "Matches", "Home_Games", "Cards", "Expected", "Cards_per_Match",
            "Expected_per_Match", "Pair_Ratio", "Referee_Strictness_Elsewhere", "Club_Excess_Elsewhere", "z", "p_value", "q_value",
            # descriptive extras for the dashboard's pick-your-club view (do not change any test)
            "Yellows", "Reds", "Fouls", "Last_Match", "Expected_SD"]
    return pair[keep].sort_values("p_value")


# ---------------------------------------------------------------------------
# Placebo: shuffle referees within season
# ---------------------------------------------------------------------------

def placebo(matches: pd.DataFrame, sides: pd.DataFrame, mu_m: np.ndarray, alpha_m: float,
            mu_s: np.ndarray, alpha_s: float, n: int = N_PLACEBO, seed: int = SEED) -> pd.DataFrame:
    """Re-run the referee and pair tests with referee names shuffled within each season.

    Keeps each referee's number of matches per season, breaks any link between the
    referee and the cards. Expectations (mu) stay fixed: they never used referees.
    """
    rng = np.random.default_rng(seed)
    rows = []
    side_match = sides["Match_ID"].to_numpy()
    for i in range(n):
        shuffled = matches["Referee"].to_numpy().copy()
        for _, idx in matches.groupby("Season").indices.items():
            shuffled[idx] = rng.permutation(shuffled[idx])
        m = matches.assign(Referee=shuffled)
        ref_of = pd.Series(shuffled, index=matches["Match_ID"])
        s = sides.assign(Referee=ref_of.reindex(side_match).to_numpy())
        refs = referee_table(m, mu_m, alpha_m, np.full(len(m), np.nan))
        pairs = referee_team_pairs(s, mu_s, alpha_s, refs.index)
        rows.append({"shuffle": i, "refs_flagged": int((refs["q_value"] < FDR_Q).sum()),
                     "ref_tau": np.sqrt(refs.attrs.get("tau2", 0.0)),
                     "pairs_flagged": int((pairs["q_value"] < FDR_Q).sum()),
                     "pairs_p05": int((pairs["p_value"] < 0.05).sum()), "pairs_tested": len(pairs)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Running everything
# ---------------------------------------------------------------------------

@dataclass
class Results:
    notes: dict
    coefficients: pd.DataFrame
    home_by_period: pd.DataFrame
    referees: pd.DataFrame
    ref_home_away: pd.DataFrame
    pairs: pd.DataFrame
    placebo: pd.DataFrame
    tables: dict = field(default_factory=dict)


def run(raw: pd.DataFrame, n_placebo: int = N_PLACEBO) -> Results:
    df, notes = prepare(raw)
    sides = to_sides(df)
    log_x_side = np.log(sides["xCards_Side"].to_numpy())
    log_x = np.log(df["xCards"].to_numpy())
    clusters = sides["Match_Code"].to_numpy()

    # A. Home vs away (side level; two rows per match, so errors clustered by match)
    side_terms = "Is_Home + Is_Derby + Is_Top6 + Strength_Gap + C(Season)"
    side_cards = fit_nb("A1 side cards", f"Cards ~ {side_terms}", sides, log_x_side, clusters)
    side_yellows = fit_nb("A2 side yellows", f"Yellows ~ {side_terms}", sides, log_x_side, clusters)
    sides["log_xCards_Side"] = log_x_side
    side_reds = fit_poisson("A3 side reds", f"Reds ~ log_xCards_Side + {side_terms}", sides, clusters)
    by_period = fit_nb("A4 home by period",
                       "Cards ~ Is_Home:C(VAR_Period) + C(VAR_Period) + Is_Derby + Is_Top6"
                       " + Strength_Gap + C(Season)", sides, log_x_side, clusters)

    # B. Fixture context (match level)
    base = fit_nb("B1 match base", f"Total_Cards ~ {BASE_TERMS}", df, log_x)
    blowout = fit_nb("B2 full-time blowout", f"Total_Cards ~ Is_Blowout + {BASE_TERMS}", df, log_x)
    ht_blowout = fit_nb("B3 half-time blowout", f"Total_Cards ~ Is_HT_Blowout + {BASE_TERMS}", df, log_x)
    core_derby = fit_nb("B4 core derbies only",
                        "Total_Cards ~ Is_Derby_Core + Is_Top6 + Strength_Gap_Abs + C(Season)", df, log_x)
    df["log_xCards"] = log_x
    reds = fit_poisson("B5 match reds", f"Total_Reds ~ log_xCards + {BASE_TERMS}", df)

    coefficients = pd.concat([irr_table(f) for f in
                              (side_cards, side_yellows, side_reds, base, blowout, ht_blowout,
                               core_derby, reds)], ignore_index=True)
    hp = irr_table(by_period)
    home_by_period = hp[hp["term"].str.startswith("Is_Home")].copy()
    home_by_period["term"] = home_by_period["term"].str.extract(r"\[T?\.?(.*)\]")[0]

    # C. Referees (expectations from the referee-free base models)
    referees = referee_table(df, base.mu, base.alpha, reds.mu)
    ref_home_away = referee_home_away(sides, side_cards.mu, side_cards.alpha, referees.index)

    # D. Referee vs club
    pairs = referee_team_pairs(sides, side_cards.mu, side_cards.alpha, referees.index)

    plac = placebo(df, sides, base.mu, base.alpha, side_cards.mu, side_cards.alpha, n=n_placebo) \
        if n_placebo > 0 else pd.DataFrame()

    notes.update({"sides": len(sides), "referees_all": int(df["Referee"].nunique()),
                  "referees_tested": len(referees), "pairs_tested": len(pairs),
                  "matches_with_tested_refs": int(df["Referee"].isin(referees.index).sum()),
                  "tau2": referees.attrs.get("tau2", float("nan")),
                  "alpha_match": base.alpha, "alpha_side": side_cards.alpha})
    return Results(notes, coefficients, home_by_period, referees, ref_home_away, pairs, plac)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def _pct(irr: float) -> str:
    return f"{(irr - 1) * 100:+.1f}%"


def _irr_line(row: pd.Series) -> str:
    star = " *" if row["p_value"] < 0.05 else ""
    return (f"  {row['term']:<22} IRR {row['IRR']:.3f} ({_pct(row['IRR'])}), "
            f"95% CI {row['CI_low']:.3f}-{row['CI_high']:.3f}, p = {row['p_value']:.3g}{star}")


def format_report(r: Results) -> str:
    n = r.notes
    out = ["STAGE 1 BIAS ANALYSIS", "=" * 60,
           f"Matches: {n['matches_in_file']} in file, {n['after_burn_in']} after dropping the "
           f"2014/15 burn-in, {n['analysed']} analysed ({n['sides']} team-match rows).",
           f"Negative binomial dispersion alpha: match level {n['alpha_match']:.3f}, "
           f"side level {n['alpha_side']:.3f} (0 would mean plain Poisson).",
           "IRR = cards relative to expected; * = p < 0.05 (single test, no correction).", ""]

    c = r.coefficients
    out.append("A. HOME vs AWAY (cards a side receives, relative to its xCards baseline)")
    for model in ("A1 side cards", "A2 side yellows", "A3 side reds"):
        row = c[(c["model"] == model) & (c["term"] == "Is_Home")].iloc[0]
        out.append(f" {model}:")
        out.append(_irr_line(row))
    out.append(" Home effect by period (IRR < 1 = home side carded less than the away side):")
    for _, row in r.home_by_period.iterrows():
        out.append(_irr_line(row))
    out.append("")

    out.append("B. FIXTURE CONTEXT (total cards in the match vs xCards)")
    for model, term in [("B1 match base", "Is_Derby"), ("B4 core derbies only", "Is_Derby_Core"),
                        ("B1 match base", "Is_Top6"), ("B1 match base", "Strength_Gap_Abs"),
                        ("B2 full-time blowout", "Is_Blowout"),
                        ("B3 half-time blowout", "Is_HT_Blowout")]:
        row = c[(c["model"] == model) & (c["term"] == term)]
        out.append(_irr_line(row.iloc[0]) if len(row) else f"  {term:<22} not estimable (never varies)")
    out.append("  (Strength_Gap_Abs IRR is per 1.0 of win-probability gap, i.e. certain win vs certain loss.)")
    out.append("")

    refs = r.referees
    out.append(f"C. REFEREES with >= {MIN_REF_MATCHES} matches: {n['referees_tested']} of "
               f"{n['referees_all']} referees, covering {n['matches_with_tested_refs']} matches")
    tau = np.sqrt(n["tau2"])
    out.append(f" True spread between referees (SD of card ratio after removing noise): {tau:.3f} "
               f"(i.e. a typical referee is about {tau * 100:.1f}% away from average)")
    flagged = refs[refs["q_value"] < FDR_Q]
    out.append(f" Flagged at BH q < {FDR_Q}: {len(flagged)} referee(s)")
    cols = ["Matches", "Cards_per_Match", "Expected_per_Match", "Card_Ratio", "Shrunk_Ratio",
            "Shrunk_Extra_Cards_per_Match", "q_value"]
    show = pd.concat([refs.head(5), refs.tail(5)]).drop_duplicates() if len(refs) > 10 else refs
    out.append(" Strictest and most lenient five (sorted by shrunk ratio):")
    out.append(show[cols].round(3).to_string())
    red_flag = refs[refs["Red_q_value"] < FDR_Q]
    out.append(f" Red cards: {len(red_flag)} referee(s) flagged at q < {FDR_Q}"
               + (": " + ", ".join(red_flag.index) if len(red_flag) else ""))
    ha = r.ref_home_away
    ha_flag = ha[ha["q_value"] < FDR_Q]
    out.append(f" Home/away gap different from the league's: {len(ha_flag)} referee(s) flagged"
               + (": " + ", ".join(f"{i} ({v:.2f})" for i, v in ha_flag['Away_vs_Home_Gap'].items())
                  if len(ha_flag) else ""))
    out.append("")

    p = r.pairs
    pf = p[p["q_value"] < FDR_Q]
    out.append(f"D. REFEREE vs CLUB pairs with >= {MIN_PAIR_MATCHES} matches: {len(p)} tested, "
               f"{len(pf)} flagged at BH q < {FDR_Q}; {int((p['p_value'] < 0.05).sum())} had p < 0.05 "
               f"before correction (about {0.05 * len(p):.0f} expected by chance alone)")
    cols = ["Referee", "Team", "Matches", "Cards", "Expected", "Pair_Ratio", "p_value", "q_value"]
    out.append(" Five smallest p-values:")
    out.append(p[cols].head(5).round(3).to_string(index=False))
    out.append("")

    if not r.placebo.empty:
        pl = r.placebo
        out.append(f"PLACEBO ({len(pl)} within-season referee shuffles)")
        real_refs, real_pairs = len(flagged), len(pf)
        out.append(f" Referees flagged: real {real_refs}; shuffled mean {pl['refs_flagged'].mean():.2f}, "
                   f"95th percentile {pl['refs_flagged'].quantile(0.95):.0f}")
        out.append(f" Referee spread (tau): real {tau:.3f}; shuffled mean {pl['ref_tau'].mean():.3f}, "
                   f"95th percentile {pl['ref_tau'].quantile(0.95):.3f}; "
                   f"share of shuffles >= real: {(pl['ref_tau'] >= tau).mean():.3f}")
        out.append(f" Pairs flagged: real {real_pairs}; shuffled mean {pl['pairs_flagged'].mean():.2f}, "
                   f"95th percentile {pl['pairs_flagged'].quantile(0.95):.0f}")
        real_p05 = int((p["p_value"] < 0.05).sum())
        out.append(f" Pairs with p < 0.05: real {real_p05}; shuffled mean {pl['pairs_p05'].mean():.1f}, "
                   f"95th percentile {pl['pairs_p05'].quantile(0.95):.0f}")
    return "\n".join(out)


def save(r: Results, results_dir: Path = RESULTS_DIR) -> None:
    results_dir.mkdir(parents=True, exist_ok=True)
    r.coefficients.to_csv(results_dir / "model_coefficients.csv", index=False)
    r.home_by_period.to_csv(results_dir / "home_effect_by_period.csv", index=False)
    refs = r.referees.drop(columns=["Var"]).copy()
    for col in ("First", "Last"):
        refs[col] = refs[col].dt.strftime("%Y-%m-%d")
    refs.to_csv(results_dir / "referee_effects.csv")
    r.ref_home_away.to_csv(results_dir / "referee_home_away.csv")
    r.pairs.to_csv(results_dir / "referee_team_pairs.csv", index=False)
    if not r.placebo.empty:
        r.placebo.to_csv(results_dir / "placebo_shuffles.csv", index=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Stage 1 referee bias analysis")
    parser.add_argument("--input", type=Path, default=INPUT_FILE)
    parser.add_argument("--save", action="store_true",
                        help="save tables to results/bias/ and the report to docs/bias_report.txt")
    parser.add_argument("--placebo", type=int, default=N_PLACEBO, help="number of referee shuffles")
    args = parser.parse_args(argv)
    if not args.input.exists():
        print(f"No file at {args.input}. Run the Alteryx workflows (or build_xcards.py) first.")
        return 1
    raw = pd.read_csv(args.input)
    results = run(raw, n_placebo=args.placebo)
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
