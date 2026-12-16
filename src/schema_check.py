"""Pre-ingestion schema check for the Football-Data.co.uk season CSVs.

Runs BEFORE Alteryx touches the data. For every file ``data/raw/E0_<SEASON>.csv``
it checks:

 1. Encoding       - the file can be read, and team/referee names have no garbled characters
 2. Columns        - every column we need is present (results, referee, fouls, cards, odds)
 3. Row count      - 380 matches in a completed season (20 teams x 19 home games)
 4. Dates          - every date parses (files mix dd/mm/yy and dd/mm/yyyy) and falls inside the season
 5. Teams          - 20 teams, each playing 19 home and 19 away games
 6. Duplicates     - no match appears twice
 7. Referees       - no missing referee names; lists name spellings to map later
 8. Value ranges   - goals, fouls and cards are whole numbers within sensible limits
 9. Column drift   - which columns appear in some seasons but not others (report only)

Each check is PASS, WARN (worth knowing, not blocking) or FAIL (fix before going on).
The script exits with code 1 if anything FAILs, so it can be used as a gate later.

Run it from the repository root:

    python src/schema_check.py
"""

from __future__ import annotations

import io
import re
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = REPO_ROOT / "data" / "raw"

MATCHES_PER_SEASON = 380
TEAMS_PER_SEASON = 20

REQUIRED_COLUMNS = [
    "Date", "HomeTeam", "AwayTeam",  # match identity
    "FTHG", "FTAG", "FTR",           # full-time result
    "Referee",
    "HF", "AF",                      # fouls
    "HY", "AY",                      # yellow cards
    "HR", "AR",                      # red cards
]

# Betting odds: Bet365 throughout; the market average column was renamed in 2019/20
ODDS_GROUPS = {
    "Bet365 (B365H/D/A)": ["B365H", "B365D", "B365A"],
    "Market average, up to 2018/19 (BbAvH/D/A)": ["BbAvH", "BbAvD", "BbAvA"],
    "Market average, 2019/20 on (AvgH/D/A)": ["AvgH", "AvgD", "AvgA"],
}

# Sensible upper limits per team per match (the PL record is 9 goals in a game)
VALUE_LIMITS = {
    "FTHG": 10, "FTAG": 10,
    "HF": 40, "AF": 40,
    "HY": 10, "AY": 10,
    "HR": 4, "AR": 4,
}

# Characters that usually mean a file was read with the wrong encoding
MOJIBAKE = re.compile("[�]|Ã.|Â")

STATUS_ORDER = {"PASS": 0, "WARN": 1, "FAIL": 2}


@dataclass
class Check:
    name: str
    status: str  # PASS / WARN / FAIL
    detail: str = ""


@dataclass
class SeasonReport:
    code: str
    checks: list[Check] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)
    referees: set[str] = field(default_factory=set)

    @property
    def label(self) -> str:
        return f"20{self.code[:2]}/{self.code[2:]}"

    @property
    def worst(self) -> str:
        if not self.checks:
            return "PASS"
        return max((c.status for c in self.checks), key=STATUS_ORDER.get)

    def add(self, name: str, status: str, detail: str = "") -> None:
        self.checks.append(Check(name, status, detail))


# ---------------------------------------------------------------------------
# Reading
# ---------------------------------------------------------------------------

def read_raw(content: bytes) -> tuple[pd.DataFrame, str]:
    """Read a Football-Data CSV. Returns (dataframe, encoding used).

    Everything is read as text first so that nothing is silently converted;
    blank trailing rows and unnamed empty columns are dropped.
    """
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    df = pd.read_csv(io.StringIO(text), dtype=str, skipinitialspace=True)
    df = df.dropna(how="all")
    df = df.loc[:, ~(df.columns.str.startswith("Unnamed") & df.isna().all())]
    df.columns = df.columns.str.strip()
    return df, encoding


def parse_dates(values: pd.Series) -> tuple[pd.Series, dict[str, int]]:
    """Parse dd/mm/yy and dd/mm/yyyy dates. Returns (dates, count per format)."""
    text = values.astype("string").str.strip()
    long = pd.to_datetime(text, format="%d/%m/%Y", errors="coerce")
    short = pd.to_datetime(text, format="%d/%m/%y", errors="coerce")
    is_long = text.str.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}").fillna(False)
    parsed = long.where(is_long, short)
    formats = {
        "dd/mm/yyyy": int((is_long & long.notna()).sum()),
        "dd/mm/yy": int((~is_long & short.notna()).sum()),
    }
    return parsed, formats


