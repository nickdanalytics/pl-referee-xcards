"""Tests for src/analysis/kmi_check.py on tiny made-up tables."""

import pandas as pd

from analysis.kmi_check import big_six, club_luck, home_away


def test_club_luck_pools_seasons_and_checks_look_elsewhere():
    clubs = pd.DataFrame({"season": ["a", "b", "a", "b"], "club": ["X", "X", "Y", "Y"],
                          "var_for": [3, 3, 0, 0], "var_against": [0, 0, 3, 3]})
    t, note = club_luck(clubs, n_sims=2000)
    x = t.set_index("club").loc["X"]
    assert (x["var_for"], x["net"]) == (6, 6)
    assert x["p_value"] < 0.05
    assert note["max_abs_net"] == 6 and note["chance_some_club_this_lopsided"] < 0.1


def test_big_six_and_home_away():
    clubs = pd.DataFrame({"club": ["Arsenal", "Fulham"], "var_for": [5, 0], "var_against": [1, 4]})
    assert big_six(clubs)["for"] == 5
    errs = pd.DataFrame({"home": ["A", "B", "C"], "away": ["D", "E", "F"], "benefited": ["A", "E", "C"]})
    assert home_away(errs)["home_benefited"] == 2
