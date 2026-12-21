# Stage 3 findings: can machine learning predict cards before kick-off?

Run on the real data on 21 December 2026: 4,180 matches from 2015/16 to 2025/26. The full numbers are in [`rf_report.txt`](rf_report.txt) and [`results/rf/`](../results/rf/), and the code is in [`src/analysis/rf_cards.py`](../src/analysis/rf_cards.py). The method, including every threshold and every model setting tried, was fixed in [`decisions.md`](decisions.md) before this run. Nothing was changed afterwards.

## The short version

**A Random Forest predicts a match's cards no better than the simple xCards baseline from Stage 1.** Neither does gradient boosting or a Poisson model. Before kick-off, most of what happens to the card count is chance. What *can* be known is already captured by two things: the teams' recent card habits and the betting odds.

That is a useful result rather than a failed one. It shows that xCards, a two-line formula, already extracts almost everything there is to extract, which is good news for every Stage 1 finding built on it.

## How the test worked

- **Four test seasons, 2022/23 to 2025/26.** Each was predicted by models that had only seen earlier seasons, the way a forecaster would have had to do it at the time. Model settings were chosen on the season before each test season, never on the test season itself.
- **Only information available before kick-off.** That covers the teams' card history (xCards), the betting odds, derby and Big Six flags, the referee's strictness *in earlier matches*, the month, and the VAR and rule-change era. Three extras were added to see if they help: days of rest, the league table (position, title race, relegation fight), and cards in the last five games.
- **Seven contenders:**
  - the training average (one number for every match)
  - xCards on its own
  - two Poisson count models
  - two Random Forests
  - gradient boosting

## 1. Nothing reliably beats xCards

| Model (1,520 test matches) | Average miss (cards) | Skill |
|---|---|---|
| Guess the average every time | 1.73 | 0 % |
| **xCards on its own** | **1.66** | **8.7 %** |
| Poisson model (core inputs) | 1.65 | 10.1 % |
| Poisson model (all inputs) | 1.66 | 9.6 % |
| Random Forest (core inputs) | 1.66 | 7.9 % |
| Random Forest (all inputs) | 1.65 | 8.3 % |
| Gradient boosting (all inputs) | 1.65 | 7.2 % |

*Skill = how much of the "guess the average" error a model removes. It is measured with Poisson deviance, the fair score for counts.*

- xCards is clearly better than guessing the average. That gap is the only one in this table that is statistically clear.
- The Poisson model, Random Forest and gradient boosting all sit within a whisker of xCards. Every 95 % interval for the differences includes zero. The Poisson model comes out narrowly best, but not convincingly.
- **The extras do not help.** Rest days, the league table and recent form made the forest 0.5 % better and the Poisson model slightly worse, and neither change is clear.

## 2. Why the ceiling is so low: luck

Even a perfect model misses, because two identical matches can end with three cards or seven. Simulating cards from the model's own predictions puts the error of a *perfect* forecast at a deviance of about 1.14. Guessing the average scores 1.32.

On that scale, **xCards already closes about two-thirds of the gap between knowing nothing and a perfect forecast**, and the best model about three-quarters. That leaves very little for any machine-learning model to find.

## 3. The forest's blind spot: a season unlike any before

| Test season (deviance, lower is better) | 2022/23 | 2023/24 | 2024/25 | 2025/26 |
|---|---|---|---|---|
| xCards | 1.145 | 1.193 | 1.309 | 1.168 |
| Poisson (core) | 1.140 | **1.128** | 1.298 | 1.179 |
| Random Forest (all inputs) | 1.149 | 1.253 | **1.276** | **1.161** |
| Actual cards per match | 3.66 | **4.32** | 4.19 | 3.85 |

In 2023/24, the dissent crackdown pushed cards to a level the forest had never seen, and it was the worst serious model that season. A tree can only predict values it has seen in training, so it cannot follow a league into new territory. The Poisson model scales up with the teams' rising card rates, so it coped.

In the more normal seasons either side, the forest edged ahead. **For a portfolio this is the most transferable lesson:** a tree model's accuracy depends on the future looking like the past.

