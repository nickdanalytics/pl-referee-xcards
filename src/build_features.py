"""Python twin of the Alteryx workflow ``alteryx/workflows/01_ingest_features.yxmd``.

It rebuilds the same match-level feature table from the raw Football-Data CSVs,
step by step in the same order as the Alteryx tools, so the two pipelines can be
checked against each other:

    python src/build_features.py            # build data/processed/matches_features_pandas.csv
    python src/build_features.py --compare  # ...and compare it with the Alteryx output

Alteryx step                         -> function here
-----------------------------------------------------------------------
Directory + read_season_csv macro    -> read_all_seasons()
Filter !IsEmpty([HomeTeam])          -> read_all_seasons()
Formula: Season, MatchDate, Trim     -> add_season_and_date(), clean_referees()
Find Replace (referee_name_map)      -> clean_referees()
Formula PairKey + Find Replace       -> add_fixture_flags()
Formula flags (derby, Top 6, VAR)    -> add_fixture_flags(), add_period_flags()
Select (numeric types)               -> to_numeric()
Formula totals, margins, odds, ID    -> add_discipline_features()

Nothing here uses information from later matches: every column is built from the
match's own row (or fixed reference tables), so there is no leakage yet. The
leakage-safe xCards baseline is a separate, later step.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from schema_check import parse_dates, read_raw

REPO_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = REPO_ROOT / "data" / "raw"
REFERENCE_DIR = REPO_ROOT / "data" / "reference"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
ALTERYX_OUTPUT = PROCESSED_DIR / "matches_features.csv"
PANDAS_OUTPUT = PROCESSED_DIR / "matches_features_pandas.csv"

BIG_SIX = ["Arsenal", "Chelsea", "Liverpool", "Man City", "Man United", "Tottenham"]
CORE_DERBY_TYPES = ["local", "regional", "historic"]

COUNT_COLUMNS = ["FTHG", "FTAG", "HTHG", "HTAG", "HS", "AS", "HST", "AST",
                 "HF", "AF", "HC", "AC", "HY", "AY", "HR", "AR"]
ODDS_COLUMNS = ["B365H", "B365D", "B365A", "BbAvH", "BbAvD", "BbAvA", "AvgH", "AvgD", "AvgA"]

# Alteryx's CSV reader drops spaces at the end of a value (found 2026-12-16: one raw
# "J Gillett " in 2023/24), so Referee_Raw is compared ignoring outer spaces. The
# cleaned Referee column is compared exactly.
COMPARE_IGNORING_OUTER_SPACES = {"Referee_Raw"}

# Columns compared with the Alteryx output (the ones we create or retype)
COMPARE_COLUMNS = [
    "Season", "MatchDate", "HomeTeam", "AwayTeam", "Referee", "Referee_Raw", "PairKey",
    "derby_type", "Is_Derby", "Is_Derby_Core", "Is_Top6", "VAR_Period",
    "Rule_ManagerCards", "Rule_DissentCrackdown", *COUNT_COLUMNS,
    "Total_Yellows", "Total_Reds", "Total_Cards", "Total_Fouls", "Cards_per_Foul",
    "Goal_Margin", "Is_Blowout", "HT_Margin", "MktAvgH", "MktAvgD", "MktAvgA",
]


# ---------------------------------------------------------------------------
# Steps (same order as the Alteryx workflow)
# ---------------------------------------------------------------------------

def read_all_seasons(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Read every E0_*.csv as text and stack them, lining columns up by name.

    Equivalent to the batch macro with "Auto Configure by Name": a column missing
    from a season is filled with NaN for that season. Fully blank rows (trailing
    empty lines in the files) are dropped, like the Filter on HomeTeam.
    """
    frames = []
    for path in sorted(raw_dir.glob("E0_*.csv")):
        df, _encoding = read_raw(path.read_bytes())
        df["FileName"] = path.name
        frames.append(df)
    if not frames:
        raise FileNotFoundError(f"No E0_*.csv files in {raw_dir}. Run: python src/download_data.py")
    matches = pd.concat(frames, ignore_index=True)
    return matches[matches["HomeTeam"].notna() & (matches["HomeTeam"].str.strip() != "")].reset_index(drop=True)


