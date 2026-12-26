---
title: VAR and stoppage time
---

```js
import {animate, countUp} from "./components/animate.js";
import {CORAL, TEAL, GREY, INK, bySeason, seasonAxisFor, seasonLabel, mmssToMin, minToMmss, startYear} from "./components/common.js";

const espnRaw = await FileAttachment("data/season_espn.csv").csv({typed: true});
const bip = (await FileAttachment("data/ball_in_play.csv").csv())
  .map((d) => ({...d, year: startYear(d.season), bip: mmssToMin(d.ball_in_play_mmss)}));
const review = await FileAttachment("data/review_time.csv").csv({typed: true});

const seasons = bySeason(espnRaw, ["Pens", "Home_Pens", "Away_Pens", "Straight_Reds", "Second_Yellows", "Added_2H", "Late_Goals"]);
const perReview = review.find((d) => d.term === "VAR_2H");
const pre = seasons.filter((d) => d.year <= 2018);
const avg = (rows, c) => rows.reduce((s, d) => s + d[c], 0) / rows.length;
const lateBefore = avg(seasons.filter((d) => d.year <= 2022), "Late_Goals"), lateSince = avg(seasons.filter((d) => d.year >= 2023), "Late_Goals");
const s2223 = seasons.find((d) => d.year === 2022), s2324 = seasons.find((d) => d.year === 2023);

// Summer markers: drawn between seasons (2018/19 -> 2019/20 is x = 2018.5)
const rules = [
  {x: 2018.5, label: "VAR arrives", short: "VAR", color: TEAL},
  {x: 2022.5, label: "Stoppage-time change (2023)", short: "2023 change", color: CORAL}
];
const narrow = (w) => w < 560;
function ruleMarks(yTop) {
  return [
    Plot.ruleX(rules, {x: "x", stroke: (d) => d.color, strokeOpacity: 0.9, strokeWidth: 1.5, strokeDasharray: "4,3"}),
    Plot.text(rules, {x: "x", y: yTop, text: narrow(width) ? "short" : "label", dx: 4, textAnchor: "start", fill: "#4B5563", fontSize: 11})
  ];
}
```

# Matches are now longer: the big jump in stoppage time came in 2023, not when VAR arrived.

<p class="lede">This page covers twelve Premier League seasons (4,560 matches), using the minute each match ended. A VAR review adds about half a minute of stoppage time. The much bigger change came in 2023/24, and it added about two minutes a match.</p>

<div class="fan-note"><p><b>What changed in 2023/24:</b> referees used to add a set allowance for each stoppage, about 30 seconds for a substitution, while time lost to goal celebrations usually wasn't added at all. Since 2023/24 they add the actual time lost to every goal celebration, substitution, injury, penalty, red card and VAR check.</p></div>

<p class="caption">VAR checks are now timed too, so VAR is part of the two minutes, but probably only a small part. Most of it is goals, substitutions and injuries being timed properly.</p>

<div class="tiles">
  <div class="tile teal"><div class="eyebrow">VAR</div><div class="big">${countUp(`+${Math.round(perReview.estimate * 60)} s`)}</div><div class="what">extra stoppage time for each VAR review. Total stoppage then jumped from 2023 onwards (see next tile).</div></div>
  <div class="tile coral"><div class="eyebrow">2023 change</div><div class="big">${countUp(`+${(s2324.Added_2H - s2223.Added_2H).toFixed(1)} min`)}</div><div class="what">second-half stoppage, 2022/23 to 2023/24, the first season of the stoppage-time change</div></div>
  <div class="tile coral"><div class="eyebrow">2023 change</div><div class="big">${countUp(`${lateBefore.toFixed(2)} → ${lateSince.toFixed(2)}`)}</div><div class="what">goals after the 90th minute per match, before 2023 vs since</div></div>
</div>

## Second-half stoppage time

<p class="caption">Average stoppage time at the end of the second half. It barely moved when VAR arrived, no more than it often changes from one season to the next. The stoppage-time change then added two minutes in 2023/24. It dropped back a little in 2024/25, when referees stopped adding the first 30 seconds of goal celebrations.</p>

