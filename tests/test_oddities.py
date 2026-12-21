"""Tests for src/analysis/oddities.py on made-up leagues (no real data needed).

We plant one oddity of each kind in a simulated league and check the scan finds
it and says it beats chance. In a league with nothing planted, the scan should
(almost) never claim a survivor.
"""

import numpy as np
import pandas as pd
import pytest

from analysis.oddities import longest_quiet_run, run, run_details, tail_chances
from test_bias_analysis import make_league

SIMS = 400


def plant(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    rng = np.random.default_rng(7)
    # 2. Watford lose every game Ref 2 takes
    lose_home = (df["Referee"] == "Ref 2") & (df["HomeTeam"] == "Watford")
    lose_away = (df["Referee"] == "Ref 2") & (df["AwayTeam"] == "Watford")
    df.loc[lose_home, ["FTHG", "FTAG"]] = [0, 2]
    df.loc[lose_away, ["FTHG", "FTAG"]] = [2, 0]
    # 3. Ref 3 never books Everton
    df.loc[(df["Referee"] == "Ref 3") & (df["HomeTeam"] == "Everton"), ["HY", "HR"]] = 0
    df.loc[(df["Referee"] == "Ref 3") & (df["AwayTeam"] == "Everton"), ["AY", "AR"]] = 0
    # 4. Ref 1 sends off only away players, and often
    r1 = df["Referee"] == "Ref 1"
    df.loc[r1, "HR"] = 0
    df.loc[r1, "AR"] = rng.binomial(1, 0.25, r1.sum())
    # 5. Fulham hardly get a yellow in 2016/17 despite fouling as usual
    f = df["Season"] == "2016/17"
    home_f, away_f = f & (df["HomeTeam"] == "Fulham"), f & (df["AwayTeam"] == "Fulham")
    df.loc[home_f, "HY"] = rng.poisson(0.3, home_f.sum())
    df.loc[away_f, "AY"] = rng.poisson(0.3, away_f.sum())
    # 1. Burnley never get a red (planted last so nothing above adds one back)
    df.loc[df["HomeTeam"] == "Burnley", "HR"] = 0
    df.loc[df["AwayTeam"] == "Burnley", "AR"] = 0
    df["Total_Reds"] = df["HR"] + df["AR"]
    return df


@pytest.fixture(scope="module")
def planted():
    df = plant(make_league(seed=3, seasons=range(2014, 2022)))
    return run(df.sort_values("MatchDate").reset_index(drop=True), n_sims=SIMS)


@pytest.fixture(scope="module")
def null():
    df = make_league(seed=4, seasons=range(2014, 2022))
    return run(df.sort_values("MatchDate").reset_index(drop=True), n_sims=SIMS)


def test_longest_quiet_run():
    ev = np.array([[0, 0, 1, 0, 0, 0, 1], [1, 1, 1, 1, 1, 1, 1]], dtype=bool)
    assert list(longest_quiet_run(ev)) == [3, 0]
    d = run_details(ev[0], pd.Series(pd.date_range("2020-01-01", periods=7)))
    assert d["Longest_Run"] == 3 and d["Run_From"] == "2020-01-04" and not d["Still_Going"]


def test_tail_chances_anyone_never_smaller_than_this_one():
    rng = np.random.default_rng(0)
    sim = rng.normal(size=(1000, 20))
    obs = np.array([3.5] + [0.5] * 19)
    this_one, anyone = tail_chances(obs, sim)
    assert (anyone >= this_one).all()
    assert this_one[0] < 0.01 and anyone[0] < 0.05


def test_finds_red_drought(planted):
    top = planted["red_droughts_clubs"].iloc[0]
    assert top["Team"] == "Burnley" and top["Still_Going"] and top["Survives"]


def test_finds_bogey_referee(planted):
    worst = planted["bogey_referees"].iloc[0]
    assert (worst["Team"], worst["Referee"]) == ("Watford", "Ref 2") and worst["Survives"]
    assert worst["Points"] == 0


def test_finds_never_booked(planted):
    top = planted["booked_pairs"].iloc[-1]          # sorted: most card-free last
    assert (top["Team"], top["Referee"]) == ("Everton", "Ref 3") and top["Survives"]
    assert top["Booked_Games"] == 0


def test_finds_one_way_reds(planted):
    top = planted["one_way_reds"].iloc[0]
    assert top["Referee"] == "Ref 1" and top["Home_Reds"] == 0 and top["Survives"]


def test_finds_foul_heavy_season(planted):
    top = planted["fouls_per_yellow"].iloc[0]
    assert (top["Team"], top["Season"]) == ("Fulham", "2016/17") and top["Survives"]


def test_null_league_has_almost_no_survivors(null):
    # Six families at 5 % each: about 0.3 false alarms expected, so allow at most 2.
    # Fouls per yellow is left out: in this fake league clubs genuinely differ in
    # yellows (AGGRESSION) but not in fouls, so a "survivor" there is real, not false.
    survivors = sum(int(t["Survives"].sum()) for k, t in null.items() if k != "fouls_per_yellow")
    assert survivors <= 2
