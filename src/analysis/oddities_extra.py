"""Oddities hunt, part 3: the ideas not yet scanned, plus a "rarest for them" ranking.

Part 1 and 2 only promoted an oddity when luck would rarely give ANY club or
referee something as extreme ("Chance_anyone"). That hid stats that are very rare
for the club or referee involved (Spurs' away penalty drought: about 1 in 75 for
Spurs, but common for "some club"). This part adds new scans and then ranks EVERY
oddity from all three parts by "Chance_this_one", with "Chance_anyone" beside it.

New scans
  6. Card-free games       which referees have far more or fewer 0-card matches than
                           the teams' card habits predict; league trend by season;
                           longest league-wide run of matches with at least one card
  7. Favourite fixtures    the most repeated referee-club pairings, and how lopsided
                           each club's referee allocation is (descriptive only)
  8. Upset magnets         referees whose matches produce more or fewer upsets
                           (a side the odds gave < 25 % winning) than expected
 13. Comebacks/collapses   points won from behind at half time, and points thrown
                           away from ahead at half time, per club, vs expected
 14. Stoppage-time points  points each club gained or lost in second-half stoppage
                           time (score at 90' vs full time), vs expected
 15. Penalty conversion    share of penalties each club scored vs the league

Run from the repository root (needs data/processed/matches_xcards.csv and the ESPN
files from `python src/download_espn.py`):

    python src/analysis/oddities_extra.py           # print the report
    python src/analysis/oddities_extra.py --save    # ...and save results/oddities/extra_*.csv,
                                                    #    results/oddities/ranked_by_rarity.csv
                                                    #    and docs/oddities_extra_report.txt

How to read the ranking
-----------------------
With about 2,000 club/referee/pair checks across the three parts, luck alone should
give roughly 20 of them a "1 in 100 for them" result. So a 1-in-100 stat is a
genuine curiosity for that club (fine to post as a fact, with the number), but not
evidence that anything is going on. Only "Chance_anyone" < 5 % says that.
"""

from __future__ import annotations

import argparse
import glob
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # so "analysis." imports work when run as a script
from analysis.oddities import (INPUT_FILE, MIN_REF_MATCHES, N_SIMS, REPO_ROOT, RESULTS_DIR,
                               SURVIVE_AT, TOP_N, chunks, fmt_table, load, pct, tail_chances)
from analysis.oddities_pens import load_espn, join, share_scan

REPORT_FILE = REPO_ROOT / "docs" / "oddities_extra_report.txt"
SEED = 20261223
UPSET_P = 0.25            # a win by a side the odds gave less than 25 % is an "upset"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def implied(m: pd.DataFrame) -> pd.DataFrame:
    inv = 1 / m[["MktAvgH", "MktAvgD", "MktAvgA"]]
    p = inv.div(inv.sum(axis=1), axis=0)
    return p.rename(columns={"MktAvgH": "PH", "MktAvgD": "PD", "MktAvgA": "PA"})


def points(goals_for: np.ndarray, goals_against: np.ndarray) -> np.ndarray:
    return np.where(goals_for > goals_against, 3, np.where(goals_for == goals_against, 1, 0))


def poisson_side_model(m: pd.DataFrame, home_y: str, away_y: str) -> tuple[np.ndarray, np.ndarray]:
    """Expected goals per side from strength (odds), home and season (Poisson GLM)."""
    n = len(m)
    sides = pd.DataFrame({
        "y": np.concatenate([m[home_y].to_numpy(), m[away_y].to_numpy()]),
        "P_Win": np.concatenate([m["PH"].to_numpy(), m["PA"].to_numpy()]),
        "Is_Home": np.r_[np.ones(n), np.zeros(n)],
        "Season": np.concatenate([m["Season"].to_numpy()] * 2)})
    X = pd.get_dummies(sides["Season"], prefix="S", drop_first=True, dtype=float)
    X["P_Win"], X["P_Win_sq"], X["Is_Home"] = sides["P_Win"], sides["P_Win"] ** 2, sides["Is_Home"]
    X = sm.add_constant(X)
    mu = sm.GLM(sides["y"], X, family=sm.families.Poisson()).fit().predict(X).to_numpy()
    return mu[:n], mu[n:]


