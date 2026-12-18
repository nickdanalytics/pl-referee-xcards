"""Tests for src/analysis/var_its.py on made-up leagues (no real data needed).

Simulate 12 seasons where we KNOW what VAR, empty stadiums and the dissent rule did,
then check the interrupted time series finds those effects, keeps them apart, and
finds nothing in a league where nothing changed.
"""

import numpy as np
import pandas as pd
import pytest

from analysis.var_its import prepare, run, season_month
from build_features import var_period

MATCHES_PER_SEASON = 380


def make_league(seed=1, red_var=1.0, yellow_dissent=1.0, home_crowd=0.85,
                yellow_trend=0.0):
    """12 seasons (2014/15-2025/26) shaped like the Alteryx output, with planted effects.

    red_var: multiplier on reds from Aug 2019 (a VAR step).
    yellow_dissent: multiplier on yellows from Aug 2023.
    home_crowd: home side's card rate relative to away WITH a crowd (1.0 without).
    yellow_trend: yearly % drift in yellows over the whole period (a smooth trend, no break).
    """
    rng = np.random.default_rng(seed)
    rows = []
    for year in range(2014, 2026):
        dates = pd.date_range(f"{year}-08-15", f"{year + 1}-05-20",
                              periods=MATCHES_PER_SEASON).normalize()
        if year == 2019:   # Covid: matches after March 2020 were played in June/July
            late = dates > "2020-03-31"
            restart = pd.date_range("2020-06-17", "2020-07-26", periods=int(late.sum())).normalize()
            dates = dates[~late].append(restart)
        season = f"{year}/{str(year + 1)[2:]}"
        for i, date in enumerate(dates):
            years = (date - pd.Timestamp("2014-08-01")).days / 365.25
            var_on = date >= pd.Timestamp("2019-08-01")
            crowdless = pd.Timestamp("2020-06-01") <= date <= pd.Timestamp("2021-05-31")
            y_mult = (1 + yellow_trend) ** years * (yellow_dissent if date >= pd.Timestamp("2023-08-01") else 1)
            r_mult = red_var if var_on else 1.0
            h_mult = 1.0 if crowdless else home_crowd
            odds_h = rng.uniform(1.5, 4.5)
            odds_d = 3.6
            fthg, ftag = rng.poisson(1.5), rng.poisson(1.2)
            rows.append({
                "Season": season, "MatchDate": date, "Match_ID": f"{season}_{i}",
                "HY": rng.poisson(1.8 * y_mult * h_mult), "AY": rng.poisson(1.8 * y_mult),
                "HR": rng.poisson(0.05 * r_mult), "AR": rng.poisson(0.06 * r_mult),
                "HF": rng.poisson(10), "AF": rng.poisson(11), "FTHG": fthg, "FTAG": ftag,
                "MktAvgH": odds_h, "MktAvgD": odds_d, "MktAvgA": 1 / (1.05 - 1 / odds_h - 1 / odds_d),
                "Is_Derby": int(rng.random() < 0.05), "Is_Top6": int(rng.random() < 0.08),
            })
    df = pd.DataFrame(rows)
    df["Total_Yellows"] = df["HY"] + df["AY"]
    df["Total_Reds"] = df["HR"] + df["AR"]
    df["Total_Fouls"] = df["HF"] + df["AF"]
    df["VAR_Period"] = var_period(df["MatchDate"])
    df["Rule_DissentCrackdown"] = (df["MatchDate"] >= "2023-08-01").astype(int)
    df["MatchDate"] = df["MatchDate"].dt.strftime("%Y-%m-%d")
    return df


def effect(results, model, term):
    e = results.effects
    return e[(e["model"] == model) & (e["term"] == term)].iloc[0]


def test_season_month_runs_august_to_may():
    d = pd.Series(pd.to_datetime(["2019-08-10", "2019-12-26", "2020-05-01", "2020-07-01"]))
    assert season_month(d).tolist() == [1, 5, 10, 10]


def test_time_terms():
    df, notes = prepare(make_league())
    assert notes["analysed"] == 12 * MATCHES_PER_SEASON
    assert (df.loc[df["MatchDate"] < "2019-08-01", "Years_Since_VAR"] == 0).all()
    assert df.loc[df["MatchDate"] >= "2019-08-01", "VAR"].eq(1).all()
    assert df["No_Crowd"].sum() == notes["no_crowd"] > 0
    assert set(df["VAR_Period"]) == {"Pre-VAR", "VAR with crowds", "VAR without crowds"}


@pytest.fixture(scope="module")
def planted():
    return run(make_league(seed=5, red_var=1.6, yellow_dissent=1.25), with_placebo=True)


def test_finds_the_red_card_jump(planted):
    row = effect(planted, "Reds", "VAR")
    assert row["CI_low"] > 0 and 30 < row["estimate"] < 95      # planted +60 %
    assert row["q_value"] < 0.05


def test_dissent_rule_not_blamed_on_var(planted):
    d = effect(planted, "Yellows", "Dissent_Rule")
    assert 12 < d["estimate"] < 40                              # planted +25 %
    v = effect(planted, "Yellows", "VAR")
    assert v["CI_low"] < 0 < v["CI_high"]                       # VAR did nothing to yellows


def test_empty_stadiums_close_the_home_gap(planted):
    base = effect(planted, "Home/away cards", "Is_Home")
    assert -25 < base["estimate"] < -8                          # planted -15 % with crowds
    crowd = effect(planted, "Home/away cards", "Is_Home:No_Crowd")
    assert crowd["estimate"] > 5 and crowd["p_value"] < 0.05    # gap closes without fans
    var_gap = effect(planted, "Home/away cards", "Is_Home:VAR")
    assert var_gap["CI_low"] < 0 < var_gap["CI_high"]           # VAR itself did not


def test_outputs_have_expected_shape(planted):
    assert planted.effects["q_value"].notna().sum() == 10
    assert len(planted.periods) == 13                           # 2019/20 split in two
    m = planted.monthly
    assert {"Reds_Fitted", "Reds_No_VAR", "Home_Goal_Margin_No_VAR"} <= set(m.columns)
    pre = m[m["Month_Start"] < "2019-08-01"]
    assert np.allclose(pre["Reds_Fitted"], pre["Reds_No_VAR"])  # identical before VAR
    assert m["Matches"].sum() == 12 * MATCHES_PER_SEASON


def test_smooth_trend_is_not_mistaken_for_a_var_break():
    r = run(make_league(seed=9, yellow_trend=0.03, home_crowd=1.0), with_placebo=True)
    trend = effect(r, "Yellows", "Years")
    assert 1 < trend["estimate"] < 5                            # planted +3 % a season
    assert (r.effects["q_value"].dropna() >= 0.05).all()        # no VAR or crowd "effects"
    assert (r.placebo["p_value"] < 0.05).sum() <= 2              # of 10 placebo terms
    assert "Net VAR-era change" in set(r.slope_check["term"])


def test_summer_ranking(planted):
    s = planted.summers
    assert len(s) == 5 * 11                                     # 5 outcomes x 11 summers
    assert (s["boundary"] == "Normal summer").sum() == 5 * 7
    reds_var = s[(s["model"] == "Reds") & (s["boundary"] == "VAR arrives")].iloc[0]
    assert reds_var["jump"] > 20 and reds_var["rank_among_normal_plus_this"] <= 2
    assert np.isclose(s["empirical_p"].min(), 1 / 8)            # best possible with 7 normal summers