```js
animate(Plot.plot({
  width,
  height: 320, marginTop: 30,
  x: seasonAxisFor(width),
  y: {label: "Minutes", domain: [4, 9], grid: true},
  marks: [
    ...ruleMarks(8.9),
    Plot.lineY(seasons, {x: "year", y: "Added_2H", stroke: CORAL, strokeWidth: 2}),
    Plot.dot(seasons, {x: "year", y: "Added_2H", fill: CORAL, stroke: "white", strokeWidth: 2, r: 4.5}),
    Plot.text(seasons.filter((d) => d.year === 2023), {x: "year", y: "Added_2H", text: (d) => `${d.Added_2H.toFixed(1)} min`, dy: -14, fill: INK, fontWeight: 600}),
    Plot.text(seasons.filter((d) => d.year === 2014), {x: "year", y: "Added_2H", text: (d) => `${d.Added_2H.toFixed(1)} min`, dy: -14, dx: 14, fill: INK, fontWeight: 600}),
    Plot.tip(seasons, Plot.pointerX({x: "year", y: "Added_2H", title: (d) => `${d.Season}\n${d.Added_2H.toFixed(2)} min of second-half stoppage\n${d.Matches} matches`}))
  ]
}))
```

<details class="table-view"><summary>Show the numbers</summary>

```js
Inputs.table(seasons.map((d) => ({Season: d.Season, "Matches": d.Matches, "2nd-half stoppage (min)": d.Added_2H.toFixed(2), "Goals after 90'": d.Late_Goals.toFixed(2)})), {select: false})
```

</details>

## VAR didn't reduce the time the ball is in play. The 2023 change added three minutes, but most of it has since gone.

<p class="caption">I wanted to know whether VAR was eating into the actual football, with the clock running down while reviews dragged on. It wasn't. Opta's average ball-in-play time barely moved when VAR arrived (55:26 to 55:40). The bigger change came in 2023/24, when the time lost to stoppages started being added back: ball-in-play jumped from 54:49 to 58:11, the most on record. It may sound obvious, but adding time back meant more football. That rise hasn't lasted, though. It fell to 56:59 the next season and 55:23 last season, close to where it was before. Opta only publishes these figures for the seasons shown, so the line breaks before 2016/17.</p>

```js
animate(Plot.plot({
  width,
  height: 300, marginTop: 30,
  x: seasonAxisFor(width),
  y: {label: "Minutes of ball in play", domain: [54, 59], grid: true},
  marks: [
    ...ruleMarks(58.9),
    Plot.lineY(bip.filter((d) => d.year >= 2016), {x: "year", y: "bip", stroke: TEAL, strokeWidth: 2}),
    Plot.dot(bip, {x: "year", y: "bip", fill: TEAL, stroke: "white", strokeWidth: 2, r: 4.5}),
    Plot.text(bip.filter((d) => d.year === 2023), {x: "year", y: "bip", text: "ball_in_play_mmss", dy: -14, fill: INK, fontWeight: 600}),
    Plot.text(bip.filter((d) => d.year === 2013), {x: "year", y: "bip", text: (d) => narrow(width) ? d.ball_in_play_mmss : `${d.ball_in_play_mmss} (record high until 2023/24)`, dx: 10, textAnchor: "start", fill: INK, fontWeight: 600}),
    Plot.tip(bip, Plot.pointerX({x: "year", y: "bip", title: (d) => `${d.season}\n${d.ball_in_play_mmss} of ball in play${d.match_length_mmss ? `\nmatch length ${d.match_length_mmss}` : ""}`}))
  ]
}))
```

<details class="table-view"><summary>Show the numbers and sources</summary>

```js
Inputs.table(bip.map((d) => ({Season: d.season, "Ball in play": d.ball_in_play_mmss, "Match length": d.match_length_mmss || "", Source: d.source})), {select: false})
```

</details>

## Since 2023, about twice as many results change after the 90th minute.

<p class="caption">Goals after the 90th minute, per match. It could be as simple as teams having more minutes to attack in, which would explain just over half of the rise. The data can't say what's behind the rest. Defenders may be tiring in longer matches, especially as they're substituted less often than other players, or some of it could simply be chance. Between 37 and 52 matches a season have now changed result in stoppage time, against about 23 before 2023/24.</p>

