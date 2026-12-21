"""Do some clubs get fewer free kicks or penalties than they should?

Fans' biggest grievances are often decisions NOT given: "we never get a free kick",
"we never get a penalty". A missed foul leaves no record, but a club that is
regularly denied decisions should win fewer free kicks and penalties than expected
over hundreds of games. This script checks that, club by club.

    python src/analysis/won_by_club.py           # print the report
    python src/analysis/won_by_club.py --save    # ...and save results/won_by_club/*.csv
                                                 #    and docs/won_by_club_report.txt

Fouls won (Football-Data, all 12 seasons)
-----------------------------------------
The free kicks a club wins are the fouls its OPPONENT is penalised for. Expected
fouls won in a match = how often that opponent is usually penalised, from a count
model of fouls committed with:
  * the committing team x season (its usual foul rate that season),
  * home or away, and how strong the bookies thought it was (win probability).
The model has NO term for the club being fouled, on purpose: a term for "fouls won
by Spurs" would soak up exactly the thing we are testing.

Caveat (stated in the report): style. A side that dribbles and keeps the ball draws
more fouls than one that doesn't, and Football-Data has no possession or dribble
data. Strength (odds) covers some of it, not all. So a club far below expectation
could be denied fouls OR simply rarely tackled.

Penalties won (ESPN, all 12 seasons)
------------------------------------
Reuses the oddities-hunt penalty model (src/analysis/oddities_pens.py): expected
penalties per side from strength, home and season. Here home and away are combined
into one number per club. Skipped if the ESPN files are not in data/raw/.

Luck test
---------
Same as the oddities hunt: 5,000 simulated histories with every club treated
alike. "Chance_anyone" is the honest number after checking every club at once;
a club stands out only if it is below 5 %. Fouls are simulated as negative
binomial (fouls are a little more variable than Poisson), penalties as Poisson.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # so "analysis." imports work when run as a script
from analysis.oddities import (INPUT_FILE, N_SIMS, REPO_ROOT, SURVIVE_AT, chunks, load,
                               tail_chances)

RESULTS_DIR = REPO_ROOT / "results" / "won_by_club"
REPORT_FILE = REPO_ROOT / "docs" / "won_by_club_report.txt"
SEED = 20261223


# ---------------------------------------------------------------------------
# Fouls won
# ---------------------------------------------------------------------------

def foul_sides(df: pd.DataFrame) -> pd.DataFrame:
    """One row per side per match: fouls the side COMMITTED, from its point of view."""
    inv = 1 / df[["MktAvgH", "MktAvgD", "MktAvgA"]]
    p = inv.div(inv.sum(axis=1), axis=0)
    common = ["Match_ID", "Season", "MatchDate", "Referee"]
    home = df[common].assign(Team=df["HomeTeam"], Opponent=df["AwayTeam"], Is_Home=1,
                             P_Win=p["MktAvgH"], Fouls=df["HF"])
    away = df[common].assign(Team=df["AwayTeam"], Opponent=df["HomeTeam"], Is_Home=0,
                             P_Win=p["MktAvgA"], Fouls=df["AF"])
    s = pd.concat([home, away], ignore_index=True).dropna(subset=["P_Win", "Fouls"])
    return s.sort_values(["MatchDate", "Match_ID", "Is_Home"]).reset_index(drop=True)


def expected_fouls(s: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    """Expected fouls committed per side, with NO term for the team being fouled.

    Returns the table with xFouls and the negative binomial alpha (extra variance).
    """
    X = pd.get_dummies(s["Team"] + " " + s["Season"], prefix="TS", drop_first=True, dtype=float)
    X["Is_Home"] = s["Is_Home"].astype(float)
    X["P_Win"] = s["P_Win"]
    X["P_Win_sq"] = s["P_Win"] ** 2
    X = sm.add_constant(X)
    pois = sm.GLM(s["Fouls"], X, family=sm.families.Poisson()).fit()
    mu = pois.predict(X)
    # method-of-moments alpha for var = mu + alpha mu^2 (0 if no extra variance)
    alpha = max(0.0, float((((s["Fouls"] - mu) ** 2 - s["Fouls"]).sum()) / (mu ** 2).sum()))
    return s.assign(xFouls=mu), alpha


def won_table(s: pd.DataFrame) -> pd.DataFrame:
    """Flip to the fouled club's point of view: fouls won = the opponent's fouls."""
    return s.rename(columns={"Team": "Fouler", "Opponent": "Team", "Fouls": "Won",
                             "xFouls": "xWon"}).assign(Team_Is_Home=lambda d: 1 - d["Is_Home"])


def nb_draw(rng: np.random.Generator, mu: np.ndarray, alpha: float, size: int) -> np.ndarray:
    if alpha <= 0:
        return rng.poisson(mu, size=(size, len(mu)))
    lam = rng.gamma(1 / alpha, alpha * mu, size=(size, len(mu)))
    return rng.poisson(lam)


def scan(table: pd.DataFrame, units: list[str], obs: str, mu: str, alpha: float,
         n_sims: int, rng: np.random.Generator) -> pd.DataFrame:
    """Observed vs expected per unit, with simulated this-one and anyone chances."""
    code, uniq = pd.factorize(table[units].astype(str).agg(" | ".join, axis=1))
    out = table.groupby(code).agg(Games=(obs, "size"), Observed=(obs, "sum"), Expected=(mu, "sum"))
    keys = table.groupby(code)[units].first()
    out = pd.concat([keys, out], axis=1).reset_index(drop=True)
    m = table[mu].to_numpy()
    exp = out["Expected"].to_numpy()
    var = np.bincount(code, weights=m + alpha * m ** 2, minlength=len(out))
    sd = np.sqrt(var)
    obs_z = (out["Observed"].to_numpy() - exp) / sd
    sims = []
    for size in chunks(n_sims):
        y = nb_draw(rng, m, alpha, size)
        tot = np.stack([np.bincount(code, weights=y[i], minlength=len(out)) for i in range(size)])
        sims.append((tot - exp) / sd)
    this_one, anyone = tail_chances(obs_z, np.vstack(sims))
    out["Ratio"] = out["Observed"] / out["Expected"]
    out["Pct_vs_Expected"] = 100 * (out["Ratio"] - 1)
    out["Range_Low_Pct"] = 100 * ((out["Observed"] - 1.96 * sd) / exp - 1)
    out["Range_High_Pct"] = 100 * ((out["Observed"] + 1.96 * sd) / exp - 1)
    out["Z"] = obs_z
    out["Chance_this_one"] = this_one
    out["Chance_anyone"] = anyone
    out["Survives"] = out["Chance_anyone"] < SURVIVE_AT
    return out.sort_values("Z").reset_index(drop=True)


def fouls_won(df: pd.DataFrame, n_sims: int, rng: np.random.Generator) -> tuple[dict, dict]:
    s, alpha = expected_fouls(foul_sides(df))
    w = won_table(s)
    clubs = scan(w, ["Team"], "Won", "xWon", alpha, n_sims, rng)
    club_seasons = scan(w, ["Team", "Season"], "Won", "xWon", alpha, n_sims, rng)
    notes = {"fouls_alpha": alpha, "fouls_sides": len(s), "fouls_per_side": float(s["Fouls"].mean())}
    return {"fouls_won_clubs": clubs, "fouls_won_club_seasons": club_seasons}, notes


# ---------------------------------------------------------------------------
# Penalties won (needs ESPN files)
# ---------------------------------------------------------------------------

def pens_won(df: pd.DataFrame, n_sims: int, rng: np.random.Generator,
             espn: tuple[pd.DataFrame, pd.DataFrame] | None) -> tuple[dict, dict]:
    if espn is None:
        return {}, {"pens": "skipped: ESPN files not found in data/raw/"}
    from analysis.oddities_pens import expected_pens, join, to_sides
    joined, jn = join(df, *espn)
    s = expected_pens(to_sides(joined))
    clubs = scan(s, ["Team"], "Pens_For", "xPens_For", 0.0, n_sims, rng)
    return {"pens_won_clubs": clubs}, {"pens_matched": jn["matched"], "pens_total": jn["penalties"]}


def load_espn_or_none() -> tuple[pd.DataFrame, pd.DataFrame] | None:
    from analysis.oddities_pens import RAW_DIR, load_espn
    if not (RAW_DIR / "espn_matches.csv").exists():
        return None
    return load_espn(RAW_DIR)


def run(df: pd.DataFrame, espn=None, n_sims: int = N_SIMS, seed: int = SEED) -> tuple[dict, dict]:
    rng = np.random.default_rng(seed)
    res, notes = fouls_won(df, n_sims, rng)
    r2, n2 = pens_won(df, n_sims, rng, espn)
    res.update(r2)
    notes.update(n2)
    return res, notes


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def fmt(t: pd.DataFrame, label: str, n: int = 6) -> str:
    cols = ["Games", "Observed", "Expected", "Pct_vs_Expected", "Chance_this_one", "Chance_anyone"]
    lines = []
    for _, r in pd.concat([t.head(n), t.tail(n)]).drop_duplicates().iterrows():
        lines.append(f"  {r[label]:<22} {int(r['Games']):>4} games  {int(r['Observed']):>5} won vs "
                     f"{r['Expected']:>7.1f} expected  {r['Pct_vs_Expected']:+6.1f}%  "
                     f"this one {r['Chance_this_one']:.3f}  anyone {r['Chance_anyone']:.3f}"
                     + ("  SURVIVES" if r["Survives"] else ""))
    return "\n".join(lines)


def report(res: dict, notes: dict) -> str:
    out = ["FOULS AND PENALTIES WON BY CLUB", "=" * 32, ""]
    f = res["fouls_won_clubs"]
    out += [f"Fouls won: {notes['fouls_sides']:,} side-matches, {notes['fouls_per_side']:.1f} fouls per side, "
            f"extra variance alpha {notes['fouls_alpha']:.3f}.",
            f"Clubs that beat chance after checking all {len(f)}: {int(f['Survives'].sum())}.",
            "Fewest and most fouls won vs expected:", fmt(f, "Team"), ""]
    cs = res["fouls_won_club_seasons"]
    out += [f"Club-seasons ({len(cs)}) that beat chance: {int(cs['Survives'].sum())}.", ""]
    spurs = cs[cs["Team"] == "Tottenham"].sort_values("Season")
    if len(spurs):
        out += ["Tottenham by season (fouls won vs expected):"]
        out += [f"  {r['Season']}  {r['Pct_vs_Expected']:+6.1f}%  ({int(r['Observed'])} vs {r['Expected']:.0f})"
                for _, r in spurs.iterrows()]
        out += [""]
    if "pens_won_clubs" in res:
        p = res["pens_won_clubs"]
        out += [f"Penalties won: {notes['pens_total']} penalties in {notes['pens_matched']} matched matches.",
                f"Clubs that beat chance after checking all {len(p)}: {int(p['Survives'].sum())}.",
                "Fewest and most penalties won vs expected:", fmt(p, "Team"), ""]
    else:
        out += [f"Penalties won: {notes.get('pens')}", ""]
    out += ["Caveat: style. Clubs that dribble and keep the ball draw more fouls; Football-Data has",
            "no possession data, so 'won fewer fouls than expected' can mean denied OR rarely tackled."]
    return "\n".join(out)


def save(res: dict, text: str) -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    for name, t in res.items():
        t.to_csv(RESULTS_DIR / f"{name}.csv", index=False)
    REPORT_FILE.write_text(text + "\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--save", action="store_true", help="save tables and the report")
    args = ap.parse_args()
    if not INPUT_FILE.exists():
        print(f"Missing {INPUT_FILE}. Run the pipeline first (see README).")
        return 1
    res, notes = run(load(), load_espn_or_none())
    text = report(res, notes)
    print(text)
    if args.save:
        save(res, text)
        print(f"\nSaved tables to {RESULTS_DIR.relative_to(REPO_ROOT)}/ and the report to "
              f"{REPORT_FILE.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
