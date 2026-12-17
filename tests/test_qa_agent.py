"""Tests for src/qa/qa_agent.py on small made-up data (no real data needed).

The idea: build a small, clean, realistic league (10 teams, 3 seasons) that should
pass every check, then break ONE thing at a time and make sure the right check
FAILs. A QA check that never fails is worse than no check at all.
"""

import io

import numpy as np
import pandas as pd
import pytest

from build_xcards import build as build_xcards
from qa.qa_agent import expected_seasons, load, main, run_checks

SEASONS = expected_seasons(2014, 2016)
TEAMS = {
    2014: ["Arsenal", "Chelsea", "Liverpool", "Everton", "Burnley",
           "Fulham", "Leeds", "Wolves", "Brighton", "Watford"],
    2015: ["Arsenal", "Chelsea", "Liverpool", "Everton", "Burnley",
           "Fulham", "Leeds", "Wolves", "Brighton", "Norwich"],   # Watford down, Norwich up
    2016: ["Arsenal", "Chelsea", "Liverpool", "Everton", "Burnley",
           "Fulham", "Leeds", "Wolves", "Brighton", "Watford"],   # Watford back after a season away
}
# Some teams pick up more cards than others, so xCards has a real signal to find
ALL_TEAMS = sorted({t for teams in TEAMS.values() for t in teams})
AGGRESSION = {team: 1.0 + 0.12 * i for i, team in enumerate(ALL_TEAMS)}
DERBIES = {"Everton|Liverpool": "local", "Arsenal|Chelsea": "other_london"}
BIG_SIX = {"Arsenal", "Chelsea", "Liverpool", "Man City", "Man United", "Tottenham"}


def make_league(seed: int = 1) -> pd.DataFrame:
    """A clean league table shaped like the Alteryx output, read back as text."""
    rng = np.random.default_rng(seed)
    rows = []
    for year, teams in TEAMS.items():
        fixtures = [(h, a) for h in teams for a in teams if h != a]
        rng.shuffle(fixtures)
        dates = pd.date_range(f"{year}-08-15", f"{year + 1}-05-20", periods=len(fixtures)).normalize()
        for (home, away), date in zip(fixtures, dates):
            fthg, ftag = rng.poisson(1.5), rng.poisson(1.2)
            odds_h = rng.uniform(1.5, 4.5)
            odds_d = 3.6
            odds_a = 1 / (1.05 - 1 / odds_h - 1 / odds_d)  # bookmaker margin of 5 %
            rows.append({
                "Season": f"{year}/{str(year + 1)[2:]}", "Season_Num": year,
                "MatchDate": date, "HomeTeam": home, "AwayTeam": away,
                "Referee": f"Ref {rng.integers(1, 5)}",
                "FTHG": fthg, "FTAG": ftag,
                "HTHG": rng.binomial(fthg, 0.45), "HTAG": rng.binomial(ftag, 0.45),
                "HF": rng.poisson(10), "AF": rng.poisson(11),
                "HY": rng.poisson(AGGRESSION[home]), "AY": rng.poisson(AGGRESSION[away] + 0.2),
                "HR": rng.binomial(1, 0.04), "AR": rng.binomial(1, 0.05),
                "MktAvgH": odds_h, "MktAvgD": odds_d, "MktAvgA": odds_a,
                "Match_ID": f"{year}/{str(year + 1)[2:]}_{home}_{away}",
            })
    df = pd.DataFrame(rows)
    df["PairKey"] = [("|".join(sorted([h, a]))) for h, a in zip(df["HomeTeam"], df["AwayTeam"])]
    df["derby_type"] = df["PairKey"].map(DERBIES)
    df["Is_Derby"] = df["derby_type"].notna().astype(int)
    df["Is_Derby_Core"] = df["derby_type"].isin(["local", "regional", "historic"]).astype(int)
    df["Is_Top6"] = (df["HomeTeam"].isin(BIG_SIX) & df["AwayTeam"].isin(BIG_SIX)).astype(int)
    df["VAR_Period"] = "Pre-VAR"
    df["Rule_ManagerCards"] = 0
    df["Rule_DissentCrackdown"] = 0
    df["Total_Yellows"] = df["HY"] + df["AY"]
    df["Total_Reds"] = df["HR"] + df["AR"]
    df["Total_Cards"] = df["Total_Yellows"] + df["Total_Reds"]
    df["Total_Fouls"] = df["HF"] + df["AF"]
    df["Cards_per_Foul"] = df["Total_Cards"] / df["Total_Fouls"]
    df["Goal_Margin"] = (df["FTHG"] - df["FTAG"]).abs()
    df["Is_Blowout"] = (df["Goal_Margin"] > 3).astype(int)
    df["HT_Margin"] = (df["HTHG"] - df["HTAG"]).abs()
    out = build_xcards(df)  # the real xCards code, so the columns are exactly as in production
    out["MatchDate"] = out["MatchDate"].dt.strftime("%Y-%m-%d")
    buffer = io.StringIO()
    out.drop(columns="Season_Num").to_csv(buffer, index=False)
    buffer.seek(0)
    return load(buffer)  # back as text, exactly like reading the real CSV


