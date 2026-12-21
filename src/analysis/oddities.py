"""Oddities hunt, part 1: quirky, shareable stats from the Football-Data files.

Finds five kinds of oddity and asks of each one: "could plain luck do this?"

  1. Red card droughts   longest run of games a club went without a red card,
                         and a referee went without showing one
  2. Bogey referees      clubs whose results under one referee are far better or
                         worse than the bookies' odds said (N >= 8 games)
  3. Always/never booked clubs booked in (almost) every game under one referee, or
                         hardly ever, given their usual card count and that
                         referee's usual strictness (N >= 8 games)
  4. One-way reds        referees whose red cards went mostly to one side,
                         home or away (referees with N >= 30 games)
  5. Getting away with it club-seasons with the most (or fewest) fouls per yellow

Run from the repository root:

    python src/analysis/oddities.py           # print the report
    python src/analysis/oddities.py --save    # ...and save results/oddities/*.csv
                                              #    and docs/oddities_report.txt

Ruling out luck, in plain terms
-------------------------------
Every oddity is checked by SIMULATION. We replay the 12 seasons thousands of times
in a computer, where nothing odd is going on: each club gets the league's usual
red-card rate, each result happens with the probability the odds gave it, and so
on. Then we count how often the fake histories produce something as extreme.

Two numbers come out for each oddity:

* Chance_this_one: how often luck alone gives THIS club (or referee, or pair)
  something this extreme. Small = odd for them.
* Chance_anyone: how often luck alone gives ANY club (or referee, or pair) in
  the whole league something this extreme. This is the honest number. With 20
  clubs, 30 referees and 400 pairs, something will look strange by accident;
  this "look-elsewhere" check asks whether the oddity beats that.

An oddity SURVIVES when Chance_anyone < 5 %. Those are the ones worth posting.
An oddity with a small Chance_this_one but a large Chance_anyone is a fun fact
that luck explains: fine as trivia, but not as a claim about referees.

Simulations use a fixed seed, so the numbers are the same every run.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
INPUT_FILE = REPO_ROOT / "data" / "processed" / "matches_xcards.csv"
RESULTS_DIR = REPO_ROOT / "results" / "oddities"
REPORT_FILE = REPO_ROOT / "docs" / "oddities_report.txt"

MIN_REF_MATCHES = 30      # project rule: referee baselines need N >= 30
MIN_PAIR_MATCHES = 8      # project rule: referee-vs-club pairs need N >= 8
SURVIVE_AT = 0.05         # Chance_anyone below this = survives
N_SIMS = 5000
CHUNK = 500               # simulations per batch (keeps memory small)
SEED = 20261221
TOP_N = 8                 # rows shown per oddity in the printed report


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def load(path: Path = INPUT_FILE) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["MatchDate"] = pd.to_datetime(df["MatchDate"])
    df = df.dropna(subset=["Referee", "HR", "AR", "HY", "AY", "FTHG", "FTAG"])
    return df.sort_values(["MatchDate", "Match_ID"]).reset_index(drop=True)


def to_sides(df: pd.DataFrame) -> pd.DataFrame:
    """Two rows per match, one per club, from that club's point of view."""
    common = ["Match_ID", "Season", "MatchDate", "Referee"]
    home = df[common].assign(
        Team=df["HomeTeam"], Opponent=df["AwayTeam"], Is_Home=1, Match_Row=df.index,
        Yellows=df["HY"], Reds=df["HR"], Fouls=df["HF"],
        Goals_For=df["FTHG"], Goals_Against=df["FTAG"],
        xCards_Side=df.get("xCards_Home"))
    away = df[common].assign(
        Team=df["AwayTeam"], Opponent=df["HomeTeam"], Is_Home=0, Match_Row=df.index,
        Yellows=df["AY"], Reds=df["AR"], Fouls=df["AF"],
        Goals_For=df["FTAG"], Goals_Against=df["FTHG"],
        xCards_Side=df.get("xCards_Away"))
    sides = pd.concat([home, away], ignore_index=True)
    sides["Cards"] = sides["Yellows"] + sides["Reds"]
    return sides.sort_values(["MatchDate", "Match_ID", "Is_Home"]).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Shared simulation helpers
# ---------------------------------------------------------------------------

def longest_quiet_run(events: np.ndarray) -> np.ndarray:
    """Longest run of consecutive False values along the last axis.

    events: bool array (..., n), True = something happened (e.g. a red card).
    """
    events = np.atleast_2d(events)
    run = np.zeros(events.shape[0], dtype=np.int32)
    best = np.zeros(events.shape[0], dtype=np.int32)
    for j in range(events.shape[1]):
        run = np.where(events[:, j], 0, run + 1)
        np.maximum(best, run, out=best)
    return best


