"""Download penalty and goal events from Understat (oddities hunt, part 2).

Football-Data's files have no penalties and no goal minutes, so for oddities 9-12
(penalty droughts, penalty referees, penalties conceded at home, stoppage-time
goals) we take Understat's shot data, via the `soccerdata` package.

    pip install soccerdata
    python src/download_understat.py --seasons 2425      # quick test, one season
    python src/download_understat.py                     # all 12 seasons (slow, ~30-60 min)

It saves two files in data/raw/ (NOT committed: the data belongs to Understat):

    understat_matches.csv   one row per match: date, teams, score, Understat id
    understat_events.csv    every penalty (scored or not) and every goal, with minute

Downloads are cached by soccerdata in ~/soccerdata, so if it stops halfway, run the
same command again and it carries on from where it was.

Source: Understat (https://understat.com), credited in the README.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = REPO_ROOT / "data" / "raw"
SEASONS = [f"{y % 100:02d}{(y + 1) % 100:02d}" for y in range(2014, 2026)]   # 1415 ... 2526


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--seasons", nargs="+", default=SEASONS,
                        help="e.g. 2425 for 2024/25 (default: all 12)")
    args = parser.parse_args()

    import soccerdata as sd
    import soccerdata.understat as us

    # soccerdata's lookup table has no entry for penalties, so they would come back
    # blank. Add it so they are labelled "Penalty".
    us.SHOT_SITUATIONS.setdefault("Penalty", "Penalty")

    reader = sd.Understat(leagues="ENG-Premier League", seasons=args.seasons)
    schedule = reader.read_schedule().reset_index()
    matches = schedule[["season", "game_id", "date", "home_team", "away_team",
                        "home_goals", "away_goals", "is_result"]]
    matches = matches[matches["is_result"] == True]                     # noqa: E712 (pandas NA-safe)
    print(f"Schedule: {len(matches)} played matches in {len(args.seasons)} season(s). "
          "Downloading shots (one request per match, cached)...")

    shots = reader.read_shot_events().reset_index()
    events = shots[(shots["situation"] == "Penalty") |
                   shots["result"].isin(["Goal", "Own Goal"])]
    events = events[["season", "game_id", "date", "team", "player", "minute",
                     "situation", "result"]]

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    tag = "" if args.seasons == SEASONS else "_" + "_".join(args.seasons)
    matches.to_csv(RAW_DIR / f"understat_matches{tag}.csv", index=False)
    events.to_csv(RAW_DIR / f"understat_events{tag}.csv", index=False)

    pens = events[events["situation"] == "Penalty"]
    goals = events[events["result"].isin(["Goal", "Own Goal"])]
    print("CHECK", f"matches={len(matches)}", f"penalties={len(pens)}",
          f"pens_scored={int((pens['result'] == 'Goal').sum())}",
          f"goals={len(goals)}", f"max_minute={int(events['minute'].max())}",
          f"goals_after_90={int((goals['minute'] > 90).sum())}",
          f"blank_situation={int(shots['situation'].isna().sum())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