def club_matrix(m: pd.DataFrame, weights_home: np.ndarray, weights_away: np.ndarray):
    """Matrices that add up a per-match quantity for each club (home and away rows)."""
    clubs = np.array(sorted(set(m["HomeTeam"]) | set(m["AwayTeam"])))
    idx = {c: i for i, c in enumerate(clubs)}
    H = np.zeros((len(m), len(clubs)), dtype=np.float32)
    A = np.zeros_like(H)
    H[np.arange(len(m)), m["HomeTeam"].map(idx).to_numpy()] = weights_home
    A[np.arange(len(m)), m["AwayTeam"].map(idx).to_numpy()] = weights_away
    return clubs, H, A


def club_points_scan(m: pd.DataFrame, obs_h: np.ndarray, obs_a: np.ndarray, sim_fn, w_h: np.ndarray,
                     w_a: np.ndarray, n_sims: int, label: str) -> pd.DataFrame:
    """Per club: sum of a per-match stat over the rows where the weight is 1, vs simulations.

    sim_fn(size) -> (stat_home, stat_away), each sims x matches.
    """
    clubs, H, A = club_matrix(m, w_h, w_a)
    obs = obs_h @ H + obs_a @ A
    sims = []
    for size in chunks(n_sims):
        sh, sa = sim_fn(size)
        sims.append(sh.astype(np.float32) @ H + sa.astype(np.float32) @ A)
    sims = np.vstack(sims)
    exp, sd = sims.mean(axis=0), sims.std(axis=0)
    sd[sd == 0] = np.nan
    obs_z = (obs - exp) / sd
    sim_z = (sims - exp) / sd
    ok = ~np.isnan(obs_z)
    this_one, anyone = np.full(len(clubs), np.nan), np.full(len(clubs), np.nan)
    if ok.any():
        this_one[ok], anyone[ok] = tail_chances(obs_z[ok], sim_z[:, ok])
    out = pd.DataFrame({"Team": clubs, "Games": (H + A).sum(axis=0).astype(int),
                        label: obs, f"Expected_{label}": exp, "Z": obs_z,
                        "Chance_this_one": this_one, "Chance_anyone": anyone})
    out = out[out["Games"] > 0].dropna(subset=["Z"])
    out["Survives"] = out["Chance_anyone"] < SURVIVE_AT
    return out.sort_values("Z").reset_index(drop=True)


# ---------------------------------------------------------------------------
# 6. Card-free games
# ---------------------------------------------------------------------------

def card_free(m: pd.DataFrame, n_sims: int, rng: np.random.Generator) -> dict[str, pd.DataFrame]:
    d = m.dropna(subset=["xCards"]).copy()
    d = d[d["xCards"] > 0]
    p0 = np.exp(-d["xCards"])
    d["Clean"] = (d["Total_Cards"] == 0).astype(int)
    d["P_Clean"] = np.clip(p0 * d["Clean"].mean() / p0.mean(), 1e-6, 1 - 1e-6)
    d["One"] = 1
    games = d.groupby("Referee").size()
    r = d[d["Referee"].isin(games[games >= MIN_REF_MATCHES].index)]
    refs = share_scan(r, ["Referee"], "One", "Clean", "P_Clean", n_sims, rng)
    refs = refs.drop(columns=["Trials", "All_Games"]).rename(columns={
        "Observed": "Card_Free", "Expected": "Expected_Card_Free", "Share": "Card_Free_Share"})
    season = m.assign(Clean=(m["Total_Cards"] == 0).astype(int)).groupby("Season").agg(
        Matches=("Clean", "size"), Card_Free=("Clean", "sum")).reset_index()
    season["Card_Free_Share"] = season["Card_Free"] / season["Matches"]
    # longest run of consecutive league matches (in date order) that all had a card
    carded = (m.sort_values(["MatchDate", "Match_ID"])["Total_Cards"] > 0).to_numpy()
    best = run = 0
    for c in carded:
        run = run + 1 if c else 0
        best = max(best, run)
    season.attrs["longest_carded_run"] = best
    season.attrs["current_carded_run"] = run
    return {"extra_card_free_referees": refs, "extra_card_free_by_season": season}


