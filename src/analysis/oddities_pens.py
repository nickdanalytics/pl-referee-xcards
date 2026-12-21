"""Oddities hunt, part 2: penalties and stoppage-time goals (ESPN + Football-Data).

  9. Penalty droughts    longest run of home games / away games without being given
                         a penalty, per club
 10. Penalty referees    referees who give many or few penalties, who give a big
                         share to home sides, and club-referee pairs (N >= 8) where a
                         club gets far more or fewer penalties than expected
 11. Penalties conceded  clubs that concede far fewer (or more) penalties at home or
                         away than expected, plus the longest runs without conceding one
 12. Late drama          goals after the 90th minute, per club (scored, conceded) and
                         per referee (all goals in their games)

Run from the repository root, after `python src/download_espn.py`:

    python src/analysis/oddities_pens.py           # print the report
    python src/analysis/oddities_pens.py --save    # ...and save results/oddities/pens_*.csv
                                                   #    and docs/oddities_pens_report.txt

What "expected" means here
--------------------------
Good teams win more penalties (they spend more time in the opposition box) and
concede fewer. So a raw "fewest penalties conceded" table mostly re-ranks the league
by strength, which every fan already knows. Instead, every side in every match gets
an EXPECTED number of penalties from a simple count model: how strong the bookies
thought the side was (win probability from the odds), whether it was at home, and
the season (VAR changed penalty numbers). An oddity is a club or referee far from
THAT expectation.

The luck test is the same as part 1 (see src/analysis/oddities.py): thousands of
simulated histories with nothing odd going on; "Chance_anyone" is the honest
look-elsewhere number and an oddity survives only if it is below 5 %.

ESPN lists penalties scored and missed as key events, so a penalty "given" here means
a penalty taken. A goal counts as "late" when ESPN's clock shows 90'+ (minute > 90).
Referees come from Football-Data (ESPN's referee field is only a cross-check).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # so "analysis." imports work when run as a script
from analysis.oddities import (INPUT_FILE, MIN_PAIR_MATCHES, MIN_REF_MATCHES, N_SIMS,
                               REPO_ROOT, RESULTS_DIR, SURVIVE_AT, TOP_N, chunks,
                               drought_scan, fmt_table, load, pct, tail_chances)

RAW_DIR = REPO_ROOT / "data" / "raw"
REPORT_FILE = REPO_ROOT / "docs" / "oddities_pens_report.txt"
SEED = 20261222
LATE_MINUTE = 90          # a goal with minute > 90 = scored in second-half stoppage time

# ESPN team names -> Football-Data team names (only those that differ)
TEAM_MAP = {
    "Manchester City": "Man City", "Manchester United": "Man United",
    "Newcastle United": "Newcastle", "Nottingham Forest": "Nott'm Forest",
    "Queens Park Rangers": "QPR", "West Bromwich Albion": "West Brom",
    "Wolverhampton Wanderers": "Wolves", "Sheffield Utd": "Sheffield United",
    "Leeds United": "Leeds", "Leicester City": "Leicester", "Norwich City": "Norwich",
    "Cardiff City": "Cardiff", "Hull City": "Hull", "Stoke City": "Stoke",
    "Swansea City": "Swansea", "Ipswich Town": "Ipswich", "Luton Town": "Luton",
    "Huddersfield Town": "Huddersfield", "Brighton & Hove Albion": "Brighton",
    "West Ham United": "West Ham", "Tottenham Hotspur": "Tottenham",
    "AFC Bournemouth": "Bournemouth",
}


# ---------------------------------------------------------------------------
# Loading and joining
# ---------------------------------------------------------------------------

def load_espn(raw_dir: Path = RAW_DIR) -> tuple[pd.DataFrame, pd.DataFrame]:
    matches = pd.read_csv(raw_dir / "espn_matches.csv")
    events = pd.read_csv(raw_dir / "espn_events.csv")
    # VAR reviews ("VAR - Penalty Awarded" etc.) are notes about a decision, not the
    # penalty itself, which ESPN lists separately as scored / saved / missed.
    events = events[~events["type"].str.startswith("VAR")]
    matches["date"] = pd.to_datetime(matches["date"]).dt.tz_localize(None)
    for col in ("home_team", "away_team"):
        matches[col] = matches[col].replace(TEAM_MAP)
    events["team"] = events["team"].replace(TEAM_MAP)
    return matches, events


def join(fd: pd.DataFrame, matches: pd.DataFrame, events: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Add penalty and late-goal counts per side to the Football-Data matches.

    Matched on home team + away team + season-start year (each pairing happens once
    a season at each ground), which survives ESPN dates being in UTC.
    """
    def season_start(d: pd.Series) -> pd.Series:
        return np.where(d.dt.month >= 7, d.dt.year, d.dt.year - 1)

    fd = fd.copy()
    fd["Start"] = season_start(fd["MatchDate"])
    m = matches.assign(Start=season_start(matches["date"]))
    m = m[["game_id", "date", "home_team", "away_team", "home_goals", "away_goals", "Start"]]
    n_fd = len(fd)
    fd = fd.merge(m, how="left", left_on=["HomeTeam", "AwayTeam", "Start"],
                  right_on=["home_team", "away_team", "Start"])
    # ESPN sometimes lists one fixture twice (e.g. a postponed or abandoned game and
    # its replay). Keep the ESPN entry whose score matches Football-Data's, then the
    # one closest in date, so each Football-Data match appears exactly once.
    n_rows = len(fd)
    fd["_score_ok"] = ((pd.to_numeric(fd["home_goals"], errors="coerce") == fd["FTHG"]) &
                       (pd.to_numeric(fd["away_goals"], errors="coerce") == fd["FTAG"]))
    fd["_days"] = (fd["date"] - fd["MatchDate"]).abs().dt.days
    fd = (fd.sort_values(["Match_ID", "_score_ok", "_days"], ascending=[True, False, True])
            .drop_duplicates("Match_ID").sort_values(["MatchDate", "Match_ID"]))
    notes = {"fd_matches": n_fd, "matched": int(fd["game_id"].notna().sum()),
             "duplicates_dropped": n_rows - len(fd),
             "score_mismatches": int((fd["game_id"].notna() & ~fd["_score_ok"]).sum()),
             "source_teams_not_in_fd": sorted(
                 set(m["home_team"]) - set(fd["HomeTeam"]))}
    fd = fd[fd["game_id"].notna()].copy()
    fd["game_id"] = fd["game_id"].astype(int)

    pens = events[events["situation"] == "Penalty"]
    goals = events[events["result"] == "Goal"]
    late = goals[goals["minute"] > LATE_MINUTE]

    def count(ev, team_col_value):
        return ev.groupby(["game_id", "team"]).size().rename(team_col_value)

    for side, team_col in (("H", "HomeTeam"), ("A", "AwayTeam")):
        key = pd.MultiIndex.from_arrays([fd["game_id"], fd[team_col]])
        fd[f"{side}Pens"] = count(pens, "n").reindex(key).fillna(0).to_numpy().astype(int)
        fd[f"{side}Goals_US"] = count(goals, "n").reindex(key).fillna(0).to_numpy().astype(int)
        fd[f"{side}Late"] = count(late, "n").reindex(key).fillna(0).to_numpy().astype(int)
    notes["penalties"] = int(fd["HPens"].sum() + fd["APens"].sum())
    notes["late_goals"] = int(fd["HLate"].sum() + fd["ALate"].sum())
    notes["max_minute"] = int(events["minute"].max())
    return fd.reset_index(drop=True), notes


