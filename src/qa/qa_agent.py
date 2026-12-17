"""Post-ETL QA agent: the data quality gate between Alteryx and Tableau.

Reads the final Alteryx output ``data/processed/matches_xcards.csv`` and runs
13 checks. Each one is PASS, WARN (worth knowing, not blocking) or FAIL (fix
before the data goes anywhere near Tableau or a model). The script exits with
code 1 if anything FAILs, so it works as an automatic gate.

 1. Columns          - every column the analysis needs is there
 2. Row counts       - 12 seasons x 380 matches = 4,560
 3. Unique matches   - Match_ID unique; no home/away pairing twice in a season
 4. Teams            - 20 teams a season, each with 19 home and 19 away games
 5. Missing values   - no blanks where there should be none; blanks only where expected
 6. Dates & periods  - dates inside their season; VAR_Period agrees with the date
 7. Value ranges     - goals, fouls, cards, odds and xCards within sensible limits
 8. Derived columns  - totals, margins and xCards add up from their parts
 9. Flags            - 0/1 flags really are 0/1 and agree with each other
10. Burn-in          - xCards blank in 2014/15 only, filled everywhere else
11. Season drift     - no season jumps far from the one before (unless explained)
12. xCards calibration - mean Delta Discipline near 0 per season; xCards ranks matches
13. Referee sample   - how many referees reach the N >= 30 matches threshold

Run it from the repository root:

    python src/qa/qa_agent.py                # check, print the report
    python src/qa/qa_agent.py --save         # ...and save it to docs/qa_report.txt

Why WARN instead of FAIL for known shifts: real football changes. The 2023/24
dissent crackdown raised yellow cards league-wide, and the xCards baseline only
looks backwards, so it lags that season on purpose (see docs/decisions.md).
Those seasons are listed in KNOWN_SHIFTS / KNOWN_LAG below, with the reason,
so an unexplained jump still FAILs.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
INPUT_FILE = REPO_ROOT / "data" / "processed" / "matches_xcards.csv"
REPORT_FILE = REPO_ROOT / "docs" / "qa_report.txt"

STATUS_ORDER = {"PASS": 0, "WARN": 1, "FAIL": 2}

ID_COLUMNS = ["Match_ID", "Season", "MatchDate", "HomeTeam", "AwayTeam", "Referee"]
COUNT_COLUMNS = ["FTHG", "FTAG", "HTHG", "HTAG", "HF", "AF", "HY", "AY", "HR", "AR"]
DERIVED_COLUMNS = ["Total_Yellows", "Total_Reds", "Total_Cards", "Total_Fouls", "Cards_per_Foul",
                   "Goal_Margin", "Is_Blowout", "HT_Margin"]
FLAG_COLUMNS = ["Is_Derby", "Is_Derby_Core", "Is_Top6", "Rule_ManagerCards",
                "Rule_DissentCrackdown", "Is_Burn_In"]
ODDS_COLUMNS = ["MktAvgH", "MktAvgD", "MktAvgA"]
XCARDS_COLUMNS = [
    "League_Rate", "Home_Prior_n", "Away_Prior_n",
    "Home_Rate_Committed", "Home_Rate_Conceded", "Away_Rate_Committed", "Away_Rate_Conceded",
    "xCards_Home", "xCards_Away", "xCards", "Delta_Home", "Delta_Away", "Delta_Discipline",
]
REQUIRED_COLUMNS = (ID_COLUMNS + COUNT_COLUMNS + DERIVED_COLUMNS + FLAG_COLUMNS
                    + ["derby_type", "VAR_Period"] + ODDS_COLUMNS + XCARDS_COLUMNS)
NUMERIC_COLUMNS = COUNT_COLUMNS + DERIVED_COLUMNS + FLAG_COLUMNS + ODDS_COLUMNS + XCARDS_COLUMNS

BIG_SIX = {"Arsenal", "Chelsea", "Liverpool", "Man City", "Man United", "Tottenham"}
CORE_DERBY_TYPES = {"local", "regional", "historic"}
VAR_LABELS = {"Pre-VAR", "VAR with crowds", "VAR without crowds"}

# Sensible limits per TEAM per match (the PL record is 9 goals by one team)
VALUE_LIMITS = {"FTHG": 10, "FTAG": 10, "HTHG": 10, "HTAG": 10, "HF": 40, "AF": 40,
                "HY": 10, "AY": 10, "HR": 4, "AR": 4}
ODDS_RANGE = (1.01, 100.0)      # decimal odds
OVERROUND_RANGE = (0.98, 1.25)  # 1/H + 1/D + 1/A: a bookmaker margin of a few per cent
WINDOW = 20                     # xCards look-back (matches), see build_xcards.py
MIN_REF_MATCHES = 30            # project rule: referee baselines need N >= 30

# Drift: a season FAILs only if its mean moves by more than DRIFT_RELATIVE (25 %)
# from the season before AND the move is statistically clear (|z| > DRIFT_Z).
DRIFT_METRICS = {"Total_Cards": "cards", "Total_Yellows": "yellows",
                 "Total_Fouls": "fouls", "Goals": "goals"}
DRIFT_RELATIVE = 0.25
DRIFT_Z = 3.0
MAX_MEAN_REDS = 0.5  # reds are too rare for a relative test; check the level instead
KNOWN_SHIFTS = {
    "2019/20": "VAR and manager cards introduced",
    "2020/21": "matches without crowds (COVID)",
    "2023/24": "dissent crackdown (more yellow cards)",
}

# Calibration: mean Delta_Discipline per season within +/- CAL_TOLERANCE cards,
# except seasons where the backward-looking baseline is known to lag.
CAL_TOLERANCE = 0.5
KNOWN_LAG = {"2023/24": 1.5}  # season -> largest acceptable |mean Delta|


@dataclass
class Check:
    name: str
    status: str
    detail: str = ""


@dataclass
class Report:
    rows: int = 0
    columns: int = 0
    checks: list[Check] = field(default_factory=list)
    tables: dict[str, str] = field(default_factory=dict)

    def add(self, name: str, problems: list[str], warnings: list[str] | None = None,
            ok: str = "") -> None:
        warnings = warnings or []
        if problems:
            self.checks.append(Check(name, "FAIL", "; ".join(problems + warnings)))
        elif warnings:
            self.checks.append(Check(name, "WARN", "; ".join(warnings)))
        else:
            self.checks.append(Check(name, "PASS", ok))

    @property
    def worst(self) -> str:
        return max((c.status for c in self.checks), key=STATUS_ORDER.get, default="PASS")

    def status_of(self, name: str) -> str:
        return next(c.status for c in self.checks if c.name == name)


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def load(path: Path = INPUT_FILE) -> pd.DataFrame:
    """Read everything as text first, so the checks (not pandas) decide what is wrong."""
    return pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])


def prepare(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Typed copy of the table, plus the number of values per column that were
    not blank but did not convert to a number (text where a number should be)."""
    df = raw.copy()
    bad_numbers = {}
    for col in NUMERIC_COLUMNS:
        if col in df:
            converted = pd.to_numeric(df[col], errors="coerce")
            bad = int((converted.isna() & df[col].notna()).sum())
            if bad:
                bad_numbers[col] = bad
            df[col] = converted.astype("float64")
    if "MatchDate" in df:
        df["MatchDate"] = pd.to_datetime(df["MatchDate"], format="ISO8601", errors="coerce")
    if "Season" in df:
        df["Season_Start"] = pd.to_numeric(df["Season"].str[:4], errors="coerce")
    if {"FTHG", "FTAG"} <= set(df.columns):
        df["Goals"] = df["FTHG"] + df["FTAG"]
    return df, bad_numbers


