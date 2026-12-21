"""Tests for src/analysis/won_by_club.py on made-up leagues (no real data needed)."""

import numpy as np
import pytest

from analysis.won_by_club import run
from test_bias_analysis import make_league
from analysis.oddities_pens import TEAM_MAP
from test_oddities_pens import fake_espn

SIMS = 300


def espn(df, seed, plant=True):
    m, ev = fake_espn(df, seed=seed, plant=plant)
    for col in ("home_team", "away_team"):
        m[col] = m[col].replace(TEAM_MAP)
    ev["team"] = ev["team"].replace(TEAM_MAP)
    return m, ev


def plant(df):
    """Liverpool's opponents get penalised 30 % less often: Liverpool 'win' fewer fouls."""
    df = df.copy()
    rng = np.random.default_rng(11)
    h = df["AwayTeam"] == "Liverpool"            # home side fouling Liverpool
    a = df["HomeTeam"] == "Liverpool"            # away side fouling Liverpool
    df.loc[h, "HF"] = rng.binomial(df.loc[h, "HF"].astype(int), 0.7)
    df.loc[a, "AF"] = rng.binomial(df.loc[a, "AF"].astype(int), 0.7)
    return df


@pytest.fixture(scope="module")
def planted():
    df = plant(make_league(seed=5, seasons=range(2014, 2022)))
    df = df.sort_values("MatchDate").reset_index(drop=True)
    return run(df, espn(df, 2), n_sims=SIMS)


@pytest.fixture(scope="module")
def null():
    df = make_league(seed=6, seasons=range(2014, 2022)).sort_values("MatchDate").reset_index(drop=True)
    return run(df, espn(df, 3, plant=False), n_sims=SIMS)


def test_finds_club_denied_fouls(planted):
    res, _ = planted
    top = res["fouls_won_clubs"].iloc[0]
    assert top["Team"] == "Liverpool" and top["Survives"]
    assert -40 < top["Pct_vs_Expected"] < -20


def test_null_league_has_no_fouls_survivor(null):
    res, _ = null
    assert res["fouls_won_clubs"]["Survives"].sum() == 0


def test_penalties_planted_wolves_low(planted):
    res, notes = planted
    p = res["pens_won_clubs"]
    assert notes["pens_total"] > 0
    assert p.loc[p["Team"] == "Wolves", "Pct_vs_Expected"].iloc[0] < -20


def test_expected_totals_match_observed(null):
    res, _ = null
    f = res["fouls_won_clubs"]
    assert abs(f["Observed"].sum() / f["Expected"].sum() - 1) < 0.01
