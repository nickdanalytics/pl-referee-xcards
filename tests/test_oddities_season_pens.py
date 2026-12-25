import numpy as np
import pandas as pd

from analysis.oddities_season_pens import chance_anyone_zero, season_table


def test_season_table_sums_and_zero_chance():
    s = pd.DataFrame({"Season": ["2025/26"] * 3, "Team": ["A", "A", "B"], "Match_ID": [1, 2, 1],
                      "Pens_Against": [0, 0, 1], "xPens_Against": [0.1, 0.2, 0.3]})
    t = season_table(s).set_index("Team")
    assert t.loc["A", "Games"] == 2 and t.loc["A", "Conceded"] == 0
    assert np.isclose(t.loc["A", "Chance_this_one"], np.exp(-0.3))


def test_chance_anyone_zero_bounds():
    rng = np.random.default_rng(1)
    assert chance_anyone_zero(np.array([50.0, 50.0]), 200, rng) == 0.0
    assert chance_anyone_zero(np.array([0.0001]), 200, rng) == 1.0