def expected_seasons(first: int = 2014, last: int = 2025) -> list[str]:
    return [f"{y}/{str(y + 1)[2:]}" for y in range(first, last + 1)]


def var_period(dates: pd.Series) -> pd.Series:
    """Same rule as build_features.var_period (decided 2026-10-29)."""
    conditions = [dates < "2019-08-01", dates <= "2020-03-31",
                  dates.between("2020-06-01", "2021-05-31"), dates >= "2021-08-01"]
    labels = ["Pre-VAR", "VAR with crowds", "VAR without crowds", "VAR with crowds"]
    return pd.Series(np.select(conditions, labels, default="CHECK"), index=dates.index)


def examples(ids: pd.Series, n: int = 3) -> str:
    ids = list(ids[:n])
    return f" (e.g. {', '.join(map(str, ids))})" if ids else ""


# ---------------------------------------------------------------------------
# The checks (each adds one line to the report)
# ---------------------------------------------------------------------------

def check_columns(raw: pd.DataFrame, report: Report) -> bool:
    missing = [c for c in REQUIRED_COLUMNS if c not in raw.columns]
    report.add("Columns", [f"missing: {missing}"] if missing else [],
               ok=f"all {len(REQUIRED_COLUMNS)} required columns present ({raw.shape[1]} in total)")
    return not missing


