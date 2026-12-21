---
title: "Referee map: home towns"
---

```js
import {CORAL, TEAL, INK} from "./components/common.js";
import {CLUBS, fullName} from "./components/clubs.js";

const uk = await FileAttachment("data/uk_ireland.geojson").json();
const origins = await FileAttachment("data/referee_origins.csv").csv({typed: true});
const stadiums = await FileAttachment("data/stadiums.csv").csv({typed: true});
const effects = await FileAttachment("data/referees.csv").csv({typed: true});
const pairs = await FileAttachment("data/club_referees.csv").csv({typed: true});

const eff = new Map(effects.map((d) => [d.Referee, d]));
const refs = origins.map((d) => {
  const e = eff.get(d.referee);
  return {...d, matches: e.Matches, pct: 100 * (e.Shrunk_Ratio - 1), current: new Date(e.Last) >= new Date("2025-08-01")};
});
const onMap = refs.filter((d) => d.lat != null);
const offMap = refs.filter((d) => d.lat == null);

// Distance in miles between two points
function miles(a, b) {
  const R = 3958.8, rad = Math.PI / 180;
  const dLat = (b.lat - a.lat) * rad, dLon = (b.lon - a.lon) * rad;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}
const where = (d) => (d.basis === "grew_up" ? `Grew up in ${d.place}` : `Born in ${d.place}`);
const sign = (x) => (x >= 0 ? "+" : "−") + Math.abs(x).toFixed(0) + "%";
// England and Wales framing (Scotland's far north and Ireland are cropped)
const frame = {type: "MultiPoint", coordinates: [[-5.6, 50.0], [1.8, 50.0], [-5.6, 55.4], [1.8, 55.4]]};
```

# Not one Premier League referee is a Londoner

<p class="lede">Where the 32 referees in this project grew up, or where they were born if their upbringing isn't public. Most come from the North and the Midlands, and the North West alone produced a third of them. Pick your club to see how far each of today's referees is from your ground.</p>

```js
const currentOnly = view(Inputs.toggle({label: "Only referees active in 2025/26", value: true}));
const club = view(Inputs.select([null, ...stadiums.map((d) => d.club).sort()], {label: "Your club", value: null, format: (c) => (c ? fullName(c) : "No club picked")}));
```

```js
const shown = currentOnly ? onMap.filter((d) => d.current) : onMap;
const ground = club ? stadiums.find((d) => d.club === club) : null;
const withDist = ground ? shown.map((d) => ({...d, miles: miles(ground, d)})).sort((a, b) => a.miles - b.miles) : shown;
const maxAbs = Math.max(...shown.map((d) => Math.abs(d.pct)), 1);
const badge = ground ? (CLUBS[club] ?? {code: club.slice(0, 3).toUpperCase(), bg: "#E5E7EB", fg: INK}) : null;

display(Plot.plot({
  width: Math.min(width, 760),
  height: Math.min(width, 760) * 1.05,
  projection: {type: "mercator", domain: frame, inset: 10},
  r: {range: [4, 16], domain: [0, 330]},
  marks: [
    Plot.geo(uk, {fill: "#F1F2F4", stroke: "#D5D9DF", strokeWidth: 0.8}),
    ground ? Plot.link(withDist, {x1: ground.lon, y1: ground.lat, x2: "lon", y2: "lat", stroke: INK, strokeOpacity: 0.28, strokeWidth: 1.2, curve: "linear"}) : null,
    ...["grew_up", "born"].map((b) => Plot.dot(withDist.filter((d) => d.basis === b), {x: "lon", y: "lat", r: "matches",
      fill: (d) => (d.pct >= 0 ? CORAL : TEAL), fillOpacity: (d) => 0.35 + 0.65 * Math.min(1, Math.abs(d.pct) / maxAbs),
      stroke: b === "born" ? INK : "white", strokeWidth: 1.5, strokeDasharray: b === "born" ? "2,2" : null})),
    ground ? Plot.dot([ground], {x: "lon", y: "lat", r: 15, fill: badge.bg, stroke: INK, strokeOpacity: 0.3, strokeWidth: 2}) : null,
    ground ? Plot.text([ground], {x: "lon", y: "lat", text: () => badge.code, fill: badge.fg, fontWeight: 800, fontSize: 9}) : null,
    Plot.tip(withDist, Plot.pointer({x: "lon", y: "lat", title: (d) => [
      `${d.full_name}`,
      d.detail,
      `${d.matches} Premier League games, ${sign(d.pct)} cards vs expected`,
      ground ? `${Math.round(d.miles)} miles from ${ground.stadium}` : null
    ].filter(Boolean).join("\n")}))
  ]
}));
```

<p class="caption">Each dot is a referee. Bigger dots have refereed more Premier League games. Coral means they give more cards than expected and teal fewer, and the stronger the colour, the bigger the gap. A solid white edge means we know where they grew up; a dotted edge means we only know where they were born.</p>

```js
if (ground) {
  const games = new Map(pairs.filter((p) => p.Team === club).map((p) => [p.Referee, p]));
  display(Inputs.table(withDist.map((d) => {
    const p = games.get(d.referee);
    return {Referee: d.full_name, "From": where(d), "Miles from your ground": Math.round(d.miles),
            [`Games with ${fullName(club)}`]: p ? p.Matches : "fewer than 8",
            [`Cards vs normal for ${fullName(club)}`]: p ? sign(100 * (p.Cards / (p.Expected / p.Referee_Strictness_Elsewhere) - 1)) : ""};
  }), {select: false, rows: 20}));
}
```

<div class="fan-note"><p><b>Do referees go easy on clubs near home?</b> Referees aren't given games involving clubs from the town or city where they live. Across the 34 referee–club pairings from the same broad region with eight or more games together, those clubs got 1.02 times the cards expected, against 1.00 for every other pairing. That's no sign of a home-region soft spot.</p></div>

<p class="small">Not on the map: ${offMap.map((d) => `${d.full_name} (${d.detail})`).join("; ")}. Sources: mostly Wikipedia and local press, checked 21 December 2026; each referee's source is in the project's <a href="https://github.com/nickdanalytics/pl-referee-xcards/blob/main/data/reference/geo/referee_origins.csv">reference file</a>. Map outlines: Natural Earth.</p>
