# Stage 4 findings: what VAR really changed, the official verdicts, and the model tidy-ups

Reports: [`var_espn_report.txt`](var_espn_report.txt), [`kmi_report.txt`](kmi_report.txt), [`xcards_windows_report.txt`](xcards_windows_report.txt), [`rf_report.txt`](rf_report.txt) (Linear Regression rows). Method choices and their dates: [`decisions.md`](decisions.md). Dashboard: [`dashboard/`](../dashboard/).

## In one line

**VAR adds a little time. The 2023 rulebook added a lot.** A VAR review costs about half a minute of stoppage. Before 2023, referees added a standard allowance for each stoppage, about 30 seconds for a substitution and little for a goal. From 2023, they were told to add the actual time lost at every stoppage, and games got about two minutes longer. Ball-in-play time hit a record, and goals after the 90th minute doubled.

## Part A: what did VAR really change?

Data: ESPN's match feed for all 4,560 matches from 2014/15 to 2025/26 (penalties, red-card types and the minute of the final whistle), joined to Football-Data. The method is the same interrupted time series as Stage 2: a long-run trend plus steps for VAR (August 2019), empty stadiums (June 2020 to May 2021) and the 2023/24 rules. Each known change is also ranked against the jumps across the seven ordinary summers.

| Measure | Before VAR (2014/15 to 2018/19) | VAR's first summer | 2023/24 rules | Verdict |
|---|---|---|---|---|
| Second-half stoppage (minutes) | 5.1 | +0.26 (4th of 8 summers) | **+1.97 (biggest of any summer)** | The 2023 rule, not VAR |
| Goals after 90' per match | 0.14 | −30 % (4th of 8) | **+114 % (biggest)** | The 2023 rule |
| Penalties per match | 0.24 | −17 % (5th of 8) | +6 % (7th of 8) | No VAR change |
| Straight reds per match | 0.07 | −26 % (2nd of 8) | +69 % (biggest) | No VAR rise |
| Second yellows per match | 0.06 | +27 % (4th of 8) | **+134 % (biggest)** | Dissent crackdown |

