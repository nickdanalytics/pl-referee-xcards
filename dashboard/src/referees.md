---
title: Referees and clubs
---

```js
import {CORAL, TEAL, GREY, INK} from "./components/common.js";

const refs = (await FileAttachment("data/referees.csv").csv({typed: true}))
  .map((d) => ({...d, pct: 100 * (d.Shrunk_Ratio - 1), lo: 100 * (d.Shrunk_CI_low - 1), hi: 100 * (d.Shrunk_CI_high - 1),
                verdict: d.q_value < 0.05 ? (d.Shrunk_Ratio > 1 ? "Stricter than expected" : "More lenient than expected") : "Within the normal range"}))
  .sort((a, b) => b.Shrunk_Ratio - a.Shrunk_Ratio);
const luck = (await FileAttachment("data/club_var_luck.csv").csv({typed: true})).filter((d) => d.n > 0);
const gap = (await FileAttachment("data/season_cards.csv").csv({typed: true}))
  .map((d, i) => ({...d, order: i, label: d.VAR_Period === "VAR without crowds" ? `${d.Season} (no fans)` : d.Season,
                   empty: d.VAR_Period === "VAR without crowds"}));
const verdictColour = {domain: ["Stricter than expected", "Within the normal range", "More lenient than expected"], range: [CORAL, GREY, TEAL]};
```

# The fans matter more than the referee

<p class="lede">Every card judged against what those two teams normally pick up (the xCards baseline). Referees do differ a little, but the clearest effect in the data is the crowd.</p>

## Away teams get extra cards, until the fans disappear

<p class="caption">How many more cards the away side got than the home side, per match. In the empty-stadium games of 2020 and 2021 the gap all but vanished.</p>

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

## Referees: one strict, two lenient, the rest normal

<p class="caption">Cards each referee gives compared with what the fixture would normally produce (0 % = exactly as expected), with a 95 % range. Only Mike Dean stands out as strict. Graham Scott and Lee Probert stand out as lenient, though Probert has just 36 matches. Referees with 30+ Premier League games, 2015/16 to 2025/26.</p>

```js
Plot.plot({
  width,
  height: 640, marginLeft: 110,
  x: {label: "Cards vs expected (%)", grid: true, domain: [-20, 20]},
  y: {label: null, domain: refs.map((d) => d.Referee)},
  color: {...verdictColour, legend: true},
  marks: [
    Plot.ruleX([0], {stroke: INK, strokeOpacity: 0.5}),
    Plot.ruleY(refs, {y: "Referee", x1: "lo", x2: "hi", stroke: "verdict", strokeWidth: 2, strokeOpacity: 0.6}),
    Plot.dot(refs, {y: "Referee", x: "pct", fill: "verdict", stroke: "white", strokeWidth: 2, r: 6}),
    Plot.tip(refs, Plot.pointerY({y: "Referee", x: "pct", title: (d) => `${d.Referee} (${d.Matches} matches)\n${d.pct >= 0 ? "+" : ""}${d.pct.toFixed(1)} % cards vs expected\n95 % range ${d.lo.toFixed(1)} to ${d.hi.toFixed(1)} %\n${d.verdict}`}))
  ]
})
```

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
