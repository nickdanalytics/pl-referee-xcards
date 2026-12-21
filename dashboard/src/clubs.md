---
title: Your club's referees
---

```js
import {CORAL, TEAL, INK} from "./components/common.js";
import {CLUBS, fullName, refName, badge} from "./components/clubs.js";

const refs = await FileAttachment("data/referees.csv").csv({typed: true});
const pairs = await FileAttachment("data/club_referees.csv").csv({typed: true});

// "Current" = refereed Premier League games in 2025/26, the latest full season in the data
const current = new Map(refs.filter((d) => new Date(d.Last) >= new Date("2025-08-01")).map((d) => [d.Referee, d]));
const hasSplit = pairs.columns.includes("Yellows");

// Cards vs what this club would normally get in the same fixtures. Unlike the strict
// referee-club test, this keeps the referee's general strictness in, because that is what
// a fan feels: "how harsh is this referee with us?"
const rows = pairs.filter((d) => current.has(d.Referee)).map((d) => {
  const expectedForClub = d.Expected / d.Referee_Strictness_Elsewhere;
  const sd = (d.Expected_SD ?? 1.05 * Math.sqrt(d.Expected)) / d.Referee_Strictness_Elsewhere;
  const ratio = d.Cards / expectedForClub;
  return {...d, name: refName(d.Referee), expectedForClub, pct: 100 * (ratio - 1),
          lo: 100 * ((d.Cards - 1.96 * sd) / expectedForClub - 1), hi: 100 * ((d.Cards + 1.96 * sd) / expectedForClub - 1),
          general: 100 * (d.Referee_Strictness_Elsewhere - 1)};
});
const clubs = [...new Set(rows.map((d) => d.Team))].sort();
```

# Which of today's referees are toughest on your club?

<p class="lede">Pick your club. Every referee who took charge of Premier League games in 2025/26 and has refereed your club at least eight times since 2015/16, ranked by how many cards your club got from them compared with what it would normally get in those same fixtures.</p>

```js
const club = view(Inputs.select(clubs, {label: "Your club", value: "Tottenham", format: fullName}));
```

```js
const mine = rows.filter((d) => d.Team === club).sort((a, b) => b.pct - a.pct);
const top = mine.slice(0, 3);
const sign = (x) => (x >= 0 ? "+" : "−") + Math.abs(x).toFixed(0) + " %";
const perMatch = (x, n) => (x / n).toFixed(2);
```

<div class="club-head">
  ${Object.assign(document.createElement("span"), {innerHTML: badge(CLUBS[club] ?? {code: club.slice(0, 3).toUpperCase(), bg: "#E5E7EB", fg: INK})})}
  <div>
    <div class="club-name">${fullName(club)}</div>
    <div class="small">${mine.length} current referee${mine.length === 1 ? "" : "s"} with 8+ games against ${fullName(club)}</div>
  </div>
</div>

<div class="tiles">
  ${top.map((d, i) => html`<div class="tile ${d.pct > 0 ? "coral" : "teal"}">
    <div class="rank">${i === 0 ? "Toughest" : i === 1 ? "Second toughest" : "Third toughest"}</div>
    <div class="ref">${d.name}</div>
    <div class="big">${sign(d.pct)}</div>
    <div class="what">${d.Cards} cards in ${d.Matches} games, where ${fullName(club)} would normally get about ${Math.round(d.expectedForClub)}</div>
    ${hasSplit ? html`<div class="stats"><span><b>${perMatch(d.Yellows, d.Matches)}</b> yellows a game</span><span><b>${d.Reds}</b> red${d.Reds === 1 ? "" : "s"}</span><span><b>${perMatch(d.Fouls, d.Matches)}</b> fouls a game</span></div>` : ""}
    <div class="what small">With other clubs, ${d.name.split(" ").slice(-1)} is ${sign(d.general)} on cards overall.</div>
  </div>`)}
</div>

