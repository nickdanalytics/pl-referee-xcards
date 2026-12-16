"""Download Premier League season CSVs from Football-Data.co.uk.

What it does
------------
For each season from 2014/15 to 2025/26 it downloads the Premier League
results file (``E0.csv``) and saves it as ``data/raw/E0_<SEASON>.csv``,
e.g. ``data/raw/E0_1415.csv``.

- Files that already exist are skipped, so it is safe to run again.
  Use ``--force`` to download everything again.
- It waits a few seconds between downloads to be polite to the website.
- It prints how many matches (rows) each season file contains.

Run it from the repository root:

    python src/download_data.py
"""

from __future__ import annotations

import argparse
import io
import sys
import time
from pathlib import Path

import pandas as pd
import requests

BASE_URL = "https://www.football-data.co.uk/mmz4281/{code}/E0.csv"
FIRST_SEASON_START = 2014  # 2014/15
LAST_SEASON_START = 2025  # 2025/26
DELAY_SECONDS = 3
TIMEOUT_SECONDS = 30
HEADERS = {"User-Agent": "pl-referee-xcards research script (python-requests)"}

REPO_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = REPO_ROOT / "data" / "raw"


def season_code(start_year: int) -> str:
    """2014 -> '1415', 2025 -> '2526'."""
    return f"{start_year % 100:02d}{(start_year + 1) % 100:02d}"


def season_codes(first: int = FIRST_SEASON_START, last: int = LAST_SEASON_START) -> list[str]:
    return [season_code(year) for year in range(first, last + 1)]


def count_matches(content: bytes) -> int:
    """Count real match rows, ignoring the blank lines some files end with."""
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("latin-1")
    df = pd.read_csv(io.StringIO(text), dtype=str)
    df = df.dropna(how="all")
    if "HomeTeam" in df.columns:
        df = df[df["HomeTeam"].notna()]
    return len(df)


def download_season(code: str, force: bool = False) -> tuple[str, int | None]:
    """Download one season. Returns (status, rows)."""
    target = RAW_DIR / f"E0_{code}.csv"
    if target.exists() and not force:
        return "skipped (already downloaded)", count_matches(target.read_bytes())

    url = BASE_URL.format(code=code)
    response = requests.get(url, headers=HEADERS, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()

    content = response.content
    if not content.lstrip().startswith(b"Div") and b"HomeTeam" not in content[:2000]:
        raise ValueError(f"{url} did not return a Football-Data CSV (got something else)")

    target.write_bytes(content)  # saved exactly as downloaded
    return "downloaded", count_matches(content)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--force", action="store_true", help="download again even if the file exists")
    args = parser.parse_args(argv)

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    codes = season_codes()
    failures = []

    print(f"Saving to {RAW_DIR.relative_to(REPO_ROOT)}/\n")
    print(f"{'Season':<9}{'Rows':>6}  Status")
    for i, code in enumerate(codes):
        label = f"20{code[:2]}/{code[2:]}"
        try:
            status, rows = download_season(code, force=args.force)
            print(f"{label:<9}{rows:>6}  {status}")
            if status == "downloaded" and i < len(codes) - 1:
                time.sleep(DELAY_SECONDS)
        except Exception as exc:  # report and carry on with the other seasons
            failures.append(code)
            print(f"{label:<9}{'-':>6}  FAILED: {exc}")

    print()
    if failures:
        print(f"{len(failures)} season(s) failed: {', '.join(failures)}. Run the script again to retry.")
        return 1
    print(f"All {len(codes)} seasons are in place. Next: python src/schema_check.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
