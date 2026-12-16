"""Tests for src/build_features.py on small made-up data (no download needed)."""

import pandas as pd

from build_features import (
    add_discipline_features,
    add_fixture_flags,
    clean_referees,
    compare,
    pair_key,
    to_numeric,
    var_period,
)


def test_var_period_boundaries():
    dates = pd.to_datetime(pd.Series([
        "2019-07-31", "2019-08-01", "2020-03-09", "2020-06-17",
        "2021-05-23", "2021-08-13", "2020-04-15",
    ]))
    assert list(var_period(dates)) == [
        "Pre-VAR", "VAR with crowds", "VAR with crowds", "VAR without crowds",
        "VAR without crowds", "VAR with crowds", "CHECK",  # no PL games in April 2020
    ]


def test_pair_key_same_for_both_orderings():
    home = pd.Series(["Tottenham", "Arsenal", "Man United"])
    away = pd.Series(["Arsenal", "Tottenham", "Man City"])
    assert list(pair_key(home, away)) == ["Arsenal|Tottenham", "Arsenal|Tottenham", "Man City|Man United"]


def test_referee_map_is_exact_and_case_sensitive():
    matches = pd.DataFrame({"Referee": ["l Mason", "L Mason ", "M Oliver", "O Oliver", "A Madley"]})
    name_map = pd.DataFrame({
        "raw_name": ["l Mason", "O Oliver"],
        "canonical_name": ["L Mason", "M Oliver"],
    })
    out = clean_referees(matches, name_map)
    assert list(out["Referee"]) == ["L Mason", "L Mason", "M Oliver", "M Oliver", "A Madley"]
    assert list(out["Referee_Raw"]) == list(matches["Referee"])  # audit trail kept


def test_derby_flags_and_no_extra_rows():
    matches = pd.DataFrame({
        "HomeTeam": ["Tottenham", "Fulham", "Luton", "Chelsea"],
        "AwayTeam": ["Arsenal", "Brentford", "West Ham", "Man City"],
    })
    derbies = pd.DataFrame({
        "team_a": ["Arsenal", "Brentford"],
        "team_b": ["Tottenham", "Fulham"],
        "derby_type": ["local", "other_london"],
    })
    out = add_fixture_flags(matches, derbies)
    assert len(out) == 4
    assert list(out["Is_Derby"]) == [1, 1, 0, 0]
    assert list(out["Is_Derby_Core"]) == [1, 0, 0, 0]
    assert list(out["Is_Top6"]) == [1, 0, 0, 1]


def _discipline_input(**overrides):
    row = {c: "0" for c in ["FTHG", "FTAG", "HTHG", "HTAG", "HS", "AS", "HST", "AST",
                            "HF", "AF", "HC", "AC", "HY", "AY", "HR", "AR"]}
    row.update({"BbAvH": "2.0", "BbAvD": "3.0", "BbAvA": "4.0", "AvgH": None, "AvgD": None, "AvgA": None,
                "Season": "2014/15", "HomeTeam": "A", "AwayTeam": "B"})
    row.update(overrides)
    return to_numeric(pd.DataFrame([row]))


def test_cards_per_foul_zero_fouls_is_missing_not_zero():
    out = add_discipline_features(_discipline_input(HY="2"))
    assert out.loc[0, "Total_Cards"] == 2
    assert pd.isna(out.loc[0, "Cards_per_Foul"])


def test_blowout_and_market_odds():
    out = add_discipline_features(_discipline_input(FTHG="0", FTAG="4", HF="10", AF="10", HY="1"))
    assert out.loc[0, "Goal_Margin"] == 4
    assert out.loc[0, "Is_Blowout"] == 1
    assert out.loc[0, "Cards_per_Foul"] == 0.05
    assert out.loc[0, "MktAvgH"] == 2.0  # falls back to the pre-2019/20 column name
    assert out.loc[0, "Match_ID"] == "2014/15_A_B"


def test_compare_spots_case_only_difference():
    base = add_discipline_features(_discipline_input(HF="10", AF="10"))
    base["Referee"] = "L Mason"
    other = base.copy()
    other["Referee"] = "l Mason"
    problems = compare(base, other.astype(str))
    assert any(p.startswith("Referee:") for p in problems)


def test_compare_ignores_outer_spaces_only_in_referee_raw():
    base = add_discipline_features(_discipline_input(HF="10", AF="10"))
    base["Referee_Raw"] = "J Gillett "
    base["Referee"] = "J Gillett"
    other = base.copy()
    other["Referee_Raw"] = "J Gillett"      # Alteryx drops the trailing space
    assert not any(p.startswith("Referee_Raw:") for p in compare(base, other.astype(str)))
    other["Referee"] = "J Gillett "
    assert any(p.startswith("Referee:") for p in compare(base, other.astype(str)))