@pytest.fixture(scope="module")
def clean():
    return make_league()


def run(df):
    return run_checks(df, seasons=SEASONS, teams_per_season=10)


def statuses(report):
    return {c.name: c.status for c in report.checks}


def test_clean_league_passes_every_check(clean):
    report = run(clean)
    assert len(report.checks) == 13
    assert statuses(report) == {c.name: "PASS" for c in report.checks}, \
        [(c.name, c.detail) for c in report.checks if c.status != "PASS"]


def test_missing_column_stops_early(clean):
    report = run(clean.drop(columns="xCards"))
    assert statuses(report) == {"Columns": "FAIL"}


def test_dropped_match_fails_row_and_team_counts(clean):
    report = run(clean.drop(index=5))
    assert report.status_of("Row counts") == "FAIL"
    assert report.status_of("Teams") == "FAIL"


def test_duplicate_match_fails(clean):
    report = run(pd.concat([clean, clean.iloc[[0]]], ignore_index=True))
    assert report.status_of("Unique matches") == "FAIL"


def test_blank_referee_fails_missing_values(clean):
    df = clean.copy()
    df.loc[3, "Referee"] = np.nan
    assert run(df).status_of("Missing values") == "FAIL"


def test_a_few_blank_odds_only_warn(clean):
    df = clean.copy()
    df.loc[3, "MktAvgH"] = np.nan
    assert run(df).status_of("Missing values") == "WARN"


def test_date_outside_season_fails(clean):
    df = clean.copy()
    df.loc[0, "MatchDate"] = "2016-09-01"  # a 2014/15 match dated two seasons later
    assert run(df).status_of("Dates & periods") == "FAIL"


def test_wrong_var_period_fails(clean):
    df = clean.copy()
    df.loc[0, "VAR_Period"] = "VAR with crowds"
    assert run(df).status_of("Dates & periods") == "FAIL"


@pytest.mark.parametrize("col, value", [("HY", "25"), ("HR", "-1"), ("HF", "lots"), ("MktAvgA", "0.5")])
def test_impossible_values_fail(clean, col, value):
    df = clean.copy()
    df.loc[7, col] = value
    assert run(df).status_of("Value ranges") == "FAIL"


def test_totals_that_do_not_add_up_fail(clean):
    df = clean.copy()
    df.loc[10, "Total_Cards"] = str(int(df.loc[10, "Total_Cards"]) + 1)
    assert run(df).status_of("Derived columns") == "FAIL"


def test_flag_that_is_not_0_or_1_fails(clean):
    df = clean.copy()
    df.loc[10, "Is_Top6"] = "2"
    assert run(df).status_of("Flags") == "FAIL"


def test_xcards_in_burn_in_season_fails(clean):
    df = clean.copy()
    first = df.index[df["Season"] == SEASONS[0]][0]
    df.loc[first, "xCards"] = "3.5"
    assert run(df).status_of("Burn-in") == "FAIL"


def test_xcards_missing_after_burn_in_fails(clean):
    df = clean.copy()
    later = df.index[df["Season"] == SEASONS[2]][0]
    df.loc[later, "xCards"] = np.nan
    assert run(df).status_of("Burn-in") == "FAIL"


def scale_cards(df, season, factor):
    """Multiply every card in one season (and keep the totals consistent)."""
    df = df.copy()
    rows = df["Season"] == season
    for col in ["HY", "AY", "Total_Yellows", "Total_Cards"]:
        df.loc[rows, col] = (pd.to_numeric(df.loc[rows, col]) * factor).astype(int).astype(str)
    return df


def test_unexplained_jump_in_cards_fails_drift(clean):
    report = run(scale_cards(clean, SEASONS[2], 2))
    assert report.status_of("Season drift") == "FAIL"


def test_known_rule_change_only_warns(clean, monkeypatch):
    monkeypatch.setitem(__import__("qa.qa_agent").qa_agent.KNOWN_SHIFTS, SEASONS[2], "made-up rule change")
    report = run(scale_cards(clean, SEASONS[2], 2))
    assert report.status_of("Season drift") == "WARN"


def test_shifted_baseline_fails_calibration(clean):
    df = clean.copy()
    later = df["xCards"].notna()
    df.loc[later, "xCards"] = (pd.to_numeric(df.loc[later, "xCards"]) + 2).astype(str)
    df.loc[later, "Delta_Discipline"] = (pd.to_numeric(df.loc[later, "Delta_Discipline"]) - 2).astype(str)
    assert run(df).status_of("xCards calibration") == "FAIL"


def test_main_exit_codes(clean, tmp_path, capsys):
    good = tmp_path / "good.csv"
    clean.to_csv(good, index=False)
    bad = tmp_path / "bad.csv"
    pd.concat([clean, clean.iloc[[0]]]).to_csv(bad, index=False)
    toy = ["--first-season", "2014", "--last-season", "2016", "--teams", "10"]
    assert main(["--input", str(good), *toy]) == 0
    assert "RESULT: PASS" in capsys.readouterr().out
    assert main(["--input", str(bad), *toy]) == 1
    assert "RESULT: FAIL" in capsys.readouterr().out
    assert main(["--input", str(tmp_path / "missing.csv")]) == 1