```js
animate(Plot.plot({
  width,
  height: 280, marginTop: 30,
  x: seasonAxisFor(width),
  y: {label: "Goals after 90' per match", domain: [0, 0.32], grid: true},
  marks: [
    ...ruleMarks(0.31),
    Plot.rectY(seasons, {x1: (d) => d.year - 0.32, x2: (d) => d.year + 0.32, y: "Late_Goals", fill: (d) => d.year >= 2023 ? CORAL : GREY, rx: 4}),
    Plot.tip(seasons, Plot.pointerX({x: "year", y: "Late_Goals", title: (d) => `${d.Season}\n${d.Late_Goals.toFixed(2)} goals after 90' per match`}))
  ]
}))
```

## VAR didn't bring more red cards. The jump came in 2023/24, and it has since faded.

<p class="caption">In these seasons, VAR could upgrade or cancel a straight red but couldn't review a second yellow. If VAR had changed refereeing as much as fans often say, straight reds would have moved in 2019/20. They didn't. Red cards haven't risen since VAR: both kinds jumped in 2023/24, the season of the dissent crackdown, when second yellows more than doubled, and they've drifted back down since.</p>

```js
const reds = seasons.flatMap((d) => [
  {year: d.year, Season: d.Season, kind: "Straight red", value: d.Straight_Reds},
  {year: d.year, Season: d.Season, kind: "Second yellow", value: d.Second_Yellows}
]);
display(animate(Plot.plot({
  width,
  height: 300, marginTop: 30, marginRight: narrow(width) ? 16 : 100,
  x: seasonAxisFor(width),
  y: {label: "Per match", domain: [0, 0.1], grid: true},
  color: {domain: ["Straight red", "Second yellow"], range: [TEAL, CORAL], legend: true},
  marks: [
    ...ruleMarks(0.098),
    Plot.lineY(reds, {x: "year", y: "value", stroke: "kind", strokeWidth: 2}),
    Plot.dot(reds, {x: "year", y: "value", fill: "kind", stroke: "white", strokeWidth: 2, r: 4}),
    narrow(width) ? null : Plot.text(reds, Plot.selectLast({x: "year", y: "value", z: "kind", text: "kind", dx: 8, textAnchor: "start", fill: INK})),
    Plot.tip(reds, Plot.pointer({x: "year", y: "value", title: (d) => `${d.Season}\n${d.kind}: ${d.value.toFixed(3)} per match`}))
  ]
})));
```

## Penalties: no VAR bump

<p class="caption">Penalties taken per match. VAR's arrival changed nothing measurable. The empty-stadium season (2020/21) had the most, mainly because away sides got more, but penalties swing a lot between ordinary seasons too.</p>

```js
const pens = seasons.flatMap((d) => [
  {year: d.year, Season: d.Season, side: "Home side", value: d.Home_Pens},
  {year: d.year, Season: d.Season, side: "Away side", value: d.Away_Pens}
]);
display(animate(Plot.plot({
  width,
  height: 300, marginTop: 30, marginRight: narrow(width) ? 16 : 90,
  x: seasonAxisFor(width),
  y: {label: "Penalties per match", domain: [0, 0.2], grid: true},
  color: {domain: ["Home side", "Away side"], range: [TEAL, CORAL], legend: true},
  marks: [
    ...ruleMarks(0.197),
    Plot.lineY(pens, {x: "year", y: "value", stroke: "side", strokeWidth: 2}),
    Plot.dot(pens, {x: "year", y: "value", fill: "side", stroke: "white", strokeWidth: 2, r: 4}),
    narrow(width) ? null : Plot.text(pens, Plot.selectLast({x: "year", y: "value", z: "side", text: "side", dx: 8, textAnchor: "start", fill: INK})),
    Plot.tip(pens, Plot.pointer({x: "year", y: "value", title: (d) => `${d.Season}\n${d.side}: ${d.value.toFixed(3)} penalties per match`}))
  ]
})));
```

<details class="table-view"><summary>Show the numbers</summary>

```js
Inputs.table(seasons.map((d) => ({Season: d.Season, "Penalties": d.Pens.toFixed(2), "Home": d.Home_Pens.toFixed(2), "Away": d.Away_Pens.toFixed(2), "Straight reds": d.Straight_Reds.toFixed(3), "Second yellows": d.Second_Yellows.toFixed(3)})), {select: false})
```

</details>

<p class="small">Method: interrupted time series with separate steps for VAR (Aug 2019), empty stadiums (Jun 2020 to May 2021) and the 2023/24 changes (the stoppage-time change and the dissent crackdown), each checked against the jumps across seven ordinary summers. Seasons run August to May; 2019/20 combines the with-crowds and empty-stadium parts. The VAR estimate uses 2019/20 and 2020/21, the only seasons where the match feed logs every VAR review. The point about defenders being substituted less often comes from <a href="https://www.premierleague.com/en/news/4437338/opta-analysis-of-why-more-late-goals-are-being-scored-in-2025-26-premier-league-season">Opta's analysis on premierleague.com</a>. Full write-up and code on <a href="https://github.com/nickdanalytics/pl-referee-xcards">GitHub</a>.</p>
