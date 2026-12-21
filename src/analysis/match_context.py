"""Pre-kick-off match context: rest days, recent card form, and the league table.

Every value here is built ONLY from matches played on EARLIER dates, so it is known
before kick-off and safe to use as a model input (no data leakage). Used by
``rf_cards.py`` (Stage 3); kept separate so later stages can reuse it.

What it adds (per side: Home_ / Away_, plus match-level summaries)
------------------------------------------------------------------
Rest_Days        days since the team's previous PREMIER LEAGUE match, capped at
                 REST_CAP. Cup and European matches are not in Football-Data, so a
                 team that played in the Champions League in midweek still looks
                 rested: a stated limitation.
Form5            cards the team received in its previous (up to) 5 league matches of
                 the SAME season, shrunk towards its 20-match xCards rate with
                 FORM_K pseudo-matches. Form5_Diff = Form5 - that rate: is the team
                 picking up more cards than usual lately?
Position         league position before the matchday (points, goal difference,
                 goals scored, then name). Everyone is 10.5 (mid) before a season's
                 first match.
Pts_From_Top     points behind the leader.
Pts_Above_Drop   points above the team in 18th place (negative = in the drop zone).
Games_Left       38 (2 x (teams - 1)) minus matches already played this season.
Title_Race       Games_Left <= LATE_GAMES and Pts_From_Top <= STAKES_POINTS
Relegation_Fight Games_Left <= LATE_GAMES and Pts_Above_Drop <= STAKES_POINTS
Match level: Rest_Min, Position_Gap, Any_Title_Race, Any_Relegation_Fight,
Both_Midtable_Late (Games_Left <= MIDTABLE_GAMES for both sides and neither is in a
title race or relegation fight: "not much to play for", European places ignored).
Thresholds fixed before seeing results (docs/decisions.md, 2026-12-21).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

REST_CAP = 14          # days; the first match after a summer or winter break gets 14
FORM_WINDOW = 5
FORM_K = 2             # pseudo-matches at the team's 20-match rate
LATE_GAMES = 12        # "last third" of the season
STAKES_POINTS = 6      # within two wins of the top / of the drop
MIDTABLE_GAMES = 8
DROP_PLACE = 18


def _team_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Two rows per match (home side, away side), with what the side received and scored."""
    base = df[["Match_ID", "Season", "MatchDate"]]
    home = base.assign(Side="Home", Team=df["HomeTeam"], Cards=df["HY"] + df["HR"],
                       GF=df["FTHG"], GA=df["FTAG"],
                       Rate20=df.get("Home_Rate_Committed", np.nan))
    away = base.assign(Side="Away", Team=df["AwayTeam"], Cards=df["AY"] + df["AR"],
                       GF=df["FTAG"], GA=df["FTHG"],
                       Rate20=df.get("Away_Rate_Committed", np.nan))
    t = pd.concat([home, away], ignore_index=True)
    t["Pts"] = np.select([t["GF"] > t["GA"], t["GF"] == t["GA"]], [3, 1], 0)
    return t.sort_values(["Team", "MatchDate", "Match_ID"]).reset_index(drop=True)


def rest_and_form(t: pd.DataFrame) -> pd.DataFrame:
    """Rest days and last-5 card form per team-match row (earlier matches only)."""
    t = t.copy()
    prev_date = t.groupby("Team")["MatchDate"].shift(1)
    t["Rest_Days"] = (t["MatchDate"] - prev_date).dt.days.clip(upper=REST_CAP).fillna(REST_CAP)
    g = t.groupby(["Team", "Season"])["Cards"]
    t["Form_n"] = g.cumcount().clip(upper=FORM_WINDOW)
    t["Form_sum"] = g.transform(lambda s: s.shift(1).rolling(FORM_WINDOW, min_periods=1).sum()).fillna(0)
    rate = t["Rate20"]
    t["Form5"] = np.where(rate.notna(), (t["Form_sum"] + FORM_K * rate) / (t["Form_n"] + FORM_K),
                          np.where(t["Form_n"] > 0, t["Form_sum"] / t["Form_n"].where(t["Form_n"] > 0, 1),
                                   np.nan))
    t["Form5_Diff"] = t["Form5"] - rate
    return t


