"""Tests for src/analysis/rf_cards.py and match_context.py on made-up leagues.

The idea: simulate leagues where we KNOW what drives cards, then check that
  * nothing from inside the match (or from later matches) leaks into the inputs,
  * the models find a planted tipping point and a planted home/away gap,
  * inputs that do nothing in the simulation come out as unimportant,
  * the probabilities, explanations and leakage demonstration behave as described.
"""

import numpy as np
import pandas as pd
import pytest

from analysis import rf_cards as rf
from analysis.match_context import add_match_context
from build_features import var_period
from build_xcards import build as build_xcards

TEAMS = ["Arsenal", "Chelsea", "Liverpool", "Everton", "Burnley",
         "Fulham", "Leeds", "Wolves", "Brighton", "Watford"]
REFS = [f"Ref {i}" for i in range(1, 7)]
AGGRESSION = {team: 0.85 + 0.06 * i for i, team in enumerate(TEAMS)}
BIG_SIX = {"Arsenal", "Chelsea", "Liverpool", "Man City", "Man United", "Tottenham"}


def make_league(seed=1, seasons=range(2014, 2026), tight_factor=1.0, home_factor=0.85,
                harsh_ref=None, harsh_factor=1.0):
    """Double round-robin leagues shaped like the Alteryx output.

    tight_factor: card multiplier when the betting odds say the match is close
                  (|P_home - P_away| < 0.10), a planted tipping point.
    home_factor:  home side's card rate relative to the away side's (with a crowd).
    Fouls rise with cards, so a model given fouls would "cheat".
    """
    rng = np.random.default_rng(seed)
    rows = []
    for year in seasons:
        fixtures = [(h, a) for h in TEAMS for a in TEAMS if h != a]
        rng.shuffle(fixtures)
        dates = pd.date_range(f"{year}-08-15", f"{year + 1}-05-20", periods=len(fixtures)).normalize()
        if year == 2020:   # a season without crowds
            dates = pd.date_range("2020-09-12", "2021-05-23", periods=len(fixtures)).normalize()
        for (home, away), date in zip(fixtures, dates):
            ref = REFS[rng.integers(len(REFS))]
            odds_h = rng.uniform(1.4, 5.0)
            odds_d = 3.6
            odds_a = 1 / (1.05 - 1 / odds_h - 1 / odds_d)
            inv = np.array([1 / odds_h, 1 / odds_d, 1 / odds_a])
            p = inv / inv.sum()
            tight = abs(p[0] - p[2]) < 0.10
            m = (tight_factor if tight else 1.0) * (harsh_factor if ref == harsh_ref else 1.0)
            crowd = not (pd.Timestamp("2020-06-01") <= date <= pd.Timestamp("2021-05-31"))
            hy = rng.poisson(1.9 * AGGRESSION[home] * m * (home_factor if crowd else 1.0))
            ay = rng.poisson(1.9 * AGGRESSION[away] * m)
            fthg, ftag = rng.poisson(1.5), rng.poisson(1.2)
            rows.append({
                "Season": f"{year}/{str(year + 1)[2:]}", "Season_Num": year,
                "MatchDate": date, "HomeTeam": home, "AwayTeam": away, "Referee": ref,
                "FTHG": fthg, "FTAG": ftag,
                "HTHG": rng.binomial(fthg, 0.45), "HTAG": rng.binomial(ftag, 0.45),
                "HF": 6 + 2 * hy + rng.poisson(3), "AF": 6 + 2 * ay + rng.poisson(3),
                "HY": hy, "AY": ay, "HR": rng.binomial(1, 0.04), "AR": rng.binomial(1, 0.05),
                "MktAvgH": odds_h, "MktAvgD": odds_d, "MktAvgA": odds_a,
                "Match_ID": f"{year}/{str(year + 1)[2:]}_{home}_{away}",
            })
    df = pd.DataFrame(rows)
    pair = df[["HomeTeam", "AwayTeam"]].apply(sorted, axis=1).str.join("|")
    df["derby_type"] = np.where(pair == "Everton|Liverpool", "local", None)
    df["Is_Derby"] = df["derby_type"].notna().astype(int)
    df["Is_Derby_Core"] = df["Is_Derby"]
    df["Is_Top6"] = (df["HomeTeam"].isin(BIG_SIX) & df["AwayTeam"].isin(BIG_SIX)).astype(int)
    df["VAR_Period"] = var_period(df["MatchDate"])
    df["Total_Yellows"] = df["HY"] + df["AY"]
    df["Total_Reds"] = df["HR"] + df["AR"]
    df["Total_Cards"] = df["Total_Yellows"] + df["Total_Reds"]
    df["Total_Fouls"] = df["HF"] + df["AF"]
    df["Goal_Margin"] = (df["FTHG"] - df["FTAG"]).abs()
    df["Is_Blowout"] = (df["Goal_Margin"] > 3).astype(int)
    df["HT_Margin"] = (df["HTHG"] - df["HTAG"]).abs()
    return build_xcards(df).drop(columns="Season_Num")


