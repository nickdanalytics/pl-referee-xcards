"""Tests for src/analysis/bias_analysis.py on made-up leagues (no real data needed).

The idea: simulate a league where we KNOW the truth, then check the analysis finds
what we planted (a harsh referee, a referee who targets one club, a home effect)
and does NOT find things in a league where referees are all identical.
"""

import numpy as np
import pandas as pd
import pytest

from analysis.bias_analysis import bh_qvalues, eb_shrink, run
from build_xcards import build as build_xcards

TEAMS = ["Arsenal", "Chelsea", "Liverpool", "Everton", "Burnley",
         "Fulham", "Leeds", "Wolves", "Brighton", "Watford"]
REFS = [f"Ref {i}" for i in range(1, 7)]
AGGRESSION = {team: 0.9 + 0.08 * i for i, team in enumerate(TEAMS)}
BIG_SIX = {"Arsenal", "Chelsea", "Liverpool", "Man City", "Man United", "Tottenham"}


def make_league(seed=1, seasons=range(2014, 2020), harsh_ref=None, harsh_factor=1.0,
                pair=None, pair_factor=1.0, home_factor=0.85):
    """A double round-robin league shaped like the Alteryx output, with planted effects."""
    rng = np.random.default_rng(seed)
    rows = []
    for year in seasons:
        fixtures = [(h, a) for h in TEAMS for a in TEAMS if h != a]
        rng.shuffle(fixtures)
        dates = pd.date_range(f"{year}-08-15", f"{year + 1}-05-20", periods=len(fixtures)).normalize()
        for (home, away), date in zip(fixtures, dates):
            ref = REFS[rng.integers(len(REFS))]
            ref_f = harsh_factor if ref == harsh_ref else 1.0
            pf_h = pair_factor if pair == (ref, home) else 1.0
            pf_a = pair_factor if pair == (ref, away) else 1.0
            fthg, ftag = rng.poisson(1.5), rng.poisson(1.2)
            odds_h = rng.uniform(1.5, 4.5)
            odds_d = 3.6
            odds_a = 1 / (1.05 - 1 / odds_h - 1 / odds_d)
            rows.append({
                "Season": f"{year}/{str(year + 1)[2:]}", "Season_Num": year,
                "MatchDate": date, "HomeTeam": home, "AwayTeam": away, "Referee": ref,
                "FTHG": fthg, "FTAG": ftag,
                "HTHG": rng.binomial(fthg, 0.45), "HTAG": rng.binomial(ftag, 0.45),
                "HF": rng.poisson(10), "AF": rng.poisson(11),
                "HY": rng.poisson(1.8 * AGGRESSION[home] * home_factor * ref_f * pf_h),
                "AY": rng.poisson(1.8 * AGGRESSION[away] * ref_f * pf_a),
                "HR": rng.binomial(1, 0.04), "AR": rng.binomial(1, 0.05),
                "MktAvgH": odds_h, "MktAvgD": odds_d, "MktAvgA": odds_a,
                "Match_ID": f"{year}/{str(year + 1)[2:]}_{home}_{away}",
            })
    df = pd.DataFrame(rows)
    df["derby_type"] = np.where(
        df[["HomeTeam", "AwayTeam"]].apply(sorted, axis=1).str.join("|") == "Everton|Liverpool",
        "local", None)
    df["Is_Derby"] = df["derby_type"].notna().astype(int)
    df["Is_Derby_Core"] = df["Is_Derby"]
    df["Is_Top6"] = (df["HomeTeam"].isin(BIG_SIX) & df["AwayTeam"].isin(BIG_SIX)).astype(int)
    df["VAR_Period"] = np.where(df["MatchDate"] >= "2019-08-01", "VAR with crowds", "Pre-VAR")
    df["Total_Yellows"] = df["HY"] + df["AY"]
    df["Total_Reds"] = df["HR"] + df["AR"]
    df["Total_Cards"] = df["Total_Yellows"] + df["Total_Reds"]
    df["Total_Fouls"] = df["HF"] + df["AF"]
    df["Goal_Margin"] = (df["FTHG"] - df["FTAG"]).abs()
    df["Is_Blowout"] = (df["Goal_Margin"] > 3).astype(int)
    df["HT_Margin"] = (df["HTHG"] - df["HTAG"]).abs()
    out = build_xcards(df)
    return out.drop(columns="Season_Num")


def test_bh_matches_hand_calculation():
    # p sorted: 0.01, 0.02, 0.03, 0.5 -> p * n / rank = 0.04, 0.04, 0.04, 0.5
    q = bh_qvalues(np.array([0.03, 0.5, 0.01, 0.02]))
    assert np.allclose(q, [0.04, 0.5, 0.04, 0.04])


def test_shrinkage_pulls_noisy_estimates_harder():
    ratio = np.array([1.3, 1.3, 0.8, 1.0, 1.1, 0.9])
    s2 = np.array([0.001, 0.05, 0.01, 0.01, 0.01, 0.01])
    shrunk, _, tau2 = eb_shrink(ratio, s2)
    assert tau2 > 0
    # same raw ratio, but the noisier one is pulled further towards the centre
    assert abs(shrunk[0] - 1.3) < abs(shrunk[1] - 1.3)


@pytest.fixture(scope="module")
def planted():
    league = make_league(seed=3, harsh_ref="Ref 1", harsh_factor=1.5,
                         pair=("Ref 2", "Chelsea"), pair_factor=2.5)
    return run(league, n_placebo=20)


def test_finds_the_harsh_referee(planted):
    refs = planted.referees
    assert refs.index[0] == "Ref 1"                 # strictest after shrinkage
    assert refs.loc["Ref 1", "q_value"] < 0.05
    assert refs.loc["Ref 1", "Shrunk_Ratio"] > 1.2


def test_finds_the_targeted_club(planted):
    pairs = planted.pairs
    top = pairs.iloc[0]
    assert (top["Referee"], top["Team"]) == ("Ref 2", "Chelsea")
    assert top["q_value"] < 0.05


def test_harsh_referee_is_not_mistaken_for_club_bias(planted):
    # Ref 1 is harsh on EVERYONE: the leave-the-club-out yardstick should absorb that
    ref1 = planted.pairs[planted.pairs["Referee"] == "Ref 1"]
    assert (ref1["q_value"] >= 0.05).all()


def test_home_effect_recovered(planted):
    c = planted.coefficients
    irr = c[(c["model"] == "A1 side cards") & (c["term"] == "Is_Home")]["IRR"].iloc[0]
    assert 0.75 < irr < 0.95   # planted 0.85 on yellows


def test_real_beats_placebo(planted):
    assert len(planted.referees[planted.referees["q_value"] < 0.05]) > planted.placebo["refs_flagged"].mean()


def test_no_false_alarms_when_referees_are_identical():
    r = run(make_league(seed=11), n_placebo=0)
    assert (r.referees["q_value"] >= 0.05).all()
    assert (r.pairs["q_value"] >= 0.05).all()
    assert np.sqrt(r.notes["tau2"]) < 0.06


def test_burn_in_excluded_and_sample_rules_applied(planted):
    assert planted.notes["analysed"] == planted.notes["after_burn_in"] < planted.notes["matches_in_file"]
    assert (planted.referees["Matches"] >= 30).all()
    assert (planted.pairs["Matches"] >= 8).all()
