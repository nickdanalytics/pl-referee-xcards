"""Turn the bias analysis results into tidy, Tableau-ready CSVs.

Tableau works best with one clean table per chart, plain-English labels and
percentages that are already worked out. This script reads the aggregated
tables in ``results/bias/`` (committed to the repo) and writes three files to
``results/tableau/``:

  headline_effects.csv  one row per headline finding (home/away by period,
                        derbies, Big Six, blowouts): % change in cards vs the
                        xCards baseline, with a 95 % interval -> dot-and-whisker chart
  referees.csv          one row per referee (>= 30 matches): shrunk % vs expected,
                        interval, BH flag, cards per match, fouls, home/away gap
  referee_club_pairs.csv one row per referee-club pair (>= 8 matches): % vs
                        expected, raw p and BH q -> heatmap / "nothing survives" chart

No match-level data is needed, so this runs anywhere (no Codespace data download).

Run from the repository root:

    python src/dashboard/build_tableau_files.py
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
BIAS_DIR = ROOT / "results" / "bias"
OUT_DIR = ROOT / "results" / "tableau"
Q_LEVEL = 0.05  # Benjamini-Hochberg false discovery rate


def pct(ratio: pd.Series | float) -> pd.Series | float:
    """Ratio (1.07) -> percentage change (7.0)."""
    return (ratio - 1.0) * 100.0


def headline_effects(bias_dir: Path) -> pd.DataFrame:
    """One row per headline finding, all expressed as % vs the comparison group.

    Home/away rows are flipped to read from the AWAY side's point of view
    (away vs home = 1 / home IRR), because "away teams get X % more cards" is the
    finding people ask about.
    """
    coefs = pd.read_csv(bias_dir / "model_coefficients.csv")
    periods = pd.read_csv(bias_dir / "home_effect_by_period.csv")

    def coef(model: str, term: str) -> pd.Series:
        row = coefs[(coefs["model"] == model) & (coefs["term"] == term)]
        if len(row) != 1:
            raise ValueError(f"expected one row for {model} / {term}, found {len(row)}")
        return row.iloc[0]

    rows = []

    def add(group, label, irr, lo, hi, p, n, note, order, flip=False):
        if flip:  # away vs home: invert the ratio and swap the interval ends
            irr, lo, hi = 1 / irr, 1 / hi, 1 / lo
        rows.append(
            {
                "Order": order,
                "Group": group,
                "Finding": label,
                "Ratio": irr,
                "Pct_vs_Expected": pct(irr),
                "CI_Low_Pct": pct(lo),
                "CI_High_Pct": pct(hi),
                "p_value": p,
                "Significant": "Yes" if p < 0.05 else "No",
                "N": int(n),
                "Note": note,
            }
        )

    c = coef("A1 side cards", "Is_Home")
    add("Home vs away", "Away teams, all seasons", c.IRR, c.CI_low, c.CI_high, c.p_value,
        c.n_obs, "Cards for the away side vs the home side, same baseline", 1, flip=True)
    for i, r in enumerate(periods.itertuples(), start=2):
        add("Home vs away", f"Away teams, {r.term}", r.IRR, r.CI_low, r.CI_high, r.p_value,
            r.n_obs, "Away side vs home side within this period", i, flip=True)

    c = coef("B4 core derbies only", "Is_Derby_Core")
    add("Fixture type", "Core derbies", c.IRR, c.CI_low, c.CI_high, c.p_value, c.n_obs,
        "Local and historic derbies vs other matches", 10)
    c = coef("B1 match base", "Is_Derby")
    add("Fixture type", "All derbies (incl. regional)", c.IRR, c.CI_low, c.CI_high, c.p_value,
        c.n_obs, "Wider derby list vs other matches", 11)
    c = coef("B1 match base", "Is_Top6")
    add("Fixture type", "Big Six v Big Six", c.IRR, c.CI_low, c.CI_high, c.p_value, c.n_obs,
        "Meetings between two Big Six clubs vs other matches", 12)
    c = coef("B2 full-time blowout", "Is_Blowout")
    add("Game state", "Blowouts (4+ goal margin at full time)", c.IRR, c.CI_low, c.CI_high,
        c.p_value, c.n_obs, "Ends a mismatch; partly reverse causation (cards can change scores)", 20)
    c = coef("B3 half-time blowout", "Is_HT_Blowout")
    add("Game state", "Already 3+ goals clear at half time", c.IRR, c.CI_low, c.CI_high,
        c.p_value, c.n_obs, "Cleaner test: margin known before the second half", 21)

    return pd.DataFrame(rows).sort_values("Order").reset_index(drop=True)


def referees(bias_dir: Path) -> pd.DataFrame:
    ref = pd.read_csv(bias_dir / "referee_effects.csv")
    ha = pd.read_csv(bias_dir / "referee_home_away.csv")
    out = pd.DataFrame(
        {
            "Referee": ref["Referee"],
            "Matches": ref["Matches"],
            "First_Match": ref["First"],
            "Last_Match": ref["Last"],
            "Cards_per_Match": ref["Cards_per_Match"],
            "Expected_per_Match": ref["Expected_per_Match"],
            "Fouls_per_Match": ref["Fouls_per_Match"],
            "Cards_per_Foul": ref["Cards_per_Foul"],
            "Reds": ref["Reds"],
            "Expected_Reds": ref["Expected_Reds"],
            "Raw_Pct_vs_Expected": pct(ref["Card_Ratio"]),
            "Shrunk_Pct_vs_Expected": pct(ref["Shrunk_Ratio"]),
            "Shrunk_CI_Low_Pct": pct(ref["Shrunk_CI_low"]),
            "Shrunk_CI_High_Pct": pct(ref["Shrunk_CI_high"]),
            "Extra_Cards_per_Match": ref["Shrunk_Extra_Cards_per_Match"],
            "q_value": ref["q_value"],
        }
    )

    def verdict(row) -> str:
        if row["q_value"] >= Q_LEVEL:
            return "Within normal range"
        return "Stricter than expected" if row["Raw_Pct_vs_Expected"] > 0 else "More lenient than expected"

    out["Verdict"] = out.apply(verdict, axis=1)
    ha = ha.rename(columns={"q_value": "Home_Away_q_value", "p_value": "Home_Away_p_value"})
    ha["Away_vs_Home_Gap_Pct"] = pct(ha["Away_vs_Home_Gap"])
    out = out.merge(
        ha[["Referee", "Away_vs_Home_Gap_Pct", "Home_Away_q_value"]], on="Referee", how="left",
        validate="one_to_one",
    )
    return out.sort_values("Shrunk_Pct_vs_Expected", ascending=False).reset_index(drop=True)


def pairs(bias_dir: Path) -> pd.DataFrame:
    p = pd.read_csv(bias_dir / "referee_team_pairs.csv")
    out = pd.DataFrame(
        {
            "Referee": p["Referee"],
            "Club": p["Team"],
            "Matches": p["Matches"],
            "Cards": p["Cards"],
            "Expected": p["Expected"],
            "Pct_vs_Expected": pct(p["Pair_Ratio"]),
            "p_value": p["p_value"],
            "q_value": p["q_value"],
        }
    )
    out["Raw_p_below_05"] = (out["p_value"] < 0.05).map({True: "Yes", False: "No"})
    out["Flagged_after_BH"] = (out["q_value"] < Q_LEVEL).map({True: "Yes", False: "No"})
    return out.sort_values(["Referee", "Club"]).reset_index(drop=True)


def build(bias_dir: Path = BIAS_DIR, out_dir: Path = OUT_DIR) -> dict[str, pd.DataFrame]:
    tables = {
        "headline_effects.csv": headline_effects(bias_dir),
        "referees.csv": referees(bias_dir),
        "referee_club_pairs.csv": pairs(bias_dir),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        df.round(4).to_csv(out_dir / name, index=False)
        print(f"wrote {name}: {len(df)} rows")
    return tables


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    build()