def check_row_counts(df: pd.DataFrame, report: Report, seasons: list[str],
                     per_season: int) -> None:
    counts = df["Season"].value_counts()
    problems = []
    if set(counts.index) != set(seasons):
        extra = sorted(set(counts.index) - set(seasons))
        absent = sorted(set(seasons) - set(counts.index))
        problems.append(f"seasons missing {absent}, unexpected {extra}")
    wrong = {s: int(n) for s, n in counts.items() if n != per_season}
    if wrong:
        problems.append(f"not {per_season} matches: {wrong}")
    report.add("Row counts", problems,
               ok=f"{len(seasons)} seasons x {per_season} = {len(df):,} matches")


def check_unique(df: pd.DataFrame, report: Report) -> None:
    problems = []
    dup_ids = df.loc[df["Match_ID"].duplicated(), "Match_ID"]
    if len(dup_ids):
        problems.append(f"{len(dup_ids)} repeated Match_IDs{examples(dup_ids)}")
    dup_fixture = df.duplicated(["Season", "HomeTeam", "AwayTeam"])
    if dup_fixture.any():
        problems.append(f"{int(dup_fixture.sum())} home/away pairings appear twice in a season"
                        f"{examples(df.loc[dup_fixture, 'Match_ID'])}")
    self_play = df["HomeTeam"] == df["AwayTeam"]
    if self_play.any():
        problems.append(f"{int(self_play.sum())} matches with a team playing itself")
    report.add("Unique matches", problems, ok="every Match_ID and fixture appears once")


def check_teams(df: pd.DataFrame, report: Report, teams_per_season: int) -> None:
    problems = []
    games = teams_per_season - 1
    for season, s in df.groupby("Season"):
        home = s["HomeTeam"].value_counts()
        away = s["AwayTeam"].value_counts()
        teams = set(home.index) | set(away.index)
        if len(teams) != teams_per_season:
            problems.append(f"{season}: {len(teams)} teams")
        odd = sorted(t for t in teams if home.get(t, 0) != games or away.get(t, 0) != games)
        if odd:
            problems.append(f"{season}: not {games} home + {games} away for {odd[:3]}")
    report.add("Teams", problems,
               ok=f"{teams_per_season} teams a season, {games} home + {games} away each")


def check_missing(df: pd.DataFrame, report: Report) -> None:
    problems, warnings = [], []
    must_be_full = (ID_COLUMNS + COUNT_COLUMNS + [c for c in DERIVED_COLUMNS if c != "Cards_per_Foul"]
                    + FLAG_COLUMNS + ["VAR_Period"])
    blanks = {c: int(df[c].isna().sum()) for c in must_be_full if df[c].isna().any()}
    if blanks:
        problems.append(f"blanks in {blanks}")
    # Cards_per_Foul is left blank on purpose when a match has 0 fouls (no dividing by 0)
    cpf_wrong = df["Cards_per_Foul"].isna() != (df["Total_Fouls"] == 0)
    if cpf_wrong.any():
        problems.append(f"Cards_per_Foul blank where fouls > 0 (or filled where 0): {int(cpf_wrong.sum())}")
    derby_wrong = df["derby_type"].notna() != (df["Is_Derby"] == 1)
    if derby_wrong.any():
        problems.append(f"derby_type and Is_Derby disagree in {int(derby_wrong.sum())} matches")
    odds_blank = df[ODDS_COLUMNS].isna().any(axis=1)
    if odds_blank.any():
        by_season = odds_blank.groupby(df["Season"]).mean()
        heavy = by_season[by_season > 0.05]
        text = f"{int(odds_blank.sum())} matches without market odds{examples(df.loc[odds_blank, 'Match_ID'])}"
        (problems if len(heavy) else warnings).append(
            text + (f"; over 5 % in {list(heavy.index)}" if len(heavy) else ""))
    report.add("Missing values", problems, warnings,
               ok="no unexpected blanks (Cards_per_Foul and derby_type blank only where expected)")


