"""Penalties conceded per club-season: how rare is a whole season without conceding one?

Post hoc check, asked for by Nick on 25 Dec 2026 after reports that Arsenal conceded no
Premier League penalty in 2025/26. Uses the same expected-penalty model as
oddities_pens.py (Poisson GLM on betting-odds strength, home and season), so a side
that dominates games is expected to concede fewer.

For every club-season it reports:
  Conceded          penalties taken against the club (ESPN key events: scored + missed)
  Expected          sum of the model's expected penalties conceded over that season
  Chance_this_one   chance of conceding none, by luck alone, given that expectation
                    (Poisson: exp(-Expected))
  Chance_anyone     chance that at least one of the club-seasons in the data goes a
                    whole season without conceding, from N_SIMS replays (look-elsewhere)

Run:  python src/analysis/oddities_season_pens.py [--save]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from analysis.oddities import INPUT_FILE, N_SIMS, REPO_ROOT, RESULTS_DIR, load
from analysis.oddities_pens import RAW_DIR, expected_pens, join, load_espn, to_sides

SEED = 20261225
OUT_FILE = RESULTS_DIR / "season_pens_conceded.csv"


def season_table(s: pd.DataFrame) -> pd.DataFrame:
    """One row per club-season: games, penalties conceded and expected."""
    t = (s.groupby(["Season", "Team"])
           .agg(Games=("Match_ID", "size"), Conceded=("Pens_Against", "sum"),
                Expected=("xPens_Against", "sum"))
           .reset_index())
    t["Chance_this_one"] = np.exp(-t["Expected"])
    return t


def chance_anyone_zero(expected: np.ndarray, n_sims: int, rng: np.random.Generator) -> float:
    """Share of replays in which at least one club-season concedes no penalties."""
    hits = 0
    for _ in range(n_sims):
        if (rng.poisson(expected) == 0).any():
            hits += 1
    return hits / n_sims


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--input", type=Path, default=INPUT_FILE)
    parser.add_argument("--sims", type=int, default=N_SIMS)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    for f in (args.input, RAW_DIR / "espn_matches.csv", RAW_DIR / "espn_events.csv"):
        if not f.exists():
            print(f"Missing {f}. See data/raw/README.md.")
            return 1
    matches, events = load_espn()
    joined, _ = join(load(args.input), matches, events)
    t = season_table(expected_pens(to_sides(joined)))
    any_zero = chance_anyone_zero(t["Expected"].to_numpy(), args.sims, np.random.default_rng(SEED))
    t["Chance_anyone"] = any_zero
    t = t.sort_values(["Conceded", "Chance_this_one"]).reset_index(drop=True)

    print(f"{len(t)} club-seasons. Seasons without conceding a penalty: {(t['Conceded'] == 0).sum()}")
    print(f"Chance at least one club-season has none, by luck alone: {any_zero:.1%}\n")
    print(t.head(12).to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    ars = t[(t["Team"] == "Arsenal") & (t["Season"].astype(str).str.contains("2025"))]
    print("\nArsenal 2025/26:\n" + ars.to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    if args.save:
        t.to_csv(OUT_FILE, index=False)
        print(f"\nSaved {OUT_FILE.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