def to_sides(fd: pd.DataFrame) -> pd.DataFrame:
    """Two rows per match from each club's point of view, with odds-based strength."""
    inv = 1 / fd[["MktAvgH", "MktAvgD", "MktAvgA"]]
    p = inv.div(inv.sum(axis=1), axis=0)
    common = ["Match_ID", "Season", "MatchDate", "Referee"]
    home = fd[common].assign(Team=fd["HomeTeam"], Opponent=fd["AwayTeam"], Is_Home=1,
                             P_Win=p["MktAvgH"], P_Lose=p["MktAvgA"],
                             Pens_For=fd["HPens"], Pens_Against=fd["APens"],
                             Goals_For=fd["HGoals_US"], Goals_Against=fd["AGoals_US"],
                             Late_For=fd["HLate"], Late_Against=fd["ALate"])
    away = fd[common].assign(Team=fd["AwayTeam"], Opponent=fd["HomeTeam"], Is_Home=0,
                             P_Win=p["MktAvgA"], P_Lose=p["MktAvgH"],
                             Pens_For=fd["APens"], Pens_Against=fd["HPens"],
                             Goals_For=fd["AGoals_US"], Goals_Against=fd["HGoals_US"],
                             Late_For=fd["ALate"], Late_Against=fd["HLate"])
    sides = pd.concat([home, away], ignore_index=True).dropna(subset=["P_Win"])
    return sides.sort_values(["MatchDate", "Match_ID", "Is_Home"]).reset_index(drop=True)