```js
const shade = d3.scaleDiverging([-40, 0, 40], d3.interpolateRgbBasis([TEAL, "#EEF0F3", CORAL])).clamp(true);
display(Plot.plot({
  width,
  height: 70 + 30 * mine.length, marginLeft: 140, marginRight: 90,
  x: {label: `Cards vs what ${fullName(club)} would normally get (%)`, grid: true, domain: [-80, 100], tickFormat: (d) => (d > 0 ? "+" : "") + d},
  y: {label: null, domain: mine.map((d) => d.name)},
  marks: [
    Plot.ruleX([0], {stroke: INK, strokeOpacity: 0.5}),
    Plot.ruleY(mine, {y: "name", x1: (d) => Math.max(-80, d.lo), x2: (d) => Math.min(100, d.hi), stroke: "#C9CED6", strokeWidth: 2}),
    Plot.dot(mine, {y: "name", x: "pct", fill: (d) => shade(d.pct), stroke: "white", strokeWidth: 1.5, r: 8}),
    Plot.text(mine, {y: "name", x: (d) => Math.min(100, d.hi), text: (d) => `${sign(d.pct)} · ${d.Matches} games`, dx: 8, textAnchor: "start", fill: "#4B5563", fontSize: 11}),
    Plot.tip(mine, Plot.pointerY({y: "name", x: "pct", title: (d) => [
      `${d.name} and ${fullName(club)}: ${d.Matches} games, last ${d.Last_Match ? new Date(d.Last_Match).toLocaleDateString("en-GB", {month: "short", year: "numeric"}) : "2025/26 or earlier"}`,
      `${d.Cards} cards, about ${Math.round(d.expectedForClub)} expected (${sign(d.pct)})`,
      hasSplit ? `${d.Yellows} yellows, ${d.Reds} red${d.Reds === 1 ? "" : "s"}, ${d.Fouls} fouls given against them` : null,
      `Likely range ${sign(d.lo)} to ${sign(d.hi)}`,
      `With other clubs: ${sign(d.general)} overall`
    ].filter(Boolean).join("\n")}))
  ]
}));
```

<p class="caption">The dot is the result, and the grey line is its likely range. With only 10 or 20 games, that range is wide. Colour shows how far from normal: deeper coral means tougher, deeper teal means more lenient.</p>

<div class="fan-note">
<p><b>Your club's "bogey ref" probably isn't out to get you.</b> We checked 415 referee–club pairings with at least eight games together. Test that many and some will look harsh purely by coincidence, like a coin landing heads five times in a row. About 20 would look suspicious by luck alone, and we found 17. None stands out once that's allowed for, including every pairing on this page.</p>
<p><b>One honest limit:</b> this only counts what referees gave. The decisions fans remember most are often the ones not given, like the foul that wasn't called or the booking that never came, and those leave no trace in the data. The only exception is the panel's verdicts on big incidents, and those show no club being favoured either.</p>
</div>

<details class="table-view"><summary>Show the numbers</summary>

```js
Inputs.table(mine.map((d) => ({Referee: d.name, Games: d.Matches, Cards: d.Cards, "Normally expected": Math.round(d.expectedForClub), "vs normal": sign(d.pct), "Likely range": `${sign(d.lo)} to ${sign(d.hi)}`,
  ...(hasSplit ? {Yellows: d.Yellows, Reds: d.Reds, Fouls: d.Fouls} : {}), "With other clubs": sign(d.general)})), {select: false})
```

</details>

<p class="small">Method: "normally get" is what both teams' usual card habits, the type of fixture (derby, Big Six) and the betting odds predict for those games (built on the xCards baseline), adjusted for how far above or below its baseline the club runs with every other referee. Referees in 2025/26 only, so retired referees such as Mike Dean are left out. Club badges are simple colour badges, not official crests. Full method on <a href="https://github.com/nickdanalytics/pl-referee-xcards">GitHub</a>.</p>
