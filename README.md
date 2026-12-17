# Premier League Referee Discipline: xCards, Club Bias and VAR

> **Status: Stage 1 (core analysis) in progress.** This README describes what exists now; later stages are listed under [Future work](#future-work).

An end-to-end analytics project asking three questions about Premier League refereeing from **2014/15 to 2025/26**:

1. **Do some referees show more cards than the match "should" have produced?** Measured against an Expected Cards (**xCards**) baseline rather than raw card counts.
2. **Is there evidence of bias towards particular clubs, or towards home teams?**
3. **What changed when VAR arrived in 2019/20**, and how much of that was really the empty stadiums of COVID?

Raw card counts are a symptom, not proof of bias: a referee who takes charge of lots of derbies will show more cards. So every comparison is made against a baseline, and the model controls for the teams, the fixture and the game state.

## Contents

- [Data sources](#data-sources)
- [Method in brief](#method-in-brief)
- [VAR period definitions](#var-period-definitions)
- [Build order](#build-order)
- [What's already known](#whats-already-known)
- [What I expected (written before results)](#what-i-expected-written-before-results)
- [First results (Stage 1 bias analysis)](#first-results-stage-1-bias-analysis)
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
| **1. Core** | All 20 clubs; Football-Data CSVs incl. odds; Alteryx ETL; Python schema check and QA script; xCards; bias analysis (count models, mixed effects, Benjamini-Hochberg); one Tableau dashboard | **In progress** |
| 2. VAR | Interrupted time series on reds, yellows and home advantage across the three periods | Planned |
| 3. Machine learning | Small Random Forest compared with the count model | Planned |
| 4. Extensions | FBref penalties, full Linear Regression vs Random Forest, recent-form xCards, second dashboard, PGMOL Key Match Incidents validation | Planned |

## What's already known

*Placeholder, to be written up.* Short summary of published work this project builds on and replicates (studies on home advantage in "ghost games", VAR meta-analyses, and referee card models), and where this project adds something: 12 seasons, a three-period crowd vs VAR split, and seasons after 2022 including the 2023/24 dissent crackdown.

## What I expected (written before results)

Jotted down on 16 December 2026, once the xCards baseline was built but before I had looked at a single bias, referee or VAR result. The commit history keeps me honest.

- **Away teams.** Fairly obviously, I expect away sides to pick up more cards than they deserve. Home fans sway the ref.
- **Certain clubs.** Some clubs seem to be disliked more than others by fans of other teams: Man United, Spurs, and Arsenal (especially since the fan cams started), to name a few. I expect certain referees to treat certain clubs more harshly.
- **Referees.** I expect a handful of referees to stand out, either reaching for their pocket far more readily than their colleagues or noticeably less.
- **VAR.** I expect more red cards and more penalties since VAR arrived in 2019/20. I would also bet on longer stoppages, though Football-Data does not record stoppage time, so that one will have to wait for the time being.

## First results (Stage 1 bias analysis)

Full write-up: [`docs/bias_findings.md`](docs/bias_findings.md). All figures are relative to the xCards baseline, 2015/16 to 2025/26.

- **Away teams get about 7 % more cards than expected**, and the gap disappeared entirely in the season played without crowds.
- **Fixture matters:** core derbies +15 %, Big Six meetings +14 %, lopsided games and blowouts noticeably fewer cards (referees appear to ease off).
- **Referees genuinely differ** by about 6 %, far more than random shuffling produces. Three stand out after correction for multiple testing: M Dean (strictest, about +0.4 cards a game), G Scott and L Probert (more lenient).
- **No evidence that any referee targets a particular club**: none of 415 referee-club pairings survives correction, and the near-misses are as many as chance alone produces.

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

See Stages 2 to 4 in the [build order](#build-order). This section will be updated as each stage is completed.

## Licensing and credits

- **Code and documentation:** MIT licence (see [`LICENSE`](LICENSE)).
- **Data:** belongs to its original sources and is not redistributed here. Match data from [Football-Data.co.uk](https://www.football-data.co.uk/).
