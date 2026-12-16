"""Profile every referee name spelling in the raw files, to decide which are the same person.

Football-Data.co.uk types referee names by hand, so the same referee can appear
as e.g. "L Mason" and "l Mason". Before we calculate referee baselines we need
one clean name per person (otherwise one referee gets split into two smaller,
noisier samples, or two different people get merged into one).

This script prints:

 1. Every raw name: number of matches, first and last match date, and seasons.
 2. The "possible duplicates" (names sharing a surname), side by side, with
    the evidence that helps decide: how many matches each has, whether their
    careers overlap, and - for rare spellings - the exact dates they appear.
 3. Any raw name not yet covered by data/reference/referee_name_map.csv.

Rule of thumb when judging a pair:
 - A spelling seen only once or twice, on dates when the other spelling was
   active, is almost certainly a typo -> map it to the main spelling.
 - Two spellings that each have many matches across several seasons are
   probably two different referees (e.g. the Madley brothers) -> keep apart.

Run it from the repository root:

    python src/referee_names.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

from schema_check import RAW_DIR, REPO_ROOT, parse_dates, read_raw, referee_name_clusters

MAP_PATH = REPO_ROOT / "data" / "reference" / "referee_name_map.csv"
RARE_MATCHES = 5  # spellings with fewer matches than this get their dates listed


def season_label(code: str) -> str:
    return f"{code[:2]}/{code[2:]}"


def load_referee_matches(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """One row per match: season, date, home, away, raw referee name (exactly as typed)."""
    frames = []
    for path in sorted(raw_dir.glob("E0_*.csv")):
        df, _ = read_raw(path.read_bytes())
        dates, _ = parse_dates(df["Date"])
        frames.append(pd.DataFrame({
            "season": path.stem.split("_")[1],
            "date": dates,
            "home": df["HomeTeam"].str.strip(),
            "away": df["AwayTeam"].str.strip(),
            "raw_name": df["Referee"].str.strip(),
        }))
    if not frames:
        return pd.DataFrame(columns=["season", "date", "home", "away", "raw_name"])
    return pd.concat(frames, ignore_index=True)


def profile_names(matches: pd.DataFrame) -> pd.DataFrame:
    """Matches, first/last date and seasons for every raw referee name."""
    grouped = matches.groupby("raw_name")
    out = pd.DataFrame({
        "matches": grouped.size(),
        "first_date": grouped["date"].min(),
        "last_date": grouped["date"].max(),
        "n_seasons": grouped["season"].nunique(),
        "seasons": grouped["season"].agg(lambda s: ", ".join(season_label(c) for c in sorted(set(s)))),
    })
    return out.sort_values("matches", ascending=False)


def careers_overlap(a: pd.Series, b: pd.Series, pad_days: int = 0) -> bool:
    """True if the two date ranges overlap, allowing pad_days of slack either side."""
    pad = pd.Timedelta(days=pad_days)
    return a["first_date"] - pad <= b["last_date"] and b["first_date"] - pad <= a["last_date"]


def print_all_names(profile: pd.DataFrame) -> None:
    print("=" * 90)
    print(f"ALL REFEREE NAME SPELLINGS ({len(profile)})")
    print("=" * 90)
    print(f"{'Raw name':<22}{'Matches':>8}  {'First match':<12} {'Last match':<12} Seasons")
    for name, row in profile.iterrows():
        print(f"{name!r:<22}{row.matches:>8}  {row.first_date:%d/%m/%Y}   {row.last_date:%d/%m/%Y}   "
              f"{row.n_seasons} ({row.seasons})")


def print_clusters(profile: pd.DataFrame, matches: pd.DataFrame) -> None:
    clusters = referee_name_clusters(set(profile.index))
    print("\n" + "=" * 90)
    print("POSSIBLE DUPLICATES (same surname) - evidence to decide same person or not")
    print("=" * 90)
    if not clusters:
        print("  none")
    for group in clusters:
        print()
        for name in group:
            r = profile.loc[name]
            print(f"  {name!r:<20} {r.matches:>4} matches  {r.first_date:%d/%m/%Y} to {r.last_date:%d/%m/%Y}  "
                  f"seasons: {r.seasons}")
        main, *others = sorted(group, key=lambda n: -profile.loc[n, "matches"])
        main_dates = matches.loc[matches["raw_name"] == main, "date"]
        for other in others:
            overlap = careers_overlap(profile.loc[main], profile.loc[other], pad_days=60)
            print(f"    -> {other!r} vs {main!r}: {other!r} appears "
                  f"{'INSIDE' if overlap else 'OUTSIDE'} the period {main!r} was active (+/- 60 days)")
            if profile.loc[other, "matches"] < RARE_MATCHES:
                rare = matches[matches["raw_name"] == other].sort_values("date")
                for d, home, away in zip(rare["date"], rare["home"], rare["away"]):
                    gap = (main_dates - pd.Timestamp(d)).abs()
                    same_day = int((gap == pd.Timedelta(0)).sum())
                    near = int((gap <= pd.Timedelta(days=3)).sum()) - same_day
                    if same_day:
                        clue = f"{main!r} refereed ANOTHER match that same day -> probably a different person"
                    elif near:
                        clue = f"{main!r} refereed {near} match(es) within 3 days -> consistent with a typo"
                    else:
                        clue = f"{main!r} had no match within 3 days"
                    print(f"       {d:%d/%m/%Y} {home} v {away}: {clue}")


def print_unmapped(profile: pd.DataFrame) -> None:
    print("\n" + "=" * 90)
    print("NAME MAP COVERAGE")
    print("=" * 90)
    if not MAP_PATH.exists():
        print(f"  {MAP_PATH.relative_to(REPO_ROOT)} not found")
        return
    name_map = pd.read_csv(MAP_PATH, dtype=str)
    mapped = set(name_map["raw_name"].str.strip())
    unknown = sorted(set(name_map["raw_name"]) - set(profile.index))
    print(f"  {len(mapped)} raw names in the map; names not in the map are used as they are.")
    if unknown:
        print(f"  In the map but not in the data (check spelling/spaces): {unknown}")
    proposed = name_map[name_map["status"].str.strip() == "proposed"]
    if len(proposed):
        print(f"  {len(proposed)} rows still marked 'proposed' (not yet confirmed by Nick).")


def main() -> int:
    matches = load_referee_matches()
    if matches.empty:
        print(f"No files found in {RAW_DIR}. Run: python src/download_data.py")
        return 1
    missing = int(matches["raw_name"].isna().sum())
    if missing:
        print(f"Note: {missing} matches have no referee name and are left out.\n")
    matches = matches.dropna(subset=["raw_name"])
    profile = profile_names(matches)
    print_all_names(profile)
    print_clusters(profile, matches)
    print_unmapped(profile)
    return 0


if __name__ == "__main__":
    sys.exit(main())
