# Premier League Referee Discipline: xCards, Club Bias and VAR

> **Status: all four stages complete** (core analysis and dashboard, VAR, machine learning, extensions), plus the oddities hunt.

Are Premier League referees biased? Rather than counting cards, this project compares every match from **2015/16 to 2025/26** with the cards those two teams would normally pick up, then asks who and what pushes a game above or below that.

[![The dashboard home page: a tactics board showing how the project was built, step by step](https://nickdanalytics.github.io/pl-referee-xcards/readme-hero.png)](https://nickdanalytics.github.io/pl-referee-xcards/)

**[Explore the interactive dashboard](https://nickdanalytics.github.io/pl-referee-xcards/)** (referees, a pick-your-club page ranking current referees against your club, a referee map, VAR and stoppage time, and a page of improbable Premier League stats).

## Key findings

- **Games got longer in 2023, not 2019.** A VAR review adds about half a minute of stoppage, and VAR's first season looks like any other. Before 2023, referees added a standard allowance for each stoppage, about 30 seconds for a substitution and little for a goal. From 2023, they were told to add the actual time lost at every stoppage, and games got about two minutes longer. Ball in play reached a record 58 minutes, and goals after the 90th minute doubled. Penalties and straight reds (the reds VAR can review) did not rise with VAR either.
- **Away teams pick up about 8 % more cards than expected, but not when the stadium is empty.** In the Covid matches played behind closed doors, that gap vanished completely. Referees, it seems, hear the crowd more than they'd like to admit.
- **Referees really do differ, but only one stands out as strict.** Of 32 referees, Mike Dean was the only one clearly stricter than expected (+11 %). G Scott and L Probert were more lenient (Probert on just 36 matches, so treat that one as tentative).
- **Referees don't seem to single out clubs, even if it feels that way.** I checked 415 referee-club pairings with at least eight games together. Test that many and some will look harsh purely by coincidence, like a coin landing heads five times in a row. About 20 would look suspicious by luck alone, and I found 17. None stands out once that's allowed for. One honest limit: this only counts what referees gave. The decisions fans remember most are often the ones not given, like the foul that wasn't called, and those leave no trace in the data. The only exception is the panel's verdicts on big incidents, and those show no club being favoured either.
- **Some clubs win far more free kicks than others, but it follows the players, not the referees.** Aston Villa win about a fifth more fouls than expected and Liverpool about a tenth fewer. The gap lasts season after season and tracks players and managers: Villa peaked in the Grealish years, Palace in Zaha's. Penalties won show no club treated unusually.
- **The fixture matters more than the referee.** Derbies like the North London derby produce about 15 % more cards than the two teams' normal habits would predict, and Big Six meetings about 14 % more. Even Mike Dean, the strictest referee in the data, added only about 11 %. Referees also ease off once a team is 3+ goals ahead at half time and a comeback looks unlikely (18 % fewer cards).
- **VAR barely changed how many cards referees give; empty stadiums changed refereeing far more.** The summer VAR arrived looks like any other summer for cards, fouls and home advantage (Stage 4 adds stoppages and penalties). The summer fans left brought the biggest drop of the twelve seasons in home teams' card and goal advantage. Red cards haven't risen since VAR. They were already falling before it arrived, and the first four VAR seasons carried on at the same level, around 40 a season. The real jump came in 2023/24, when the dissent crackdown pushed reds to 57, the most since 2015/16. They've drifted back down since, to 39 last season.
- **"VAR luck" by club is luck.** In the Premier League's own panel verdicts on 43 VAR errors (2024/25 and 2025/26), no club, the Big Six included, is more favoured than chance allows, and errors helped away sides as often as home sides.
- **Almost every "weird stat" about referees is luck.** A scan of twelve seasons for droughts, referees with a poor record against one club, and one-sided referees found just two oddities that beat chance: Chelsea went 100 home league games without conceding a penalty (2016 to 2021), and goals in Jon Moss's games were unusually likely to come in stoppage time (8.7 % after the 90th minute, against a league average of about 6 %). Spurs' away penalty drought is real (58 away games since May 2023), but luck explains it (or bad luck, if you're a Spurs fan).
- **Machine learning can't beat a two-line formula at predicting cards.** A Random Forest, gradient boosting and a Poisson model were all tested on four seasons they had never seen, and none reliably beat the xCards baseline. Before kick-off, cards are mostly luck; the teams' card habits and the betting odds carry nearly all the signal. Red cards are a lottery.

**Tools:** Alteryx Designer and KNIME (ETL) · Python (pandas, statsmodels, scikit-learn, SHAP, SciPy, pytest) · Tableau Public · Observable Framework and Plot (GitHub Pages, GitHub Actions) · GitHub Codespaces

**How I used AI:** I used Claude throughout this project. It wrote the Python and dashboard code and suggested statistical methods. I decided what to investigate, built the Alteryx, KNIME and Tableau work with its guidance, questioned the results and made the final calls on what to include.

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
- [Machine learning results (Stage 3)](#machine-learning-results-stage-3)
- [Oddities hunt](#oddities-hunt)
- [Stage 4 results](#stage-4-results)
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
| [ESPN](https://www.espn.co.uk/football/) public match feed | Goals, penalties, red-card types and the final-whistle minute (oddities hunt, Stage 4) | No: [`src/download_espn.py`](src/download_espn.py) |
| [Opta / The Analyst](https://theanalyst.com/) articles | Season ball-in-play time and match length (Stage 4) | Six figures plus a chart, with sources: [`data/reference/opta_ball_in_play.csv`](data/reference/opta_ball_in_play.csv) |
| Key Match Incidents panel verdicts, as reported by ESPN and GiveMeSport | VAR and referee errors by club and referee, 2024/25 and 2025/26 (Stage 4) | Hand-copied counts: [`data/reference/kmi/`](data/reference/kmi/) |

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
| 2. VAR | Interrupted time series on reds, yellows and home advantage across the three periods | **Complete** ([findings](docs/var_findings.md); monthly table also built in [KNIME](knime/)) |
| 3. Machine learning | Random Forest and gradient boosting vs xCards and a Poisson model, four-season walk-forward test, card-fest and red-card probabilities, match explanations | **Complete** ([findings](docs/rf_findings.md)) |
| Oddities hunt | Shareable "weird stats" (droughts, referee-club records, one-sided refs, late goals), each tested against luck with 5,000 simulated histories; ESPN penalties and goal minutes | **Complete** ([findings](docs/oddities_findings.md); [improbable stats page](https://nickdanalytics.github.io/pl-referee-xcards/improbable)) |
| 4. Extensions | "What did VAR really change?" (penalties, straight reds vs second yellows, stoppage time, late goals, time per VAR review, Opta ball in play) from ESPN's feed; Key Match Incidents panel check; Linear Regression vs Random Forest; recent-form xCards; second dashboard (Observable Framework on GitHub Pages). FBref was dropped: it lost its Opta data in 2026 | **Complete** ([findings](docs/stage4_findings.md); [dashboard](https://nickdanalytics.github.io/pl-referee-xcards/)) |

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
- **My expectation of more reds since VAR does not hold up.** Stage 4 tested penalties, where VAR should matter most, with ESPN data: no VAR change there either.

## Machine learning results (Stage 3)

Full write-up: [`docs/rf_findings.md`](docs/rf_findings.md). Could a Random Forest predict how many cards a match will have, using only what is known before kick-off? Each of four seasons (2022/23 to 2025/26) was predicted by models that had only seen earlier seasons, just as a forecaster would have had to.

- **The Random Forest was no better than xCards.** Nor were gradient boosting or a Poisson model: all were within a whisker of the baseline, and none of the gaps was statistically clear. Measured from "know nothing" to "perfect forecast", xCards already gets about two-thirds of the way. The rest is mostly luck on the day.
- **Trees can't see a new era coming.** In 2023/24, the dissent crackdown pushed cards to a level the forest had never seen, and it was the worst serious model that season. The Poisson model coped.
- **The teams' card habits and the betting odds carry nearly all the signal** in every season. Referees and derbies add a little. Rest days, league position and recent form add nothing.
- **Once the bookies make one side a heavy favourite** (about 70 % to win), the forest expects about 0.2 fewer cards. In a mismatch there is less to fight over.
- **Card-fests are mildly predictable; red cards are not.** The forest's most likely fifth of matches had 5+ cards 46 % of the time, against 28 % for its least likely fifth. No model beat "about one match in ten" for a red.
- **Most of the away side's extra cards come from being the underdog.** The raw gap is 17 %. With the odds accounted for, the home effect is about 6 %, in line with Stage 1.
- **A leakage demonstration:** handing the forest the match's own fouls "improves" it by 7 %, more than any honest model managed. That is why every input is checked in code against a list of things only known after the final whistle.

## Oddities hunt

Full write-up: [`docs/oddities_findings.md`](docs/oddities_findings.md). Fans love a weird stat. This stage hunted for the most extreme ones (red-card and penalty droughts, referees with a poor record against one club, one-sided referees, late-goal magnets) and replayed every season 5,000 times in a world where nothing odd happens, to see whether luck alone would throw up something as strange *for some club or referee*.

The pick of them are on the dashboard's **[Improbable Premier League stats](https://nickdanalytics.github.io/pl-referee-xcards/improbable)** page: tap a card to see the odds of it happening by chance.

- **Two oddities survived.** Chelsea went **100 home league games without conceding a penalty** (May 2016 to September 2021); luck does that to any club only about 2 % of the time, even allowing for how good they were. And **Jon Moss's games produced late goals unusually often** (8.7 % of goals after the 90th minute, against a league average of about 6 %); that happens to some referee by luck about 3 % of the time.
- **Everything else is luck.** Stuart Attwell giving 19 of his 23 reds to away sides, Burnley going 119 games without a red, Southampton taking 0.53 points a game under Graham Scott, Spurs' 58 away games (and counting) without a penalty: odd for them, but over twelve seasons some club or referee does something like it most of the time.
- With about a dozen scans run, one of the two survivors could still be a fluke, so both are flagged for a second-source check before anything is posted.
- **Part 3 re-ranked every check by how rare it is for that club**, not just for the league. One more oddity beat chance for anyone: **Southampton threw away 102 points from half-time leads** (68 expected). Spurs are Spursy both ways: 93 points dropped from half-time leads (62 expected) and 83 won from behind (58 expected), rare for Spurs but within luck for the league.

## Stage 4 results

Full write-up: [`docs/stage4_findings.md`](docs/stage4_findings.md). Penalties, red-card types and the minute of every final whistle come from ESPN's match feed, tested with the same interrupted time series as Stage 2.

- **Games got longer in 2023, not 2019.** Second-half stoppage averaged 5.1 minutes before VAR and 5.6 in VAR's first season, an ordinary-sized change. Then it reached 8.1 minutes in 2023/24. Before 2023, referees added a standard allowance for each stoppage, about 30 seconds for a substitution and little for a goal. From 2023, they were told to add the actual time lost at every stoppage, and games got about two minutes longer. That was the biggest jump of any summer. Opta's ball-in-play time tells the same story: 55:26 before VAR, 55:40 with it, 58:11 in 2023/24.
- **A VAR review adds about 34 seconds** of stoppage (2019/20 and 2020/21, allowing for goals, substitutions and cards). VAR adds a little time; the 2023 rulebook added a lot.
- **Goals after the 90th minute doubled** in 2023/24 (0.12 to 0.26 a match). More stoppage means more time to score in it.
- **No VAR rise in penalties or straight reds.** VAR can review straight reds but not second yellows. Neither changed in 2019. Both rose in 2023/24, with second yellows (the dissent crackdown) more than doubling.
- **The official verdicts don't show bias.** In 43 VAR errors confirmed by the Key Match Incidents panel, the Big Six got 14 for and 8 against, and home sides 8 against 10 for away sides. Neither is beyond chance. Referees don't differ in panel accuracy more than luck allows.
- **Linear Regression matched every other model and beat the Random Forest.** Recent form makes the xCards baseline worse, not better. The baseline stays as it is.
- **Fouls and penalties won by club** ([report](docs/won_by_club_report.txt), asked for because fans' biggest grievances are often decisions *not* given). Expected fouls won come from how often each opponent is usually penalised, with no term for the club being fouled. Clubs genuinely differ (Villa +19 %, Palace and Chelsea +8 %, Sheffield United −21 %, Liverpool −8 %, Brighton −7 %, Man City −6 %), but the gap lasts season after season and moves with players and managers. That points to style (who dribbles into tackles), which Football-Data can't measure, rather than referees. No club wins unusually few or many penalties once chance is allowed for.

## Author's perspective

I live in London, was born in Watford and have supported Tottenham Hotspur all my life, and have been lucky (or unlucky) enough to watch them home and away over the years. That's partly why this project exists: every fan has a theory about the officials, and I wanted to see which ones survive contact with the data.

Knowing my bias, I tried to keep it out of the analysis. The derby list was fixed before I looked at any card data, my expectations were written down before the first result came in, and every method choice is logged in the decisions file with its date. Plenty of my hunches didn't survive. VAR hasn't brought more red cards, and the stories about a referee having it in for a club, mine included, look a lot like luck. If you spot anything that looks soft on Spurs or harsh on Arsenal, Chelsea, West Ham or Watford, the code is all here to check.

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
dashboard/      Observable Framework dashboard (Stage 4), published by .github/workflows/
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

- A per-club VAR decisions table across all VAR seasons, if a complete free source appears (ESPN's feed stopped logging reviews after 2021/22).
- 2023/24 Key Match Incidents verdicts (behind a paywall at the time of writing).
- Social media posts built on the findings above.

## Licensing and credits

- **Code and documentation:** MIT licence (see [`LICENSE`](LICENSE)).
- **Data:** belongs to its original sources and is not redistributed here. Match data from [Football-Data.co.uk](https://www.football-data.co.uk/); goal, penalty, card and final-whistle events from [ESPN](https://www.espn.co.uk/football/); ball-in-play figures from Opta via [The Analyst](https://theanalyst.com/); Key Match Incidents verdicts as reported by [ESPN](https://www.espn.co.uk/football/) and [GiveMeSport](https://www.givemesport.com/).
