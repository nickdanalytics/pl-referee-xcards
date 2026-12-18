# Premier League Referee Discipline: xCards, Club Bias and VAR

> **Status: Stage 1 (core analysis and dashboard) complete. Stage 2 (VAR) results are in; its Alteryx step is in progress.** Stages 3 and 4 are listed under [Future work](#future-work).

Are Premier League referees biased? Rather than counting cards, this project compares every match from **2015/16 to 2025/26** with the cards those two teams would normally pick up, then asks who and what pushes a game above or below that.

[![Referee bias dashboard](docs/img/dashboard.png)](https://public.tableau.com/app/profile/nicholas.dartford/viz/PremierLeagueRefereeBias/RefereeBiasDashboard)

**[Explore the interactive dashboard on Tableau Public](https://public.tableau.com/app/profile/nicholas.dartford/viz/PremierLeagueRefereeBias/RefereeBiasDashboard)** (pick your club to see its referees).

## Key findings

- **Away teams get about 8 % more cards than normal, except in Covid's empty stadiums**, where the gap vanished completely. That points squarely at the crowd.
- **Referees really do differ, but only one stands out as strict.** Of 32 referees, Mike Dean was the only one clearly stricter than expected (+11 %). G Scott and L Probert were more lenient (Probert on just 36 matches, so treat that one as tentative).
- **Your club's "bogey ref" is probably bad luck.** None of 415 referee-club pairings stands out once chance is accounted for.
- **The fixture matters more than the referee:** core derbies +15 %, Big Six meetings +14 %, while referees ease off once a team is 3+ goals ahead at half time and a comeback looks unlikely (−18 %).
- **VAR barely changed how many cards referees give; empty stadiums changed refereeing far more.** The summer VAR arrived looks like any other summer for cards, fouls and home advantage (stoppages and penalties are not in this data). The summer fans left brought the biggest drop of the twelve seasons in home teams' card and goal advantage. Red cards did jump, but in 2023/24 (the dissent crackdown), not in 2019.

**Tools:** Alteryx Designer (ETL) · Python (pandas, statsmodels, SciPy, pytest) · Tableau Public · GitHub Codespaces

## Contents

- [Key findings](#key-findings)
- [Data sources](#data-sources)
- [Method in brief](#method-in-brief)
- [VAR period definitions](#var-period-definitions)
- [Build order](#build-order)
- [What's already known](#whats-already-known)
- [What I expected (written before results)](#what-i-expected-written-before-results)
- [First results (Stage 1 bias analysis)](#first-results-stage-1-bias-analysis)
- [VAR results (Stage 2)](#var-results-stage-2)
- [Author's perspective](#authors-perspective)
- [Repository layout](#repository-layout)
- [Getting started](#getting-started)
- [Future work](#future-work)
- [Licensing and credits](#licensing-and-credits)

## Data sources

| Source | Used for | In repo? |
|---|---|---|
| [Football-Data.co.uk](https://www.football-data.co.uk/) | Match results, fouls, yellow and red cards, referee, betting odds (one CSV per season) | No: download instructions in [`data/raw/README.md`](data/raw/README.md) |
| Own reference tables | Derby/rivalry list, referee name mapping | Yes: [`data/reference/`](data/reference/) |
| FBref (Stage 4 only) | Penalties; second yellow vs straight red | Never committed |

Many thanks to **Football-Data.co.uk** for making this data freely available.

## Method in brief

- **xCards baseline:** expected cards for a match, built only from information available *before* kick-off (each team's previous matches) to avoid data leakage. **Delta Discipline = Total Cards − xCards.**
- **Tactical normalisation:** cards per foul alongside cards per match, because a high-pressing side and a deep-block side commit different kinds of fouls.
- **Fixture context:** `Is_Derby` (from a fixed list) and `Is_Top6` (the fixed Big Six) flags.
- **Game state:** full-time goal margin, to test whether referees ease off in one-sided games (margin > 3).
- **Card types kept separate:** yellows, second yellows and straight reds.
- **Sample size rules:** referees need **at least 30** Premier League matches; referee-vs-club pairings need **at least 8**.
- **Statistics:** count models (Poisson / negative binomial), mixed-effects shrinkage for referees, Benjamini-Hochberg correction for testing many referees and clubs at once.
- **Quality checks:** a Python QA script checks every Alteryx output (nulls, ranges, duplicates, drift) before it reaches Tableau.

**Stated limit:** if *every* referee treats one club differently, that shows up in the club's own baseline. This project measures differences *between referees*, not league-wide bias against a club.

## VAR period definitions

Periods are assigned by **match date**, not by season, because the 2019/20 season contains both VAR with crowds and VAR without crowds.

| Period | Match dates | Notes |
|---|---|---|
| Before VAR | up to May 2019 | 2014/15 to 2018/19 |
| VAR with crowds | Aug 2019 to Mar 2020 | first VAR season, before the COVID pause |
| VAR without crowds | Jun 2020 to May 2021 | 2019/20 restart and all of 2020/21; the few 2020/21 games with limited crowds are counted as *without* |
| VAR with crowds | Aug 2021 onwards | 2021/22 to 2025/26 |

Two rule changes are also flagged: 2019/20 (cards for managers and coaching staff) and 2023/24 (crackdown on dissent and time-wasting).

## Build order

Each stage is finished completely, then reviewed, before the next begins.

| Stage | Scope | Status |
|---|---|---|
| **1. Core** | All 20 clubs; Football-Data CSVs incl. odds; Alteryx ETL; Python schema check and QA script; xCards; bias analysis (count models, mixed effects, Benjamini-Hochberg); one Tableau dashboard | **Complete** ([dashboard](https://public.tableau.com/app/profile/nicholas.dartford/viz/PremierLeagueRefereeBias/RefereeBiasDashboard)) |
| 2. VAR | Interrupted time series on reds, yellows and home advantage across the three periods | Results in ([findings](docs/var_findings.md)); Alteryx step in progress |
| 3. Machine learning | Small Random Forest compared with the count model | Planned |
| 4. Extensions | FBref penalties; "Did VAR make games longer?" (Opta ball-in-play time per season since 2006/07, stoppage-time goals per match from FBref); full Linear Regression vs Random Forest, recent-form xCards, second dashboard, PGMOL Key Match Incidents validation | Planned |

## What's already known

This project is not new research. Several strands of published work cover the same ground, and part of the point is to check whether their findings hold up in the Premier League over a longer run.

- **Empty stadiums.** A systematic review of football during the COVID-19 pandemic ([*The cauldron has cooled down*](https://link.springer.com/article/10.1007/s11301-021-00254-5), *Management Review Quarterly*, 2023) found that home advantage shrank in most "ghost games" studies, with referee bias the most cited reason. Away teams typically received fewer cards without fans.
- **VAR.** A meta-analysis across 20 competitions ([Rogerson et al., 2024](https://bmcsportsscimedrehabil.biomedcentral.com/articles/10.1186/s13102-024-00813-9), *BMC Sports Science, Medicine and Rehabilitation*) compared one season before and after VAR and found no significant change in goals or home advantage. It notes the need for longer time series and for separating VAR from the effect of crowds.
- **Referee card models.** Statistical models with referee and team effects already exist for Europe's big five leagues, and broadly agree that home sides are carded less.

**Where this project adds something:** 11 analysed seasons rather than one or two; a three-way split of before VAR, VAR with crowds and VAR without crowds, so that VAR and empty stadiums are not confused; seasons after 2022, including the 2023/24 dissent crackdown; and every referee judged against a leakage-safe baseline, with corrections for testing many referees and clubs at once.

## What I expected (written before results)

Jotted down on 16 December 2026, once the xCards baseline was built but before I had looked at a single bias, referee or VAR result. The commit history keeps me honest.

- **Away teams.** Fairly obviously, I expect away sides to pick up more cards than they deserve. Home fans sway the ref.
- **Certain clubs.** Some clubs seem to be disliked more than others by fans of other teams: Man United, Spurs, and Arsenal (especially since the fan cams started), to name a few. I expect certain referees to treat certain clubs more harshly.
- **Referees.** I expect a handful of referees to stand out, either reaching for their pocket far more readily than their colleagues or noticeably less.
- **VAR.** I expect more red cards and more penalties since VAR arrived in 2019/20. I would also bet on longer stoppages, though Football-Data does not record stoppage time, so that one will have to wait for the time being.

## First results (Stage 1 bias analysis)

Full write-up: [`docs/bias_findings.md`](docs/bias_findings.md). All figures are relative to the xCards baseline, 2015/16 to 2025/26.

- **Away teams get about 8 % more cards than expected** (equivalently, home sides 7 % fewer), and the gap disappeared entirely in the season played without crowds.
- **Fixture matters:** core derbies +15 %, Big Six meetings +14 %, noticeably fewer cards once a team is 3+ goals ahead and a comeback looks unlikely (referees appear to ease off once the result is settled).
- **Referees genuinely differ** by about 6 %, far more than random shuffling produces. Three stand out after correction for multiple testing: M Dean (strictest, about +0.4 cards a game), G Scott and L Probert (more lenient).
- **No evidence that any referee targets a particular club**: none of 415 referee-club pairings survives correction, and the near-misses are as many as chance alone produces.

## VAR results (Stage 2)

Full write-up: [`docs/var_findings.md`](docs/var_findings.md). This is an interrupted time series on all 4,560 matches from 2014/15 to 2025/26, using raw counts (not xCards, which would adapt to the change being measured). It has separate steps for VAR (August 2019), empty stadiums (June 2020 to May 2021) and the 2023/24 dissent crackdown.

- **Empty stadiums:** the away side's extra cards almost vanished, and home teams' goal advantage fell from about 0.3 goals a match to zero. On both measures this was the biggest change of any summer in the data.
- **VAR:** no clear change in yellows, reds, fouls or home advantage. A first model said yellows rose 15 %, but the placebo check put the same-sized "jumps" at fake dates in 2016 and 2017. Yellow rates swing that much between ordinary seasons.
- **Red cards** doubled from 2022/23 to 2023/24, the summer of the dissent crackdown. 2022/23 was a record low, though, and by 2025/26 the rate was back to 0.10 a match. Over the long run, reds are becoming rarer.
- **My expectation of more reds since VAR does not hold up.** Penalties, where VAR should matter most, wait for FBref data in Stage 4.

## Author's perspective

*Placeholder, to be expanded.* I live in London, was born in Watford and support Tottenham Hotspur. I have tried to stop this affecting the analysis (for example, the derby list was fixed before looking at any card data), but readers should know it, especially for results involving Spurs, Arsenal, Chelsea, West Ham and Watford.

## Repository layout

```
data/
  raw/          downloaded source CSVs (not committed; see README inside)
  processed/    cleaned outputs from Alteryx that pass QA
  reference/    derby list, referee name map
alteryx/
  workflows/    Alteryx Designer workflows (.yxmd), numbered in run order
  macros/       reusable macros (.yxmc)
src/            Python: schema check, QA agent, analysis code
  qa/
results/        aggregated analysis tables (e.g. results/bias/)
tests/          pytest tests for the Python code
notebooks/      exploration and analysis notebooks
tableau/        notes and links for Tableau Public dashboards
docs/           decision log and write-ups
.devcontainer/  GitHub Codespaces setup (Python 3.12 + packages)
```

## Getting started

1. On GitHub, click **Code → Codespaces → Create codespace on main**. The first start takes a few minutes while it installs the packages in `requirements.txt`.
2. In the Codespace terminal, download the data and check it:
   ```bash
   python src/download_data.py
   python src/schema_check.py
   ```
3. Run the tests: `pytest`.

## Future work

Stage 2's Alteryx step, then Stages 3 and 4 in the [build order](#build-order). This section will be updated as each stage is completed.

## Licensing and credits

- **Code and documentation:** MIT licence (see [`LICENSE`](LICENSE)).
- **Data:** belongs to its original sources and is not redistributed here. Match data from [Football-Data.co.uk](https://www.football-data.co.uk/).
