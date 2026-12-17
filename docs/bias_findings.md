# Stage 1 findings: home advantage, fixture context, referees and clubs

First run on the real data, 17 December 2026: 4,180 matches (2015/16 to 2025/26; 2014/15 is the xCards burn-in). Full numbers in [`bias_report.txt`](bias_report.txt) and [`results/bias/`](../results/bias/). The method was fixed in [`decisions.md`](decisions.md) before this run.

Every number below is **relative to the xCards baseline**, so it already allows for how many cards the two teams usually pick up. "IRR 0.93" means 7 % fewer cards than expected.

## 1. Away teams are carded more, and the crowd seems to be why

| | Home side vs away side | 95 % CI |
|---|---|---|
| All seasons | **7 % fewer cards for the home side** | 4.5 % to 9.8 % fewer |
| Before VAR | 5 % fewer | 0.6 % to 9.7 % fewer |
| VAR with crowds | 10 % fewer | 6 % to 13 % fewer |
| **VAR without crowds** (COVID) | **no difference** (+0.2 %) | −8 % to +10 % |

My first expectation holds: away sides pick up more cards than their usual rate says they should. The telling part is the empty-stadium season: with no fans, the home/away gap vanishes. That is what published "ghost games" studies found too, and it points at the crowd rather than, say, away teams simply defending more (which the strength-gap control partly handles anyway). The gap did not shrink once VAR arrived; if anything it was larger, though VAR does not review yellow cards, so that is not a surprise.

Red cards show the same direction (13 % fewer for home sides) but are too rare for a firm answer (p = 0.13).

## 2. The fixture matters more than the referee

| Context | Cards vs expected |
|---|---|
| Core derbies (local, regional, historic) | **+15 %** |
| Big Six meeting another Big Six club | **+14 %** |
| All derbies incl. the other-London tier | +2 % (not significant) |
| One-sided on the betting (certain winner vs certain loser) | **−27 %** |
| Full-time margin of 4+ goals | **−20 %** |
| Half-time margin of 3+ goals | **−18 %** |

- Real rivalries are feistier. The "every London pairing" tier dilutes that to nothing, which is a useful finding about the derby definition itself: Brentford v Fulham is not Arsenal v Spurs.
- Referees do appear to **ease off in blowouts**. The half-time version matters, because a red card can *cause* a big full-time margin; the effect survives at half-time, so it is not just reverse causality. It cannot rule out that players simply stop competing.
- These are the reasons referees must be compared like for like: a referee who gets lots of big derbies will show more cards without being any stricter.

## 3. Referees really do differ, by about 6 %

After allowing for the fixtures they were given, the true spread between the 32 referees with 30+ matches is about **6 %** of a match's cards (a typical referee is ±0.2 cards a game from average). When referee names were shuffled at random 500 times, the spread was never this large (shuffled mean 0.9 %; real result beaten 0 times out of 500), so this is not noise.

Three referees stand out after Benjamini-Hochberg correction:

| Referee | Matches | Cards vs expected (shrunk) | Extra cards per match | q |
|---|---|---|---|---|
| **M Dean** | 195 | **+11 %** | +0.37 | 0.003 |
| **G Scott** | 105 | −9 % | −0.30 | 0.035 |
| **L Probert** | 36 | −9 % (raw −30 %) | −0.30 | 0.023 |

Mike Dean is the one most fans would have guessed. Probert's raw figure looks dramatic but rests on only 36 matches, so shrinkage pulls it most of the way back to average; that is exactly what shrinkage is for. Under random shuffles, 0 referees were flagged in 95 % of runs, so three is well beyond chance.

No referee shows an unusual **home/away** gap (everyone favours the home side by about the same amount), and no referee is unusual on **red cards** once corrected for multiple testing.

## 4. No evidence that any referee targets a particular club

415 referee-club pairs had 8+ matches. **None** survives correction, and the number with p < 0.05 before correction (17) is exactly what shuffled referees produce (mean 17.0) and below the ~21 expected by chance alone. Each pair was judged against that referee's strictness with other clubs **and** that club's usual card rate with other referees.

So my second expectation does not hold up. Spurs, Arsenal and Man United as a whole get almost exactly the cards expected from the referees they meet most (Spurs 0.98x, Arsenal 1.03x, Man United 1.03x, across their pairings with 8+ matches). The top of the list (J Moss with Chelsea, 46 cards against 30 expected over 21 games) is the sort of pairing that becomes a pub argument, but it is what you would expect to see somewhere among 415 pairs by luck.

## What this does and does not show

- **Not proof of bias, or of its absence, against a club league-wide.** If *every* referee treated a club the same way, it would sit inside that club's baseline. This project measures differences between referees.
- **Referee assignment is not random.** The models control for derbies, Big Six games, betting-odds mismatch and season, but PGMOL may match referees to games in ways those do not capture.
- **Yellows and reds only.** Football-Data cannot separate second yellows from straight reds (Stage 4, FBref).
- **"Strict" is not "wrong".** A referee showing more cards than expected may be right; this measures consistency, not accuracy (the Key Match Incidents extension in Stage 4 gets closer to accuracy).
- Sample-size rules (N ≥ 30 referees, N ≥ 8 pairs) were applied; 13 referees with fewer than 30 matches are not tested.

## Scorecard against what I expected

| Expectation (16 Dec) | Result |
|---|---|
| Away teams get more cards (home fans) | **Yes**: about 7 % more, and the gap vanished without crowds |
| Certain referees harsher on certain clubs | **No evidence** across 415 pairs |
| A handful of referees stand out | **Yes**: three, with M Dean the strictest |
| More reds since VAR | Not tested here: Stage 2 (VAR interrupted time series) |
