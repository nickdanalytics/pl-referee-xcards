---
title: Are referees consistent?
---

```js
import {CORAL, TEAL, GREY, INK} from "./components/common.js";
import {refName} from "./components/clubs.js";
import {optaBars} from "./components/opta.js";
import {animate, countUp} from "./components/animate.js";

const refs = (await FileAttachment("data/referees.csv").csv({typed: true}))
  .map((d) => ({...d, Referee: refName(d.Referee), pct: 100 * (d.Shrunk_Ratio - 1), lo: 100 * (d.Shrunk_CI_low - 1), hi: 100 * (d.Shrunk_CI_high - 1),
                verdict: d.q_value < 0.05 ? (d.Shrunk_Ratio > 1 ? "Stricter than expected" : "More lenient than expected") : "Within the normal range"}))
  .sort((a, b) => b.Shrunk_Ratio - a.Shrunk_Ratio);
const luck = (await FileAttachment("data/club_var_luck.csv").csv({typed: true})).filter((d) => d.n > 0);
const gap = (await FileAttachment("data/season_cards.csv").csv({typed: true}))
  .map((d, i) => ({...d, order: i, label: d.VAR_Period === "VAR without crowds" ? `${d.Season} (no fans)` : d.Season,
                   empty: d.VAR_Period === "VAR without crowds"}));
const verdictColour = {domain: ["Stricter than expected", "Within the normal range", "More lenient than expected"], range: [CORAL, GREY, TEAL]};
```

# Referees differ little from one another on cards, and VAR's mistakes don't seem to favour any club

<p class="lede">I compared the cards in every match with what those two teams would normally get (their expected cards, or xCards). Referees turn out to be fairly consistent with each other, but away teams do tend to get more cards than home teams. I've also looked at VAR mistakes, and which clubs they helped or hurt.</p>

## Away teams get more cards, except behind closed doors

<p class="caption">How many more cards the away side got than the home side, per match. During Covid, when matches were played behind closed doors, the gap all but vanished. Could this be concrete evidence of the crowd influencing referees? Possibly, although home teams also lost their usual goal advantage that season, which suggests other factors may have played a part.</p>

```js
animate(Plot.plot({
  width,
  height: 340, marginLeft: 130,
  x: {label: "Away cards minus home cards, per match", grid: true, domain: [-0.1, 0.45]},
  y: {label: null, domain: gap.map((d) => d.label)},
  marks: [
    Plot.ruleX([0], {stroke: INK, strokeOpacity: 0.5}),
    Plot.barX(gap, {y: "label", x: "Away_minus_Home_Cards", fill: (d) => d.empty ? TEAL : GREY, rx: 4, insetTop: 2, insetBottom: 2}),
    Plot.text(gap.filter((d) => d.empty), {y: "label", x: (d) => Math.max(0, d.Away_minus_Home_Cards), text: (d) => (d.Away_minus_Home_Cards > 0 ? "+" : "") + d.Away_minus_Home_Cards.toFixed(2), dx: 6, textAnchor: "start", fill: INK, fontWeight: 600}),
    Plot.tip(gap, Plot.pointerY({y: "label", x: "Away_minus_Home_Cards", title: (d) => `${d.Season}, ${d.VAR_Period}\nAway side got ${d.Away_minus_Home_Cards.toFixed(2)} more cards a match\n(${d.Away_Cards.toFixed(2)} away, ${d.Home_Cards.toFixed(2)} home; ${d.Matches} matches)`}))
  ]
}), {mode: "rows", last: TEAL})
```

## Referees are more consistent on cards than you might expect

<p class="caption">It can feel like certain referees are a bit more card-happy, or that certain games are refereed differently. There's some truth in both, but the gaps between referees are small. Over ten games, most show only a card or two more or fewer than average, and even Mike Dean, the strictest of the 32, showed about four more. The fixture tends to matter more: big derbies see around 15% more cards, whoever is in charge.</p>

<p class="small">Cards each referee gives compared with what the fixture would normally produce. Referees with 30+ Premier League games, 2015/16 to 2025/26.</p>

```js
const currentOnly = view(Inputs.toggle({label: "Only referees active in 2025/26"}));
```

