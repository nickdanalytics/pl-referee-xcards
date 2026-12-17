"""Python twin of the Alteryx workflow ``alteryx/workflows/02_xcards.yxmd``.

Builds a leakage-safe Expected Cards (xCards) baseline for every match, using
ONLY matches played before it, and compares the result with the Alteryx output:

    python src/build_xcards.py            # build data/processed/matches_xcards_pandas.csv
    python src/build_xcards.py --compare  # ...and compare it with the Alteryx output

Input: data/processed/matches_features.csv (the Alteryx output of workflow 01,
already checked against build_features.py). Both pipelines read the same file, so
any difference found by --compare comes from the xCards steps alone.

The method (decided 16/12/2026, see docs/decisions.md)
------------------------------------------------------
1. Split each match into two "team-match" rows: one for the home team, one for
   the away team. Each row has the cards that team received (Cards_Committed)
   and the cards its opponent received (Cards_Conceded, i.e. how many cards the
   team "draws" from opponents).
2. Sort by Team, MatchDate, Match_ID. For each team, sum Cards_Committed and
   Cards_Conceded over its previous WINDOW (20) league matches. The current match
   is never included: that is what makes the baseline leakage-safe.
3. A "spell" is an unbroken run of PL seasons. The window never reaches back into
   an earlier spell, so a promoted (or returning) team starts from scratch.
4. Shrink each team's rate towards the league average of the PREVIOUS season,
   as if it had played SHRINK_K (10) extra matches at the league average:
       rate = (prior sum + K * league rate) / (prior matches + K)
   A team with no history gets exactly the league average.
5. xCards_Home = (home team's committed rate + away team's conceded rate) / 2
   xCards_Away = (away team's committed rate + home team's conceded rate) / 2
   xCards      = xCards_Home + xCards_Away
   This equals the project formula (Home Team Avg + Away Team Avg) / 2 when
   "Team Avg" means the average TOTAL cards in that team's matches, because a
   team's total = its committed + its conceded cards.
6. Delta_Discipline = Total_Cards - xCards (and the same per side).

2014/15 is the burn-in season: there is no previous-season league average, so
its xCards are left blank (Is_Burn_In = 1). Its cards still feed the 2015/16
team windows, which only look backwards.

Alteryx step                               -> function here
-------------------------------------------------------------------------
Input + Select + Formula (Season_Num)      -> load_matches()
Formula x2 (home / away) + Union + Sort    -> to_team_matches()
Multi-Row (Spell_Match_No)                 -> add_spells()
Multi-Row x2 (Prior sums), Formula Prior_n -> add_prior_sums()
Summarize + Formula + Join + Union          -> league_rates(), add_rates()
Formula (shrunk rates)                     -> add_rates()
Filter + Select x2 + Join Multiple         -> back_to_matches()
Formula (xCards, Delta)                    -> add_xcards()
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
INPUT_FILE = PROCESSED_DIR / "matches_features.csv"
ALTERYX_OUTPUT = PROCESSED_DIR / "matches_xcards.csv"
PANDAS_OUTPUT = PROCESSED_DIR / "matches_xcards_pandas.csv"

WINDOW = 20      # previous league matches per team
SHRINK_K = 10    # weight of the league average, in "matches"
BURN_IN_SEASON = 2014

NEW_COLUMNS = [
    "Is_Burn_In", "League_Rate",
    "Home_Prior_n", "Away_Prior_n",
    "Home_Rate_Committed", "Home_Rate_Conceded", "Away_Rate_Committed", "Away_Rate_Conceded",
    "xCards_Home", "xCards_Away", "xCards",
    "Delta_Home", "Delta_Away", "Delta_Discipline",
]


# ---------------------------------------------------------------------------
# Steps (same order as the Alteryx workflow)
# ---------------------------------------------------------------------------

def load_matches(path: Path = INPUT_FILE) -> pd.DataFrame:
    matches = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])
    matches["MatchDate"] = pd.to_datetime(matches["MatchDate"])
    for col in ["HY", "AY", "HR", "AR", "Total_Cards"]:
        matches[col] = pd.to_numeric(matches[col], errors="raise").astype("int64")
    matches["Season_Num"] = matches["Season"].str[:4].astype("int64")
    return matches


def to_team_matches(matches: pd.DataFrame) -> pd.DataFrame:
    """Two rows per match (home view and away view), sorted for the rolling steps."""
    keep = ["Match_ID", "MatchDate", "Season_Num"]
    home = matches[keep].assign(
        Team=matches["HomeTeam"], Is_Home=1,
        Cards_Committed=matches["HY"] + matches["HR"],
        Cards_Conceded=matches["AY"] + matches["AR"],
    )
    away = matches[keep].assign(
        Team=matches["AwayTeam"], Is_Home=0,
        Cards_Committed=matches["AY"] + matches["AR"],
        Cards_Conceded=matches["HY"] + matches["HR"],
    )
    team_matches = pd.concat([home, away], ignore_index=True)
    # Match_ID breaks ties; a team never plays twice on one day, so the order is unique.
    return team_matches.sort_values(["Team", "MatchDate", "Match_ID"], ignore_index=True)


def add_spells(team_matches: pd.DataFrame) -> pd.DataFrame:
    """Spell_Match_No: 1 for a team's first match of a spell (first season, or after a
    season away), then 2, 3, ... Same as the Multi-Row Formula grouped by Team."""
    out = team_matches.copy()
    previous_season = out.groupby("Team")["Season_Num"].shift(1)
    new_spell = previous_season.isna() | (out["Season_Num"] - previous_season > 1)
    out["Spell_ID"] = new_spell.astype(int).groupby(out["Team"]).cumsum()
    out["Spell_Match_No"] = out.groupby(["Team", "Spell_ID"]).cumcount() + 1
    return out


def add_prior_sums(team_matches: pd.DataFrame, window: int = WINDOW) -> pd.DataFrame:
    """Sums over the previous `window` matches of the same spell (current match excluded)."""
    out = team_matches.copy()
    groups = out.groupby(["Team", "Spell_ID"])
    for col in ["Cards_Committed", "Cards_Conceded"]:
        previous = groups[col].shift(1)  # the current match is never in its own baseline
        out[f"Prior_Sum_{col.split('_')[1]}"] = (
            previous.groupby([out["Team"], out["Spell_ID"]])
            .rolling(window, min_periods=1).sum()
            .reset_index(level=[0, 1], drop=True)
            .fillna(0.0)
        )
    out["Prior_n"] = np.minimum(out["Spell_Match_No"] - 1, window)
    return out


def league_rates(matches: pd.DataFrame) -> pd.Series:
    """Average cards per team per match in each season, keyed by the NEXT season
    (so a season only ever sees the one before it)."""
    by_season = matches.groupby("Season_Num")["Total_Cards"].agg(["sum", "count"])
    rate = by_season["sum"] / (2 * by_season["count"])
    rate.index = rate.index + 1
    return rate.rename("League_Rate")


def add_rates(team_matches: pd.DataFrame, rates: pd.Series, k: float = SHRINK_K) -> pd.DataFrame:
    out = team_matches.copy()
    out["League_Rate"] = out["Season_Num"].map(rates)  # blank for the burn-in season
    for side in ["Committed", "Conceded"]:
        out[f"Rate_{side}"] = (out[f"Prior_Sum_{side}"] + k * out["League_Rate"]) / (out["Prior_n"] + k)
    return out


def back_to_matches(matches: pd.DataFrame, team_matches: pd.DataFrame) -> pd.DataFrame:
    cols = ["Match_ID", "Prior_n", "Rate_Committed", "Rate_Conceded"]
    home = team_matches.loc[team_matches["Is_Home"] == 1, cols + ["League_Rate"]]
    away = team_matches.loc[team_matches["Is_Home"] == 0, cols]
    home = home.rename(columns={c: f"Home_{c}" for c in cols[1:]})
    away = away.rename(columns={c: f"Away_{c}" for c in cols[1:]})
    out = matches.merge(home, on="Match_ID", how="left", validate="one_to_one")
    out = out.merge(away, on="Match_ID", how="left", validate="one_to_one")
    assert len(out) == len(matches), "joining back changed the number of matches"
    return out


def add_xcards(matches: pd.DataFrame) -> pd.DataFrame:
    out = matches.copy()
    out["Is_Burn_In"] = (out["Season_Num"] == BURN_IN_SEASON).astype(int)
    out["xCards_Home"] = (out["Home_Rate_Committed"] + out["Away_Rate_Conceded"]) / 2
    out["xCards_Away"] = (out["Away_Rate_Committed"] + out["Home_Rate_Conceded"]) / 2
    out["xCards"] = out["xCards_Home"] + out["xCards_Away"]
    out["Delta_Home"] = (out["HY"] + out["HR"]) - out["xCards_Home"]
    out["Delta_Away"] = (out["AY"] + out["AR"]) - out["xCards_Away"]
    out["Delta_Discipline"] = out["Total_Cards"] - out["xCards"]
    return out


def build(matches: pd.DataFrame, window: int = WINDOW, k: float = SHRINK_K) -> pd.DataFrame:
    team_matches = to_team_matches(matches)
    team_matches = add_spells(team_matches)
    team_matches = add_prior_sums(team_matches, window)
    team_matches = add_rates(team_matches, league_rates(matches), k)
    return add_xcards(back_to_matches(matches, team_matches))


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------

def compare(pandas_df: pd.DataFrame, alteryx_df: pd.DataFrame, tolerance: float = 1e-9) -> list[str]:
    """Differences in the new columns (empty list = identical)."""
    problems = []
    if len(pandas_df) != len(alteryx_df):
        problems.append(f"Row count: pandas {len(pandas_df)} vs Alteryx {len(alteryx_df)}")
    left, right = pandas_df.set_index("Match_ID"), alteryx_df.set_index("Match_ID")
    common = left.index.intersection(right.index)
    if len(common) < max(len(left), len(right)):
        problems.append(f"Only {len(common)} Match_IDs in common")
    for col in NEW_COLUMNS:
        if col not in right:
            problems.append(f"{col}: missing from Alteryx output")
            continue
        a = left.loc[common, col].astype("Float64")
        b = pd.to_numeric(right.loc[common, col], errors="coerce").astype("Float64")
        same = (((a - b).abs() <= tolerance) | (a.isna() & b.isna())).fillna(False)
        if not same.all():
            example = same[~same].index[0]
            problems.append(f"{col}: {int((~same).sum())} differences, e.g. {example}: "
                            f"pandas={a[example]} Alteryx={b[example]}")
    return problems


def summary(df: pd.DataFrame) -> str:
    """Short sanity read-out: mean xCards and mean Delta per season (should hover near 0)."""
    table = (df.groupby("Season")
               .agg(matches=("Match_ID", "size"), cards=("Total_Cards", "mean"),
                    xCards=("xCards", "mean"), delta=("Delta_Discipline", "mean"))
               .round(2))
    return table.to_string()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--compare", action="store_true", help="compare with the Alteryx output")
    args = parser.parse_args()

    if not INPUT_FILE.exists():
        print(f"No input at {INPUT_FILE.relative_to(REPO_ROOT)}; run Alteryx workflow 01 first.")
        return 1
    result = build(load_matches())
    out = result.copy()
    out["MatchDate"] = out["MatchDate"].dt.strftime("%Y-%m-%d")
    out.drop(columns="Season_Num").to_csv(PANDAS_OUTPUT, index=False)
    print(f"Built xCards for {len(result)} matches -> {PANDAS_OUTPUT.relative_to(REPO_ROOT)}")
    print(summary(result))

    if args.compare:
        if not ALTERYX_OUTPUT.exists():
            print(f"No Alteryx output at {ALTERYX_OUTPUT.relative_to(REPO_ROOT)}; copy it there first.")
            return 1
        alteryx = pd.read_csv(ALTERYX_OUTPUT, dtype=str, keep_default_na=False, na_values=[""])
        problems = compare(result, alteryx)
        if problems:
            print(f"FAIL: {len(problems)} column(s) differ between pandas and Alteryx:")
            for p in problems:
                print(f"  - {p}")
            return 1
        print(f"PASS: pandas and Alteryx agree on all {len(NEW_COLUMNS)} xCards columns "
              f"for all {len(result)} matches.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
