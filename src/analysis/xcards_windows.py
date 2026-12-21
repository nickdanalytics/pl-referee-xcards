"""Stage 4, Part C: recent-form xCards. Would a shorter (or longer) memory make a better baseline?

xCards uses each team's previous 20 league matches, shrunk towards the league average
with K = 10 pseudo-matches (docs/decisions.md, 16 Dec 2026). That choice was made
before seeing results. Here we rebuild xCards with other memories and other amounts of
shrinkage, and score each one against the cards that actually followed:

    window (previous matches):  5 (recent form), 10, 20 (current), 38 (a full season)
    K (shrinkage):              5, 10 (current), 20   -> also the sensitivity check
                                                        promised in decisions.md

    python src/analysis/xcards_windows.py           # print the report
    python src/analysis/xcards_windows.py --save    # ...and save docs/xcards_windows_report.txt
                                                    #    and results/xcards_windows/

Every version is still leakage-safe (built with src/build_xcards.py, which only ever
looks at earlier matches) and has no fitted parameters, so scoring all twelve on all
seasons is fair. But picking the best of twelve is itself a choice made after seeing
the data, so a winner only counts if it beats the current version clearly (95 %
interval from resampling whole matchdays, as in Stage 3), and the current version stays
the project baseline either way: changing it now would quietly re-run every earlier stage.

Input: data/processed/matches_features.csv (the Alteryx output of workflow 01).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from analysis.rf_cards import bootstrap_difference, scores, unit_deviance
from build_xcards import INPUT_FILE, SHRINK_K, WINDOW, build, load_matches

REPO_ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = REPO_ROOT / "results" / "xcards_windows"
REPORT_FILE = REPO_ROOT / "docs" / "xcards_windows_report.txt"
WINDOWS = [5, 10, 20, 38]
KS = [5, 10, 20]
N_BOOT = 2000


def variants(matches: pd.DataFrame, windows=WINDOWS, ks=KS) -> pd.DataFrame:
    """One column of xCards per (window, K), for every non-burn-in match."""
    base = build(matches)
    out = base.loc[base["Is_Burn_In"] == 0, ["Match_ID", "Season", "MatchDate", "Total_Cards"]].copy()
    for w in windows:
        for k in ks:
            b = build(matches, window=w, k=k).set_index("Match_ID")
            out[f"w{w}_k{k}"] = b.loc[out["Match_ID"], "xCards"].to_numpy()
    return out.reset_index(drop=True)


def score_variants(v: pd.DataFrame, n_boot: int = N_BOOT) -> pd.DataFrame:
    y = v["Total_Cards"].to_numpy()
    days = pd.to_datetime(v["MatchDate"]).dt.strftime("%Y-%m-%d").to_numpy()
    current = f"w{WINDOW}_k{SHRINK_K:g}"
    rows = []
    for col in [c for c in v.columns if c.startswith("w")]:
        p = v[col].to_numpy()
        d = bootstrap_difference(unit_deviance(y, p), unit_deviance(y, v[current].to_numpy()), days, n_boot)
        w, k = col[1:].split("_k")
        rows.append({"version": col, "window": int(w), "K": float(k), "current": col == current,
                     **scores(y, p), "dev_vs_current": d["diff"], "dev_low": d["low"], "dev_high": d["high"]})
    out = pd.DataFrame(rows).sort_values("poisson_deviance").reset_index(drop=True)
    out["clearly_better"] = out["dev_high"] < 0
    out["clearly_worse"] = out["dev_low"] > 0
    return out


def by_season(v: pd.DataFrame) -> pd.DataFrame:
    cols = [c for c in v.columns if c.startswith("w")]
    return pd.DataFrame([{"Season": s, **{c: scores(g["Total_Cards"].to_numpy(), g[c].to_numpy())["poisson_deviance"]
                                         for c in cols}} for s, g in v.groupby("Season")])


def report(sc: pd.DataFrame, seasons: pd.DataFrame, n: int) -> str:
    out = ["STAGE 4C: RECENT-FORM xCARDS (how long a memory should the baseline have?)", "=" * 72,
           f"{n} matches (2015/16 onwards). Lower deviance / avg miss = better.",
           "vs current = deviance difference against the current baseline (20 matches, K = 10),",
           "with a 95 % interval from resampling whole matchdays; negative = better.", "",
           f"   {'version':<10}{'window':>7}{'K':>5}{'avg miss':>10}{'deviance':>10}{'vs current':>12}  95% interval"]
    for _, r in sc.iterrows():
        tag = "  <- current" if r["current"] else ("  clearly better" if r["clearly_better"]
                                                  else "  clearly worse" if r["clearly_worse"] else "")
        out.append(f"   {r['version']:<10}{r['window']:>7}{r['K']:>5.0f}{r['MAE']:>10.3f}{r['poisson_deviance']:>10.4f}"
                   f"{r['dev_vs_current']:>+12.4f}  {r['dev_low']:+.4f} to {r['dev_high']:+.4f}{tag}")
    best, worst = seasons.drop(columns="Season").idxmin(axis=1), seasons.drop(columns="Season").idxmax(axis=1)
    out += ["", "Best and worst version each season (deviance):"]
    out += [f"   {s}: best {b}, worst {w}" for s, b, w in zip(seasons["Season"], best, worst)]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Stage 4C: xCards window and shrinkage check")
    parser.add_argument("--input", type=Path, default=INPUT_FILE)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args(argv)
    if not args.input.exists():
        print(f"No file at {args.input}. Run the Alteryx workflow 01 (or build_features.py) first.")
        return 1
    v = variants(load_matches(args.input))
    sc, seasons = score_variants(v), by_season(v)
    text = report(sc, seasons, len(v))
    print(text)
    if args.save:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        sc.to_csv(RESULTS_DIR / "window_scores.csv", index=False)
        seasons.to_csv(RESULTS_DIR / "window_scores_by_season.csv", index=False)
        REPORT_FILE.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
