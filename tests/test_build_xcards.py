"""Tests for src/build_xcards.py on small made-up data (no download needed)."""

import numpy as np
import pandas as pd
import pytest

from build_xcards import build


def season(season_num, fixtures, start="08-10"):
    """fixtures: list of (home, away, HY, AY, HR, AR); one match per week."""
    rows = []
    for i, (home, away, hy, ay, hr, ar) in enumerate(fixtures):
        rows.append({
            "Season": f"{season_num}/{str(season_num + 1)[2:]}",
            "Season_Num": season_num,
            "MatchDate": pd.Timestamp(f"{season_num}-{start}") + pd.Timedelta(weeks=i),
            "HomeTeam": home, "AwayTeam": away,
            "HY": hy, "AY": ay, "HR": hr, "AR": ar,
            "Match_ID": f"{season_num}_{home}_{away}_{i}",
        })
    df = pd.DataFrame(rows)
    df["Total_Cards"] = df["HY"] + df["AY"] + df["HR"] + df["AR"]
    return df


def toy_league():
    # Season 1 (burn-in): A, B, C. Season 2: A, B, D (D promoted, C relegated).
    s1 = season(2014, [("A", "B", 3, 1, 0, 0), ("B", "C", 2, 2, 0, 0), ("C", "A", 1, 1, 1, 0),
                       ("B", "A", 2, 2, 0, 0)])
    s2 = season(2015, [("A", "D", 1, 3, 0, 0), ("D", "B", 2, 1, 0, 1), ("B", "A", 0, 4, 0, 0)])
    return pd.concat([s1, s2], ignore_index=True)


def test_burn_in_season_has_no_xcards():
    out = build(toy_league())
    burn = out[out["Season_Num"] == 2014]
    assert burn["Is_Burn_In"].eq(1).all()
    assert burn["xCards"].isna().all()
    assert out.loc[out["Season_Num"] == 2015, "xCards"].notna().all()


def test_hand_calculation_window_and_shrinkage():
    out = build(toy_league(), window=20, k=10).set_index("Match_ID")
    league = 15 / (2 * 4)  # 2014/15: 15 cards in 4 matches -> 1.875 per team per match
    # A's 2014/15 matches (A's cards, opponent's cards):
    # A v B: 3, 1 | C v A: 1, 2 (C's yellow + red) | B v A: 2, 2
    a_committed, a_conceded, a_n = 3 + 1 + 2, 1 + 2 + 2, 3
    # D is promoted: no history, so exactly the league average.
    row = out.loc["2015_A_D_0"]
    a_rate_comm = (a_committed + 10 * league) / (a_n + 10)
    a_rate_conc = (a_conceded + 10 * league) / (a_n + 10)
    assert row["League_Rate"] == pytest.approx(league)
    assert row["Home_Prior_n"] == 3 and row["Away_Prior_n"] == 0
    assert row["Away_Rate_Committed"] == pytest.approx(league)
    assert row["xCards_Home"] == pytest.approx((a_rate_comm + league) / 2)
    assert row["xCards_Away"] == pytest.approx((league + a_rate_conc) / 2)
    assert row["Delta_Discipline"] == pytest.approx(4 - row["xCards"])


def test_no_leakage_future_cards_do_not_change_past_xcards():
    base = toy_league()
    changed = base.copy()
    last = changed.index[-1]
    changed.loc[last, ["HY", "AY"]] = [9, 9]
    changed.loc[last, "Total_Cards"] = 18
    a = build(base).set_index("Match_ID")["xCards"]
    b = build(changed).set_index("Match_ID")["xCards"]
    # Every match up to the changed one is identical, including the changed one itself.
    pd.testing.assert_series_equal(a, b)


def test_window_only_uses_last_n_matches():
    # A plays 4 matches against rotating teams; window of 2.
    s1 = season(2014, [("A", "B", 1, 0, 0, 0), ("C", "A", 0, 2, 0, 0)])
    s2 = season(2015, [("A", "B", 5, 0, 0, 0), ("C", "A", 0, 7, 0, 0), ("A", "B", 0, 0, 0, 0)])
    out = build(pd.concat([s1, s2], ignore_index=True), window=2, k=0).set_index("Match_ID")
    # Last match: A's previous two matches had 5 and 7 cards -> rate 6 (k=0, no shrinkage).
    assert out.loc["2015_A_B_2", "Home_Rate_Committed"] == pytest.approx(6.0)
    assert out.loc["2015_A_B_2", "Home_Prior_n"] == 2


def test_team_returning_after_a_season_away_starts_fresh():
    s1 = season(2014, [("A", "B", 6, 0, 0, 0)])
    s2 = season(2015, [("C", "B", 1, 1, 0, 0)])           # A relegated
    s3 = season(2016, [("A", "B", 0, 0, 0, 0)])           # A back
    out = build(pd.concat([s1, s2, s3], ignore_index=True)).set_index("Match_ID")
    row = out.loc["2016_A_B_0"]
    assert row["Home_Prior_n"] == 0
    assert row["Home_Rate_Committed"] == pytest.approx(row["League_Rate"])
    # B stayed up, so its history carries over the season boundary.
    assert row["Away_Prior_n"] == 2


def test_rows_preserved_and_identity_with_project_formula():
    out = build(toy_league())
    assert len(out) == len(toy_league())
    s2 = out[out["Is_Burn_In"] == 0]
    # xCards = (home team's avg total cards + away team's avg total cards) / 2
    home_total = s2["Home_Rate_Committed"] + s2["Home_Rate_Conceded"]
    away_total = s2["Away_Rate_Committed"] + s2["Away_Rate_Conceded"]
    assert np.allclose(s2["xCards"], (home_total + away_total) / 2)
