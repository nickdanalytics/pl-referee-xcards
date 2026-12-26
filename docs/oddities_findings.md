# Oddities hunt: which "weird stats" survive a luck test?

Run on the real data on 21 December 2026 (parts 1 and 2) and 23 December 2026 (part 3), covering all 4,560 Premier League matches from 2014/15 to 2025/26. The full tables are in [`oddities_report.txt`](oddities_report.txt) (part 1, Football-Data) and [`oddities_pens_report.txt`](oddities_pens_report.txt) (part 2, penalties and late goals from ESPN) and [`oddities_extra_report.txt`](oddities_extra_report.txt) (part 3, new scans and a ranking of every check by rarity), with the CSVs in [`results/oddities/`](../results/oddities/). Methods were fixed in [`decisions.md`](decisions.md) before the runs.

## The short version

Every fanbase has a stat that "proves" something: a referee who always seems to beat your club, a penalty drought, a ref who always books your captain. I scanned twelve seasons for the most extreme of these and asked of each one: **would luck alone produce something this odd, for some club or referee, if nothing strange were going on?**

Almost everything failed. Two oddities survived:

1. **Chelsea went 100 home league games without conceding a penalty** (May 2016 to September 2021), more than five seasons at Stamford Bridge. Even allowing for how good Chelsea were in that spell, luck gives *any* club a run that long only about **2 %** of the time.
2. **Jon Moss's matches were unusually late-goal heavy.** 52 of the 599 goals in his 216 games came after the 90th minute (8.7 %, against about 6 % for the league in the same seasons). Luck gives some referee a share that high only about **3 %** of the time. The natural suspicion is that he added more stoppage time, but this data does not record added time, so that is a hypothesis, not a finding.

Even these two need a caveat. I ran about a dozen separate scans, each allowed a 5 % false-alarm rate, so one survivor among them could be a fluke. Chelsea's run has since been checked against [FBref](https://fbref.com/en/squads/cff3d9bb/Chelsea-Stats): its season totals of penalties attempted against Chelsea, 2016/17 to 2021/22, match the data used here in every season.

## How the luck test works

For each kind of oddity, the season is replayed **5,000 times in a computer** where nothing odd happens: every club has the league's normal red-card rate that season, every result happens with the probability the betting odds gave it, every side's chance of a penalty depends only on how strong the bookies thought it was, whether it was at home, and the season. The final step is to count how often those fake histories throw up something as extreme as the real one.

Two numbers come out:

- **Chance for this one:** how often luck gives *this* club, referee or pairing something this extreme.
- **Chance for anyone:** how often luck gives *any* of them something this extreme. This is the honest number. Look at 20 clubs, 32 referees and 460 pairings, and something will look bizarre by accident.

An oddity **survives** only if the "anyone" chance is below 5 %.

## Near misses (odd for them, but luck explains it)

These are fine as trivia, but none of them shows that something is going on.

| Oddity | The stat | Chance for this one | Chance for anyone |
|---|---|---|---|
| Stuart Attwell's red cards | 19 of 23 to away sides (league ~53 %) | 0.4 % | 8 % |
| Burnley's clean sheet for reds | 119 games without a red card (Jan 2019 to Mar 2022) | 1.3 % | 29 % |
| Tottenham's away penalty drought | No league penalty away from home since 28 May 2023: **58 away games and still going** | 1.3 % | 87 % |
| Leicester's away penalties | 35 won away against 19 expected | 0.1 % | 12 % |
| Southampton under Graham Scott | 0.53 points a game when the odds expected 1.44 (15 games) | 0.2 % | 77 % |
| Burnley at Turf Moor | 8 home penalties in 171 games against 20 expected | 0.8 % | 69 % |

On the Spurs drought, the viral version says five seasons. In this data it is three seasons (58 away games). That is long and unusual for a club Spurs' size, but over twelve seasons some club has a drought like it most of the time.

## What found nothing at all

