"""Tests for src/analysis/var_espn.py (no real data needed).

1. Reading ESPN key events: second yellows vs straight reds, stoppage minute.
2. A made-up league with planted effects: VAR doubles straight reds but not second
   yellows, adds 0.5 min of stoppage time, and the 2023/24 rules add 2.5 min. The ITS
   must find each one and keep them apart.
"""

import numpy as np
import pandas as pd
import pytest

from analysis.var_espn import match_extras, run
from test_var_its import make_league


def test_second_yellow_from_text_and_from_earlier_booking():
    ev = [
        {"type": "Yellow Card", "team": "Tottenham Hotspur", "text": "Kyle Walker (Tottenham Hotspur) is shown the yellow card."},
        {"type": "Red Card", "team": "Tottenham Hotspur", "text": "Kyle Walker (Tottenham Hotspur) is shown the red card."},
        {"type": "Red Card", "team": "West Ham United", "text": "Second yellow card to James Collins (West Ham United) for a bad foul."},
        {"type": "Red Card", "team": "West Ham United", "text": "Mark Noble (West Ham United) is shown the red card."},
        {"type": "End Regular Time", "period": 2, "clock": "90'+4'"},
        {"type": "End Regular Time", "period": 2, "clock": "90'+6'"},
    ]
    ex = match_extras(ev)
    assert ex["teams"]["Tottenham"] == {"Straight": 0, "Second": 1}     # TEAM_MAP applied
    assert ex["teams"]["West Ham"] == {"Straight": 1, "Second": 1}
    assert ex["added_2h"] == 6                                         # last whistle wins


def test_booking_for_a_teammate_does_not_count():
    ev = [
        {"type": "Yellow Card", "team": "Arsenal", "text": "Bukayo Saka (Arsenal) is shown the yellow card."},
        {"type": "Red Card", "team": "Arsenal", "text": "Declan Rice (Arsenal) is shown the red card."},
    ]
    ex = match_extras(ev)
    assert ex["teams"]["Arsenal"] == {"Straight": 1, "Second": 0}
    assert ex["added_2h"] is None


def planted_league(seed=3):
    """Stage 2's made-up league plus ESPN-style columns with known effects."""
    df = make_league(seed=seed)
    rng = np.random.default_rng(seed)
    d = pd.to_datetime(df["MatchDate"])
    var_on = (d >= "2019-08-01").to_numpy()
    rules = (d >= "2023-08-01").to_numpy()
    n = len(df)
    df["HPens"] = rng.poisson(0.14 * np.where(var_on, 1.3, 1.0))      # VAR: +30 % pens
    df["APens"] = rng.poisson(0.11 * np.where(var_on, 1.3, 1.0))
    df["HStraight"] = rng.poisson(0.08 * np.where(var_on, 2.0, 1.0), n)   # VAR doubles straight reds
    df["AStraight"] = rng.poisson(0.08 * np.where(var_on, 2.0, 1.0), n)
    df["HSecond"] = rng.poisson(0.03, n)                                  # second yellows untouched
    df["ASecond"] = rng.poisson(0.03, n)
    df["HLate"] = rng.poisson(0.1, n)
    df["ALate"] = rng.poisson(0.08, n)
    df["Added_2H"] = np.round(5 + 0.5 * var_on + 2.5 * rules + rng.normal(0, 1.5, n))
    df["Total_Pens"] = df["HPens"] + df["APens"]
    df["Straight_Reds"] = df["HStraight"] + df["AStraight"]
    df["Second_Yellows"] = df["HSecond"] + df["ASecond"]
    df["Late_Goals"] = df["HLate"] + df["ALate"]
    df["Total_Reds"] = df["Straight_Reds"] + df["Second_Yellows"]
    return df


@pytest.fixture(scope="module")
def planted():
    return run(planted_league(), {"matched": 4560, "fd_matches": 4560})


def eff(r, model, term):
    e = r.effects
    return e[(e["model"] == model) & (e["term"] == term)].iloc[0]


def test_var_hits_straight_reds_not_second_yellows(planted):
    s = eff(planted, "Straight reds", "VAR")
    assert 50 < s["estimate"] < 170 and s["q_value"] < 0.05           # planted +100 %
    y = eff(planted, "Second yellows", "VAR")
    # No planted effect on second yellows. With about 0.06 a match the step-vs-trend
    # estimate is noisy (on 40 simulated leagues about 1 in 10 gave p < 0.05), so the
    # test only asks that straight reds clearly outrun second yellows.
    assert s["estimate"] - y["estimate"] > 50


def test_stoppage_time_split_between_var_and_2023_rules(planted):
    v = eff(planted, "Stoppage time (2nd half)", "VAR")
    assert 0.2 < v["estimate"] < 0.8 and v["scale"] == "minutes"       # planted +0.5 min
    r = eff(planted, "Stoppage time (2nd half)", "Dissent_Rule")
    assert 2.1 < r["estimate"] < 2.9                                    # planted +2.5 min
    assert "full added time" in r["meaning"]


def test_penalty_jump_found(planted):
    p = eff(planted, "Penalties", "VAR")
    assert 10 < p["estimate"] < 55                                      # planted +30 %


def test_outputs(planted):
    assert planted.effects["q_value"].notna().sum() == 12
    assert planted.notes["red_mismatch_vs_football_data"] == 0
    assert (planted.placebo["p_value"] < 0.05).sum() <= 2                # of 12 placebo terms
    s = planted.summers
    assert len(s) == 6 * 11 and (s["boundary"] == "Normal summer").sum() == 6 * 7
    t = s[(s["model"] == "Stoppage time (2nd half)") & (s["boundary"] == "2023/24 rule changes")].iloc[0]
    assert t["rank"] == 1
    assert len(planted.seasons) == 13


def test_half_counts():
    ev = [
        {"type": "VAR - Goal Awarded", "period": 1},
        {"type": "Goal - Header", "period": 2},
        {"type": "Penalty - Scored", "period": 2},
        {"type": "VAR - Penalty Awarded", "period": 2},
        {"type": "Substitution", "period": 2},
        {"type": "Yellow Card", "period": 2, "team": "Arsenal", "text": "A B (Arsenal) is shown the yellow card."},
    ]
    ex = match_extras(ev)
    assert (ex["VAR_1H"], ex["VAR_2H"], ex["Goals_2H"], ex["Subs_2H"], ex["Cards_2H"]) == (1, 1, 2, 1, 1)


def test_review_time_finds_planted_minutes():
    """Each second-half review adds 1.5 min; first-half reviews add nothing."""
    df = planted_league(seed=4)
    rng = np.random.default_rng(4)
    n = len(df)
    df["VAR_1H"] = rng.poisson(0.3, n)
    df["VAR_2H"] = rng.poisson(0.3, n)
    df["Goals_2H"] = rng.poisson(1.5, n)
    df["Subs_2H"] = rng.poisson(5, n)
    df["Cards_2H"] = rng.poisson(2, n)
    df["Added_2H"] = (df["Added_2H"] + 1.5 * df["VAR_2H"] + 0.4 * df["Goals_2H"]).round()
    rv = run(df, {}, with_placebo=False).reviews.set_index("term")
    assert 1.2 < rv.loc["VAR_2H", "estimate"] < 1.8
    assert rv.loc["VAR_1H", "CI_low"] < 0 < rv.loc["VAR_1H", "CI_high"]
    assert rv.loc["VAR_2H", "n_obs"] == 760
