---
title: How your club is refereed
---

```js
import {CORAL, TEAL, INK} from "./components/common.js";
import {CLUBS, fullName, refName, badge} from "./components/clubs.js";
import {optaBars} from "./components/opta.js";
import {animate, countUp} from "./components/animate.js";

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

# Which current referees are toughest on your club?

<p class="lede">Pick your club. Every referee who took charge of Premier League games in 2025/26 and has refereed your club at least eight times since 2015/16, ranked by how many cards your club got from them compared with what it would normally get in those same fixtures.</p>

```js
const club = view(Inputs.select(clubs, {label: "Your club", value: "Tottenham", format: fullName}));
```

```js
const mine = rows.filter((d) => d.Team === club).sort((a, b) => b.pct - a.pct);
const top = mine.slice(0, 3);
const sign = (x) => (x >= 0 ? "+" : "−") + Math.abs(x).toFixed(0) + " %";
const perMatch = (x, n) => (x / n).toFixed(2);
const perGame = (d) => {
  const x = (d.Cards - d.expectedForClub) / d.Matches, v = Math.abs(x);
  const t = v >= 0.95 && v < 1.05 ? "1" : v.toFixed(1);
  return `About ${t} ${x >= 0 ? "extra" : "fewer"} card${t === "1" ? "" : "s"} a game`;
};
```

```js
display(html`<div class="club-head">
  ${Object.assign(document.createElement("span"), {innerHTML: badge(CLUBS[club] ?? {code: club.slice(0, 3).toUpperCase(), bg: "#E5E7EB", fg: INK})})}
  <div>
    <div class="club-name">${fullName(club)}</div>
    <div class="small">${mine.length} current referee${mine.length === 1 ? " has" : "s have"} taken charge of 8+ ${fullName(club)} games</div>
  </div>
</div>`);
```

<p class="small pairs-note">These percentages can look dramatic, but most referees have taken charge of a club fewer than 20 times, so even a few extra cards can push the percentage up sharply. Across all 415 referee and club pairings, none stands out from what chance alone would produce.</p>

<div class="tiles">
  ${top.map((d, i) => html`<div class="tile ${d.pct > 0 ? "coral" : "teal"}">
    <div class="rank">${i === 0 ? "Toughest" : i === 1 ? "Second toughest" : "Third toughest"}</div>
    <div class="ref">${d.name}</div>
    <div class="big">${countUp(sign(d.pct))}</div>
    <div class="per-game">${perGame(d)}</div>
    <div class="what">${d.Cards} cards in ${d.Matches} games, where ${fullName(club)} would normally get about ${Math.round(d.expectedForClub)}</div>
    ${hasSplit ? html`<div class="stats"><span><b>${perMatch(d.Yellows, d.Matches)}</b> yellows a game</span><span><b>${d.Reds}</b> red${d.Reds === 1 ? "" : "s"} in ${d.Matches} games</span><span><b>${perMatch(d.Fouls, d.Matches)}</b> fouls a game</span></div>` : ""}
    <div class="what small">Against other clubs, ${d.name.split(" ").slice(-1)} gives ${Math.abs(d.general) < 0.5 ? "about as many cards as expected" : `${Math.abs(Math.round(d.general))} % ${d.general > 0 ? "more" : "fewer"} cards than expected`}.</div>
  </div>`)}
</div>

<p class="small seasons-note">All figures are from Premier League games between 2015/16 and 2025/26.</p>

```js
display(animate(optaBars(mine, {y: "name", x: "pct", lo: "lo", hi: "hi", n: "Matches", domain: [-90, 100], width,
  xLabel: `Cards vs what ${fullName(club)} would normally get (%)`, xLabelShort: "Cards vs normal (%)",
  tip: (d) => [
      `${d.name} and ${fullName(club)}: ${d.Matches} games, last ${d.Last_Match ? new Date(d.Last_Match).toLocaleDateString("en-GB", {month: "short", year: "numeric"}) : "2025/26 or earlier"}`,
      `${d.Cards} cards, about ${Math.round(d.expectedForClub)} expected (${sign(d.pct)})`,
      hasSplit ? `${d.Yellows} yellows, ${d.Reds} red${d.Reds === 1 ? "" : "s"}, ${d.Fouls} fouls given against them` : null,
      `Likely range ${sign(d.lo)} to ${sign(d.hi)}`,
      `Against other clubs: ${sign(d.general)}`
    ].filter(Boolean).join("\n")}), {mode: "rows"}));
```

<p class="caption">Coral bars mean more cards than normal and teal bars fewer, and the stronger the colour, the bigger the gap. The thin line is the likely range: with only 10 or 20 games, it's wide.</p>

<div class="fan-note">
<p><b>Your club's "bogey ref" probably isn't out to get you.</b> We checked 415 referee–club pairings with at least eight games together. Test that many and some will look harsh purely by coincidence, like a coin landing heads five times in a row. About 20 would look suspicious by luck alone, and we found 17. None stands out once that's allowed for, including every pairing on this page.</p>
<p><b>One honest limit:</b> this only counts what referees gave. The decisions fans remember most are often the ones not given, like the foul that wasn't called or the booking that never came, and those leave no trace in the data. The only exception is the panel's verdicts on big incidents, and those show no club being favoured either.</p>
</div>

<details class="table-view"><summary>Show the numbers</summary>

```js
Inputs.table(mine.map((d) => ({Referee: d.name, Games: d.Matches, Cards: d.Cards, "Normally expected": Math.round(d.expectedForClub), "vs normal": sign(d.pct), "Likely range": `${sign(d.lo)} to ${sign(d.hi)}`,
  ...(hasSplit ? {Yellows: d.Yellows, Reds: d.Reds, Fouls: d.Fouls} : {}), "Against other clubs": sign(d.general)})), {select: false})
```

</details>

<p class="small">Method: "normally get" is what both teams' usual card habits, the type of fixture (derby, Big Six) and the betting odds predict for those games (built on the xCards baseline), adjusted for how far above or below its baseline the club runs with every other referee. Referees in 2025/26 only, so retired referees such as Mike Dean are left out. Club badges are simple colour badges, not official crests. Full method on <a href="https://github.com/nickdanalytics/pl-referee-xcards">GitHub</a>.</p>