# ---------------------------------------------------------------------------
# 7. Favourite fixtures (descriptive)
# ---------------------------------------------------------------------------

def favourite_fixtures(m: pd.DataFrame) -> dict[str, pd.DataFrame]:
    sides = pd.concat([m[["Referee", "HomeTeam"]].rename(columns={"HomeTeam": "Team"}),
                       m[["Referee", "AwayTeam"]].rename(columns={"AwayTeam": "Team"})])
    pairs = sides.groupby(["Referee", "Team"]).size().rename("Games").reset_index()
    club_games = sides.groupby("Team").size()
    ref_share = sides.groupby("Referee").size() / len(sides)
    pairs["Club_Games"] = pairs["Team"].map(club_games)
    pairs["Share_of_Club_Games"] = pairs["Games"] / pairs["Club_Games"]
    pairs["Expected_if_random"] = pairs["Club_Games"] * pairs["Referee"].map(ref_share)
    pairs = pairs.sort_values("Games", ascending=False).reset_index(drop=True)
    # busy referees who (almost) never took a given club, despite many chances
    ref_games = m.groupby("Referee").size()
    busy = ref_games[ref_games >= 150].index
    full = pd.MultiIndex.from_product([busy, club_games[club_games >= 150].index], names=["Referee", "Team"])
    never = pairs.set_index(["Referee", "Team"])["Games"].reindex(full, fill_value=0).reset_index()
    never["Expected_if_random"] = never["Team"].map(club_games) * never["Referee"].map(ref_share)
    never = never[never["Games"] <= 2].sort_values("Expected_if_random", ascending=False).reset_index(drop=True)
    return {"extra_favourite_fixtures": pairs, "extra_rare_pairings": never}


# ---------------------------------------------------------------------------
# 8. Upset magnets
# ---------------------------------------------------------------------------

def upsets(m: pd.DataFrame, n_sims: int, rng: np.random.Generator) -> dict[str, pd.DataFrame]:
    d = m.copy()
    home_win, away_win = d["FTHG"] > d["FTAG"], d["FTHG"] < d["FTAG"]
    d["Upset"] = ((home_win & (d["PH"] < UPSET_P)) | (away_win & (d["PA"] < UPSET_P))).astype(int)
    d["P_Upset"] = np.where(d["PH"] < UPSET_P, d["PH"], 0) + np.where(d["PA"] < UPSET_P, d["PA"], 0)
    d["One"] = 1
    games = d.groupby("Referee").size()
    r = d[d["Referee"].isin(games[games >= MIN_REF_MATCHES].index) & (d["P_Upset"] > 0)]
    refs = share_scan(r.assign(P_Upset=r["P_Upset"].clip(1e-6, 1 - 1e-6)), ["Referee"], "One", "Upset",
                      "P_Upset", n_sims, rng)
    refs = refs.rename(columns={"Trials": "Mismatches", "Observed": "Upsets", "Expected": "Expected_Upsets",
                                "Share": "Upset_Share", "Expected_Share": "Expected_Share"})
    refs["Games"] = refs["Referee"].map(games)
    win_p = np.where(home_win, d["PH"], np.where(away_win, d["PA"], np.nan))
    biggest = d.assign(Winner_Chance=win_p).dropna(subset=["Winner_Chance"]).nsmallest(15, "Winner_Chance")
    biggest = biggest[["MatchDate", "HomeTeam", "AwayTeam", "FTHG", "FTAG", "Referee", "Winner_Chance"]]
    return {"extra_upset_referees": refs, "extra_biggest_upsets": biggest.reset_index(drop=True)}