def add_season_and_date(matches: pd.DataFrame) -> pd.DataFrame:
    """Season ('2014/15') from the file name; MatchDate from mixed dd/mm/yy and dd/mm/yyyy text."""
    out = matches.copy()
    out["Season"] = "20" + out["FileName"].str[3:5] + "/" + out["FileName"].str[5:7]
    out["MatchDate"], _formats = parse_dates(out["Date"])
    if out["MatchDate"].isna().any():
        bad = out.loc[out["MatchDate"].isna(), "Date"].unique()[:5]
        raise ValueError(f"Unparseable dates, e.g. {list(bad)}")
    return out


def clean_referees(matches: pd.DataFrame, name_map: pd.DataFrame) -> pd.DataFrame:
    """Keep the original name, trim spaces, then apply the confirmed name map (exact, case-sensitive)."""
    out = matches.copy()
    out["Referee_Raw"] = out["Referee"]
    out["Referee"] = out["Referee"].str.strip()
    lookup = dict(zip(name_map["raw_name"], name_map["canonical_name"]))
    out["Referee"] = out["Referee"].replace(lookup)
    return out


def pair_key(home: pd.Series, away: pd.Series) -> pd.Series:
    """Alphabetical 'TeamA|TeamB' key, the same for both home/away orderings.

    Compared case-insensitively, like Alteryx's < on text.
    """
    home_first = home.str.lower() < away.str.lower()
    first = home.where(home_first, away)
    second = away.where(home_first, home)
    return first + "|" + second


def add_fixture_flags(matches: pd.DataFrame, derbies: pd.DataFrame) -> pd.DataFrame:
    """PairKey, derby_type (left lookup), Is_Derby, Is_Derby_Core, Is_Top6."""
    out = matches.copy()
    out["PairKey"] = pair_key(out["HomeTeam"], out["AwayTeam"])
    lookup = derbies.assign(PairKey=derbies["team_a"] + "|" + derbies["team_b"])[["PairKey", "derby_type"]]
    rows_before = len(out)
    out = out.merge(lookup, on="PairKey", how="left", validate="many_to_one")
    assert len(out) == rows_before, "derby lookup changed the number of matches"
    out["Is_Derby"] = out["derby_type"].notna().astype("Int16")
    out["Is_Derby_Core"] = out["derby_type"].isin(CORE_DERBY_TYPES).astype("Int16")
    out["Is_Top6"] = (out["HomeTeam"].isin(BIG_SIX) & out["AwayTeam"].isin(BIG_SIX)).astype("Int16")
    return out


def var_period(dates: pd.Series) -> pd.Series:
    """Label each match by date: Pre-VAR / VAR with crowds / VAR without crowds / CHECK (gap)."""
    conditions = [
        dates < "2019-08-01",
        dates <= "2020-03-31",
        dates.between("2020-06-01", "2021-05-31"),
        dates >= "2021-08-01",
    ]
    labels = ["Pre-VAR", "VAR with crowds", "VAR without crowds", "VAR with crowds"]
    return pd.Series(np.select(conditions, labels, default="CHECK"), index=dates.index)


def add_period_flags(matches: pd.DataFrame) -> pd.DataFrame:
    out = matches.copy()
    out["VAR_Period"] = var_period(out["MatchDate"])
    # Same start date as VAR: the two cannot be separated statistically (see README).
    out["Rule_ManagerCards"] = (out["MatchDate"] >= "2019-08-01").astype("Int16")
    out["Rule_DissentCrackdown"] = (out["MatchDate"] >= "2023-08-01").astype("Int16")
    return out


def to_numeric(matches: pd.DataFrame) -> pd.DataFrame:
    """Counts must convert cleanly (fail loudly otherwise); odds may be blank."""
    out = matches.copy()
    for col in COUNT_COLUMNS:
        out[col] = pd.to_numeric(out[col], errors="raise").astype("Int16")
    for col in ODDS_COLUMNS:
        if col in out:
            out[col] = pd.to_numeric(out[col], errors="coerce")
    return out


