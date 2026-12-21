"""Stage 4, step 1: what can ESPN's key events tell us? (a quick look before building on them)

Reads the match files saved by src/download_espn.py (data/raw/espn/<id>.json and
data/raw/espn_matches.csv). Nothing is downloaded.

    python src/analysis/espn_labels_check.py

Prints three short tables:

  1. VAR review notes per season. If ESPN logged reviews consistently, the counts should
     be roughly steady from 2019/20 and zero before it.
  2. The "End Regular Time" event: which half it marks and its minute (e.g. 90'+6'),
     season by season. If it marks the final whistle, it tells us how much stoppage
     time each match really had.
  3. Red cards: how many were a second yellow (same player booked earlier in the match,
     or the text says so) and how many were straight reds. VAR can only review the second kind.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "raw"
CACHE_DIR = RAW_DIR / "espn"


def parse_clock(clock: str | None) -> tuple[float, float]:
    """"90'+6'" -> (90, 6); "67'" -> (67, 0); missing -> (nan, nan)."""
    m = re.match(r"\s*(\d+)'?\s*(?:\+\s*(\d+))?", clock or "")
    if not m:
        return float("nan"), float("nan")
    return float(m.group(1)), float(m.group(2) or 0)


def player_of(text: str | None) -> str | None:
    """ESPN text usually starts 'Player Name (Team) ...'; return the name part."""
    if not text or "(" not in text:
        return None
    return text.split("(")[0].strip().lower() or None


def load_events() -> pd.DataFrame:
    matches = pd.read_csv(RAW_DIR / "espn_matches.csv").drop_duplicates("game_id")
    season = dict(zip(matches["game_id"], matches["season"]))
    rows = []
    for gid, ssn in season.items():
        path = CACHE_DIR / f"{gid}.json"
        if not path.exists():
            continue
        for i, k in enumerate(json.loads(path.read_text())["keyEvents"]):
            base, added = parse_clock(k.get("clock"))
            rows.append({"game_id": gid, "season": ssn, "order": i, "type": k.get("type") or "",
                         "period": k.get("period"), "clock": k.get("clock"),
                         "base": base, "added": added, "text": k.get("text") or ""})
    return pd.DataFrame(rows)


def main() -> int:
    ev = load_events()
    n_matches = ev.groupby("season")["game_id"].nunique()
    pd.set_option("display.width", 200)

    # 1. VAR notes per season
    var = ev[ev["type"].str.startswith("VAR")].copy()
    var["type"] = var["type"].str.replace("VAR - ", "", regex=False)
    table = pd.crosstab(var["season"], var["type"]).reindex(n_matches.index, fill_value=0)
    table["TOTAL"] = table.sum(axis=1)
    print("1. VAR NOTES PER SEASON")
    print(table.to_string())

    # 2. End Regular Time: which half, and minute
    ert = ev[ev["type"] == "End Regular Time"]
    print("\n2. END REGULAR TIME: count by half =", ert["period"].value_counts().sort_index().to_dict(),
          "| examples:", ", ".join(ert["clock"].dropna().astype(str).head(4)))
    last = ert.sort_values("order").groupby("game_id").tail(1)
    summ = last.groupby("season").agg(matches=("game_id", "size"),
                                      with_added=("added", lambda s: int((s > 0).sum())),
                                      mean_added_2nd=("added", "mean"))
    summ["mean_added_2nd"] = summ["mean_added_2nd"].round(2)
    print(summ.to_string())

    # 3. Second yellows vs straight reds
    cards = ev[ev["type"].isin(["Yellow Card", "Red Card"])].copy()
    cards["player"] = cards["text"].map(player_of)
    reds = cards[cards["type"] == "Red Card"]
    second = []
    for _, r in reds.iterrows():
        said = "second yellow" in r["text"].lower()
        earlier = cards[(cards["game_id"] == r["game_id"]) & (cards["type"] == "Yellow Card")
                        & (cards["order"] < r["order"]) & (cards["player"] == r["player"])]
        second.append(said or (r["player"] is not None and len(earlier) > 0))
    reds = reds.assign(second_yellow=second)
    print("\n3. RED CARDS: total", len(reds), "| second yellows", int(reds["second_yellow"].sum()),
          "| straight", int((~reds["second_yellow"]).sum()),
          "| no player name found", int(reds["player"].isna().sum()))
    print("   example texts:", " || ".join(reds["text"].head(2)))
    print(reds.groupby("season")["second_yellow"].agg(reds="size", second_yellows="sum").T.to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
