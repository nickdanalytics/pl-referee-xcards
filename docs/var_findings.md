# Stage 2 findings: what VAR and empty stadiums did to refereeing

Run on the real data on 18 December 2026, using all 4,560 matches from 2014/15 to 2025/26. The full numbers are in [`var_report.txt`](var_report.txt) and [`results/var/`](../results/var/). The method was fixed in [`decisions.md`](decisions.md) before this run. One check was added afterwards, and section 4 explains why.

This stage uses **raw card counts, not xCards**. The xCards baseline follows each team's last 20 matches, so it catches up with a league-wide change within half a season and would hide the very shift being measured.

## The short version

**VAR barely changed how many cards referees give, or how big the home edge is. Empty stadiums did.** The summer VAR arrived (2019) looks like an ordinary summer on every one of those measures. The summer the fans left (2020) brought the biggest change of any summer in twelve seasons to both the home/away card gap and home teams' goal advantage.

That is a narrow claim. VAR plainly changes matches in other ways: stoppages for checks, penalties awarded on review, and goals ruled out. Football-Data does not record any of those, so this stage cannot measure them (see the end of this page).

## 1. Empty stadiums: the home edge disappeared

| Season averages | Away cards minus home cards, per match | Home goals minus away goals, per match |
|---|---|---|
| Pre-VAR (2014/15 to 2018/19) | 0.10 to 0.38 | 0.28 to 0.39 |
| 2019/20 before Covid | 0.25 | 0.29 |
| **2020/21, no crowds** | **0.04** | **0.01** |
| 2021/22 onwards, crowds back | 0.11 to 0.42 | 0.09 to 0.42 |

- **Cards:** without fans, the away side's extra cards almost vanished. In the main model the home/away gap narrowed by 10 % (q = 0.03). When each season is compared with the one before, the drop in 2020 was bigger than in any of the seven normal summers.
- **Goals:** home advantage in goals fell by about a quarter of a goal per match (model: −0.27, q = 0.01). This was also bigger than any normal summer's change. In 2020/21 home teams scored almost exactly as many goals as their visitors.
- Both results pass the placebo check (fake VAR dates in 2016 and 2017 found nothing for these two measures). They also match Stage 1 and the published "ghost games" studies.

## 2. VAR: no clear change

| Summer VAR arrived (2019) | Change | Rank against 7 normal summers |
|---|---|---|
| Yellows | +7 % | 5th of 8 |
| Reds | −6 % | 7th of 8 |
| Fouls | +3 % | 5th of 8 |
| Home/away card gap | −3 % | 7th of 8 |
| Home goal margin | −0.01 goals | 8th of 8 |

The pre-registered model said yellows jumped **15 %** when VAR arrived, with q = 0.005. **I do not believe it.** The same model "found" jumps of +24 % and −12 % at fake VAR dates in 2016 and 2017 (section 4). Yellow rates swing by up to ±20 % between ordinary seasons, probably because referees get new guidance every summer, and 2019 sits in the middle of that range.

That makes sense on reflection: VAR does not review yellow cards, and red cards are reviewed only for clear errors, which are rare.

My pre-results expectation of **more red cards since VAR** does not hold up. The reds that VAR overturns or upgrades are too few to show in a season's totals.

## 3. The surprise: red cards in 2023/24

Reds went from **0.07 a match in 2022/23 to 0.15 in 2023/24**. That was the largest jump of any summer in the data, and it came in the summer of the dissent crackdown. The obvious reading is that the crackdown produced more second yellows.

It comes with two caveats:

- 2022/23 was the lowest red-card season in the data, so part of the jump is a bounce back to normal. A rate of 0.15 matches 2015/16 (0.16).
- By 2025/26 the rate had fallen back to 0.10. Football-Data does not separate second yellows from straight reds, so the mechanism stays unproven until the FBref data (Stage 4).

The longer-run story is that **red cards are becoming rarer**. Leaving out 2023/24, they fell from 0.19 a match in 2014/15 to about 0.10.

Yellows also rose in 2023/24 (+16 % on the season before). The main model, which compares the whole post-2023 period with the long-run trend, puts the rise at +21 %. Again, that is within the size of a normal summer's swing.

## 4. How the placebo check changed the answer

The method fixed in advance had standard errors that allowed matches in the same **month** to share shocks. The placebo test then put fake VAR dates in the pre-VAR seasons. For yellows and fouls, those fake dates produced "significant" jumps (4 of 10 placebo terms had p < 0.05, where about 0.5 would be expected by chance).

The lesson is that the league moves between seasons more than between months. A one-off jump at one summer therefore has to be compared with the jumps at other summers. I added that comparison after seeing the results (logged in `decisions.md`). For each outcome it fits a separate level for each season and ranks every known change against the seven summers with no known rule change.

With only seven normal summers, the best possible result is p = 1/8 = 0.125. **Twelve seasons cannot prove that a single summer changed refereeing unless that summer stands out from every ordinary one.** The crowd effect does stand out, on two measures, and the same direction appears in the pre-registered model and in the published research. VAR does not stand out.

The pre-registered results are still reported unchanged in `var_report.txt`.

## What this does and does not show

- **"VAR" here means the VAR era.** The 2019/20 manager-card rule and the 2019 handball law started on the same day, so they cannot be separated from VAR.
- **Penalties are not tested yet.** They are the place VAR is most likely to show up, but Football-Data does not record them. They wait for FBref in Stage 4.
- **Second yellows and straight reds are combined** in Football-Data, which limits what section 3 can say.
- **Stoppages, VAR checks and goals ruled out are not available** in Football-Data, so the "longer games" part of my expectation cannot be tested here. These are where VAR is most visible to fans, and they are candidates for Stage 4 if a reliable source exists.