def check_dates(df: pd.DataFrame, report: Report) -> None:
    problems = []
    unparsed = df["MatchDate"].isna()
    if unparsed.any():
        problems.append(f"{int(unparsed.sum())} dates did not parse")
    start = pd.to_datetime(df["Season_Start"].astype("Int64").astype(str) + "-08-01", errors="coerce")
    end = pd.to_datetime((df["Season_Start"] + 1).astype("Int64").astype(str) + "-07-31", errors="coerce")
    outside = ~unparsed & ~df["MatchDate"].between(start, end)
    if outside.any():
        problems.append(f"{int(outside.sum())} dates outside their season{examples(df.loc[outside, 'Match_ID'])}")
    expected = var_period(df["MatchDate"])
    wrong = ~unparsed & (df["VAR_Period"] != expected)
    if wrong.any():
        problems.append(f"VAR_Period disagrees with the date in {int(wrong.sum())} matches"
                        f"{examples(df.loc[wrong, 'Match_ID'])}")
    unknown = set(df["VAR_Period"].dropna()) - VAR_LABELS
    if unknown:
        problems.append(f"unknown VAR_Period labels {sorted(unknown)}")
    periods = df["VAR_Period"].value_counts().to_dict()
    report.add("Dates & periods", problems,
               ok=f"{df['MatchDate'].min():%d %b %Y} to {df['MatchDate'].max():%d %b %Y}; " +
                  ", ".join(f"{k} {v:,}" for k, v in periods.items()))


def check_ranges(df: pd.DataFrame, bad_numbers: dict[str, int], report: Report) -> None:
    problems, warnings = [], []
    if bad_numbers:
        problems.append(f"text where numbers should be: {bad_numbers}")
    for col, upper in VALUE_LIMITS.items():
        v = df[col].dropna()
        if ((v < 0) | (v > upper) | (v != v.round())).any():
            problems.append(f"{col} outside 0-{upper} or not a whole number")
    if (df["HTHG"] > df["FTHG"]).any() or (df["HTAG"] > df["FTAG"]).any():
        problems.append("half-time goals above full-time goals")
    cpf = df["Cards_per_Foul"].dropna()
    if ((cpf < 0) | (cpf > 2)).any():
        problems.append("Cards_per_Foul outside 0-2")
    odds = df[ODDS_COLUMNS]
    if ((odds < ODDS_RANGE[0]) | (odds > ODDS_RANGE[1])).any().any():
        problems.append(f"market odds outside {ODDS_RANGE[0]}-{ODDS_RANGE[1]:.0f}")
    overround = (1 / odds).sum(axis=1, min_count=3).dropna()
    odd_books = ~overround.between(*OVERROUND_RANGE)
    if odd_books.any():
        warnings.append(f"{int(odd_books.sum())} matches with odd bookmaker margins "
                        f"(1/H+1/D+1/A outside {OVERROUND_RANGE})")
    for col in ["Home_Prior_n", "Away_Prior_n"]:
        v = df[col].dropna()
        if ((v < 0) | (v > WINDOW) | (v != v.round())).any():
            problems.append(f"{col} outside 0-{WINDOW}")
    rates = df[["League_Rate", "Home_Rate_Committed", "Home_Rate_Conceded",
                "Away_Rate_Committed", "Away_Rate_Conceded"]]
    if ((rates <= 0) | (rates > 10)).any().any():
        problems.append("a card rate is 0 or below, or above 10 per match")
    xc = df["xCards"].dropna()
    if ((xc <= 0) | (xc > 15)).any():
        problems.append("xCards outside 0-15")
    report.add("Value ranges", problems, warnings,
               ok=f"counts, odds (overround {overround.min():.3f}-{overround.max():.3f}) "
                  f"and xCards all in range")