# ---------------------------------------------------------------------------
# Leakage: inputs use only earlier information
# ---------------------------------------------------------------------------

def test_no_banned_inputs():
    rf.check_no_leakage(rf.ALL_FEATURES)
    rf.check_no_leakage(rf.SIDE_FEATURES)
    with pytest.raises(ValueError, match="leakage"):
        rf.check_no_leakage(rf.ALL_FEATURES + ["Total_Fouls"])


def test_referee_strictness_uses_earlier_matches_only():
    df = pd.DataFrame({"Referee": ["A", "A", "B", "A"], "Total_Cards": [6, 2, 4, 9],
                       "xCards": [4.0, 4.0, 4.0, 4.0]})
    s = rf.referee_strictness(df, k=10)
    assert s["Ref_Strictness"].iloc[0] == 1.0 and s["Ref_Prior_n"].iloc[0] == 0   # first match: average
    assert s["Ref_Strictness"].iloc[2] == 1.0                                     # B's first match
    # A's second match knows only the first (6 cards vs 4 expected): (1 * 1.5 + 10) / 11
    assert s["Ref_Strictness"].iloc[1] == pytest.approx((1.5 + 10) / 11)
    # changing the LAST match's cards changes nothing before it (or itself)
    df2 = df.assign(Total_Cards=[6, 2, 4, 0])
    assert rf.referee_strictness(df2, k=10).equals(s)


def test_match_context_ignores_the_match_itself_and_later_results():
    league = make_league(seasons=range(2014, 2016))
    ctx = add_match_context(league)
    cols = [c for c in ctx.columns if c.endswith(("Rest_Days", "Form5", "Position", "Pts_From_Top",
                                                  "Pts_Above_Drop", "Games_Left"))]
    # rewrite the result and cards of the last 30 matches: earlier context must not move
    changed = league.copy()
    late = changed.sort_values("MatchDate").index[-30:]
    changed.loc[late, ["FTHG", "FTAG", "HY", "AY"]] = [9, 0, 8, 8]
    ctx2 = add_match_context(changed)
    cutoff = changed.loc[late, "MatchDate"].min()
    keep = pd.to_datetime(ctx["MatchDate"]) <= cutoff
    pd.testing.assert_frame_equal(ctx.loc[keep, cols], ctx2.loc[keep, cols])


def test_league_table_and_rest_days_by_hand():
    m = pd.DataFrame({
        "Match_ID": ["m1", "m2", "m3", "m4"], "Season": ["2015/16"] * 4,
        "MatchDate": ["2015-08-08", "2015-08-08", "2015-08-15", "2015-08-15"],
        "HomeTeam": ["A", "C", "B", "D"], "AwayTeam": ["B", "D", "C", "A"],
        "FTHG": [2, 1, 0, 1], "FTAG": [0, 1, 0, 3], "HY": [1, 2, 3, 0], "AY": [2, 0, 1, 1],
        "HR": [0, 0, 0, 0], "AR": [0, 0, 0, 0],
    })
    ctx = add_match_context(m).set_index("Match_ID")
    assert ctx.loc["m1", "Home_Position"] == 2.5                 # nobody has played yet
    assert ctx.loc["m4", "Away_Position"] == 1                   # A won 2-0 on day one
    assert ctx.loc["m4", "Home_Pts_From_Top"] == 2               # D drew (1 pt), A has 3
    assert ctx.loc["m3", "Home_Rest_Days"] == 7
    assert ctx.loc["m1", "Home_Rest_Days"] == 14                 # no earlier match: capped
    assert ctx.loc["m3", "Home_Form5"] == 2                      # B received 2 cards in m1


def test_walk_forward_folds_are_chronological():
    df, _ = rf.prepare(make_league())
    folds = rf.walk_forward_folds(df)
    assert [f.test_season for f in folds] == rf.TEST_SEASONS
    for f in folds:
        assert f.tune["Season"].nunique() == 1
        assert f.train["Season"].max() < f.tune["Season"].iloc[0] < f.test_season
        assert f.train["MatchDate"].max() < f.tune["MatchDate"].min()
    assert folds[0].train["Season"].min() == "2015/16"   # burn-in season never used


# ---------------------------------------------------------------------------
# Small building blocks
# ---------------------------------------------------------------------------

def test_prob_at_least_matches_poisson_without_extra_spread():
    from scipy import stats
    mu = np.array([3.0, 4.5])
    assert np.allclose(rf.prob_at_least(mu, 0.0, 5), stats.poisson.sf(4, mu))
    # extra spread makes card-fests more likely when the mean is below the threshold
    assert rf.prob_at_least(np.array([3.0]), 0.2, 5)[0] > stats.poisson.sf(4, 3.0)