def expected_pens(sides: pd.DataFrame) -> pd.DataFrame:
    """Expected penalties won per side: Poisson GLM on strength, home and season."""
    s = sides.copy()
    X = pd.get_dummies(s["Season"], prefix="S", drop_first=True, dtype=float)
    X["P_Win"] = s["P_Win"]
    X["P_Win_sq"] = s["P_Win"] ** 2
    X["Is_Home"] = s["Is_Home"]
    X = sm.add_constant(X)
    fit = sm.GLM(s["Pens_For"], X, family=sm.families.Poisson()).fit()
    s["xPens_For"] = fit.predict(X)
    # the opponent's expected penalties = expected penalties conceded by this side
    opp = s[["Match_ID", "Is_Home", "xPens_For"]].assign(Is_Home=1 - s["Is_Home"])
    s = s.merge(opp.rename(columns={"xPens_For": "xPens_Against"}), on=["Match_ID", "Is_Home"])
    return s.sort_values(["MatchDate", "Match_ID", "Is_Home"]).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Generic count tests
# ---------------------------------------------------------------------------

def count_scan(table: pd.DataFrame, units: list[str], obs_col: str, mu_col: str,
               n_sims: int, rng: np.random.Generator, min_games: int = 0) -> pd.DataFrame:
    """Observed vs expected counts per unit; luck model: Poisson with the expected rate."""
    g = table.groupby(units)
    out = g.agg(Games=(obs_col, "size"), Observed=(obs_col, "sum"),
                Expected=(mu_col, "sum")).reset_index()
    keep = out["Games"] >= min_games
    code = g.ngroup().to_numpy()
    remap = -np.ones(len(out), dtype=int)
    remap[keep.to_numpy()] = np.arange(keep.sum())
    out = out[keep].reset_index(drop=True)
    member = remap[code]
    rows = member >= 0
    member, mu = member[rows], table[mu_col].to_numpy()[rows]
    exp = out["Expected"].to_numpy()
    sd = np.sqrt(exp)
    obs_z = (out["Observed"].to_numpy() - exp) / sd
    sim_z = []
    for size in chunks(n_sims):
        y = rng.poisson(mu, size=(size, len(mu)))
        tot = np.stack([np.bincount(member, weights=y[i], minlength=len(out)) for i in range(size)])
        sim_z.append((tot - exp) / sd)
    this_one, anyone = tail_chances(obs_z, np.vstack(sim_z))
    out["Ratio"] = out["Observed"] / out["Expected"]
    out["Z"] = obs_z
    out["Chance_this_one"] = this_one
    out["Chance_anyone"] = anyone
    out["Survives"] = out["Chance_anyone"] < SURVIVE_AT
    return out.sort_values("Z").reset_index(drop=True)