def add_discipline_features(matches: pd.DataFrame) -> pd.DataFrame:
    out = matches.copy()
    out["Total_Yellows"] = out["HY"] + out["AY"]
    out["Total_Reds"] = out["HR"] + out["AR"]
    out["Total_Cards"] = out["Total_Yellows"] + out["Total_Reds"]
    out["Total_Fouls"] = out["HF"] + out["AF"]
    fouls = out["Total_Fouls"].astype("Float64")
    out["Cards_per_Foul"] = out["Total_Cards"].astype("Float64") / fouls.where(fouls > 0)  # 0 fouls -> missing
    out["Goal_Margin"] = (out["FTHG"] - out["FTAG"]).abs()
    out["Is_Blowout"] = (out["Goal_Margin"] > 3).astype("Int16")
    out["HT_Margin"] = (out["HTHG"] - out["HTAG"]).abs()
    for x in "HDA":
        out[f"MktAvg{x}"] = out[f"Avg{x}"].fillna(out[f"BbAv{x}"])  # renamed by Football-Data in 2019/20
    out["Match_ID"] = out["Season"] + "_" + out["HomeTeam"] + "_" + out["AwayTeam"]
    if not out["Match_ID"].is_unique:
        raise ValueError("Match_ID is not unique")
    return out


def build(raw_dir: Path = RAW_DIR, reference_dir: Path = REFERENCE_DIR) -> pd.DataFrame:
    name_map = pd.read_csv(reference_dir / "referee_name_map.csv", dtype=str)
    derbies = pd.read_csv(reference_dir / "derby_lookup.csv", dtype=str)
    matches = read_all_seasons(raw_dir)
    matches = add_season_and_date(matches)
    matches = clean_referees(matches, name_map)
    matches = add_fixture_flags(matches, derbies)
    matches = add_period_flags(matches)
    matches = to_numeric(matches)
    return add_discipline_features(matches)


# ---------------------------------------------------------------------------
# Compare with Alteryx
# ---------------------------------------------------------------------------

def compare(pandas_df: pd.DataFrame, alteryx_df: pd.DataFrame, tolerance: float = 1e-6) -> list[str]:
    """Return a list of differences between the two pipelines (empty list = identical)."""
    problems = []
    if len(pandas_df) != len(alteryx_df):
        problems.append(f"Row count: pandas {len(pandas_df)} vs Alteryx {len(alteryx_df)}")
    left = pandas_df.set_index("Match_ID")
    right = alteryx_df.set_index("Match_ID")
    only_left, only_right = left.index.difference(right.index), right.index.difference(left.index)
    if len(only_left) or len(only_right):
        problems.append(f"Match_IDs only in pandas: {list(only_left[:5])}; only in Alteryx: {list(only_right[:5])}")
    common = left.index.intersection(right.index)
    for col in COMPARE_COLUMNS:
        if col not in right:
            problems.append(f"{col}: missing from Alteryx output")
            continue
        a, b = left.loc[common, col], right.loc[common, col]
        if col == "MatchDate":
            a, b = a.dt.strftime("%Y-%m-%d"), pd.to_datetime(b).dt.strftime("%Y-%m-%d")
        if pd.api.types.is_numeric_dtype(a):
            a = a.astype("Float64")
            b = pd.to_numeric(b, errors="coerce").astype("Float64")
            same = ((a - b).abs() <= tolerance) | (a.isna() & b.isna())
        else:
            a, b = a.astype("string"), b.astype("string")
            if col in COMPARE_IGNORING_OUTER_SPACES:
                a, b = a.str.strip(), b.str.strip()
            same = (a == b) | (a.isna() & b.isna())  # exact, case-sensitive
        same = same.fillna(False)
        if not same.all():
            example = same[~same].index[0]
            problems.append(f"{col}: {int((~same).sum())} differences, e.g. {example}: "
                            f"pandas={a[example]!r} Alteryx={b[example]!r}")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--compare", action="store_true", help="compare with the Alteryx output")
    args = parser.parse_args()

    matches = build()
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    matches.to_csv(PANDAS_OUTPUT, index=False, date_format="%Y-%m-%d")
    print(f"Built {len(matches)} matches x {matches.shape[1]} columns -> {PANDAS_OUTPUT.relative_to(REPO_ROOT)}")

    if args.compare:
        if not ALTERYX_OUTPUT.exists():
            print(f"No Alteryx output at {ALTERYX_OUTPUT.relative_to(REPO_ROOT)}; copy it there first.")
            return 1
        alteryx = pd.read_csv(ALTERYX_OUTPUT, dtype=str, keep_default_na=False, na_values=[""])
        problems = compare(matches, alteryx)
        if problems:
            print(f"FAIL: {len(problems)} column(s) differ between pandas and Alteryx:")
            for p in problems:
                print(f"  - {p}")
            return 1
        print(f"PASS: pandas and Alteryx agree on all {len(COMPARE_COLUMNS)} compared columns "
              f"for all {len(matches)} matches.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