def table_before(t: pd.DataFrame) -> pd.DataFrame:
    """League table for each team on each matchday, using results from EARLIER dates only."""
    out = []
    for season, s in t.groupby("Season", sort=False):
        teams = sorted(s["Team"].unique())
        season_games = 2 * (len(teams) - 1)   # 38 in a 20-team league
        pts = dict.fromkeys(teams, 0)
        gd = dict.fromkeys(teams, 0)
        gf = dict.fromkeys(teams, 0)
        played = dict.fromkeys(teams, 0)
        for date, day in s.sort_values("MatchDate").groupby("MatchDate", sort=True):
            # standings as they were before this date's matches
            if sum(played.values()) == 0:
                pos = dict.fromkeys(teams, (len(teams) + 1) / 2)
            else:
                order = sorted(teams, key=lambda x: (-pts[x], -gd[x], -gf[x], x))
                pos = {team: i + 1 for i, team in enumerate(order)}
            leader = max(pts.values())
            drop_team_pts = sorted(pts.values(), reverse=True)[min(DROP_PLACE, len(teams)) - 1]
            for idx, row in day.iterrows():
                out.append({"_idx": idx, "Position": pos[row["Team"]],
                            "Pts_From_Top": leader - pts[row["Team"]],
                            "Pts_Above_Drop": pts[row["Team"]] - drop_team_pts,
                            "Games_Left": season_games - played[row["Team"]]})
            for _, row in day.iterrows():   # then add this date's results
                pts[row["Team"]] += row["Pts"]
                gd[row["Team"]] += row["GF"] - row["GA"]
                gf[row["Team"]] += row["GF"]
                played[row["Team"]] += 1
    tab = pd.DataFrame(out).set_index("_idx").sort_index()
    return t.join(tab)


def add_match_context(df: pd.DataFrame) -> pd.DataFrame:
    """Return df with the context columns added (one row per match, same order)."""
    df = df.copy()
    df["MatchDate"] = pd.to_datetime(df["MatchDate"])
    t = table_before(rest_and_form(_team_rows(df)))
    late = t["Games_Left"] <= LATE_GAMES
    t["Title_Race"] = (late & (t["Pts_From_Top"] <= STAKES_POINTS)).astype(int)
    t["Relegation_Fight"] = (late & (t["Pts_Above_Drop"] <= STAKES_POINTS)).astype(int)
    t["Midtable_Late"] = ((t["Games_Left"] <= MIDTABLE_GAMES) & (t["Title_Race"] == 0)
                          & (t["Relegation_Fight"] == 0)).astype(int)
    cols = ["Rest_Days", "Form5", "Form5_Diff", "Position", "Pts_From_Top", "Pts_Above_Drop",
            "Games_Left", "Title_Race", "Relegation_Fight", "Midtable_Late"]
    for side in ("Home", "Away"):
        part = t[t["Side"] == side].set_index("Match_ID")[cols].add_prefix(f"{side}_")
        df = df.join(part, on="Match_ID")
    df["Rest_Min"] = df[["Home_Rest_Days", "Away_Rest_Days"]].min(axis=1)
    df["Position_Gap"] = (df["Home_Position"] - df["Away_Position"]).abs()
    df["Games_Left_Min"] = df[["Home_Games_Left", "Away_Games_Left"]].min(axis=1)
    df["Any_Title_Race"] = df[["Home_Title_Race", "Away_Title_Race"]].max(axis=1)
    df["Any_Relegation_Fight"] = df[["Home_Relegation_Fight", "Away_Relegation_Fight"]].max(axis=1)
    df["Both_Midtable_Late"] = df[["Home_Midtable_Late", "Away_Midtable_Late"]].min(axis=1)
    return df.drop(columns=["Home_Midtable_Late", "Away_Midtable_Late"])