def share_scan(table: pd.DataFrame, units: list[str], trials_col: str, success_col: str,
               p_col: str, n_sims: int, rng: np.random.Generator, min_games: int = 0) -> pd.DataFrame:
    """Share of trials that are successes per unit vs expected chance p per row.

    Luck model: each row's successes ~ Binomial(trials, p). E.g. late goals out of all
    goals, or home penalties out of all penalties.
    """
    t = table[table[trials_col] > 0]
    g = t.groupby(units)
    t = t.assign(_exp=t[trials_col] * t[p_col], _var=t[trials_col] * t[p_col] * (1 - t[p_col]))
    out = t.groupby(units).agg(Games=(trials_col, "size"), Trials=(trials_col, "sum"),
                               Observed=(success_col, "sum"), Expected=("_exp", "sum"),
                               Var=("_var", "sum")).reset_index()
    games = table.groupby(units).size().rename("All_Games").reset_index()
    out = out.merge(games, on=units)
    keep = (out["All_Games"] >= min_games).to_numpy()
    code = g.ngroup().to_numpy()
    remap = -np.ones(len(out), dtype=int)
    remap[keep] = np.arange(keep.sum())
    out = out[keep].reset_index(drop=True)
    member = remap[code]
    rows = member >= 0
    member = member[rows]
    n = t[trials_col].to_numpy()[rows].astype(int)
    p = t[p_col].to_numpy()[rows]
    exp, sd = out["Expected"].to_numpy(), np.sqrt(out["Var"].to_numpy())
    obs_z = (out["Observed"].to_numpy() - exp) / sd
    sim_z = []
    for size in chunks(n_sims):
        y = rng.binomial(n, p, size=(size, len(n)))
        tot = np.stack([np.bincount(member, weights=y[i], minlength=len(out)) for i in range(size)])
        sim_z.append((tot - exp) / sd)
    this_one, anyone = tail_chances(obs_z, np.vstack(sim_z))
    out["Share"] = out["Observed"] / out["Trials"]
    out["Expected_Share"] = out["Expected"] / out["Trials"]
    out["Z"] = obs_z
    out["Chance_this_one"] = this_one
    out["Chance_anyone"] = anyone
    out["Survives"] = out["Chance_anyone"] < SURVIVE_AT
    return out.drop(columns="Var").sort_values("Z").reset_index(drop=True)


# ---------------------------------------------------------------------------
# The four oddities
# ---------------------------------------------------------------------------

def penalty_droughts(s: pd.DataFrame, n_sims: int, rng: np.random.Generator) -> pd.DataFrame:
    """9 + 11: longest runs without winning / conceding a penalty, home and away.

    All four kinds are scanned as ONE family, so the look-elsewhere check covers
    every club x {won, conceded} x {home, away}.
    """
    parts = []
    for kind, col, mu in (("won", "Pens_For", "xPens_For"), ("conceded", "Pens_Against", "xPens_Against")):
        for venue, flag in (("home", 1), ("away", 0)):
            part = s[s["Is_Home"] == flag].assign(
                Unit=lambda d: d["Team"] + f", {kind} {venue}",
                Event=lambda d: d[col] > 0, P=lambda d: 1 - np.exp(-d[mu]))
            parts.append(part)
    t = pd.concat(parts).sort_values("MatchDate").reset_index(drop=True)
    return drought_scan(t, "Unit", t["Event"].to_numpy(), t["P"].to_numpy(), n_sims, rng)


def penalty_counts(s: pd.DataFrame, n_sims: int, rng: np.random.Generator) -> pd.DataFrame:
    """11 (and 9): penalties won / conceded, home / away, vs expected, per club."""
    parts = []
    for kind, col, mu in (("won", "Pens_For", "xPens_For"), ("conceded", "Pens_Against", "xPens_Against")):
        for venue, flag in (("home", 1), ("away", 0)):
            parts.append(s[s["Is_Home"] == flag].assign(
                Unit=lambda d: d["Team"] + f", {kind} {venue}", Obs=s[col], Mu=s[mu]))
    t = pd.concat(parts, ignore_index=True)
    return count_scan(t, ["Unit"], "Obs", "Mu", n_sims, rng)


