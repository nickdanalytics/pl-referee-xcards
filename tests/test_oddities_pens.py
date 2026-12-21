"""Tests for src/analysis/oddities_pens.py on a made-up league with made-up ESPN files."""

import numpy as np
import pandas as pd
import pytest

from analysis.oddities_pens import TEAM_MAP, run
from test_bias_analysis import make_league

SIMS = 300
TO_ESPN = {"Liverpool": "Liverpool", "Wolves": "Wolverhampton Wanderers"}


def fake_espn(fd: pd.DataFrame, seed: int = 1, plant: bool = True):
    """ESPN-style matches and events: penalties and goals with minutes."""
    rng = np.random.default_rng(seed)
    name = lambda t: TO_ESPN.get(t, t)                       # noqa: E731
    matches = pd.DataFrame({
        "season": fd["Season"], "game_id": np.arange(len(fd)) + 1000,
        "date": fd["MatchDate"] + pd.Timedelta(hours=15),
        "home_team": fd["HomeTeam"].map(name), "away_team": fd["AwayTeam"].map(name),
        "home_goals": fd["FTHG"], "away_goals": fd["FTAG"], "is_result": True})
    events = []
    for i, row in fd.iterrows():
        gid = 1000 + i
        for side, team, goals in (("H", row["HomeTeam"], row["FTHG"]), ("A", row["AwayTeam"], row["FTAG"])):
            pen_rate = 0.16 if side == "H" else 0.12
            n_pens = rng.poisson(pen_rate)
            if plant and team == "Wolves" and side == "A":
                n_pens = 0                                        # Wolves never get an away pen
            if plant and row["Referee"] == "Ref 2" and side == "H":
                n_pens = rng.poisson(0.8)                         # Ref 2 loves a home penalty
            for _ in range(n_pens):
                events.append((gid, name(team), int(rng.integers(1, 90)), "Penalty", "Goal"))
            late_p = 0.6 if (plant and team == "Liverpool") else 0.06
            for _ in range(int(goals)):
                minute = int(rng.integers(91, 98)) if rng.random() < late_p else int(rng.integers(1, 90))
                events.append((gid, name(team), minute, "Open Play", "Goal"))
    ev = pd.DataFrame(events, columns=["game_id", "team", "minute", "situation", "result"])
    ev = ev.merge(matches[["game_id", "date", "season"]], on="game_id")
    ev["player"] = "Someone"
    return matches, ev


@pytest.fixture(scope="module")
def planted():
    fd = make_league(seed=11, seasons=range(2014, 2022)).sort_values("MatchDate").reset_index(drop=True)
    m, ev = fake_espn(fd)
    for col in ("home_team", "away_team"):
        m[col] = m[col].replace(TEAM_MAP)
    ev["team"] = ev["team"].replace(TEAM_MAP)
    return run(fd, m, ev, n_sims=SIMS)


def test_all_matches_join(planted):
    _, notes = planted
    assert notes["matched"] == notes["fd_matches"]
    assert notes["source_teams_not_in_fd"] == []


def test_finds_away_penalty_drought(planted):
    res, _ = planted
    top = res["pens_droughts"].iloc[0]
    assert top["Unit"] == "Wolves, won away" and top["Events_In_Data"] == 0 and top["Survives"]


def test_finds_home_penalty_referee(planted):
    res, _ = planted
    top = res["pens_referee_home_share"].iloc[-1]
    assert top["Referee"] == "Ref 2" and top["Survives"]


def test_finds_late_goal_club(planted):
    res, _ = planted
    top = res["late_goals_scored"].iloc[-1]
    assert top["Team"] == "Liverpool" and top["Survives"]


def test_null_league_quiet():
    fd = make_league(seed=12, seasons=range(2014, 2022)).sort_values("MatchDate").reset_index(drop=True)
    m, ev = fake_espn(fd, seed=2, plant=False)
    for col in ("home_team", "away_team"):
        m[col] = m[col].replace(TEAM_MAP)
    ev["team"] = ev["team"].replace(TEAM_MAP)
    res, _ = run(fd, m, ev, n_sims=SIMS)
    assert sum(int(t["Survives"].sum()) for t in res.values()) <= 2


def test_duplicate_espn_fixture_is_counted_once():
    fd = make_league(seed=13, seasons=range(2014, 2017)).sort_values("MatchDate").reset_index(drop=True)
    m, ev = fake_espn(fd, plant=False)
    for col in ("home_team", "away_team"):
        m[col] = m[col].replace(TEAM_MAP)
    ev["team"] = ev["team"].replace(TEAM_MAP)
    dup = m.iloc[:5].copy()                       # e.g. abandoned games listed again
    dup["game_id"] += 100000
    dup["home_goals"] += 7
    dup["date"] -= pd.Timedelta(days=3)
    res, notes = run(fd, pd.concat([m, dup]), ev, n_sims=50)
    assert notes["matched"] == notes["fd_matches"] == len(fd)
    assert notes["score_mismatches"] == 0
    # each match gives 2 sides x (won, conceded) = 4 rows in the drought family
    assert res["pens_droughts"]["Games"].sum() == 4 * len(fd)
