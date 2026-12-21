"""Stage 4, Part B: the official verdicts. Do the KMI panel's error counts back up our findings?

The Premier League's Key Match Incidents (KMI) panel (three ex-players or coaches, one
Premier League and one PGMOL representative) judges every key decision. Its verdicts are
not released as data, so the counts were copied by hand from published articles into
data/reference/kmi/ (sources in its README). Small samples: a sense check, not proof.

    python src/analysis/kmi_check.py           # print the report
    python src/analysis/kmi_check.py --save    # ...and save docs/kmi_report.txt + results/kmi/

Questions
---------
1. "VAR luck" by club (2024/25 + 2025/26, 43 VAR errors). Is any club's balance of
   errors for and against further from 50:50 than luck produces? Each club's errors are
   treated as coin flips (for or against), and the most lopsided club is compared with
   the most lopsided club in 10,000 simulated pairs of seasons (look-elsewhere check).
2. Big Six vs the rest: do VAR errors favour the big clubs?
3. Home vs away (2024/25, the season with a full error list): do errors favour home sides?
4. Referees (2024/25): are referees our Stage 1 model calls strict or lenient also the
   ones with more panel-confirmed errors? Spearman correlation, referees with 10+ games.

Method fixed before running: see docs/decisions.md (21 Dec 2026).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

REPO_ROOT = Path(__file__).resolve().parents[2]
KMI_DIR = REPO_ROOT / "data" / "reference" / "kmi"
REF_FILE = REPO_ROOT / "results" / "bias" / "referee_effects.csv"
RESULTS_DIR = REPO_ROOT / "results" / "kmi"
REPORT_FILE = REPO_ROOT / "docs" / "kmi_report.txt"
BIG_SIX = {"Arsenal", "Chelsea", "Liverpool", "Man City", "Man United", "Tottenham"}
N_SIMS = 10_000
SEED = 20261221
MIN_GAMES = 10


def club_luck(clubs: pd.DataFrame, n_sims: int = N_SIMS, seed: int = SEED) -> tuple[pd.DataFrame, dict]:
    """Pool seasons per club; exact two-sided binomial p for for-vs-against; max-|net| check."""
    t = clubs.groupby("club")[["var_for", "var_against"]].sum()
    t["n"] = t["var_for"] + t["var_against"]
    t["net"] = t["var_for"] - t["var_against"]
    t["p_value"] = [stats.binomtest(int(f), int(n), 0.5).pvalue if n else 1.0
                    for f, n in zip(t["var_for"], t["n"])]
    t = t.sort_values(["net", "var_for"], ascending=False)
    rng = np.random.default_rng(seed)
    sims = rng.binomial(t["n"].to_numpy()[None, :].repeat(n_sims, 0), 0.5)
    sim_max = np.abs(2 * sims - t["n"].to_numpy()).max(axis=1)
    obs_max = int(t["net"].abs().max())
    return t.reset_index(), {"max_abs_net": obs_max,
                             "chance_some_club_this_lopsided": float((sim_max >= obs_max).mean())}


def big_six(clubs: pd.DataFrame) -> dict:
    b = clubs[clubs["club"].isin(BIG_SIX)]
    f, a = int(b["var_for"].sum()), int(b["var_against"].sum())
    return {"for": f, "against": a, "p_value": stats.binomtest(f, f + a, 0.5).pvalue}


def home_away(errors: pd.DataFrame) -> dict:
    home = int((errors["benefited"] == errors["home"]).sum())
    n = len(errors)
    return {"home_benefited": home, "away_benefited": n - home,
            "p_value": stats.binomtest(home, n, 0.5).pvalue}


def referee_link(acc: pd.DataFrame, refs: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    a = acc[acc["games"] >= MIN_GAMES].copy()
    a["error_rate"] = a["errors"] / a["kmis"]
    m = a.merge(refs[["Referee", "Matches", "Shrunk_Ratio"]], on="Referee", how="inner")
    rho, p = stats.spearmanr(m["Shrunk_Ratio"], m["error_rate"]) if len(m) >= 5 else (np.nan, np.nan)
    # Do referees differ in panel accuracy more than luck? Chi-square on errors vs correct calls.
    table = np.column_stack([a["errors"], a["kmis"] - a["errors"]])
    chi2, p_het, dof, _ = stats.chi2_contingency(table)
    return m.sort_values("Shrunk_Ratio", ascending=False), {
        "n_refs": len(m), "spearman_rho": rho, "p_value": p, "het_refs": len(a),
        "het_chi2": chi2, "het_dof": dof, "het_p": p_het,
        "overall_rate": a["errors"].sum() / a["kmis"].sum()}


def report(luck, luck_note, b6, ha, refm, ref_note, ref_errors_2526) -> str:
    out = ["STAGE 4B: KEY MATCH INCIDENTS PANEL (sense check, small samples)", "=" * 64,
           f"VAR errors used: {int(luck['var_for'].sum())} (2024/25: 18, 2025/26: 25)", "",
           "1. VAR LUCK BY CLUB (errors in favour minus errors against, both seasons)"]
    for _, r in luck.iterrows():
        out.append(f"   {r['club']:<15} for {int(r['var_for'])}  against {int(r['var_against'])}  "
                   f"net {int(r['net']):+d}  (p = {r['p_value']:.2f})")
    out += [f"   Most lopsided club: net {luck_note['max_abs_net']:+d}. Luck makes SOME club at least this "
            f"lopsided {100 * luck_note['chance_some_club_this_lopsided']:.0f}% of the time.", "",
            f"2. BIG SIX: {b6['for']} VAR errors in their favour, {b6['against']} against "
            f"(p = {b6['p_value']:.2f}).",
            f"   On-field referee errors 2025/26: Big Six {ref_errors_2526['for']} for, "
            f"{ref_errors_2526['against']} against (p = {ref_errors_2526['p_value']:.2f}).", "",
            f"3. HOME vs AWAY (2024/25): {ha['home_benefited']} errors helped the home side, "
            f"{ha['away_benefited']} the away side (p = {ha['p_value']:.2f}).", "",
            f"4. REFEREES (2024/25, {MIN_GAMES}+ games, in Stage 1's baseline): {ref_note['n_refs']} referees. "
            f"Spearman rho between Stage 1 strictness and panel error rate = {ref_note['spearman_rho']:+.2f} "
            f"(p = {ref_note['p_value']:.2f}).",
            f"   Do referees differ in accuracy more than luck? {ref_note['het_refs']} referees, overall "
            f"{100 * ref_note['overall_rate']:.1f}% of KMIs wrong; chi-square = {ref_note['het_chi2']:.1f} on "
            f"{ref_note['het_dof']} df, p = {ref_note['het_p']:.2f}.",
            refm[["Referee", "Shrunk_Ratio", "games", "kmis", "errors", "error_rate"]]
            .to_string(index=False, float_format=lambda x: f"{x:.3f}")]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Stage 4B: KMI panel sense check")
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args(argv)
    clubs = pd.read_csv(KMI_DIR / "club_errors.csv")
    errors = pd.read_csv(KMI_DIR / "var_errors_2024_25.csv")
    acc = pd.read_csv(KMI_DIR / "referee_accuracy_2024_25.csv")
    refs = pd.read_csv(REF_FILE)
    luck, luck_note = club_luck(clubs)
    c26 = clubs[clubs["season"] == "2025/26"]
    b26 = c26[c26["club"].isin(BIG_SIX)]
    rf, ra = int(b26["ref_for"].sum()), int(b26["ref_against"].sum())
    ref_errors = {"for": rf, "against": ra, "p_value": stats.binomtest(rf, rf + ra, 0.5).pvalue}
    refm, ref_note = referee_link(acc, refs)
    text = report(luck, luck_note, big_six(clubs), home_away(errors), refm, ref_note, ref_errors)
    print(text)
    if args.save:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        luck.to_csv(RESULTS_DIR / "club_var_luck.csv", index=False)
        refm.to_csv(RESULTS_DIR / "referee_kmi_vs_strictness.csv", index=False)
        REPORT_FILE.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