def penalty_referees(s: pd.DataFrame, n_sims: int, rng: np.random.Generator) -> dict[str, pd.DataFrame]:
    """10: referees' penalty rates, home share, and club-referee pairs."""
    s = s.copy()
    games = s.groupby("Referee")["Match_ID"].nunique()
    refs = games[games >= MIN_REF_MATCHES].index
    r = s[s["Referee"].isin(refs)]
    rate = count_scan(r, ["Referee"], "Pens_For", "xPens_For", n_sims, rng)
    rate["Games"] = rate["Referee"].map(games)
    # home share: one row per match, trials = all penalties, success = home penalties
    home = r[r["Is_Home"] == 1].assign(
        Total=lambda d: d["Pens_For"] + d["Pens_Against"],
        P_Home=lambda d: d["xPens_For"] / (d["xPens_For"] + d["xPens_Against"]))
    share = share_scan(home, ["Referee"], "Total", "Pens_For", "P_Home", n_sims, rng)
    share = share.rename(columns={"Trials": "Penalties", "Observed": "Home_Penalties",
                                  "Share": "Home_Share", "Expected_Share": "Expected_Home_Share"})
    share["Games"] = share["Referee"].map(games)
    # pairs: expected = side's expected x referee's overall ratio
    ratio = s.groupby("Referee")["Pens_For"].sum() / s.groupby("Referee")["xPens_For"].sum()
    s["Mu_Ref"] = s["xPens_For"] * s["Referee"].map(ratio)
    pairs = count_scan(s, ["Referee", "Team"], "Pens_For", "Mu_Ref", n_sims, rng,
                       min_games=MIN_PAIR_MATCHES)
    return {"pens_referee_rates": rate, "pens_referee_home_share": share,
            "pens_referee_club_pairs": pairs}


def late_goals(s: pd.DataFrame, n_sims: int, rng: np.random.Generator) -> dict[str, pd.DataFrame]:
    """12: share of goals scored after the 90th minute, by club and by referee.

    Expected share = the league's share of goals that came after 90' that season
    (stoppage time got much longer from 2023/24).
    """
    season_share = s.groupby("Season")["Late_For"].sum() / s.groupby("Season")["Goals_For"].sum()
    s = s.assign(P_Late=s["Season"].map(season_share))
    scored = share_scan(s, ["Team"], "Goals_For", "Late_For", "P_Late", n_sims, rng)
    conceded = share_scan(s, ["Team"], "Goals_Against", "Late_Against", "P_Late", n_sims, rng)
    games = s.groupby("Referee")["Match_ID"].nunique()
    r = s[s["Referee"].isin(games[games >= MIN_REF_MATCHES].index)]
    refs = share_scan(r, ["Referee"], "Goals_For", "Late_For", "P_Late", n_sims, rng)
    refs["Games"] = refs["Referee"].map(games)
    for t in (scored, conceded, refs):
        t.rename(columns={"Trials": "Goals", "Observed": "Late_Goals",
                          "Share": "Late_Share", "Expected_Share": "League_Late_Share"}, inplace=True)
    return {"late_goals_scored": scored, "late_goals_conceded": conceded,
            "late_goals_referees": refs}