def check_derived(df: pd.DataFrame, report: Report, tol: float = 1e-6) -> None:
    sums = {
        "Total_Yellows": df["HY"] + df["AY"],
        "Total_Reds": df["HR"] + df["AR"],
        "Total_Cards": df["HY"] + df["AY"] + df["HR"] + df["AR"],
        "Total_Fouls": df["HF"] + df["AF"],
        "Cards_per_Foul": df["Total_Cards"] / df["Total_Fouls"].where(df["Total_Fouls"] > 0),
        "Goal_Margin": (df["FTHG"] - df["FTAG"]).abs(),
        "Is_Blowout": ((df["FTHG"] - df["FTAG"]).abs() > 3).astype(float),
        "HT_Margin": (df["HTHG"] - df["HTAG"]).abs(),
        "xCards_Home": (df["Home_Rate_Committed"] + df["Away_Rate_Conceded"]) / 2,
        "xCards_Away": (df["Away_Rate_Committed"] + df["Home_Rate_Conceded"]) / 2,
        "xCards": df["xCards_Home"] + df["xCards_Away"],
        "Delta_Home": df["HY"] + df["HR"] - df["xCards_Home"],
        "Delta_Away": df["AY"] + df["AR"] - df["xCards_Away"],
        "Delta_Discipline": df["Total_Cards"] - df["xCards"],
    }
    problems = []
    for col, expected in sums.items():
        actual = df[col]
        wrong = ~(((actual - expected).abs() <= tol) | (actual.isna() & expected.isna()))
        if wrong.any():
            problems.append(f"{col} wrong in {int(wrong.sum())}{examples(df.loc[wrong, 'Match_ID'], 1)}")
    report.add("Derived columns", problems, ok=f"all {len(sums)} derived columns recompute exactly")


def check_flags(df: pd.DataFrame, report: Report) -> None:
    problems = []
    for col in FLAG_COLUMNS:
        if not df[col].dropna().isin([0, 1]).all():
            problems.append(f"{col} has values other than 0/1")
    if ((df["Is_Derby_Core"] == 1) & (df["Is_Derby"] == 0)).any():
        problems.append("Is_Derby_Core = 1 but Is_Derby = 0")
    core_wrong = (df["Is_Derby_Core"] == 1) != df["derby_type"].isin(CORE_DERBY_TYPES)
    if core_wrong.any():
        problems.append(f"Is_Derby_Core disagrees with derby_type in {int(core_wrong.sum())}")
    top6 = (df["HomeTeam"].isin(BIG_SIX) & df["AwayTeam"].isin(BIG_SIX)).astype(float)
    if (df["Is_Top6"] != top6).any():
        problems.append(f"Is_Top6 wrong in {int((df['Is_Top6'] != top6).sum())} matches")
    for col, date in [("Rule_ManagerCards", "2019-08-01"), ("Rule_DissentCrackdown", "2023-08-01")]:
        expected = (df["MatchDate"] >= date).astype(float)
        if (df[col] != expected).any():
            problems.append(f"{col} does not switch on at {date}")
    report.add("Flags", problems,
               ok=f"Is_Derby {int(df['Is_Derby'].sum())}, Is_Derby_Core {int(df['Is_Derby_Core'].sum())}, "
                  f"Is_Top6 {int(df['Is_Top6'].sum())}, Is_Blowout {int(df['Is_Blowout'].sum())}")