# ---------------------------------------------------------------------------
# Checks on one season
# ---------------------------------------------------------------------------

def check_season(code: str, content: bytes) -> SeasonReport:
    report = SeasonReport(code)
    start_year = 2000 + int(code[:2])

    try:
        df, encoding = read_raw(content)
    except Exception as exc:
        report.add("Encoding", "FAIL", f"could not read file: {exc}")
        return report
    report.columns = list(df.columns)

    # 1. Encoding
    text_cols = [c for c in ("HomeTeam", "AwayTeam", "Referee") if c in df.columns]
    garbled = sorted({v for c in text_cols for v in df[c].dropna() if MOJIBAKE.search(v)})
    if garbled:
        report.add("Encoding", "FAIL", f"read as {encoding}; garbled names: {garbled[:5]}")
    elif encoding != "utf-8-sig":
        report.add("Encoding", "WARN", f"not UTF-8, read as {encoding} (names look fine)")
    else:
        report.add("Encoding", "PASS", "UTF-8")

    # 2. Columns
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    odds_present = [name for name, cols in ODDS_GROUPS.items() if all(c in df.columns for c in cols)]
    if missing:
        report.add("Columns", "FAIL", f"missing required: {missing}")
    elif not odds_present:
        report.add("Columns", "FAIL", "no complete set of betting odds columns")
    else:
        report.add("Columns", "PASS", f"{len(df.columns)} columns; odds: {'; '.join(odds_present)}")

    # 3. Row count
    n = len(df)
    if n == MATCHES_PER_SEASON:
        report.add("Row count", "PASS", f"{n} matches")
    elif n < MATCHES_PER_SEASON:
        report.add("Row count", "FAIL", f"{n} matches, expected {MATCHES_PER_SEASON} (season incomplete?)")
    else:
        report.add("Row count", "FAIL", f"{n} rows, more than {MATCHES_PER_SEASON}")

    # 4. Dates
    if "Date" in df.columns:
        dates, formats = parse_dates(df["Date"])
        used = ", ".join(f"{k} x{v}" for k, v in formats.items() if v)
        unparsed = int(dates.isna().sum())
        # Window is generous because 2019/20 ran into late July 2020 (COVID)
        window_start = pd.Timestamp(date(start_year, 7, 1))
        window_end = pd.Timestamp(date(start_year + 1, 8, 31))
        outside = int(((dates < window_start) | (dates > window_end)).sum())
        if unparsed or outside:
            report.add("Dates", "FAIL", f"{unparsed} unparseable, {outside} outside the season ({used})")
        else:
            report.add("Dates", "PASS", f"{dates.min():%d %b %Y} to {dates.max():%d %b %Y} ({used})")

    # 5. Teams
    if {"HomeTeam", "AwayTeam"} <= set(df.columns):
        home = df["HomeTeam"].str.strip().value_counts()
        away = df["AwayTeam"].str.strip().value_counts()
        teams = set(home.index) | set(away.index)
        odd = sorted(t for t in teams if home.get(t, 0) != 19 or away.get(t, 0) != 19)
        if len(teams) != TEAMS_PER_SEASON:
            report.add("Teams", "FAIL", f"{len(teams)} teams, expected {TEAMS_PER_SEASON}")
        elif odd:
            report.add("Teams", "FAIL", f"not 19 home + 19 away games: {odd}")
        else:
            report.add("Teams", "PASS", "20 teams, 19 home + 19 away each")

    # 6. Duplicates
    if {"HomeTeam", "AwayTeam"} <= set(df.columns):
        dupes = int(df.duplicated(subset=["HomeTeam", "AwayTeam"]).sum())
        if dupes:
            report.add("Duplicates", "FAIL", f"{dupes} repeated home/away pairings")
        else:
            report.add("Duplicates", "PASS", "each fixture once")

    # 7. Referees
    if "Referee" in df.columns:
        refs = df["Referee"].str.strip()
        blank = int((refs.isna() | (refs == "")).sum())
        report.referees = set(refs.dropna()) - {""}
        if blank:
            report.add("Referees", "FAIL", f"{blank} matches with no referee")
        else:
            report.add("Referees", "PASS", f"{len(report.referees)} referee name spellings")

    # 8. Value ranges
    problems = []
    for col, limit in VALUE_LIMITS.items():
        if col not in df.columns:
            continue
        values = pd.to_numeric(df[col], errors="coerce")
        n_missing = int(values.isna().sum())
        not_whole = int((values.notna() & (values % 1 != 0)).sum())
        out_of_range = int(((values < 0) | (values > limit)).sum())
        if n_missing or not_whole or out_of_range:
            problems.append(f"{col}: {n_missing} missing/non-numeric, {not_whole} not whole, {out_of_range} outside 0-{limit}")
    if problems:
        report.add("Value ranges", "FAIL", "; ".join(problems))
    else:
        report.add("Value ranges", "PASS", "goals, fouls and cards all whole numbers in range")

    return report


