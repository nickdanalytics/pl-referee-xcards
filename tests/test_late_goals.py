"""Tests for src/analysis/late_goals.py (no real data needed).

1. Score states: a hand-made match where the home side equalises in stoppage time.
2. Own goals: ESPN may list them under either club; the reading that rebuilds the
   final scores must be chosen.
3. A made-up league where the per-minute late-goal rate is planted 30 % higher from
   2023/24: the Poisson check must find a rate ratio near 1.3.
"""

import numpy as np
import pandas as pd

from analysis.late_goals import add_states, run


def one_match():
    df = pd.DataFrame({"game_id": [1], "HomeTeam": ["Spurs"], "AwayTeam": ["Arsenal"], "FTHG": [2], "FTAG": [2]})
    goals = pd.DataFrame({"game_id": [1, 1, 1, 1], "team": ["Arsenal", "Spurs", "Arsenal", "Spurs"],
                          "period": [1, 2, 2, 2], "minute": [10, 50, 80, 93],
                          "result": ["Goal", "Goal", "Goal", "Goal"]})
    return df, goals


def test_states_before_each_goal():
    df, goals = one_match()
    g, notes = add_states(goals, df)
    assert notes["scores_rebuilt"] == 1
    assert list(g["State"].astype(str)) == ["Level", "Behind by 1", "Level", "Behind by 1"]


def test_own_goal_reading_is_chosen_by_final_score():
    df = pd.DataFrame({"game_id": [1, 2], "HomeTeam": ["A", "C"], "AwayTeam": ["B", "D"],
                       "FTHG": [1, 0], "FTAG": [0, 1]})
    # Own goals listed under the club that CONCEDED them (benefiting the other side)
    goals = pd.DataFrame({"game_id": [1, 2], "team": ["B", "C"], "period": [2, 2], "minute": [70, 75],
                          "result": ["Own Goal", "Own Goal"]})
    g, notes = add_states(goals, df)
    assert notes["scores_rebuilt"] == 2
    assert notes["own_goal_rule"] == "team listed = conceding club"


def test_planted_rate_increase_is_found(tmp_path):
    rng = np.random.default_rng(3)
    seasons = [f"{y}/{(y + 1) % 100:02d}" for y in range(2014, 2026)]
    rows, ev, gid = [], [], 0
    for s in seasons:
        post = s >= "2023/24"
        for _ in range(380):
            gid += 1
            added = int(rng.integers(6, 10) if post else rng.integers(4, 7))
            late = rng.poisson(added * 0.027 * (1.3 if post else 1.0))
            minutes = [90 + int(rng.integers(1, added + 1)) for _ in range(late)]
            for m in minutes:
                ev.append({"game_id": gid, "team": "H" if rng.random() < 0.5 else "A", "period": 2,
                           "minute": m, "result": "Goal"})
            h = sum(e["team"] == "H" for e in ev if e["game_id"] == gid)
            rows.append({"game_id": gid, "Season": s, "HomeTeam": "H", "AwayTeam": "A", "Added_2H": added,
                         "Late_Goals": late, "FTHG": h, "FTAG": late - h})
    df = pd.DataFrame(rows)
    pd.DataFrame(ev, columns=["game_id", "team", "period", "minute", "result"]).to_csv(
        tmp_path / "espn_events.csv", index=False)
    res, notes = run(df, tmp_path)
    rr = res["poisson_check"].iloc[0]
    assert 1.15 < rr["Rate_Ratio_Post"] < 1.45
    assert notes["scores_rebuilt"] == len(df)