# ---------------------------------------------------------------------------
# 13. Comebacks and collapses from half time
# ---------------------------------------------------------------------------

def comebacks(m: pd.DataFrame, n_sims: int, rng: np.random.Generator) -> dict[str, pd.DataFrame]:
    d = m.dropna(subset=["HTHG", "HTAG"]).reset_index(drop=True)
    d = d.assign(SHH=d["FTHG"] - d["HTHG"], SHA=d["FTAG"] - d["HTAG"])
    mu_h, mu_a = poisson_side_model(d, "SHH", "SHA")
    hth, hta = d["HTHG"].to_numpy(), d["HTAG"].to_numpy()
    behind_h, behind_a = (hth < hta).astype(np.float32), (hta < hth).astype(np.float32)
    ahead_h, ahead_a = behind_a, behind_h

    def sim(size):
        fh = hth + rng.poisson(mu_h, size=(size, len(d)))
        fa = hta + rng.poisson(mu_a, size=(size, len(d)))
        return points(fh, fa), points(fa, fh)

    ph, pa = points(d["FTHG"].to_numpy(), d["FTAG"].to_numpy()), points(d["FTAG"].to_numpy(), d["FTHG"].to_numpy())
    won = club_points_scan(d, ph, pa, sim, behind_h, behind_a, n_sims, "Points_From_Behind")
    rng2 = np.random.default_rng(rng.integers(1 << 32))

    def sim_dropped(size):
        fh = hth + rng2.poisson(mu_h, size=(size, len(d)))
        fa = hta + rng2.poisson(mu_a, size=(size, len(d)))
        return 3 - points(fh, fa), 3 - points(fa, fh)

    lost = club_points_scan(d, 3 - ph, 3 - pa, sim_dropped, ahead_h, ahead_a, n_sims, "Points_Dropped_From_Ahead")
    return {"extra_comebacks": won, "extra_collapses": lost}


# ---------------------------------------------------------------------------
# 14. Stoppage-time points
# ---------------------------------------------------------------------------

def stoppage_points(m: pd.DataFrame, n_sims: int, rng: np.random.Generator) -> pd.DataFrame:
    d = m.reset_index(drop=True)
    g90h, g90a = (d["FTHG"] - d["HLate"]).to_numpy(), (d["FTAG"] - d["ALate"]).to_numpy()
    mu_h, mu_a = poisson_side_model(d, "HLate", "ALate")
    p90h, p90a = points(g90h, g90a), points(g90a, g90h)
    obs_h = points(d["FTHG"].to_numpy(), d["FTAG"].to_numpy()) - p90h
    obs_a = points(d["FTAG"].to_numpy(), d["FTHG"].to_numpy()) - p90a

    def sim(size):
        fh = g90h + rng.poisson(mu_h, size=(size, len(d)))
        fa = g90a + rng.poisson(mu_a, size=(size, len(d)))
        return points(fh, fa) - p90h, points(fa, fh) - p90a

    ones = np.ones(len(d), dtype=np.float32)
    return club_points_scan(d, obs_h, obs_a, sim, ones, ones, n_sims, "Stoppage_Time_Points")


# ---------------------------------------------------------------------------
# 15. Penalty conversion
# ---------------------------------------------------------------------------

def pen_conversion(events: pd.DataFrame, joined: pd.DataFrame, n_sims: int,
                   rng: np.random.Generator) -> pd.DataFrame:
    pens = events[(events["situation"] == "Penalty") & events["game_id"].isin(joined["game_id"])]
    pens = pens.merge(joined[["game_id", "Season"]], on="game_id")
    pens = pens.assign(Scored=(pens["result"] == "Goal").astype(int), One=1)
    rate = pens.groupby("Season")["Scored"].mean()
    pens["P"] = pens["Season"].map(rate)
    out = share_scan(pens.rename(columns={"team": "Team"}), ["Team"], "One", "Scored", "P", n_sims, rng,
                     min_games=10)
    out["Survives"] &= out["Z"].notna()          # a club with no spread to test can't survive
    return out.rename(columns={"Trials": "Penalties", "Observed": "Scored", "Share": "Conversion",
                               "Expected_Share": "League_Conversion"})