def check_burn_in(df: pd.DataFrame, report: Report, burn_in: str) -> None:
    problems = []
    is_burn = df["Season"] == burn_in
    if (df["Is_Burn_In"] != is_burn.astype(float)).any():
        problems.append(f"Is_Burn_In should be 1 for {burn_in} only")
    filled_in_burn = df.loc[is_burn, XCARDS_COLUMNS[:1] + ["xCards", "Delta_Discipline"]].notna().any(axis=1)
    if filled_in_burn.any():
        problems.append(f"{int(filled_in_burn.sum())} {burn_in} matches have an xCards value "
                        "(no earlier season exists, so this would be leakage)")
    xc_cols = [c for c in XCARDS_COLUMNS if c not in ("Home_Prior_n", "Away_Prior_n")]
    blank_after = df.loc[~is_burn, xc_cols].isna().any(axis=1)
    if blank_after.any():
        problems.append(f"{int(blank_after.sum())} later matches missing xCards"
                        f"{examples(df.loc[~is_burn].loc[blank_after, 'Match_ID'])}")
    report.add("Burn-in", problems,
               ok=f"xCards blank for {int(is_burn.sum())} {burn_in} matches, "
                  f"filled for the other {int((~is_burn).sum()):,}")


def season_means(df: pd.DataFrame) -> pd.DataFrame:
    cols = list(DRIFT_METRICS) + ["Total_Reds"]
    return df.groupby("Season")[cols].agg(["mean", "std", "count"])


def check_drift(df: pd.DataFrame, report: Report) -> None:
    stats = season_means(df)
    problems, warnings, rows = [], [], []
    seasons = list(stats.index)
    for prev, season in zip(seasons, seasons[1:]):
        row = {"Season": season}
        for col, label in DRIFT_METRICS.items():
            m1, s1, n1 = stats.loc[prev, col]
            m2, s2, n2 = stats.loc[season, col]
            rel = (m2 - m1) / m1 if m1 else np.inf
            se = np.sqrt(s1 ** 2 / n1 + s2 ** 2 / n2)
            z = (m2 - m1) / se if se else np.inf
            row[label] = f"{m2:.2f} ({rel:+.0%})"
            if abs(rel) > DRIFT_RELATIVE and abs(z) > DRIFT_Z:
                text = f"{season} {label} {rel:+.0%} vs {prev} (z = {z:.1f})"
                if season in KNOWN_SHIFTS:
                    warnings.append(f"{text}, known: {KNOWN_SHIFTS[season]}")
                else:
                    problems.append(text)
        rows.append(row)
    reds = stats[("Total_Reds", "mean")]
    if (reds > MAX_MEAN_REDS).any():
        problems.append(f"red cards per match above {MAX_MEAN_REDS} in {list(reds[reds > MAX_MEAN_REDS].index)}")
    first = {"Season": seasons[0], **{lbl: f"{stats.loc[seasons[0], (c, 'mean')]:.2f}"
                                      for c, lbl in DRIFT_METRICS.items()}}
    table = pd.DataFrame([first] + rows).set_index("Season")
    table["reds"] = reds.round(2)
    report.tables["Season means per match (change vs previous season)"] = table.to_string()
    report.add("Season drift", problems, warnings,
               ok=f"no season moves more than {DRIFT_RELATIVE:.0%} from the one before")


def check_calibration(df: pd.DataFrame, report: Report) -> None:
    scored = df[df["xCards"].notna()]
    problems, warnings = [], []
    if scored.empty:
        report.add("xCards calibration", ["no matches with xCards"])
        return
    by_season = scored.groupby("Season").agg(matches=("Match_ID", "size"),
                                             cards=("Total_Cards", "mean"),
                                             xCards=("xCards", "mean"),
                                             delta=("Delta_Discipline", "mean"))
    for season, delta in by_season["delta"].items():
        limit = KNOWN_LAG.get(season, CAL_TOLERANCE)
        if abs(delta) > limit:
            problems.append(f"{season} mean Delta {delta:+.2f} (limit {limit})")
        elif abs(delta) > CAL_TOLERANCE:
            warnings.append(f"{season} mean Delta {delta:+.2f}, known baseline lag")
    overall = scored["Delta_Discipline"].mean()
    if abs(overall) > CAL_TOLERANCE:
        problems.append(f"overall mean Delta {overall:+.2f}")
    corr = scored["xCards"].corr(scored["Total_Cards"])
    if not corr > 0:
        problems.append(f"xCards does not rise with actual cards (correlation {corr:.2f})")
    quintile = pd.qcut(scored["xCards"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5])
    by_q = scored.groupby(quintile, observed=True).agg(xCards=("xCards", "mean"),
                                                       cards=("Total_Cards", "mean"))
    if not by_q["cards"].iloc[-1] > by_q["cards"].iloc[0]:
        problems.append("matches with the highest xCards do not get more cards than the lowest")
    report.tables["xCards calibration by season"] = by_season.round(2).to_string()
    report.tables["xCards calibration by fifth of xCards (lowest to highest)"] = by_q.round(2).to_string()
    report.add("xCards calibration", problems, warnings,
               ok=f"overall mean Delta {overall:+.2f}; correlation with actual cards {corr:.2f}")