- **Stoppage time.** The model does find VAR adding about half a minute (+0.48 min, p = 0.001), but the season-to-season ranking says VAR's first summer was an ordinary-sized change. The 2023/24 rule added about two minutes, four times as much.
- **How long is one VAR review?** In 2019/20 and 2020/21, the two seasons ESPN logged reviews, each second-half review added **34 seconds** of second-half stoppage (95 % range 23 to 45 s), allowing for goals, substitutions and cards. The negative control passed: first-half reviews did not lengthen the second half. Before 2023, goals added almost no stoppage at all (celebrations were not added back), so this is what referees *added*, not what reviews *cost*. The Premier League's own figure for an average check was 64 seconds in 2023/24.
- **Ball in play (Opta).** 55:26 in 2018/19, 55:40 in VAR's first season, then 58:11 in 2023/24, the most on record (54:49 the season before). Opta's records start in 2012/13 and are only published for some seasons ([`opta_ball_in_play.csv`](../data/reference/opta_ball_in_play.csv)).
- **Ball in play has since fallen back.** 56:59 in 2024/25 and 55:23 in 2025/26, close to pre-2023 levels, even though second-half stoppage is still about 7½ minutes.
- **Late goals follow-up (post hoc, 23 Dec 2026; `src/analysis/late_goals.py`, `docs/late_goals_report.txt`).** From 2023/24, late goals rose about 75 % (0.14 to 0.25 a match) while stoppage rose about 43 % (5.3 to 7.6 min), so the extra minutes explain a bit over half. Per stoppage minute, teams scored about 20 % more often (rate ratio 1.20, 95 % CI 1.01 to 1.42, p = 0.04, season-clustered; the same after allowing for the score at 90'), and the rise shows in level, one-goal and two-plus games alike. The mix of close games at 90' barely changed. Matches whose result changed after the 90th minute: about 23 a season before 2023/24, then 40, 37 and 52. The share of late goals scored by teams one goal down rose from 20 % to 24 %, but that shift is within chance (p = 0.25). Because the test was added after seeing the totals, the per-minute rise is "likely", not settled.
- **Red cards.** VAR can review straight reds but not second yellows, so second yellows are a built-in control. Neither moved when VAR arrived. Both rose in 2023/24, and second yellows more than doubled, which fits a crackdown on dissent.
- **Empty stadiums** had more penalties (+28 %) and more straight reds (+55 %), with about half a minute less stoppage, but both card results are only hints (q = 0.10), and penalty numbers also swung at a fake date in 2017.
- **Home penalties.** Home sides win about 55 % more penalties than away sides before VAR. Neither VAR nor empty stadiums changed that gap clearly.

**My expectation fails again:** I expected more reds and more penalties since VAR. Neither happened. I was right that games got longer, but for a different reason.

**Caveats.** ESPN's final-whistle minute is whole minutes, and only the second half. ESPN and Football-Data disagree on reds in 14 of 4,560 matches. ESPN stopped logging VAR reviews after 2021/22 (337, 204, 96, 15, 1, 0, 0 a season), so there is no per-club VAR table from the feed. The "time per review" check was added after the first results, at my prompt, and is labelled as such.

## Part B: the official verdicts (Key Match Incidents panel)

The panel (three ex-players or coaches, one Premier League and one PGMOL representative) rules on every key decision. Its verdicts were copied by hand from ESPN (2024/25) and GiveMeSport (2025/26): 43 VAR errors in total ([`data/reference/kmi/`](../data/reference/kmi/)).

- **"VAR luck" by club is luck.** Chelsea came out best (4 for, 0 against) and Crystal Palace worst (0 for, 4 against). Luck alone makes some club at least that lopsided 86 % of the time.
- **Big Six:** 14 VAR errors in their favour, 8 against (p = 0.29). On-field referee errors in 2025/26: 17 for, 15 against.
- **Home vs away (2024/25):** 8 errors helped the home side and 10 the away side.
- **Referees:** about 12 % of key incidents were judged wrong. Oliver, Taylor and Hooper were around 5 %, and others nearer 18 %, but with about 40 decisions each the spread is within luck (p = 0.15). The "strict" referees from Stage 1 are not clearly more error-prone (Spearman ρ = +0.28, p = 0.28).

**Caveats.** Two seasons, 43 VAR errors: this can only rule out big effects. 2023/24 (31 errors) is behind a paywall. The panel judges key incidents only (no ordinary yellows), and it is still a judgement.

## Part C: model tidy-ups

- **Linear Regression vs Random Forest.** Added to the Stage 3 walk-forward test (four seasons, 1,520 matches). Plain Linear Regression tied for the best score (Poisson deviance 1.185) and was clearly better than the Random Forest (1.210; difference +0.024, 95 % range +0.002 to +0.049). It did not clearly beat xCards on its own (−0.018, range −0.041 to +0.005). Both rank the inputs the same way: team card habits and betting odds first, then derbies, Big Six games and the league table. The "non-linear tipping points" trees were meant to find barely exist for card counts.
- **Recent-form xCards.** Twelve versions of the baseline (memories of 5, 10, 20 and 38 matches; shrinkage K = 5, 10 and 20). A 5-match memory was clearly the worst. A full season's memory was as good as 20 matches. K = 5 was very slightly better than K = 10 (by 0.2 % of deviance). The baseline stays at 20 matches and K = 10: the difference is negligible, and changing it now would quietly re-run Stages 1 to 3. This also completes the K sensitivity check planned on 16 December.

## Part D: second dashboard

Two pages built with Observable Framework and Observable Plot, published free on GitHub Pages: "VAR and stoppage time" and "Are referees consistent?". The data loaders read the committed results, so the dashboard always matches the analysis. The Tableau dashboard from Stage 1 stays.
