"""Download goals and penalties with minutes from ESPN's public match feed (oddities part 2).

Football-Data's files have no penalties and no goal minutes. ESPN's free JSON feed
(the one behind espn.co.uk match pages) lists every match's key events: goals,
penalties scored and missed, cards, each with the minute (stoppage time as 90'+3').

    python src/download_espn.py --seasons 2024     # quick test, 2024/25 only
    python src/download_espn.py                    # all 12 seasons (about 30-60 min)

Saves into data/raw/ (NOT committed: the data belongs to ESPN):

    espn/<event id>.json   one small file per match (only the parts we use), so a
                           stopped download carries on where it left off
    espn_matches.csv       one row per match: season, ESPN id, date, teams, referee
    espn_events.csv        one row per goal or penalty: team, minute, type

At the end it prints a CHECK line and the list of event types ESPN used, so we can
see exactly how penalties are labelled before trusting them.

Source: ESPN (https://www.espn.co.uk/football/), credited in the README.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = REPO_ROOT / "data" / "raw"
CACHE_DIR = RAW_DIR / "espn"
BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/"
SEASONS = list(range(2014, 2026))          # season start years: 2014 = 2014/15
HEADERS = {"User-Agent": "Mozilla/5.0 (research script; football stats portfolio project)"}
PAUSE = 0.15                               # seconds between requests, to be polite


def get(session: requests.Session, url: str, params: dict, tries: int = 4) -> dict:
    for attempt in range(tries):
        try:
            resp = session.get(url, params=params, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except (requests.RequestException, ValueError):
            if attempt == tries - 1:
                raise
            time.sleep(2 ** attempt)
    return {}


def season_events(session: requests.Session, start_year: int) -> list[dict]:
    """All league matches of one season, fetched a week at a time (the feed caps results)."""
    seen, out = set(), []
    day, end = date(start_year, 8, 1), date(start_year + 1, 7, 31)
    while day <= end:
        last = min(day + timedelta(days=6), end)
        data = get(session, BASE + "scoreboard",
                   {"dates": f"{day:%Y%m%d}-{last:%Y%m%d}", "limit": 200})
        for ev in data.get("events", []):
            if ev["id"] not in seen and ev.get("status", {}).get("type", {}).get("completed"):
                seen.add(ev["id"])
                out.append(ev)
        day = last + timedelta(days=1)
        time.sleep(PAUSE)
    return out


def trimmed_summary(session: requests.Session, event_id: str) -> dict:
    """The parts of a match summary we use, cached to data/raw/espn/<id>.json."""
    path = CACHE_DIR / f"{event_id}.json"
    if path.exists():
        return json.loads(path.read_text())
    s = get(session, BASE + "summary", {"event": event_id})
    keep = {
        "keyEvents": [{
            "type": (k.get("type") or {}).get("text"),
            "clock": (k.get("clock") or {}).get("displayValue"),
            "period": (k.get("period") or {}).get("number"),
            "team": (k.get("team") or {}).get("displayName"),
            "scoringPlay": k.get("scoringPlay"),
            "text": k.get("text"),
        } for k in s.get("keyEvents", [])],
        "officials": [{"name": o.get("displayName") or o.get("fullName"),
                       "role": (o.get("position") or {}).get("displayName") or o.get("position")}
                      for o in (s.get("gameInfo") or {}).get("officials", [])],
    }
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(keep))
    time.sleep(PAUSE)
    return keep


def parse_clock(clock: str | None) -> tuple[int | None, int]:
    """"90'+3'" -> (90, 3); "67'" -> (67, 0)."""
    if not clock:
        return None, 0
    m = re.match(r"\s*(\d+)'?\s*(?:\+\s*(\d+))?", clock)
    if not m:
        return None, 0
    return int(m.group(1)), int(m.group(2) or 0)


def classify(type_text: str | None) -> tuple[str, str] | None:
    """(situation, result) for goals and penalties; None for anything else."""
    t = (type_text or "").lower()
    if "shootout" in t:
        return None
    if "penalty" in t:
        return "Penalty", "Goal" if "scored" in t else "Missed"
    if "own goal" in t:
        return "Open Play", "Own Goal"
    if t.startswith("goal"):
        return "Open Play", "Goal"
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--seasons", nargs="+", type=int, default=SEASONS,
                        help="season start years, e.g. 2024 for 2024/25 (default: all 12)")
    args = parser.parse_args()
    session = requests.Session()
    session.headers.update(HEADERS)

    match_rows, event_rows, types = [], [], Counter()
    for year in args.seasons:
        events = season_events(session, year)
        print(f"{year}/{(year + 1) % 100:02d}: {len(events)} matches; fetching summaries...", flush=True)
        for ev in events:
            comp = ev["competitions"][0]
            teams = {c["homeAway"]: c for c in comp["competitors"]}
            summary = trimmed_summary(session, ev["id"])
            referee = next((o["name"] for o in summary["officials"]
                            if "referee" in str(o["role"]).lower()
                            and "assist" not in str(o["role"]).lower()
                            and "var" not in str(o["role"]).lower()), None)
            match_rows.append({
                "season": f"{year}/{(year + 1) % 100:02d}", "game_id": int(ev["id"]),
                "date": ev["date"], "home_team": teams["home"]["team"]["displayName"],
                "away_team": teams["away"]["team"]["displayName"],
                "home_goals": teams["home"].get("score"), "away_goals": teams["away"].get("score"),
                "espn_referee": referee})
            for k in summary["keyEvents"]:
                types[k["type"]] += 1
                kind = classify(k["type"])
                if kind is None:
                    continue
                base, added = parse_clock(k["clock"])
                event_rows.append({
                    "game_id": int(ev["id"]), "team": k["team"], "period": k["period"],
                    "clock": k["clock"], "minute": None if base is None else base + added,
                    "added": added, "situation": kind[0], "result": kind[1], "type": k["type"]})

    matches = pd.DataFrame(match_rows)
    events = pd.DataFrame(event_rows)
    tag = "" if args.seasons == SEASONS else "_" + "_".join(map(str, args.seasons))
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    matches.to_csv(RAW_DIR / f"espn_matches{tag}.csv", index=False)
    events.to_csv(RAW_DIR / f"espn_events{tag}.csv", index=False)

    pens = events[events["situation"] == "Penalty"] if len(events) else events
    goals = events[events["result"].isin(["Goal", "Own Goal"])] if len(events) else events
    late = goals[(goals["clock"].str.startswith("90")) & (goals["added"] > 0)] if len(goals) else goals
    score_goals = pd.to_numeric(matches["home_goals"]).sum() + pd.to_numeric(matches["away_goals"]).sum()
    print("CHECK", f"matches={len(matches)}", f"goals_listed={len(goals)}",
          f"goals_in_scores={int(score_goals)}", f"penalties={len(pens)}",
          f"pens_scored={int((pens['result'] == 'Goal').sum()) if len(pens) else 0}",
          f"late_goals={len(late)}", f"referee_named={int(matches['espn_referee'].notna().sum())}")
    print("TYPES", dict(types.most_common()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