# ---------------------------------------------------------------------------
# Checks across seasons
# ---------------------------------------------------------------------------

def column_drift(reports: list[SeasonReport]) -> dict[str, list[str]]:
    """Columns not present in every season -> list of seasons that have them."""
    all_cols: dict[str, list[str]] = {}
    for r in reports:
        for col in r.columns:
            all_cols.setdefault(col, []).append(r.label)
    return {col: seasons for col, seasons in all_cols.items() if len(seasons) < len(reports)}


def referee_name_clusters(names: set[str]) -> list[list[str]]:
    """Group spellings that share a surname, e.g. 'M Oliver' and 'Michael Oliver'."""
    by_surname: dict[str, set[str]] = {}
    for name in names:
        surname = name.replace(".", " ").split()[-1].lower()
        by_surname.setdefault(surname, set()).add(name)
    return sorted(sorted(group) for group in by_surname.values() if len(group) > 1)


def print_report(reports: list[SeasonReport]) -> None:
    width = 13
    print("=" * 78)
    print("SCHEMA CHECK: Football-Data.co.uk Premier League files")
    print("=" * 78)
    for r in reports:
        print(f"\n{r.label}  (E0_{r.code}.csv)  -> {r.worst}")
        for c in r.checks:
            print(f"  [{c.status}] {c.name:<{width}} {c.detail}")

    drift = column_drift(reports)
    print("\n" + "-" * 78)
    print("COLUMN DRIFT (columns not in every season - information only)")
    if not drift:
        print("  none: every season has the same columns")
    else:
        interesting = {c: s for c, s in drift.items() if c in REQUIRED_COLUMNS or any(c in g for g in ODDS_GROUPS.values())}
        for col, seasons in sorted(interesting.items()):
            print(f"  {col:<8} in {len(seasons)} of {len(reports)} seasons (first {seasons[0]}, last {seasons[-1]})")
        print(f"  ...plus {len(drift) - len(interesting)} other betting columns that come and go between seasons")

    all_refs = set().union(*(r.referees for r in reports))
    clusters = referee_name_clusters(all_refs)
    print("\n" + "-" * 78)
    print(f"REFEREES: {len(all_refs)} distinct spellings across all seasons")
    if clusters:
        print("  Possible duplicates to sort out in data/reference/referee_name_map.csv:")
        for group in clusters:
            print(f"    {' | '.join(group)}")

    counts = {s: sum(r.worst == s for r in reports) for s in STATUS_ORDER}
    print("\n" + "=" * 78)
    print(f"SUMMARY: {len(reports)} seasons  |  PASS {counts['PASS']}  WARN {counts['WARN']}  FAIL {counts['FAIL']}")
    print("=" * 78)


def main() -> int:
    files = sorted(RAW_DIR.glob("E0_*.csv"))
    if not files:
        print(f"No files found in {RAW_DIR}. Run: python src/download_data.py")
        return 1
    reports = [check_season(f.stem.split("_")[1], f.read_bytes()) for f in files]
    print_report(reports)
    return 1 if any(r.worst == "FAIL" for r in reports) else 0


if __name__ == "__main__":
    sys.exit(main())
