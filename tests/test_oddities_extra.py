"""Tests for src/analysis/oddities_extra.py on a made-up league with made-up ESPN files."""

import numpy as np
import pandas as pd
import pytest

from analysis.oddities_extra import points, ranked_by_rarity, run
from analysis.oddities_pens import TEAM_MAP
from test_bias_analysis import make_league
from test_oddities_pens import fake_espn

SIMS = 300


def league(plant: bool):
    fd = make_league(seed=21, seasons=range(2014, 2020)).sort_values("MatchDate").reset_index(drop=True)
    if plant:
        # Everton always come back: whenever behind at half time, they win 3-(HT score)
        h = (fd["HomeTeam"] == "Everton") & (fd["HTHG"] < fd["HTAG"])
        a = (fd["AwayTeam"] == "Everton") & (fd["HTAG"] < fd["HTHG"])
        fd.loc[h, "FTHG"] = fd.loc[h, "FTAG"] + 1
        fd.loc[a, "FTAG"] = fd.loc[a, "FTHG"] + 1
        fd.loc[fd["Referee"] == "Ref 4", ["HY", "AY", "HR", "AR"]] = 0     # Ref 4 never books anyone
        fd["Total_Cards"] = fd["HY"] + fd["AY"] + fd["HR"] + fd["AR"]
    m, ev = fake_espn(fd, plant=False)
    for col in ("home_team", "away_team"):
        m[col] = m[col].replace(TEAM_MAP)
    ev["team"] = ev["team"].replace(TEAM_MAP)
    return fd, m, ev


@pytest.fixture(scope="module")
def planted():
    return run(*league(True), n_sims=SIMS)[0]


def test_points():
    assert list(points(np.array([2, 1, 0]), np.array([1, 1, 3]))) == [3, 1, 0]


def test_finds_comeback_club(planted):
    top = planted["extra_comebacks"].iloc[-1]
    assert top["Team"] == "Everton" and top["Survives"]


def test_finds_card_free_referee(planted):
    top = planted["extra_card_free_referees"].iloc[-1]
    assert top["Referee"] == "Ref 4" and top["Survives"]


def test_all_tables_present(planted):
    for key in ("extra_favourite_fixtures", "extra_upset_referees",
                "extra_biggest_upsets", "extra_collapses", "extra_stoppage_points", "extra_pen_conversion"):
        assert key in planted and len(planted[key]) > 0


def test_null_league_quiet():
    # make_league's scores ignore its odds, so for a fair null draw each result from the odds
    fd, m, ev = league(False)
    rng = np.random.default_rng(5)
    inv = 1 / fd[["MktAvgH", "MktAvgD", "MktAvgA"]].to_numpy()
    p = inv / inv.sum(axis=1, keepdims=True)
    res_ = (rng.random(len(fd))[:, None] > p.cumsum(axis=1)[:, :2]).sum(axis=1)
    fd["FTHG"], fd["FTAG"] = (res_ == 0).astype(int), (res_ == 2).astype(int)
    fd["HTHG"], fd["HTAG"] = 0, 0
    m["home_goals"], m["away_goals"] = fd["FTHG"].to_numpy(), fd["FTAG"].to_numpy()
    res, _ = run(fd, m, ev, n_sims=SIMS)
    assert sum(int(t["Survives"].sum()) for t in res.values() if "Survives" in t) <= 2


def test_ranking_reads_saved_tables(tmp_path, planted):
    planted["extra_comebacks"].to_csv(tmp_path / "extra_comebacks.csv", index=False)
    ranked = ranked_by_rarity(tmp_path)
    assert ranked.iloc[0]["Who"] == "Everton"
    assert ranked["Chance_this_one"].is_monotonic_increasing