- **Referees with a poor record against one club** (results against the odds, 460 club-referee pairs): luck explains every one.
- **Always-booked or never-booked clubs** under one referee (415 pairs): nothing.
- **Referees' penalty rates and home/away penalty split** (32 referees): nothing. Anthony Taylor gives the most penalties against expectation (+23 %), but luck covers that.
- **Club-referee penalty pairs** (e.g. West Ham have had 0 penalties in 35 games under Anthony Taylor, against 4.5 expected): striking, but luck explains all of them.
- **Fouls per yellow card** (240 club-seasons): nothing.
- **Clubs scoring or conceding late goals**: nothing.

This lines up with Stage 1: once chance is counted properly, the "my club is targeted" story almost never holds up.

## Part 3: what the first filter hid (added 23 December 2026)

Parts 1 and 2 only promoted an oddity if luck would rarely produce it for **any** club or referee. That buried stats that are very rare for the club involved, such as Spurs' away penalty drought. Part 3 adds new scans (half-time comebacks and collapses, stoppage-time points, card-free games, upsets, penalty conversion) and ranks every check from all three parts by how rare it is **for them**, with the any-club chance beside it. The full ranking is in [`results/oddities/ranked_by_rarity.csv`](../results/oddities/ranked_by_rarity.csv).

**A third oddity beats chance for anyone.** Southampton threw away **102 points from half-time leads**, against 68 expected for a side of their standing. That is about 1 in 500 for Southampton, and 4 % for any club. They also lost 15 points in second-half stoppage time, where roughly +2 was expected (1 in 50 for them).

**Rare for them, common for "someone":**

| Oddity | The stat | For them | For anyone |
|---|---|---|---|
| Spurs, collapses | 93 points dropped from half-time leads (62 expected) | 1 in 170 | 15 % |
| Spurs, comebacks | 83 points won from behind at half time (58 expected) | 1 in 100 | 35 % |
| Crystal Palace under Andy Madley | 7 penalties in 19 games (1.6 expected) | under 1 in 1,000 | 29 % |
| Leicester away penalties | 35 won away (19 expected) | 1 in 800 | 12 % |
| Burnley under Martin Atkinson | 1.71 points a game (0.96 expected from the odds) | 1 in 450 | 54 % |
| Wolves, comebacks | 54 points won from behind at half time (33 expected) | 1 in 170 | 17 % |
| Stuart Attwell's reds | 19 of 23 to away sides | 1 in 250 | 8 % |
| Spurs' away penalty drought | 58 away games without one by May 2026 (66 by 19 Dec 2026, per Flashscore) | 1 in 75 | 87 % |

**Context, not tests:** card-free matches fell to just 7 in 2023/24, the dissent-crackdown season. The biggest upset by the odds was Man City 0-2 Wolves in October 2019 (Wolves were given a 4 % chance).

**The honest overall picture:** 31 of 2,331 checks were rarer than 1 in 100 for that club or referee, and luck alone would give about 23. Each one is a genuine curiosity, but the set as a whole is roughly what chance predicts. Only Spurs' away drought and Arsenal's home run without conceding a penalty (53 games by 30 November 2026, per Opta) are still running, and both are already widely reported.

## Data and its limits

- **Penalties and goal minutes** come from ESPN's public match feed (key events), because Football-Data has neither. Referees still come from Football-Data. All 4,560 matches were matched, with zero score mismatches. ESPN lists about 90 fixtures twice (postponed or abandoned games), and these were de-duplicated by matching the score.
- A "penalty" here means a penalty **taken** (scored, saved, missed or off the woodwork). ESPN's separate "VAR - Penalty Awarded" notes were ignored so that nothing counts twice. A penalty given but never taken (very rare) is missed.
- Understat was tried first, but on 21 December 2026 its data address had changed and it returned only its homepage.
- A "late goal" is one ESPN timestamps 90'+. Goals in first-half stoppage time are not counted.
- Expected penalties use the bookies' win probability as a measure of strength. That is fair to good teams (who win more penalties because they spend more time in the opposition box) but is not a perfect measure of attacking style.