def run_details(events: np.ndarray, dates: pd.Series) -> dict:
    """Length, start and end date of the longest quiet run, and whether it is still going."""
    best_len, best_end, run = 0, -1, 0
    for j, e in enumerate(events):
        run = 0 if e else run + 1
        if run > best_len:
            best_len, best_end = run, j
    if best_len == 0:
        return {"Longest_Run": 0, "Run_From": None, "Run_To": None, "Still_Going": False}
    start = best_end - best_len + 1
    return {"Longest_Run": best_len,
            "Run_From": dates.iloc[start].date().isoformat(),
            "Run_To": dates.iloc[best_end].date().isoformat(),
            "Still_Going": best_end == len(events) - 1}


def tail_chances(obs_z: np.ndarray, sim_z: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Two-sided chances from simulated z-scores (sims x units).

    Chance_this_one: share of sims where that unit's |z| >= its observed |z|.
    Chance_anyone:   share of sims where the LARGEST |z| over all units >= observed |z|.
    The +1s stop a chance from ever being reported as exactly 0.
    """
    obs = np.abs(obs_z)
    sim = np.abs(sim_z)
    n = sim.shape[0]
    this_one = ((sim >= obs - 1e-12).sum(axis=0) + 1) / (n + 1)
    sim_max = sim.max(axis=1)
    anyone = ((sim_max[:, None] >= obs[None, :] - 1e-12).sum(axis=0) + 1) / (n + 1)
    return this_one, anyone


def chunks(n_sims: int):
    done = 0
    while done < n_sims:
        size = min(CHUNK, n_sims - done)
        yield size
        done += size


def drought_scan(table: pd.DataFrame, unit_col: str, events: np.ndarray, probs: np.ndarray,
                 n_sims: int, rng: np.random.Generator) -> pd.DataFrame:
    """Longest run without an event for every unit (club, referee...), with chance tests.

    table must be sorted by date. events: True where the event happened (row-aligned
    with table); probs: chance of the event in that row under the luck model.
    """
    rows, sim_best = [], []
    for unit, idx in table.groupby(unit_col).indices.items():
        idx = np.sort(idx)
        det = run_details(events[idx], table["MatchDate"].iloc[idx])
        det.update({unit_col: unit, "Games": len(idx), "Events_In_Data": int(events[idx].sum())})
        rows.append(det)
        p = probs[idx]
        best = np.concatenate([longest_quiet_run(rng.random((size, len(idx))) < p)
                               for size in chunks(n_sims)])
        sim_best.append(best)
    out = pd.DataFrame(rows)
    sim_best = np.column_stack(sim_best)                    # sims x units
    obs = out["Longest_Run"].to_numpy()
    out["Chance_this_one"] = ((sim_best >= obs).sum(axis=0) + 1) / (n_sims + 1)
    sim_max = sim_best.max(axis=1)
    out["Chance_anyone"] = ((sim_max[:, None] >= obs[None, :]).sum(axis=0) + 1) / (n_sims + 1)
    out["Typical_Longest_Anyone"] = int(np.median(sim_max))
    out["Survives"] = out["Chance_anyone"] < SURVIVE_AT
    first = [unit_col, "Games", "Events_In_Data"]
    out = out[first + [c for c in out.columns if c not in first]]
    return out.sort_values("Longest_Run", ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------------------
# 1. Red card droughts
# ---------------------------------------------------------------------------

def red_droughts(df: pd.DataFrame, sides: pd.DataFrame, n_sims: int,
                 rng: np.random.Generator) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Longest run without a red, for every club (received) and referee (shown).

    Luck model: every club has the league's red-card rate FOR THAT SEASON (so the
    2023/24 dissent crackdown is allowed for), every referee likewise per match.
    """
    side_red = sides["Reds"] > 0
    p_side = side_red.groupby(sides["Season"]).transform("mean").to_numpy()
    match_red = (df["HR"] + df["AR"]) > 0
    p_match = match_red.groupby(df["Season"]).transform("mean").to_numpy()

    clubs = drought_scan(sides, "Team", side_red.to_numpy(), p_side, n_sims, rng)
    refs = drought_scan(df, "Referee", match_red.to_numpy(), p_match, n_sims, rng)
    return clubs, refs


# ---------------------------------------------------------------------------
# 2. Bogey referees (results vs the odds)
# ---------------------------------------------------------------------------

def bogey_referees(df: pd.DataFrame, n_sims: int, rng: np.random.Generator) -> pd.DataFrame:
    """Points each club took under each referee vs the points the odds expected."""
    odds = df[["MktAvgH", "MktAvgD", "MktAvgA"]]
    ok = odds.notna().all(axis=1) & (odds > 1).all(axis=1)
    m = df[ok].reset_index(drop=True)
    inv = 1 / m[["MktAvgH", "MktAvgD", "MktAvgA"]].to_numpy()
    probs = inv / inv.sum(axis=1, keepdims=True)                 # margin removed
    result = np.select([m["FTHG"] > m["FTAG"], m["FTHG"] == m["FTAG"]], [0, 1], 2)

    # One row per club per match, pointing at the match row
    home = pd.DataFrame({"Row": m.index, "Team": m["HomeTeam"], "Referee": m["Referee"],
                         "Is_Home": 1})
    away = pd.DataFrame({"Row": m.index, "Team": m["AwayTeam"], "Referee": m["Referee"],
                         "Is_Home": 0})
    sides = pd.concat([home, away], ignore_index=True)
    rows = sides["Row"].to_numpy()
    is_home = sides["Is_Home"].to_numpy() == 1
    p_win = np.where(is_home, probs[rows, 0], probs[rows, 2])
    p_draw = probs[rows, 1]
    won = np.where(is_home, result[rows] == 0, result[rows] == 2)
    drew = result[rows] == 1
    sides["Points"] = 3 * won + drew
    sides["Won"] = won.astype(int)
    sides["xPoints"] = 3 * p_win + p_draw
    sides["xWins"] = p_win
    sides["Var"] = 9 * p_win + p_draw - sides["xPoints"] ** 2

    keys = sides.groupby(["Referee", "Team"])
    pairs = keys.agg(Games=("Points", "size"), Wins=("Won", "sum"), xWins=("xWins", "sum"),
                     Points=("Points", "sum"), xPoints=("xPoints", "sum"), Var=("Var", "sum"))
    pairs = pairs[pairs["Games"] >= MIN_PAIR_MATCHES].reset_index()
    pairs["Pts_per_Game"] = pairs["Points"] / pairs["Games"]
    pairs["xPts_per_Game"] = pairs["xPoints"] / pairs["Games"]
    sd = np.sqrt(pairs["Var"].to_numpy())
    obs_z = (pairs["Points"] - pairs["xPoints"]).to_numpy() / sd

    # Which pair each side-row belongs to (-1 = pair too small)
    pair_index = {k: i for i, k in enumerate(zip(pairs["Referee"], pairs["Team"]))}
    member = np.array([pair_index.get(k, -1) for k in zip(sides["Referee"], sides["Team"])])
    keep = member >= 0
    member, rows_k, home_k = member[keep], rows[keep], is_home[keep]
    cum = probs.cumsum(axis=1)

    sim_z = []
    for size in chunks(n_sims):
        u = rng.random((size, len(m)))
        res = (u[:, :, None] > cum[None, :, :2]).sum(axis=2)    # 0 home, 1 draw, 2 away
        r = res[:, rows_k]
        pts = np.where(r == 1, 1, np.where((r == 0) == home_k[None, :], 3, 0))
        tot = np.zeros((size, len(pairs)))
        for s in range(size):
            tot[s] = np.bincount(member, weights=pts[s], minlength=len(pairs))
        sim_z.append((tot - pairs["xPoints"].to_numpy()) / sd)
    this_one, anyone = tail_chances(obs_z, np.vstack(sim_z))
    pairs["Z"] = obs_z
    pairs["Chance_this_one"] = this_one
    pairs["Chance_anyone"] = anyone
    pairs["Survives"] = pairs["Chance_anyone"] < SURVIVE_AT
    pairs = pairs.drop(columns="Var")
    return pairs.sort_values("Z").reset_index(drop=True)


# ---------------------------------------------------------------------------
# 3. Always booked / never booked under one referee
# ---------------------------------------------------------------------------

def booked_pairs(sides: pd.DataFrame, n_sims: int, rng: np.random.Generator) -> pd.DataFrame:
    """Games a club went card-free under a referee vs what we'd expect.

    Expected chance of a card-free game = Poisson zero chance from the club's xCards
    baseline, scaled by the referee's overall strictness (observed / xCards over all
    their games), then calibrated so the league-wide total matches reality.
    Burn-in season (no xCards) is left out.
    """
    s = sides.dropna(subset=["xCards_Side"]).copy()
    s = s[s["xCards_Side"] > 0]
    ref_ratio = s.groupby("Referee")["Cards"].transform("sum") / \
        s.groupby("Referee")["xCards_Side"].transform("sum")
    lam = s["xCards_Side"] * ref_ratio
    p0 = np.exp(-lam)
    calib = (s["Cards"] == 0).mean() / p0.mean()
    s["P_Clean"] = np.clip(p0 * calib, 1e-6, 1 - 1e-6)
    s["Clean"] = (s["Cards"] == 0).astype(int)

    g = s.groupby(["Referee", "Team"])
    pairs = g.agg(Games=("Clean", "size"), Card_Free_Games=("Clean", "sum"),
                  Expected_Card_Free=("P_Clean", "sum"))
    pairs = pairs[pairs["Games"] >= MIN_PAIR_MATCHES].reset_index()
    pairs["Booked_Games"] = pairs["Games"] - pairs["Card_Free_Games"]
    var = (s["P_Clean"] * (1 - s["P_Clean"])).groupby([s["Referee"], s["Team"]]).sum()
    var = var.reindex(pd.MultiIndex.from_frame(pairs[["Referee", "Team"]])).to_numpy()
    sd = np.sqrt(var)
    obs_z = (pairs["Card_Free_Games"] - pairs["Expected_Card_Free"]).to_numpy() / sd

    pair_index = {k: i for i, k in enumerate(zip(pairs["Referee"], pairs["Team"]))}
    member = np.array([pair_index.get(k, -1) for k in zip(s["Referee"], s["Team"])])
    keep = member >= 0
    p = s["P_Clean"].to_numpy()[keep]
    member = member[keep]
    sim_z = []
    for size in chunks(n_sims):
        clean = rng.random((size, len(p))) < p
        tot = np.stack([np.bincount(member, weights=clean[i], minlength=len(pairs))
                        for i in range(size)])
        sim_z.append((tot - pairs["Expected_Card_Free"].to_numpy()) / sd)
    this_one, anyone = tail_chances(obs_z, np.vstack(sim_z))
    pairs["Z"] = obs_z
    pairs["Chance_this_one"] = this_one
    pairs["Chance_anyone"] = anyone
    pairs["Survives"] = pairs["Chance_anyone"] < SURVIVE_AT
    pairs.attrs["calibration"] = float(calib)
    return pairs.sort_values("Z").reset_index(drop=True)


# ---------------------------------------------------------------------------
# 4. One-way reds
# ---------------------------------------------------------------------------

def one_way_reds(df: pd.DataFrame, n_sims: int, rng: np.random.Generator) -> pd.DataFrame:
    """Share of each referee's red cards that went to the AWAY side vs the league's share."""
    season_share = (df.groupby("Season")["AR"].sum() /
                    (df.groupby("Season")["HR"].sum() + df.groupby("Season")["AR"].sum()))
    d = df.assign(Reds=df["HR"] + df["AR"], P_Away=df["Season"].map(season_share))
    games = d.groupby("Referee").size()
    refs = games[games >= MIN_REF_MATCHES].index
    d = d[d["Referee"].isin(refs) & (d["Reds"] > 0)]
    # each red card is one "coin flip": away with the league's away share that season
    flips = d.loc[d.index.repeat(d["Reds"].astype(int))]
    flips = flips.assign(Is_Away=np.concatenate(
        [[1] * int(a) + [0] * int(h) for h, a in zip(d["HR"], d["AR"])]))
    # line up the 0/1 labels with the repeated rows (same order as above)
    g = flips.groupby("Referee")
    out = g.agg(Reds=("Is_Away", "size"), Away_Reds=("Is_Away", "sum"),
                Expected_Away=("P_Away", "sum")).reset_index()
    out["Games"] = out["Referee"].map(games)
    out["Home_Reds"] = out["Reds"] - out["Away_Reds"]
    out["Away_Share"] = out["Away_Reds"] / out["Reds"]
    out["League_Away_Share"] = out["Expected_Away"] / out["Reds"]
    var = (flips["P_Away"] * (1 - flips["P_Away"])).groupby(flips["Referee"]).sum()
    sd = np.sqrt(out["Referee"].map(var).to_numpy())
    obs_z = (out["Away_Reds"] - out["Expected_Away"]).to_numpy() / sd

    member = flips["Referee"].map({r: i for i, r in enumerate(out["Referee"])}).to_numpy()
    p = flips["P_Away"].to_numpy()
    sim_z = []
    for size in chunks(n_sims):
        away = rng.random((size, len(p))) < p
        tot = np.stack([np.bincount(member, weights=away[i], minlength=len(out))
                        for i in range(size)])
        sim_z.append((tot - out["Expected_Away"].to_numpy()) / sd)
    this_one, anyone = tail_chances(obs_z, np.vstack(sim_z))
    out["Z"] = obs_z
    out["Chance_this_one"] = this_one
    out["Chance_anyone"] = anyone
    out["Survives"] = out["Chance_anyone"] < SURVIVE_AT
    cols = ["Referee", "Games", "Reds", "Home_Reds", "Away_Reds", "Away_Share",
            "League_Away_Share", "Z", "Chance_this_one", "Chance_anyone", "Survives"]
    return out[cols].sort_values("Z", ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------------------
# 5. Fouls per yellow, club-seasons
# ---------------------------------------------------------------------------

def fouls_per_yellow(sides: pd.DataFrame, n_sims: int, rng: np.random.Generator) -> pd.DataFrame:
    """Club-seasons with unusually many (or few) fouls per yellow card.

    Luck model: each game, a club's yellows = its fouls x the league's yellows-per-foul
    rate that season, with extra spread (negative binomial) estimated from the data,
    because cards come in bunches.
    """
    s = sides.dropna(subset=["Fouls"]).copy()
    rate = s.groupby("Season")["Yellows"].transform("sum") / s.groupby("Season")["Fouls"].transform("sum")
    mu = (s["Fouls"] * rate).to_numpy()
    y = s["Yellows"].to_numpy()
    alpha = max(0.0, float(((y - mu) ** 2 - mu).sum() / (mu ** 2).sum()))

    g = s.groupby(["Team", "Season"])
    out = g.agg(Games=("Fouls", "size"), Fouls=("Fouls", "sum"), Yellows=("Yellows", "sum")).reset_index()
    out["Expected_Yellows"] = pd.Series(mu, index=s.index).groupby([s["Team"], s["Season"]]).sum().to_numpy()
    out["Fouls_per_Yellow"] = out["Fouls"] / out["Yellows"].replace(0, np.nan)
    out["League_Fouls_per_Yellow"] = out["Fouls"] / out["Expected_Yellows"]
    var = pd.Series(mu + alpha * mu ** 2, index=s.index).groupby([s["Team"], s["Season"]]).sum().to_numpy()
    sd = np.sqrt(var)
    obs_z = (out["Yellows"] - out["Expected_Yellows"]).to_numpy() / sd

    member = g.ngroup().to_numpy()   # same order as `out` (sorted group keys)
    sim_z = []
    for size in chunks(n_sims):
        if alpha > 0:
            lam = rng.gamma(1 / alpha, alpha * mu, size=(size, len(mu)))
        else:
            lam = np.broadcast_to(mu, (size, len(mu)))
        ys = rng.poisson(lam)
        tot = np.stack([np.bincount(member, weights=ys[i], minlength=len(out)) for i in range(size)])
        sim_z.append((tot - out["Expected_Yellows"].to_numpy()) / sd)
    this_one, anyone = tail_chances(obs_z, np.vstack(sim_z))
    out["Z"] = obs_z
    out["Chance_this_one"] = this_one
    out["Chance_anyone"] = anyone
    out["Survives"] = out["Chance_anyone"] < SURVIVE_AT
    out.attrs["alpha"] = alpha
    return out.sort_values("Fouls_per_Yellow", ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Run all, report
# ---------------------------------------------------------------------------

def run(df: pd.DataFrame, n_sims: int = N_SIMS, seed: int = SEED) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    sides = to_sides(df)
    clubs, refs = red_droughts(df, sides, n_sims, rng)
    return {
        "red_droughts_clubs": clubs,
        "red_droughts_referees": refs,
        "bogey_referees": bogey_referees(df, n_sims, rng),
        "booked_pairs": booked_pairs(sides, n_sims, rng),
        "one_way_reds": one_way_reds(df, n_sims, rng),
        "fouls_per_yellow": fouls_per_yellow(sides, n_sims, rng),
    }


def pct(x: float) -> str:
    return f"{100 * x:.1f}%" if x >= 0.001 else "<0.1%"


def fmt_table(t: pd.DataFrame, cols: list[str]) -> str:
    t = t[cols].copy()
    for c in t.columns:
        if c.startswith("Chance"):
            t[c] = t[c].map(pct)
        elif t[c].dtype.kind == "f":
            t[c] = t[c].round(2)
    return t.to_string(index=False)


def report(res: dict[str, pd.DataFrame], df: pd.DataFrame) -> str:
    out = [
        "ODDITIES HUNT, PART 1 (Football-Data files)",
        f"{len(df)} matches, {df['Season'].min()} to {df['Season'].max()}. "
        f"Survives = Chance_anyone < {SURVIVE_AT:.0%}.",
        "Chance_this_one = how often luck gives THIS club/ref/pair something this extreme.",
        "Chance_anyone   = how often luck gives ANY of them something this extreme (the honest one).",
        "",
    ]
    c = res["red_droughts_clubs"]
    out += ["1a. LONGEST RUN WITHOUT A RED CARD, CLUBS (league red rate each season)",
            f"    Luck alone typically gives some club a run of {c['Typical_Longest_Anyone'].iloc[0]} games.",
            fmt_table(c.head(TOP_N), ["Team", "Games", "Longest_Run", "Run_From", "Run_To",
                                      "Still_Going", "Chance_this_one", "Chance_anyone"]), ""]
    r = res["red_droughts_referees"]
    out += ["1b. LONGEST RUN WITHOUT SHOWING A RED, REFEREES",
            f"    Luck alone typically gives some referee a run of {r['Typical_Longest_Anyone'].iloc[0]} games.",
            fmt_table(r.head(TOP_N), ["Referee", "Games", "Longest_Run", "Run_From", "Run_To",
                                      "Still_Going", "Chance_this_one", "Chance_anyone"]), ""]
    b = res["bogey_referees"]
    cols = ["Team", "Referee", "Games", "Wins", "xWins", "Pts_per_Game", "xPts_per_Game",
            "Chance_this_one", "Chance_anyone"]
    out += [f"2. BOGEY REFEREES ({len(b)} club-referee pairs with >= {MIN_PAIR_MATCHES} games)",
            "   Worst results vs the odds:", fmt_table(b.head(TOP_N), cols),
            "   Best results vs the odds:", fmt_table(b.tail(TOP_N).iloc[::-1], cols), ""]
    k = res["booked_pairs"]
    cols = ["Team", "Referee", "Games", "Booked_Games", "Card_Free_Games", "Expected_Card_Free",
            "Chance_this_one", "Chance_anyone"]
    out += [f"3. ALWAYS / NEVER BOOKED ({len(k)} pairs; calibration factor "
            f"{k.attrs.get('calibration', float('nan')):.2f})",
            "   Booked far more often than expected (fewest card-free games):",
            fmt_table(k.head(TOP_N), cols),
            "   Card-free far more often than expected:",
            fmt_table(k.tail(TOP_N).iloc[::-1], cols), ""]
    o = res["one_way_reds"]
    cols = ["Referee", "Games", "Reds", "Home_Reds", "Away_Reds", "Away_Share",
            "League_Away_Share", "Chance_this_one", "Chance_anyone"]
    out += [f"4. ONE-WAY REDS ({len(o)} referees with >= {MIN_REF_MATCHES} games)",
            "   Most away-heavy:", fmt_table(o.head(TOP_N), cols),
            "   Most home-heavy:", fmt_table(o.tail(TOP_N).iloc[::-1], cols), ""]
    f = res["fouls_per_yellow"]
    cols = ["Team", "Season", "Fouls", "Yellows", "Fouls_per_Yellow", "League_Fouls_per_Yellow",
            "Chance_this_one", "Chance_anyone"]
    out += [f"5. FOULS PER YELLOW, CLUB-SEASONS ({len(f)}; extra spread alpha "
            f"{f.attrs.get('alpha', float('nan')):.3f})",
            "   Most fouls per yellow ('getting away with it'):", fmt_table(f.head(TOP_N), cols),
            "   Fewest fouls per yellow:", fmt_table(f.tail(TOP_N).iloc[::-1], cols), ""]
    out += ["SURVIVORS (Chance_anyone < 5%):"]
    n = 0
    for name, t in res.items():
        for _, row in t[t["Survives"]].iterrows():
            label = " / ".join(str(row[c]) for c in ("Team", "Referee", "Season") if c in row)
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
    if not args.input.exists():
        print(f"Missing {args.input}. Build it first (see data/processed/README.md).")
        return 1
    df = load(args.input)
    res = run(df, n_sims=args.sims)
    text = report(res, df)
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