def check_referees(df: pd.DataFrame, report: Report) -> None:
    counts = df["Referee"].value_counts()
    enough = counts[counts >= MIN_REF_MATCHES]
    share = enough.sum() / counts.sum() if counts.sum() else 0
    problems = [] if len(enough) else [f"no referee has {MIN_REF_MATCHES}+ matches"]
    report.add("Referee sample", problems,
               ok=f"{len(enough)} of {len(counts)} referees have {MIN_REF_MATCHES}+ matches, "
                  f"covering {share:.0%} of matches")


# ---------------------------------------------------------------------------
# Running everything
# ---------------------------------------------------------------------------

def run_checks(raw: pd.DataFrame, seasons: list[str] | None = None,
               teams_per_season: int = 20) -> Report:
    seasons = seasons or expected_seasons()
    report = Report(rows=len(raw), columns=raw.shape[1])
    if not check_columns(raw, report):
        return report  # nothing else can run safely without the columns
    df, bad_numbers = prepare(raw)
    per_season = teams_per_season * (teams_per_season - 1)
    check_row_counts(df, report, seasons, per_season)
    check_unique(df, report)
    check_teams(df, report, teams_per_season)
    check_missing(df, report)
    check_dates(df, report)
    check_ranges(df, bad_numbers, report)
    check_derived(df, report)
    check_flags(df, report)
    check_burn_in(df, report, seasons[0])
    check_drift(df, report)
    check_calibration(df, report)
    check_referees(df, report)
    return report


def format_report(report: Report, source: str) -> str:
    lines = ["=" * 78, "QA AGENT: data quality gate before Tableau", "=" * 78,
             f"File: {source}  ({report.rows:,} rows, {report.columns} columns)", ""]
    for i, c in enumerate(report.checks, 1):
        lines.append(f"{i:>2}. [{c.status}] {c.name:<19} {c.detail}")
    for title, table in report.tables.items():
        lines += ["", "-" * 78, title, table]
    counts = {s: sum(c.status == s for c in report.checks) for s in STATUS_ORDER}
    lines += ["", "=" * 78,
              f"RESULT: {report.worst}  (PASS {counts['PASS']}, WARN {counts['WARN']}, FAIL {counts['FAIL']})",
              "=" * 78]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Post-ETL QA checks on matches_xcards.csv")
    parser.add_argument("--input", type=Path, default=INPUT_FILE, help="CSV to check")
    parser.add_argument("--save", action="store_true", help=f"also save the report to {REPORT_FILE.name}")
    parser.add_argument("--first-season", type=int, default=2014, help="first (burn-in) season, e.g. 2014")
    parser.add_argument("--last-season", type=int, default=2025, help="last season, e.g. 2025 for 2025/26")
    parser.add_argument("--teams", type=int, default=20, help="teams per season")
    args = parser.parse_args(argv)

    if not args.input.exists():
        print(f"No file at {args.input}. Copy the Alteryx output (02_xcards) there first.")
        return 1
    report = run_checks(load(args.input), expected_seasons(args.first_season, args.last_season), args.teams)
    try:
        source = str(args.input.resolve().relative_to(REPO_ROOT))
    except ValueError:
        source = str(args.input)
    text = format_report(report, source)
    print(text)
    if args.save:
        REPORT_FILE.write_text(text + "\n", encoding="utf-8")
        print(f"Saved to {REPORT_FILE.relative_to(REPO_ROOT)}")
    return 1 if report.worst == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
