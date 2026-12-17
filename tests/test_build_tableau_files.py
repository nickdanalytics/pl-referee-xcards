"""Checks for the Tableau-ready CSVs built from the committed bias results."""

from pathlib import Path

import pytest

from src.dashboard.build_tableau_files import BIAS_DIR, build


@pytest.fixture(scope="module")
def tables(tmp_path_factory):
    return build(BIAS_DIR, tmp_path_factory.mktemp("tableau"))


def test_headline_intervals_contain_estimate(tables):
    h = tables["headline_effects.csv"]
    assert (h["CI_Low_Pct"] <= h["Pct_vs_Expected"]).all()
    assert (h["Pct_vs_Expected"] <= h["CI_High_Pct"]).all()


def test_away_flip_is_inverse_of_home(tables):
    h = tables["headline_effects.csv"].set_index("Finding")
    import pandas as pd

    coefs = pd.read_csv(Path(BIAS_DIR) / "model_coefficients.csv")
    home = coefs[(coefs.model == "A1 side cards") & (coefs.term == "Is_Home")].IRR.iloc[0]
    assert h.loc["Away teams, all seasons", "Ratio"] == pytest.approx(1 / home)


def test_referees_one_row_each_and_verdict_matches_q(tables):
    r = tables["referees.csv"]
    assert r["Referee"].is_unique
    assert r["Away_vs_Home_Gap_Pct"].notna().all()
    flagged = r["Verdict"] != "Within normal range"
    assert (flagged == (r["q_value"] < 0.05)).all()


def test_pairs_keep_all_rows(tables):
    p = tables["referee_club_pairs.csv"]
    assert len(p) == 415
    assert set(p["Flagged_after_BH"]) <= {"Yes", "No"}
