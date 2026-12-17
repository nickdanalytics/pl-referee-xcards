# Bias analysis results

Written by `python src/analysis/bias_analysis.py --save`. Aggregated tables only (no match-level rows).

| File | One row per | Key columns |
|---|---|---|
| `model_coefficients.csv` | model term | `IRR` (1.05 = 5 % more cards than expected), 95 % CI, `p_value` |
| `home_effect_by_period.csv` | VAR period | home side's IRR vs the away side in that period |
| `referee_effects.csv` | referee with >= 30 matches | `Card_Ratio` (observed / expected), `Shrunk_Ratio`, `Shrunk_Extra_Cards_per_Match`, `q_value`; fouls and cards per foul; red-card ratio and `Red_q_value` |
| `referee_home_away.csv` | referee | `Away_vs_Home_Gap` (> 1: harder on away sides than the league norm), `q_value` |
| `referee_team_pairs.csv` | referee-club pair with >= 8 matches | `Pair_Ratio`, the two yardsticks, `q_value` |
| `placebo_shuffles.csv` | referee shuffle | how many referees / pairs got flagged when referee names were random |

`q_value` < 0.05 = flagged after Benjamini-Hochberg correction. See `docs/decisions.md` (2026-12-17) for the method.