## 4. What drives the prediction

Shuffling one group of inputs at a time in the test seasons, and measuring how much worse the forest gets:

| Input group | Forest gets worse by | In how many of the 4 seasons |
|---|---|---|
| Team card history (xCards) | 2.6 % | 4 |
| Betting odds | 1.8 % | 4 |
| League table and stakes | 0.4 % | 2 |
| Recent card form (last 5) | 0.3 % | 3 |
| Derby / Big Six | 0.2 % | 4 |
| Referee strictness | 0.2 % | 3 |
| Rest days, time of season, era | about 0 | |

- **The teams and the odds dominate in every season, for every model.** Referees and derbies matter consistently, but far less. That fits Stage 1: referees differ by about 6 %, while a single match swings by several cards.
- **Rest days do nothing.** Short turnarounds do not show up in the card count. Caveat: Football-Data has league games only, so a midweek Champions League match is invisible here.
- **A tipping point in the odds.** The forest's prediction drifts down gently as a match gets more one-sided. Then, once the favourite is about 70 % to win against 15 % or less, it drops by 0.2 cards in one step. The Poisson model, which can only draw smooth curves, shows a steady decline instead. The step rests on the most lopsided tenth of matches, so treat it as suggestive: in a mismatch there is less to fight over.

## 5. Card-fests and red cards

**Five or more cards** happened in 38 % of test matches. Turning each prediction into a probability:

| Forest's predicted chance (five equal groups) | 21 % | 30 % | 35 % | 40 % | 48 % |
|---|---|---|---|---|---|
| How often it happened | 28 % | 35 % | 39 % | 42 % | 46 % |

- The forest ranks matches sensibly: its most likely fifth had card-fests 1.6 times as often as its least likely fifth. It is slightly too cautious at the low end.
- Its five strongest picks for 2025/26 ended with **8, 5, 5, 5 and 9 cards**. That's a fun line, but it's five matches out of 380, so it's a highlight, not evidence.

**Red cards are a lottery.** No model beat simply saying "about one match in ten". The logistic regression and the forest classifier were both slightly *worse* than that.

## 6. Home side vs away side

Away sides received **17 % more cards** than home sides in the test seasons. When each side is modelled separately with the betting odds included, the "pure" home effect shrinks:

- To about **6 %** in the Poisson model, close to Stage 1's 7 to 8 %.
- To under 2 % in the forest.

Most of the raw gap exists because the away side is usually the underdog, and underdogs pick up more cards.

The forest's figure is not to be trusted on its own. On a simulated league with a known +33 % away gap, it also recovered only a fraction, because forests share a yes/no input's effect with the inputs it is correlated with. For the same reason, the forest did not pick up the empty-stadium effect that Stage 2 found. The Poisson and Stage 1 count models are the right tools for that question.

## 7. Why leakage matters: a demonstration

Given the match's own **fouls**, the forest's average miss in 2025/26 "improves" from 1.61 to 1.49 cards, a 7 % gain. That's more than any honest model managed over xCards. But fouls are only known after the final whistle, so the gain is cheating: the model is being handed part of the answer. This is why every input was checked in code against a list of in-match columns.

## Limits

- Only 1,520 test matches. Small differences between models cannot be separated from luck, and the intervals show that.
- Settings came from small grids fixed in advance. A wider search might squeeze out a little more, at the risk of fitting noise in the tune season.
- No cup or European matches, injuries, line-ups or kick-off times are included. Line-ups in particular (a known hothead starting) could add real information, but they are not in this data.
- The luck ceiling assumes the Poisson model's picture of randomness is right, so it is an estimate.

## What this means for the project

- **xCards earns its place as the baseline.** The Stage 1 and Stage 2 results rest on it, and machine learning could not find much it was missing.
- **The Stage 4 "Linear Regression vs Random Forest" comparison should stay small.** This stage already shows the answer for card counts. Stage 4's machine-learning effort is better spent where tree models might add something, such as penalties with FBref data.
