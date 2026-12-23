"""Why are there more late goals since 2023/24? (follow-up to Stage 4A, 23 Dec 2026)

Goals after the 90th minute rose about 70 % from 2023/24, while second-half stoppage
time rose about 43 %. At the old scoring rate per stoppage minute, the extra minutes
explain a bit over half of the rise. This script looks at the rest, using the minute
and team of every goal in ESPN's match feed:

1. Score at 90 minutes. Is the per-minute rate higher in every kind of match (level,
   one-goal, two-plus), or only in some? A change in the mix of close games could also
   explain it.
2. Who scores the late goals: the team behind, level, or ahead at the moment of the goal.
3. How many matches had a different result at full time than at 90 minutes.
4. A match-level Poisson model: late goals ~ 2023/24 onwards + score state at 90',
   with log(stoppage minutes) as the exposure and standard errors clustered by season.
   This is POST HOC (added after seeing the season totals), so treat it as a check.

Run (in the Codespace, after the ESPN download):
    python src/analysis/late_goals.py --save
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from analysis.oddities_pens import TEAM_MAP  # noqa: E402
from analysis.var_espn import INPUT_FILE, RAW_DIR, REPO_ROOT, build_joined  # noqa: E402

RESULTS_DIR = REPO_ROOT / "results" / "late_goals"
REPORT_FILE = REPO_ROOT / "docs" / "late_goals_report.txt"
POST_FROM = "2023/24"


def goal_events(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Every goal (incl. own goals and penalties scored), in match order."""
    ev = pd.read_csv(raw_dir / "espn_events.csv")
    ev = ev[ev["result"].isin(["Goal", "Own Goal"])].copy()
    ev["team"] = ev["team"].replace(TEAM_MAP)
    return ev.sort_values(["game_id", "period", "minute"], kind="stable")


def scoring_side(goals: pd.DataFrame, matches: pd.DataFrame, own_goal_team_is_scorer: bool) -> pd.Series:
    """'H' or 'A' for each goal. ESPN may list an own goal under either club, so both
    readings are tried and the one that rebuilds more final scores is kept."""
    m = goals.merge(matches[["game_id", "HomeTeam", "AwayTeam"]], on="game_id", how="left")
    side = np.where(m["team"] == m["HomeTeam"], "H", np.where(m["team"] == m["AwayTeam"], "A", None))
    if not own_goal_team_is_scorer:
        og = (m["result"] == "Own Goal").to_numpy()
        side = np.where(og & (side == "H"), "A", np.where(og & (side == "A"), "H", side))
    return pd.Series(side, index=goals.index)