def test_overdispersion_is_zero_for_poisson_data():
    rng = np.random.default_rng(0)
    mu = rng.uniform(3, 5, 20000)
    assert rf.overdispersion(rng.poisson(mu), mu) < 0.01


def test_bootstrap_interval_contains_the_difference():
    rng = np.random.default_rng(0)
    a, b = rng.normal(1.0, 1, 400), rng.normal(1.2, 1, 400)
    days = np.repeat(np.arange(40), 10)
    out = rf.bootstrap_difference(a, b, days, n_boot=500)
    assert out["low"] < out["diff"] < out["high"] < 0.1


# ---------------------------------------------------------------------------
# A league with a planted tipping point and home effect
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def planted():
    return rf.run(make_league(seed=5, tight_factor=1.6, home_factor=0.75), rf.QUICK)


def test_models_beat_the_baselines(planted):
    s = planted.scores.set_index("model")["poisson_deviance"]
    assert s[rf.HEADLINE] < s["xCards"]
    assert s[rf.GLM_MAIN] < s["Training average"]


def test_forest_finds_the_tipping_point(planted):
    curve = planted.pd_curves[(planted.pd_curves["feature"] == "Strength_Gap_Abs")
                              & (planted.pd_curves["model"] == rf.HEADLINE)]
    close = curve.loc[curve["value"] < 0.08, "avg_prediction"].mean()
    open_ = curve.loc[curve["value"] > 0.15, "avg_prediction"].mean()
    assert close > open_ * 1.15       # planted: 60 % more cards in close matches


def test_odds_matter_most_and_dead_inputs_do_not(planted):
    imp = planted.importance[planted.importance["model"] == rf.HEADLINE].set_index("group")
    assert imp["deviance_increase"].idxmax() == "Betting odds"
    # rest days and the derby flag do nothing in this simulation
    assert imp.loc["Rest days", "pct_of_deviance"] < 0.5


def test_shap_groups_add_up_to_the_prediction(planted):
    e = planted.explanations
    groups = [g for g in rf.ALL_GROUPS if g in e.columns]
    rebuilt = e["average_match"] + e[groups].sum(axis=1)
    assert np.allclose(rebuilt, e["predicted_cards"], atol=0.02)


def test_card_fest_probabilities_are_sensible(planted):
    p = planted.probs.set_index(["outcome", "model"])
    fest = p.loc[f"{rf.CARDFEST}+ cards"]
    assert fest.loc[rf.HEADLINE, "brier"] < fest.loc["Base rate", "brier"]
    cal = planted.calibration[planted.calibration["outcome"].str.contains(rf.HEADLINE, regex=False)]
    assert cal["matches"].sum() == planted.notes["n_test"]
    assert cal["happened"].iloc[-1] > cal["happened"].iloc[0]   # higher chance, more card-fests


def test_side_model_learns_the_home_gap_and_the_empty_stadiums(planted):
    sd = planted.sides
    gap = sd["gaps"].groupby("model")["away_vs_home_pct"].mean()
    # planted: away +33 %. The Poisson model recovers most of it; the forest finds the
    # direction but shares the credit with correlated inputs (home sides are favourites)
    assert gap["Poisson (side)"] > 20
    assert gap["Random Forest (side)"] > 4
    assert sd["crowd"]["crowd flag switched on"] > sd["crowd"]["as played"]


def test_leakage_demo_shows_the_cheat(planted):
    # fouls rise with cards in this simulation, so knowing them "helps"
    assert planted.leakage_demo["MAE"] < planted.leakage_demo["honest_MAE"] - 0.1


def test_report_and_save(planted, tmp_path):
    text = rf.format_report(planted)
    assert "LUCK CEILING" in text and "WHY LEAKAGE MATTERS" in text
    rf.save(planted, tmp_path)
    expl = pd.read_csv(tmp_path / "match_explanations_2025_26.csv")
    assert "actual_cards" not in expl.columns and len(expl) == 90
    assert (tmp_path / "model_scores.csv").exists()


# ---------------------------------------------------------------------------
# A league where only the teams matter
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def null_league():
    return rf.run(make_league(seed=8, tight_factor=1.0, home_factor=1.0), rf.QUICK)


def test_null_league_finds_little(null_league):
    imp = null_league.importance[null_league.importance["model"] == rf.HEADLINE].set_index("group")
    for group in ("Rest days", "Derby / Big Six", "Referee strictness", "Betting odds"):
        assert imp.loc[group, "pct_of_deviance"] < 1.0
    gap = null_league.sides["gaps"].groupby("model")["away_vs_home_pct"].mean()
    assert abs(gap["Random Forest (side)"]) < 8