def run(fd: pd.DataFrame, matches: pd.DataFrame, events: pd.DataFrame,
        n_sims: int = N_SIMS, seed: int = SEED) -> tuple[dict[str, pd.DataFrame], dict]:
    rng = np.random.default_rng(seed)
    joined, notes = join(fd, matches, events)
    s = expected_pens(to_sides(joined))
    res = {"pens_droughts": penalty_droughts(s, n_sims, rng),
           "pens_club_counts": penalty_counts(s, n_sims, rng)}
    res.update(penalty_referees(s, n_sims, rng))
    res.update(late_goals(s, n_sims, rng))
    return res, notes


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def report(res: dict[str, pd.DataFrame], notes: dict) -> str:
    out = ["ODDITIES HUNT, PART 2 (penalties and late goals; ESPN + Football-Data)",
           f"Matched {notes['matched']} of {notes['fd_matches']} matches. "
           f"Penalties {notes['penalties']}, goals after 90' {notes['late_goals']}, "
           f"latest minute recorded {notes['max_minute']}.",
           f"ESPN team names not matched: {notes['source_teams_not_in_fd'] or 'none'}. "
           f"Matched games whose ESPN score differs from Football-Data: {notes['score_mismatches']}. "
           f"Duplicate ESPN listings dropped: {notes['duplicates_dropped']}.",
           f"Survives = Chance_anyone < {SURVIVE_AT:.0%}. Expected penalties allow for team "
           "strength (odds), home/away and season.", ""]
    d = res["pens_droughts"]
    cols = ["Unit", "Games", "Events_In_Data", "Longest_Run", "Run_From", "Run_To",
            "Still_Going", "Chance_this_one", "Chance_anyone"]
    out += ["9/11a. LONGEST RUNS WITHOUT A PENALTY (won or conceded, home or away; one family)",
            f"    Luck alone typically gives someone a run of {d['Typical_Longest_Anyone'].iloc[0]} games.",
            fmt_table(d.head(2 * TOP_N), cols), ""]
    still = d[d["Still_Going"]].head(TOP_N)
    out += ["    Droughts still going at the end of the data:", fmt_table(still, cols), ""]
    c = res["pens_club_counts"]
    cols = ["Unit", "Games", "Observed", "Expected", "Ratio", "Chance_this_one", "Chance_anyone"]
    out += ["9/11b. PENALTIES WON / CONCEDED vs EXPECTED, per club and venue",
            "    Far fewer than expected:", fmt_table(c.head(TOP_N), cols),
            "    Far more than expected:", fmt_table(c.tail(TOP_N).iloc[::-1], cols), ""]
    r = res["pens_referee_rates"]
    cols = ["Referee", "Games", "Observed", "Expected", "Ratio", "Chance_this_one", "Chance_anyone"]
    out += [f"10a. REFEREES' PENALTY RATE (N >= {MIN_REF_MATCHES})",
            "    Fewest vs expected:", fmt_table(r.head(TOP_N), cols),
            "    Most vs expected:", fmt_table(r.tail(TOP_N).iloc[::-1], cols), ""]
    h = res["pens_referee_home_share"]
    cols = ["Referee", "Games", "Penalties", "Home_Penalties", "Home_Share",
            "Expected_Home_Share", "Chance_this_one", "Chance_anyone"]
    out += ["10b. SHARE OF A REFEREE'S PENALTIES GIVEN TO THE HOME SIDE",
            "    Most home-heavy:", fmt_table(h.tail(TOP_N).iloc[::-1], cols),
            "    Most away-heavy:", fmt_table(h.head(TOP_N), cols), ""]
    p = res["pens_referee_club_pairs"]
    cols = ["Team", "Referee", "Games", "Observed", "Expected", "Chance_this_one", "Chance_anyone"]
    out += [f"10c. CLUB-REFEREE PAIRS (N >= {MIN_PAIR_MATCHES}), penalties won vs expected",
            "    Fewest:", fmt_table(p.head(TOP_N), cols),
            "    Most:", fmt_table(p.tail(TOP_N).iloc[::-1], cols), ""]
    for name, label, unit in (("late_goals_scored", "12a. LATE GOALS SCORED (after 90')", "Team"),
                              ("late_goals_conceded", "12b. LATE GOALS CONCEDED (after 90')", "Team"),
                              ("late_goals_referees", "12c. LATE GOALS IN EACH REFEREE'S GAMES", "Referee")):
        t = res[name]
        cols = [unit, "Games", "Goals", "Late_Goals", "Late_Share", "League_Late_Share",
                "Chance_this_one", "Chance_anyone"]
        out += [label, "    Highest late share:", fmt_table(t.tail(TOP_N).iloc[::-1], cols),
                "    Lowest late share:", fmt_table(t.head(TOP_N), cols), ""]
    out += ["SURVIVORS (Chance_anyone < 5%):"]
    n = 0
    for name, t in res.items():
        for _, row in t[t["Survives"]].iterrows():
            label = " / ".join(str(row[c]) for c in ("Unit", "Team", "Referee") if c in row)
            out.append(f"  {name}: {label}  (Chance_anyone {pct(row['Chance_anyone'])})")
            n += 1
    if n == 0:
        out.append("  none")
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--input", type=Path, default=INPUT_FILE)
    parser.add_argument("--sims", type=int, default=N_SIMS)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    for f in (args.input, RAW_DIR / "espn_matches.csv", RAW_DIR / "espn_events.csv"):
        if not f.exists():
            print(f"Missing {f}. See data/raw/README.md.")
            return 1
    matches, events = load_espn()
    res, notes = run(load(args.input), matches, events, n_sims=args.sims)
    text = report(res, notes)
    print(text)
    if args.save:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        for name, t in res.items():
            t.to_csv(RESULTS_DIR / f"{name}.csv", index=False)
        REPORT_FILE.write_text(text + "\n")
        print(f"\nSaved {len(res)} tables to {RESULTS_DIR.relative_to(REPO_ROOT)}/ "
              f"and the report to {REPORT_FILE.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