def add_states(goals: pd.DataFrame, matches: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    best = None
    for rule in (True, False):
        g = goals.assign(side=scoring_side(goals, matches, rule)).dropna(subset=["side"])
        fin = g.pivot_table(index="game_id", columns="side", values="minute", aggfunc="size", fill_value=0)
        fin = fin.reindex(columns=["H", "A"], fill_value=0)
        chk = matches.set_index("game_id")[["FTHG", "FTAG"]].join(fin, how="left").fillna(0)
        ok = int(((chk["H"] == chk["FTHG"]) & (chk["A"] == chk["FTAG"])).sum())
        if best is None or ok > best[1]:
            best = (rule, ok, g)
    rule, ok, g = best
    g = g.copy()
    g["H_before"] = g.groupby("game_id")["side"].transform(lambda s: (s == "H").cumsum().shift(fill_value=0))
    g["A_before"] = g.groupby("game_id")["side"].transform(lambda s: (s == "A").cumsum().shift(fill_value=0))
    margin = np.where(g["side"] == "H", g["H_before"] - g["A_before"], g["A_before"] - g["H_before"])
    g["Margin_Before"] = margin                      # scorer's lead just before the goal
    g["State"] = pd.cut(margin, [-99, -2, -1, 0, 1, 99], labels=["Behind by 2+", "Behind by 1", "Level",
                                                              "Ahead by 1", "Ahead by 2+"])
    notes = {"own_goal_rule": "team listed = scorer" if rule else "team listed = conceding club",
             "scores_rebuilt": ok, "matches": len(matches)}
    return g, notes


def match_table(df: pd.DataFrame, g: pd.DataFrame) -> pd.DataFrame:
    """One row per match: stoppage minutes, late goals, score margin at 90'."""
    by90 = g[g["minute"] <= 90].pivot_table(index="game_id", columns="side", values="minute",
                                            aggfunc="size", fill_value=0).reindex(columns=["H", "A"], fill_value=0)
    t = df[["game_id", "Season", "Added_2H", "Late_Goals", "FTHG", "FTAG"]].merge(by90, on="game_id", how="left").fillna({"H": 0, "A": 0})
    t["Result_Changed"] = np.sign(t["H"] - t["A"]) != np.sign(t["FTHG"] - t["FTAG"])
    gap = (t["H"] - t["A"]).abs()
    t["State_90"] = np.select([gap == 0, gap == 1], ["Level at 90'", "One-goal game at 90'"], "Two-plus at 90'")
    t["Post"] = (t["Season"] >= POST_FROM).astype(int)
    return t[t["Added_2H"].notna() & (t["Added_2H"] > 0)].copy()


def rates(t: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    r = t.groupby(by).agg(Matches=("game_id", "size"), Stoppage_Min=("Added_2H", "sum"),
                          Late_Goals=("Late_Goals", "sum")).reset_index()
    r["Goals_per_Match"] = r["Late_Goals"] / r["Matches"]
    r["Minutes_per_Goal"] = r["Stoppage_Min"] / r["Late_Goals"]
    r["Avg_Stoppage"] = r["Stoppage_Min"] / r["Matches"]
    return r


def poisson_check(t: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for label, formula in (("All matches", "Late_Goals ~ Post"),
                           ("Allowing for score at 90'", "Late_Goals ~ Post + C(State_90)")):
        m = smf.glm(formula, t, family=sm.families.Poisson(), offset=np.log(t["Added_2H"])).fit(
            cov_type="cluster", cov_kwds={"groups": pd.factorize(t["Season"])[0]})
        lo, hi = m.conf_int().loc["Post"]
        rows.append({"Model": label, "Rate_Ratio_Post": np.exp(m.params["Post"]),
                     "CI_Low": np.exp(lo), "CI_High": np.exp(hi), "p_value": m.pvalues["Post"]})
    return pd.DataFrame(rows)


def run(df: pd.DataFrame, raw_dir: Path = RAW_DIR) -> tuple[dict[str, pd.DataFrame], dict]:
    g, notes = add_states(goal_events(raw_dir), df)
    g = g.merge(df[["game_id", "Season"]], on="game_id")
    g["Era"] = np.where(g["Season"] >= POST_FROM, "2023/24 on", "Before 2023/24")
    t = match_table(df, g)
    t["Era"] = np.where(t["Post"] == 1, "2023/24 on", "Before 2023/24")
    late = g[g["minute"] > 90]
    who = (late.groupby(["Era", "State"], observed=False).size().rename("Late_Goals").reset_index())
    who["Share"] = who["Late_Goals"] / who.groupby("Era")["Late_Goals"].transform("sum")
    matches_per_era = t.groupby("Era").size()
    who["Per_Match"] = who["Late_Goals"] / who["Era"].map(matches_per_era)
    changed = t.groupby("Season").agg(Matches=("game_id", "size"), Late_Goals=("Late_Goals", "sum"),
                                      Results_Changed_After_90=("Result_Changed", "sum")).reset_index()
    out = {"rates_by_era": rates(t, ["Era"]), "rates_by_era_state90": rates(t, ["Era", "State_90"]),
           "rates_by_season": rates(t, ["Season"]), "late_goals_by_state": who,
           "result_changing_by_season": changed, "poisson_check": poisson_check(t)}
    return out, notes


def report(res: dict[str, pd.DataFrame], notes: dict) -> str:
    f = lambda d: d.to_string(index=False, float_format=lambda x: f"{x:.3f}")
    return "\n\n".join([
        "LATE GOALS FOLLOW-UP (post hoc, 23 Dec 2026)",
        f"Scores rebuilt from goal events: {notes['scores_rebuilt']} of {notes['matches']} matches "
        f"(own goals read as: {notes['own_goal_rule']})",
        "1. Late goals per stoppage minute, before and after 2023/24\n" + f(res["rates_by_era"]),
        "2. Same, split by the score at 90 minutes\n" + f(res["rates_by_era_state90"]),
        "3. Who scored the late goals (scorer's position just before the goal)\n" + f(res["late_goals_by_state"]),
        "4. Matches whose result changed after the 90th minute (per season)\n"
        + f(res["result_changing_by_season"]),
        "5. Poisson check: rate ratio for 2023/24 onwards, exposure = stoppage minutes, "
        "SEs clustered by season\n" + f(res["poisson_check"]),
    ])


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Late goals follow-up")
    p.add_argument("--save", action="store_true")
    a = p.parse_args(argv)
    if not INPUT_FILE.exists() or not (RAW_DIR / "espn_events.csv").exists():
        print("Missing data: needs data/processed/matches_xcards.csv and the ESPN download.")
        return 1
    df, _ = build_joined(INPUT_FILE)
    res, notes = run(df)
    text = report(res, notes)
    print(text)
    if a.save:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        for k, v in res.items():
            v.to_csv(RESULTS_DIR / f"{k}.csv", index=False)
        REPORT_FILE.write_text(text + "\n", encoding="utf-8")
        print(f"\nSaved to {RESULTS_DIR.relative_to(REPO_ROOT)}/ and {REPORT_FILE.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
