"""Stage 4, Part A: what did VAR really change? Penalties, red-card types and stoppage time.

Stage 2 tested VAR on Football-Data's columns (yellows, reds, fouls, home advantage).
Those files have no penalties, no stoppage time and no way to tell a second yellow from
a straight red. ESPN's match feed (already downloaded for the oddities hunt) has all
three, so this script runs the same interrupted time series (ITS) on them:

  Penalties            VAR should matter most here: it can award and cancel penalties.
  Straight reds        VAR can review these ...
  Second yellows       ... but NOT these. If VAR changed refereeing, straight reds should
                       move and second yellows should not. A built-in control.
  Stoppage time        The minute of the final whistle (ESPN's "End Regular Time" event,
                       e.g. 90'+6' = 6 minutes). Second half only: ESPN does not log the
                       end of the first half.
  Goals after 90 min   "Late drama": goals in second-half stoppage time.
  Home/away penalties  Did VAR or empty stadiums change the home side's penalty edge?

Run from the repository root (needs data/processed/matches_xcards.csv and the ESPN files
from src/download_espn.py):

    python src/analysis/var_espn.py            # print the report
    python src/analysis/var_espn.py --save     # ...and save tables to results/var_espn/
                                               #    and the report to docs/var_espn_report.txt

Method (fixed before running on the real data; see docs/decisions.md, 21 Dec 2026)
-------------------------------------------------------------------------------
Identical to Stage 2 (src/analysis/var_its.py), so results can sit side by side:
one long-run trend + a step for VAR (Aug 2019) + a step for empty stadiums
(Jun 2020 - May 2021) + a step for the 2023/24 rule changes, with month-of-season
effects, fixture controls and errors clustered by calendar month. Poisson for counts,
a linear model for minutes of stoppage time. Benjamini-Hochberg across the 12 headline
terms (VAR and empty-stadium steps for the five match outcomes and the home/away
penalty gap). Checks: placebo VAR dates (Aug 2016, Aug 2017) and the summer ranking
from Stage 2 (each known change against the 7 normal summers).

Important: the 2023/24 step covers TWO rule changes made the same summer, the dissent
crackdown and the instruction to add the exact time lost (goal celebrations,
substitutions, VAR checks). For stoppage time the 2023/24 step is mostly the second.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # so "analysis." imports work as a script
from analysis.bias_analysis import bh_qvalues
from analysis.oddities_pens import TEAM_MAP, join, load_espn
from analysis.var_its import (BOUNDARY_TYPES, CONTROLS, MAIN_TERMS, PLACEBO_BREAKS, SEASONALITY,
                              VAR_START, effect_table, fit_model, prepare)

REPO_ROOT = Path(__file__).resolve().parents[2]
INPUT_FILE = REPO_ROOT / "data" / "processed" / "matches_xcards.csv"
RAW_DIR = REPO_ROOT / "data" / "raw"
CACHE_DIR = RAW_DIR / "espn"
RESULTS_DIR = REPO_ROOT / "results" / "var_espn"
REPORT_FILE = REPO_ROOT / "docs" / "var_espn_report.txt"

# (label, column, family). Poisson for counts; linear model for minutes.
OUTCOMES = [
    ("Penalties", "Total_Pens", "poisson"),
    ("Straight reds", "Straight_Reds", "poisson"),
    ("Second yellows", "Second_Yellows", "poisson"),
    ("Stoppage time (2nd half)", "Added_2H", "ols"),
    ("Goals after 90 min", "Late_Goals", "poisson"),
]
SIDES_MODEL = "Home/away penalties"
HEADLINE_TERMS = ["VAR", "No_Crowd", "Is_Home:VAR", "Is_Home:No_Crowd"]
REVIEW_COUNTS = ["VAR_1H", "VAR_2H", "Goals_2H", "Subs_2H", "Cards_2H"]
REVIEW_SEASONS = ["2019/20", "2020/21"]     # ESPN logged VAR reviews fully only in these
RULE_2023 = "2023/24 rules (dissent crackdown + full added time)"
BOUNDARIES = {**BOUNDARY_TYPES, 2023: "2023/24 rule changes"}


# ---------------------------------------------------------------------------
# Reading ESPN key events
# ---------------------------------------------------------------------------

def _clock(clock: str | None) -> tuple[int | None, int]:
    m = re.match(r"\s*(\d+)'?\s*(?:\+\s*(\d+))?", clock or "")
    return (int(m.group(1)), int(m.group(2) or 0)) if m else (None, 0)


def _player(text: str | None) -> str | None:
    """ESPN card text: 'Name (Team) is shown the ...' or 'Second yellow card to Name (Team) ...'."""
    if not text or "(" not in text:
        return None
    head = text.split("(")[0]
    head = re.sub(r"(?i)^.*second yellow card to\s+", "", head)
    return head.strip().lower() or None


def match_extras(key_events: list[dict]) -> dict:
    """Straight reds and second yellows per team, plus second-half stoppage minutes.

    A red is a second yellow if the text says so, or the same player was booked earlier
    in the match. Stoppage time = the "+n" of the LAST "End Regular Time" event in the
    second half (ESPN sometimes repeats it); None if the match has no such event.
    Also counts, per half, the VAR review notes, and second-half goals, subs and cards
    (for the "how long does a review add?" model).
    """
    booked: set[tuple[str | None, str | None]] = set()
    teams: dict[str, dict[str, int]] = {}
    added = None
    counts = {"VAR_1H": 0, "VAR_2H": 0, "Goals_2H": 0, "Subs_2H": 0, "Cards_2H": 0}
    for k in key_events:
        kind, team = k.get("type") or "", TEAM_MAP.get(k.get("team"), k.get("team"))
        half = k.get("period")
        if kind.startswith("VAR") and half in (1, 2):
            counts[f"VAR_{half}H"] += 1
        elif half == 2:
            if kind.startswith(("Goal", "Own Goal", "Penalty - Scored")):
                counts["Goals_2H"] += 1
            elif kind == "Substitution":
                counts["Subs_2H"] += 1
            elif kind in ("Yellow Card", "Red Card"):
                counts["Cards_2H"] += 1
        if kind == "End Regular Time" and k.get("period") == 2:
            base, plus = _clock(k.get("clock"))
            if base is not None:
                added = plus
        if kind not in ("Yellow Card", "Red Card") or team is None:
            continue
        who = _player(k.get("text"))
        if kind == "Yellow Card":
            booked.add((team, who))
            continue
        second = "second yellow" in (k.get("text") or "").lower() or (who is not None and (team, who) in booked)
        t = teams.setdefault(team, {"Straight": 0, "Second": 0})
        t["Second" if second else "Straight"] += 1
    return {"teams": teams, "added_2h": added, **counts}


def load_extras(game_ids, cache_dir: Path = CACHE_DIR) -> pd.DataFrame:
    """One row per game: game_id, Added_2H, and a dict of red-card types per team."""
    rows = []
    for gid in sorted(set(int(g) for g in game_ids)):
        path = cache_dir / f"{gid}.json"
        if not path.exists():
            continue
        ex = match_extras(json.loads(path.read_text())["keyEvents"])
        rows.append({"game_id": gid, "Added_2H": ex["added_2h"], "teams": ex["teams"],
                     **{c: ex[c] for c in REVIEW_COUNTS}})
    return pd.DataFrame(rows, columns=["game_id", "Added_2H", "teams", *REVIEW_COUNTS])


def attach_extras(fd: pd.DataFrame, extras: pd.DataFrame) -> pd.DataFrame:
    """Add red-card types and stoppage time to the joined Football-Data + ESPN table."""
    out = fd.merge(extras, on="game_id", how="left")
    for side, team_col in (("H", "HomeTeam"), ("A", "AwayTeam")):
        get = lambda r, kind: (r["teams"] if isinstance(r["teams"], dict) else {}).get(r[team_col], {}).get(kind, 0)
        out[f"{side}Straight"] = out.apply(lambda r: get(r, "Straight"), axis=1).astype(int)
        out[f"{side}Second"] = out.apply(lambda r: get(r, "Second"), axis=1).astype(int)
    out["Total_Pens"] = out["HPens"] + out["APens"]
    out["Straight_Reds"] = out["HStraight"] + out["AStraight"]
    out["Second_Yellows"] = out["HSecond"] + out["ASecond"]
    out["Late_Goals"] = out["HLate"] + out["ALate"]
    out["Added_2H"] = pd.to_numeric(out["Added_2H"], errors="coerce")
    return out.drop(columns="teams")


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

def pen_sides(df: pd.DataFrame) -> pd.DataFrame:
    keep = ["Match_ID", "Season", "MatchDate", "Year_Month", "Season_Month", "Years", "VAR",
            "No_Crowd", "Dissent_Rule", "Is_Derby", "Is_Top6"]
    return pd.concat([df[keep].assign(Is_Home=1, Pens=df["HPens"]),
                      df[keep].assign(Is_Home=0, Pens=df["APens"])], ignore_index=True)


def _label(t: pd.DataFrame, family: str) -> pd.DataFrame:
    t = t.copy()
    if family == "ols":
        t["scale"] = "minutes"
    t["meaning"] = t["meaning"].str.replace("2023/24 dissent crackdown", RULE_2023, regex=False)
    return t


def its_effects(df: pd.DataFrame, sides: pd.DataFrame, terms: str = MAIN_TERMS) -> pd.DataFrame:
    tables = []
    for name, col, fam in OUTCOMES:
        data = df[df[col].notna()]
        tables.append(_label(effect_table(fit_model(name, col, fam,
                                                    f"{terms} + {SEASONALITY} + {CONTROLS}", data)), fam))
    fit = fit_model(SIDES_MODEL, "Pens", "poisson",
                    f"Is_Home * ({terms}) + {SEASONALITY} + Is_Derby + Is_Top6", sides)
    t = effect_table(fit)
    tables.append(_label(t[t["term"].str.startswith("Is_Home")], "poisson"))
    out = pd.concat(tables, ignore_index=True)
    head = out["term"].isin(HEADLINE_TERMS)
    out["q_value"] = np.nan
    out.loc[head, "q_value"] = bh_qvalues(out.loc[head, "p_value"].to_numpy())
    return out


def placebo(df: pd.DataFrame, sides: pd.DataFrame) -> pd.DataFrame:
    """Fake VAR dates inside the pre-VAR seasons. Should show nothing."""
    pre, pre_s = df[df["VAR"] == 0], sides[sides["VAR"] == 0]
    rows = []
    for brk in PLACEBO_BREAKS:
        fake = lambda d: d.assign(Fake_Break=(d["MatchDate"] >= pd.Timestamp(brk)).astype(int))
        for name, col, fam in OUTCOMES:
            data = fake(pre[pre[col].notna()])
            t = effect_table(fit_model(name, col, fam,
                                       f"Years + Fake_Break + {SEASONALITY} + {CONTROLS}", data))
            rows.append(_label(t[t["term"] == "Fake_Break"], fam).assign(fake_break=brk))
        t = effect_table(fit_model(SIDES_MODEL, "Pens", "poisson",
                                   f"Is_Home * (Years + Fake_Break) + {SEASONALITY} + Is_Derby + Is_Top6",
                                   fake(pre_s)))
        rows.append(t[t["term"] == "Is_Home:Fake_Break"].assign(fake_break=brk))
    return pd.concat(rows, ignore_index=True)


def summer_ranking(df: pd.DataFrame, sides: pd.DataFrame) -> pd.DataFrame:
    """Stage 2's CHECK 3: season levels, then each known summer's jump ranked against
    the 7 normal summers (p = rank / 8; the smallest possible p is 0.125)."""
    restart = (df["No_Crowd"] == 1) & (df["Season"] == "2019/20")
    df = df[~restart]
    sides = sides[~((sides["No_Crowd"] == 1) & (sides["Season"] == "2019/20"))]
    specs = [(name, col, fam, f"C(Season) + {SEASONALITY} + {CONTROLS}", df[df[col].notna()], "C(Season)[T.")
             for name, col, fam in OUTCOMES]
    specs.append((SIDES_MODEL, "Pens", "poisson", f"Is_Home * C(Season) + {SEASONALITY} + Is_Derby + Is_Top6",
                  sides, "Is_Home:C(Season)[T."))
    seasons = sorted(df["Season"].unique())
    rows = []
    for name, col, fam, rhs, data, prefix in specs:
        res = fit_model(name, col, fam, rhs, data).result
        level = np.array([0.0] + [res.params.get(f"{prefix}{s}]", np.nan) for s in seasons[1:]])
        for prev, cur, a, b in zip(seasons[:-1], seasons[1:], level[:-1], level[1:]):
            year = int(cur[:4])
            rows.append({"model": name, "summer": f"Summer {year}", "from_season": prev, "to_season": cur,
                         "boundary": BOUNDARIES.get(year, "Normal summer"),
                         "jump": (b - a) if fam == "ols" else 100 * (np.exp(b - a) - 1),
                         "scale": "minutes" if fam == "ols" else "% change"})
    out = pd.DataFrame(rows)
    out["rank"] = np.nan
    out["empirical_p"] = np.nan
    for _, g in out.groupby("model"):
        normal = g.loc[g["boundary"] == "Normal summer", "jump"].abs().to_numpy()
        for idx, row in g.iterrows():
            others = normal if row["boundary"] != "Normal summer" else normal[normal != abs(row["jump"])]
            bigger = int((others >= abs(row["jump"])).sum())
            out.loc[idx, "rank"] = bigger + 1
            out.loc[idx, "empirical_p"] = (bigger + 1) / (len(others) + 1)
    return out


def review_time(df: pd.DataFrame) -> pd.DataFrame:
    """How many minutes of second-half stoppage does one VAR review add?

    Only 2019/20 and 2020/21, the seasons ESPN logged reviews in full (the counts fade
    to zero after that). Linear model, one row per match:
        stoppage ~ second-half reviews + first-half reviews + second-half goals, subs
                   and cards + season + empty stadiums
    Goals, subs and cards stop at the main reasons for stoppage, so a review is not
    credited with the time its goal celebration took anyway. First-half reviews act as a
    NEGATIVE CONTROL: the second-half clock should not pay for them, so their coefficient
    should be near zero. If it isn't, "busy" matches simply run longer and the review
    estimate is inflated. Any review ESPN missed sits in the "no review" group and pulls
    the estimate towards zero, so treat it as a lower bound. Robust (HC1) errors.
    """
    if not set(REVIEW_COUNTS) <= set(df.columns):
        return pd.DataFrame()
    import statsmodels.formula.api as smf
    d = df[df["Season"].isin(REVIEW_SEASONS) & df["Added_2H"].notna()]
    res = smf.ols("Added_2H ~ VAR_2H + VAR_1H + Goals_2H + Subs_2H + Cards_2H + C(Season) + No_Crowd",
                  d).fit(cov_type="HC1")
    ci = res.conf_int()
    labels = {"VAR_2H": "Each second-half VAR review", "VAR_1H": "Each first-half review (should be ~0)",
              "Goals_2H": "Each second-half goal", "Subs_2H": "Each second-half substitution",
              "Cards_2H": "Each second-half card"}
    rows = [{"model": "Stoppage per event", "term": t, "meaning": m, "scale": "minutes",
             "estimate": res.params[t], "CI_low": ci.loc[t, 0], "CI_high": ci.loc[t, 1],
             "p_value": res.pvalues[t], "n_obs": int(res.nobs)} for t, m in labels.items()]
    with_review = d["VAR_2H"] > 0
    rows.append({"model": "Raw averages", "term": "with_review", "meaning":
                 f"Matches with a 2nd-half review: {with_review.sum()}, avg stoppage "
                 f"{d.loc[with_review, 'Added_2H'].mean():.2f} min vs {d.loc[~with_review, 'Added_2H'].mean():.2f} "
                 f"without ({(~with_review).sum()} matches)"})
    return pd.DataFrame(rows)


def season_table(df: pd.DataFrame) -> pd.DataFrame:
    """Plain per-season (and VAR period) averages: what fans would see. Dashboard input."""
    out = df.assign(_first=df["MatchDate"]).groupby(["Season", "VAR_Period"], sort=False).agg(
        Matches=("Match_ID", "size"), First=("_first", "min"),
        Pens=("Total_Pens", "mean"), Home_Pens=("HPens", "mean"), Away_Pens=("APens", "mean"),
        Straight_Reds=("Straight_Reds", "mean"), Second_Yellows=("Second_Yellows", "mean"),
        Added_2H=("Added_2H", "mean"), Late_Goals=("Late_Goals", "mean"),
        Total_Reds_FD=("Total_Reds", "mean")).reset_index()
    return out.sort_values("First").drop(columns="First").reset_index(drop=True)


# ---------------------------------------------------------------------------
# Run, report, save
# ---------------------------------------------------------------------------

@dataclass
class Results:
    effects: pd.DataFrame
    placebo: pd.DataFrame
    summers: pd.DataFrame
    seasons: pd.DataFrame
    reviews: pd.DataFrame = field(default_factory=pd.DataFrame)
    notes: dict = field(default_factory=dict)


def run(joined: pd.DataFrame, notes: dict | None = None, with_placebo: bool = True) -> Results:
    """joined: Football-Data matches with ESPN columns (HPens, APens, HLate, ALate,
    HStraight, AStraight, HSecond, ASecond, Added_2H, and the Total_* sums)."""
    df, prep_notes = prepare(joined)
    notes = {**(notes or {}), **prep_notes,
             "no_stoppage_minute": int(df["Added_2H"].isna().sum()),
             "red_mismatch_vs_football_data": int((df["Straight_Reds"] + df["Second_Yellows"]
                                                   != df["Total_Reds"]).sum())}
    sides = pen_sides(df)
    return Results(its_effects(df, sides), placebo(df, sides) if with_placebo else pd.DataFrame(),
                   summer_ranking(df, sides), season_table(df), review_time(df), notes)


def _fmt(row: pd.Series) -> str:
    q = f", q = {row['q_value']:.3f}" if pd.notna(row.get("q_value")) else ""
    if row["scale"] == "% change":
        val = f"{row['estimate']:+.1f}% (95% CI {row['CI_low']:+.1f} to {row['CI_high']:+.1f}"
    else:
        val = f"{row['estimate']:+.2f} min (95% CI {row['CI_low']:+.2f} to {row['CI_high']:+.2f}"
    return f"   {row['meaning']:<58} {val}; p = {row['p_value']:.3f}{q})"


def format_report(r: Results) -> str:
    n = r.notes
    out = ["STAGE 4A: WHAT DID VAR REALLY CHANGE? (penalties, red-card types, stoppage time)",
           "=" * 78,
           f"Matches analysed: {n.get('analysed')} (Football-Data matches matched to ESPN: "
           f"{n.get('matched', '?')} of {n.get('fd_matches', '?')})",
           f"Matches with no full-time minute: {n['no_stoppage_minute']}. "
           f"Matches where ESPN's red cards differ from Football-Data's: {n['red_mismatch_vs_football_data']}",
           "Counts: % change in the rate. Stoppage time: minutes per match.",
           "q = Benjamini-Hochberg adjusted p across the 12 headline VAR and crowd terms.", ""]
    for model in r.effects["model"].unique():
        out.append(f"{model}:")
        out += [_fmt(row) for _, row in r.effects[r.effects["model"] == model].iterrows()]
        out.append("")
    if not r.placebo.empty:
        out.append("CHECK 1: placebo VAR dates inside the pre-VAR seasons (should be nothing)")
        for _, row in r.placebo.iterrows():
            out.append(f"  {row['fake_break']} {row['model']:<25}{_fmt(row).strip()}")
        out.append(f"  Placebo terms with p < 0.05: {int((r.placebo['p_value'] < 0.05).sum())} "
                   f"of {len(r.placebo)} (about {0.05 * len(r.placebo):.1f} expected by chance)")
    s = r.summers
    out += ["", "CHECK 2: each known change against the 7 normal summers",
            "rank 1 = bigger than every normal summer; p = rank / 8"]
    for model in s["model"].unique():
        g = s[s["model"] == model]
        normal = g[g["boundary"] == "Normal summer"]["jump"]
        u = " min" if g["scale"].iloc[0] == "minutes" else "%"
        out.append(f"  {model}: normal summers {normal.min():+.2f}{u} to {normal.max():+.2f}{u}")
        for _, row in g[g["boundary"] != "Normal summer"].iterrows():
            out.append(f"     {row['boundary']:<22} {row['jump']:+.2f}{u}  rank {int(row['rank'])} of "
                       f"{len(normal) + 1}, p = {row['empirical_p']:.3f}")
    if not r.reviews.empty:
        out += ["", "CHECK 3: how much stoppage does a VAR review add? (2019/20 and 2020/21 only,",
                "the seasons ESPN logged reviews; missed reviews make this a lower bound)"]
        for _, row in r.reviews.iterrows():
            out.append(f"   {row['meaning']}" if row["model"] == "Raw averages" else _fmt(row))
    out += ["", "Season averages per match (no model):",
            r.seasons.to_string(index=False, float_format=lambda x: f"{x:.2f}")]
    return "\n".join(out)


def save(r: Results, results_dir: Path = RESULTS_DIR) -> None:
    results_dir.mkdir(parents=True, exist_ok=True)
    r.effects.to_csv(results_dir / "its_effects.csv", index=False)
    if not r.placebo.empty:
        r.placebo.to_csv(results_dir / "its_placebo.csv", index=False)
    r.summers.to_csv(results_dir / "summer_jumps.csv", index=False)
    r.seasons.to_csv(results_dir / "season_summary.csv", index=False)
    if not r.reviews.empty:
        r.reviews.to_csv(results_dir / "review_time.csv", index=False)


def build_joined(input_file: Path = INPUT_FILE, raw_dir: Path = RAW_DIR) -> tuple[pd.DataFrame, dict]:
    fd = pd.read_csv(input_file)
    fd["MatchDate"] = pd.to_datetime(fd["MatchDate"])
    matches, events = load_espn(raw_dir)
    joined, notes = join(fd, matches, events)
    joined = attach_extras(joined, load_extras(joined["game_id"], raw_dir / "espn"))
    joined["MatchDate"] = joined["MatchDate"].dt.strftime("%Y-%m-%d")
    return joined, notes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Stage 4A: VAR, penalties, red-card types, stoppage time")
    parser.add_argument("--input", type=Path, default=INPUT_FILE)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args(argv)
    if not args.input.exists() or not (RAW_DIR / "espn_matches.csv").exists():
        print("Missing data: needs data/processed/matches_xcards.csv and the ESPN download "
              "(python src/download_espn.py).")
        return 1
    joined, notes = build_joined(args.input)
    results = run(joined, notes)
    text = format_report(results)
    print(text)
    if args.save:
        save(results)
        REPORT_FILE.write_text(text + "\n", encoding="utf-8")
        print(f"\nSaved tables to {RESULTS_DIR.relative_to(REPO_ROOT)}/ and the report to "
              f"{REPORT_FILE.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
