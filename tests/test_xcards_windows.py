"""Tests for src/analysis/xcards_windows.py on a small made-up league."""

import numpy as np
import pandas as pd

from analysis.xcards_windows import score_variants, variants
from test_build_xcards import season


def league(seed=2):
    """Three seasons, four teams, team card habits that drift, so windows differ."""
    rng = np.random.default_rng(seed)
    teams = ["A", "B", "C", "D"]
    seasons = []
    for yr in (2014, 2015, 2016):
        fx = []
        for rnd in range(6):
            for h, a in ((teams[rnd % 4], teams[(rnd + 1) % 4]), (teams[(rnd + 2) % 4], teams[(rnd + 3) % 4])):
                fx.append((h, a, rng.poisson(2), rng.poisson(2), 0, 0))
        seasons.append(season(yr, fx))
    return pd.concat(seasons, ignore_index=True)


def test_variants_and_scores():
    v = variants(league(), windows=[5, 20], ks=[10])
    assert {"w5_k10", "w20_k10"} <= set(v.columns)
    assert len(v) == 24                                   # burn-in season dropped
    assert not v[["w5_k10", "w20_k10"]].isna().any().any()
    sc = score_variants(v, n_boot=100).set_index("version")
    assert sc.loc["w20_k10", "current"]
    assert abs(sc.loc["w20_k10", "dev_vs_current"]) < 1e-12