# ---------------------------------------------------------------------------
# Ranking across all parts
# ---------------------------------------------------------------------------

def ranked_by_rarity(results_dir: Path = RESULTS_DIR) -> pd.DataFrame:
    rows = []
    for f in sorted(glob.glob(str(results_dir / "*.csv"))):
        name = Path(f).stem
        if name == "ranked_by_rarity":
            continue
        t = pd.read_csv(f)
        if "Chance_this_one" not in t:
            continue
        for _, r in t.iterrows():
            who = " / ".join(str(r[c]) for c in ("Unit", "Team", "Referee", "Season") if c in t and pd.notna(r[c]))
            rows.append({"Scan": name, "Who": who, "Chance_this_one": r["Chance_this_one"],
                         "Chance_anyone": r["Chance_anyone"],
                         "Still_Going": bool(r["Still_Going"]) if "Still_Going" in t else None})
    out = pd.DataFrame(rows).sort_values(["Chance_this_one", "Chance_anyone"]).reset_index(drop=True)
    out.attrs["n_checks"] = len(out)
    return out


# ---------------------------------------------------------------------------
# Run and report
# ---------------------------------------------------------------------------

def run(fd: pd.DataFrame, matches: pd.DataFrame, events: pd.DataFrame, n_sims: int = N_SIMS,
        seed: int = SEED) -> tuple[dict[str, pd.DataFrame], dict]:
    rng = np.random.default_rng(seed)
    joined, notes = join(fd, matches, events)
    m = joined.join(implied(joined)).dropna(subset=["PH", "PA"]).reset_index(drop=True)
    res = {}
    res.update(card_free(m, n_sims, rng))
    res.update(favourite_fixtures(m))
    res.update(upsets(m, n_sims, rng))
    res.update(comebacks(m, n_sims, rng))
    res["extra_stoppage_points"] = stoppage_points(m, n_sims, rng)
    res["extra_pen_conversion"] = pen_conversion(events, joined, n_sims, rng)
    return res, notes