```js
const shown = currentOnly ? refs.filter((d) => new Date(d.Last) >= new Date("2025-08-01")) : refs;
// The two referees who stay clearly different after allowing for 32 tests and a decent sample
const standout = new Map([["Mike Dean", "Clearly stricter"], ["Graham Scott", "Clearly more lenient"]]);
display(animate(optaBars(shown, {y: "Referee", x: "pct", lo: "lo", hi: "hi", n: "Matches", domain: [-24, 24], width, rowH: 28,
  xLabel: "Cards vs expected (%)", highlight: (d) => standout.has(d.Referee), note: width < 560 ? null : (d) => standout.get(d.Referee),
  refLine: {x: 15, label: "Derby: +15%"}, ends: width < 560 ? ["Fewer", "More"] : ["Fewer cards", "More cards"],
  tip: (d) => `${d.Referee} (${d.Matches} matches)\n${d.pct >= 0 ? "+" : ""}${d.pct.toFixed(1)} % cards vs expected\n95 % range ${d.lo.toFixed(1)} to ${d.hi.toFixed(1)} %\n${standout.has(d.Referee) ? "Clearly different, even after allowing for 32 tests" : d.q_value < 0.05 ? `Came out lenient, but over only ${d.Matches} games` : "Not clearly different from average on its own"}`}), {mode: "rows"}));
```

${currentOnly ? html`<div class="small">Among the referees still working in 2025/26, none stands out clearly. Stuart Attwell is the strictest (+6 %) and Andy Madley the most lenient (−6 %), both within the normal range. Mike Dean, Graham Scott and Lee Probert, the three clear cases, have all left the Premier League list.</div>` : ""}

<details class="table-view"><summary>Show the numbers</summary>

<p class="small">The thin line on each bar is the 95 % range: where a referee's true figure probably sits, given how many games they've refereed. Mike Dean (+11 %) and Graham Scott (−9 %) are outlined and labelled because they stay clearly different from average even after allowing for testing 32 referees at once. Lee Probert also came out lenient (−9 %), but over only 36 games, so he isn't singled out. The derby line is for local, regional and historic derbies, such as the North London derby or Liverpool v Everton. Counting every London pairing as a derby, Brentford v Fulham included, brings the figure down to +2 %.</p>

```js
Inputs.table(refs.map((d) => ({Referee: d.Referee, Matches: d.Matches, "Cards vs expected (%)": d.pct.toFixed(1), "95 % range": `${d.lo.toFixed(1)} to ${d.hi.toFixed(1)}`, Verdict: d.verdict})), {select: false})
```

</details>

## 43 VAR mistakes in two seasons: who benefited, and who didn't

<p class="caption">Each season, an expert panel reviews every big decision in the Premier League, such as penalties, red cards and goals. It rules on whether VAR got it wrong, either by stepping in when it shouldn't have or by staying out when it should have stepped in. It found 43 VAR errors across 2024/25 and 2025/26. The chart shows errors that went a club's way minus errors that went against it. Chelsea were the luckiest (+4) and Crystal Palace the unluckiest (−4).</p>

<p class="caption">A caveat worth noting, though: if those 43 errors had been handed out completely at random, at least one club would still end up this lucky, and another this unlucky, 86 times out of 100. The Big Six got 14 in their favour and 8 against, which is also well within what chance produces.</p>

```js
animate(Plot.plot({
  width,
  height: 560, marginLeft: 110,
  x: {label: "VAR errors in favour minus against", grid: true, domain: [-4.5, 4.5]},
  y: {label: null, domain: luck.map((d) => d.club)},
  marks: [
    Plot.ruleX([0], {stroke: INK, strokeOpacity: 0.5}),
    Plot.barX(luck, {y: "club", x: "net", fill: (d) => d.net > 0 ? TEAL : d.net < 0 ? CORAL : GREY, rx: 4, insetTop: 2, insetBottom: 2}),
    Plot.dot(luck.filter((d) => d.net === 0), {y: "club", x: 0, fill: GREY, r: 4}),
    Plot.tip(luck, Plot.pointerY({y: "club", x: "net", title: (d) => `${d.club}\n${d.var_for} errors in favour, ${d.var_against} against`}))
  ]
}), {mode: "rows"})
```

<p class="caption">Want to see how your club is treated by referees? Try <a href="./clubs">how your club is refereed</a>.</p>

<p class="small">Sources: ESPN (2024/25 full list) and GiveMeSport (2025/26 club table), both reporting the KMI panel's verdicts. 2023/24 is left out because its list is behind a paywall. Referee results: negative binomial models against the xCards baseline, shrunk towards average, Benjamini-Hochberg corrected. Full method on <a href="https://github.com/nickdanalytics/pl-referee-xcards">GitHub</a>.</p>
