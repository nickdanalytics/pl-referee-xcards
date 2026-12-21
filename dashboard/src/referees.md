---
title: Referees and clubs
---

```js
import {CORAL, TEAL, GREY, INK} from "./components/common.js";
import {refName} from "./components/clubs.js";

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

# The fans matter more than the referee

<p class="lede">Every card judged against what those two teams normally pick up (the xCards baseline). Referees do differ a little, but the clearest effect in the data is the crowd. Want your own club? See <a href="./clubs">your club's referees</a>.</p>

## Away teams get extra cards, until the fans disappear

<p class="caption">How many more cards the away side got than the home side, per match. In the Covid matches played behind closed doors, the gap all but vanished. Referees, it seems, hear the crowd more than they'd like to admit.</p>

```js
Plot.plot({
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
})
```

## Referees: a real spread, but only three stand out for sure

<p class="caption">Cards each referee gives compared with what the fixture would normally produce (0 % = exactly as expected). Colour shows how far from normal: deeper coral = stricter, deeper teal = more lenient. The line is the 95 % range. A dark ring marks the three referees who stay clearly different even after allowing for testing 32 referees at once. Referees with 30+ Premier League games, 2015/16 to 2025/26.</p>

```js
const currentOnly = view(Inputs.toggle({label: "Only referees active in 2025/26"}));
```

```js
const shown = currentOnly ? refs.filter((d) => new Date(d.Last) >= new Date("2025-08-01")) : refs;
const shade = d3.scaleDiverging([-12, 0, 12], d3.interpolateRgbBasis([TEAL, "#EEF0F3", CORAL])).clamp(true);
display(Plot.plot({
  width,
  height: 60 + 19 * shown.length, marginLeft: 110, marginRight: 60,
  x: {label: "Cards vs expected (%)", grid: true, domain: [-20, 20], tickFormat: (d) => (d > 0 ? "+" : "") + d},
  y: {label: null, domain: shown.map((d) => d.Referee)},
  marks: [
    Plot.ruleX([0], {stroke: INK, strokeOpacity: 0.5}),
    Plot.ruleY(shown, {y: "Referee", x1: "lo", x2: "hi", stroke: "#C9CED6", strokeWidth: 2}),
    Plot.dot(shown, {y: "Referee", x: "pct", fill: (d) => shade(d.pct), stroke: (d) => d.q_value < 0.05 ? INK : "white", strokeWidth: (d) => d.q_value < 0.05 ? 2.5 : 1.5, r: 7}),
    Plot.text(shown, {y: "Referee", x: "hi", text: (d) => `${d.pct >= 0 ? "+" : ""}${d.pct.toFixed(0)}%`, dx: 8, textAnchor: "start", fill: "#4B5563", fontSize: 11}),
    Plot.tip(shown, Plot.pointerY({y: "Referee", x: "pct", title: (d) => `${d.Referee} (${d.Matches} matches)\n${d.pct >= 0 ? "+" : ""}${d.pct.toFixed(1)} % cards vs expected\n95 % range ${d.lo.toFixed(1)} to ${d.hi.toFixed(1)} %\n${d.q_value < 0.05 ? "Clearly different, even after allowing for 32 tests" : "Not clearly different from average on its own"}`}))
  ]
}));
```

<div class="small">${currentOnly
  ? "Among the referees still working in 2025/26, none stands out clearly. Stuart Attwell is the strictest (+6 %) and Andy Madley the most lenient (−6 %), both within the normal range. Mike Dean, Graham Scott and Lee Probert, the three clear cases, have all left the Premier League list."
  : "Read it like this: Mike Dean (+11 %), Graham Scott (−9 %) and Lee Probert (−9 %, only 36 games) are the clear cases. But the spread in between is real too. David Coote (+7 %) and Martin Atkinson (−7 %) are each not quite clear of average on their own, yet compared with each other Coote gave about 15 % more cards in a like-for-like fixture."}</div>

<details class="table-view"><summary>Show the numbers</summary>

```js
Inputs.table(refs.map((d) => ({Referee: d.Referee, Matches: d.Matches, "Cards vs expected (%)": d.pct.toFixed(1), "95 % range": `${d.lo.toFixed(1)} to ${d.hi.toFixed(1)}`, Verdict: d.verdict})), {select: false})
```

</details>

## "VAR luck" by club: it's luck

<p class="caption">VAR errors confirmed by the Premier League's Key Match Incidents panel, 2024/25 and 2025/26 (43 errors): errors that went a club's way minus errors against it. Chelsea came out best and Crystal Palace worst, but luck alone makes some club at least this lopsided 86 % of the time. The Big Six got 14 errors in their favour and 8 against, which isn't beyond chance either.</p>

```js
Plot.plot({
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
})
```

<p class="small">Sources: ESPN (2024/25 full list) and GiveMeSport (2025/26 club table), both reporting the KMI panel's verdicts. 2023/24 is left out because its list is behind a paywall. Referee results: negative binomial models against the xCards baseline, shrunk towards average, Benjamini-Hochberg corrected. Full method on <a href="https://github.com/nickdanalytics/pl-referee-xcards">GitHub</a>.</p>