def report(res: dict[str, pd.DataFrame], ranked: pd.DataFrame | None) -> str:
    out = ["ODDITIES HUNT, PART 3 (new scans + everything ranked by rarity for the club/ref)",
           f"Survives = Chance_anyone < {SURVIVE_AT:.0%}.", ""]
    s = res["extra_card_free_by_season"]
    out += ["6a. CARD-FREE MATCHES BY SEASON", fmt_table(s, ["Season", "Matches", "Card_Free", "Card_Free_Share"]),
            f"    Longest run of consecutive league matches that all had a card: "
            f"{s.attrs['longest_carded_run']} (run at the end of the data: {s.attrs['current_carded_run']})", ""]
    r = res["extra_card_free_referees"]
    cols = ["Referee", "Games", "Card_Free", "Expected_Card_Free", "Chance_this_one", "Chance_anyone"]
    out += ["6b. REFEREES' CARD-FREE MATCHES vs EXPECTED", "    Most:", fmt_table(r.tail(TOP_N).iloc[::-1], cols),
            "    Fewest:", fmt_table(r.head(TOP_N), cols), ""]
    f = res["extra_favourite_fixtures"]
    out += ["7a. MOST REPEATED REFEREE-CLUB PAIRINGS",
            fmt_table(f.head(12), ["Referee", "Team", "Games", "Club_Games", "Share_of_Club_Games", "Expected_if_random"]),
            "7b. BUSY REFEREES (150+ games) WHO (ALMOST) NEVER TOOK A BUSY CLUB (150+ games)",
            "    Usually the conflict-of-interest rule (refs don't take clubs near where they live or support).",
            fmt_table(res["extra_rare_pairings"].head(12), ["Referee", "Team", "Games", "Expected_if_random"]), ""]
    u = res["extra_upset_referees"]
    cols = ["Referee", "Games", "Mismatches", "Upsets", "Expected_Upsets", "Chance_this_one", "Chance_anyone"]
    out += [f"8a. UPSET MAGNETS (wins by a side the odds gave < {UPSET_P:.0%})",
            "    Most upsets vs expected:", fmt_table(u.tail(TOP_N).iloc[::-1], cols),
            "    Fewest:", fmt_table(u.head(TOP_N), cols),
            "8b. BIGGEST UPSETS BY THE ODDS", fmt_table(res["extra_biggest_upsets"],
            ["MatchDate", "HomeTeam", "AwayTeam", "FTHG", "FTAG", "Referee", "Winner_Chance"]), ""]
    for key, label, col in (("extra_comebacks", "13a. POINTS WON FROM BEHIND AT HALF TIME", "Points_From_Behind"),
                            ("extra_collapses", "13b. POINTS THROWN AWAY FROM AHEAD AT HALF TIME", "Points_Dropped_From_Ahead"),
                            ("extra_stoppage_points", "14. POINTS GAINED (+) OR LOST (-) IN SECOND-HALF STOPPAGE TIME", "Stoppage_Time_Points")):
        t = res[key]
        cols = ["Team", "Games", col, f"Expected_{col}", "Chance_this_one", "Chance_anyone"]
        out += [label, "    Highest:", fmt_table(t.tail(TOP_N).iloc[::-1], cols),
                "    Lowest:", fmt_table(t.head(TOP_N), cols), ""]
    p = res["extra_pen_conversion"]
    cols = ["Team", "Penalties", "Scored", "Conversion", "League_Conversion", "Chance_this_one", "Chance_anyone"]
    out += ["15. PENALTY CONVERSION BY CLUB (10+ penalties)", "    Worst:", fmt_table(p.head(TOP_N), cols),
            "    Best:", fmt_table(p.tail(TOP_N).iloc[::-1], cols), ""]
    if ranked is not None:
        n = ranked.attrs["n_checks"]
        k1 = int((ranked["Chance_this_one"] < 0.01).sum())
        out += [f"RANKED BY RARITY FOR THAT CLUB / REFEREE (all three parts, {n} checks)",
                f"    {k1} checks are rarer than 1 in 100 for the club/ref; luck alone would give about {n // 100}.",
                "    So each is a genuine curiosity for them, but the set as a whole is what chance predicts.",
                fmt_table(ranked.head(40), ["Scan", "Who", "Chance_this_one", "Chance_anyone", "Still_Going"]), ""]
    out += ["SURVIVORS IN PART 3 (Chance_anyone < 5%):"]
    n = 0
    for name, t in res.items():
        if "Survives" in t:
            for _, row in t[t["Survives"]].iterrows():
                who = " / ".join(str(row[c]) for c in ("Team", "Referee") if c in row)
                out.append(f"  {name}: {who}  (Chance_anyone {pct(row['Chance_anyone'])})")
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
    matches, events = load_espn()
    res, notes = run(load(args.input), matches, events, n_sims=args.sims)
    ranked = None
    if args.save:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        for name, t in res.items():
            t.to_csv(RESULTS_DIR / f"{name}.csv", index=False)
        ranked = ranked_by_rarity()
        ranked.to_csv(RESULTS_DIR / "ranked_by_rarity.csv", index=False)
    text = report(res, ranked)
    print(text)
    if args.save:
        REPORT_FILE.write_text(text + "\n")
        print(f"\nSaved tables to {RESULTS_DIR.relative_to(REPO_ROOT)}/ and the report to "
              f"{REPORT_FILE.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
