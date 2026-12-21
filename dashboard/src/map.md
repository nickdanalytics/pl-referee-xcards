---
title: "Referee map: home towns"
---

```js
import {CORAL, TEAL, INK} from "./components/common.js";
import {CLUBS, fullName} from "./components/clubs.js";
import {PHOTOS} from "./components/photos.js";

const uk = await FileAttachment("data/uk_ireland.geojson").json();
const regions = await FileAttachment("data/regions.geojson").json();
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
// Faint region names and a few big cities, for orientation
const regionLabels = [
  {region: "North East", lat: 55.05, lon: -2.05}, {region: "North West", lat: 54.35, lon: -2.75},
  {region: "Yorkshire and The Humber", short: "Yorkshire", lat: 54.15, lon: -1.0}, {region: "East Midlands", lat: 52.75, lon: -0.6},
  {region: "West Midlands", lat: 52.2, lon: -2.45}, {region: "East of England", short: "East", lat: 52.45, lon: 0.75},
  {region: "London", lat: 51.62, lon: 0.35}, {region: "South East", lat: 51.1, lon: 0.45},
  {region: "South West", lat: 50.75, lon: -3.75}, {region: "Wales", lat: 52.35, lon: -3.85}
];
const cities = [
  {name: "Manchester", lat: 53.48, lon: -2.24}, {name: "Liverpool", lat: 53.41, lon: -2.98}, {name: "Leeds", lat: 53.80, lon: -1.55},
  {name: "Sheffield", lat: 53.38, lon: -1.47}, {name: "Newcastle", lat: 54.98, lon: -1.61}, {name: "Birmingham", lat: 52.49, lon: -1.89},
  {name: "Nottingham", lat: 52.95, lon: -1.15}, {name: "Bristol", lat: 51.45, lon: -2.59}, {name: "London", lat: 51.51, lon: -0.13},
  {name: "Cardiff", lat: 51.48, lon: -3.18}, {name: "Southampton", lat: 50.91, lon: -1.40}
];
const regionOf = (d) => regions.features.find((f) => d3.geoContains(f, [d.lon, d.lat]))?.properties.region ?? null;
const frame = {type: "MultiPoint", coordinates: [[-5.6, 50.0], [1.8, 50.0], [-5.6, 55.4], [1.8, 55.4]]};
```

# Not one Premier League referee is a Londoner

<p class="lede">Where the 32 referees in this project grew up, or where they were born if their upbringing isn't public. Most come from the North and the Midlands, and the North West alone produced a third of them. Pick your club to see how far each of today's referees is from your ground, or click a referee to see the grounds they visit most.</p>

```js
const currentOnly = view(Inputs.toggle({label: "Only referees active in 2025/26", value: true}));
const club = view(Inputs.select([null, ...stadiums.map((d) => d.club).sort()], {label: "Your club", value: null, format: (c) => (c ? fullName(c) : "No club picked")}));
const refInput = Inputs.select([null, ...onMap.slice().sort((a, b) => d3.ascending(a.full_name.split(" ").at(-1), b.full_name.split(" ").at(-1))).map((d) => d.referee)],
  {label: "Referee", value: null, format: (r) => (r ? refs.find((d) => d.referee === r).full_name : "No referee picked")});
const refPick = view(refInput);
```

```js
const shown = currentOnly ? onMap.filter((d) => d.current || d.referee === refPick) : onMap;
const ground = club ? stadiums.find((d) => d.club === club) : null;
const withDist = ground ? shown.map((d) => ({...d, miles: miles(ground, d)})).sort((a, b) => a.miles - b.miles) : shown;
const maxAbs = Math.max(...shown.map((d) => Math.abs(d.pct)), 1);
const badge = ground ? (CLUBS[club] ?? {code: club.slice(0, 3).toUpperCase(), bg: "#E5E7EB", fg: INK}) : null;
const counts = d3.rollup(shown, (v) => v.length, regionOf);
const ref = refPick ? refs.find((d) => d.referee === refPick) : null;
const grounds = new Map(stadiums.map((d) => [d.club, d]));
const refClubs = ref ? pairs.filter((p) => p.Referee === ref.referee && grounds.has(p.Team)).map((p) => {
  const g = grounds.get(p.Team);
  return {club: p.Team, stadium: g.stadium, lat: g.lat, lon: g.lon, games: p.Matches,
          pct: 100 * (p.Cards / (p.Expected / p.Referee_Strictness_Elsewhere) - 1), miles: miles(ref, g)};
}).sort((a, b) => b.games - a.games) : [];
const dim = (d) => (ref && d.referee !== ref.referee ? 0.25 : 1);

const plot = Plot.plot({
  width: Math.min(width, 760),
  height: Math.min(width, 760) * 1.05,
  projection: {type: "mercator", domain: frame, inset: 10},
  r: {range: [4, 16], domain: [0, 330]},
  marks: [
    Plot.geo(uk, {fill: "#F1F2F4", stroke: "#D5D9DF", strokeWidth: 0.8}),
    Plot.geo(regions, {fill: (f) => (counts.get(f.properties.region) ? "#E9EBEF" : "#F5F6F8"), stroke: "white", strokeWidth: 1.6}),
    Plot.text(regionLabels, {x: "lon", y: "lat", text: (d) => `${(d.short ?? d.region).toUpperCase()}\n${counts.get(d.region) ?? 0} ref${counts.get(d.region) === 1 ? "" : "s"}`,
      fill: "#8A919C", fontSize: 9, fontWeight: 600, lineHeight: 1.25}),
    Plot.dot(cities, {x: "lon", y: "lat", r: 1.6, fill: "#9AA1AB"}),
    Plot.text(cities, {x: "lon", y: "lat", text: "name", fill: "#9AA1AB", fontSize: 9, dy: 9}),
    ground ? Plot.link(withDist, {x1: ground.lon, y1: ground.lat, x2: "lon", y2: "lat", stroke: INK, strokeOpacity: 0.28, strokeWidth: 1.2, curve: "linear"}) : null,
    ref ? Plot.link(refClubs, {x1: ref.lon, y1: ref.lat, x2: "lon", y2: "lat", stroke: (d) => (d.pct >= 0 ? CORAL : TEAL), strokeOpacity: 0.45,
      strokeWidth: (d) => 0.6 + d.games / 14, curve: "linear"}) : null,
    ref ? Plot.dot(refClubs, {x: "lon", y: "lat", r: 3, fill: INK}) : null,
    ...["grew_up", "born"].map((b) => Plot.dot(withDist.filter((d) => d.basis === b), {x: "lon", y: "lat", r: "matches",
      fill: (d) => (d.pct >= 0 ? CORAL : TEAL), fillOpacity: (d) => dim(d) * (0.35 + 0.65 * Math.min(1, Math.abs(d.pct) / maxAbs)),
      stroke: b === "born" ? INK : "white", strokeOpacity: dim, strokeWidth: 1.5, strokeDasharray: b === "born" ? "2,2" : null})),
    ref ? Plot.dot([ref], {x: "lon", y: "lat", r: 19, fill: "none", stroke: INK, strokeWidth: 2}) : null,
    ground ? Plot.dot([ground], {x: "lon", y: "lat", r: 15, fill: badge.bg, stroke: INK, strokeOpacity: 0.3, strokeWidth: 2}) : null,
    ground ? Plot.text([ground], {x: "lon", y: "lat", text: () => badge.code, fill: badge.fg, fontWeight: 800, fontSize: 9}) : null,
    // Invisible pointer layer: drives the hover card below
    Plot.dot(withDist, Plot.pointer({x: "lon", y: "lat", maxRadius: 30, r: (d) => d.matches, fill: "none", stroke: INK, strokeWidth: 1}))
  ]
});
// Clicking a referee's dot picks them in the Referee menu (clicking them again clears it)
plot.addEventListener("click", () => {
  const d = plot.value;
  refInput.value = d ? (d.referee === refPick ? null : d.referee) : null;
  refInput.dispatchEvent(new Event("input", {bubbles: true}));
});
plot.style.cursor = "pointer";

// Hover card: photo (or initials), name, home town, record
const card = html`<div class="ref-card" style="display:none"></div>`;
const initials = (n) => n.split(" ").map((w) => w[0]).join("").slice(0, 2);
plot.addEventListener("input", () => {
  const d = plot.value;
  if (!d) return void (card.style.display = "none");
  const photo = PHOTOS[d.referee];
  card.innerHTML = "";
  card.append(html`<div class="ref-card-top">
    ${photo ? html`<img src=${photo.src} alt="">` : html`<div class="ref-initials" style="background:${d.pct >= 0 ? CORAL : TEAL}">${initials(d.full_name)}</div>`}
    <div><div class="ref-name">${d.full_name}</div><div class="ref-from">${where(d)}</div></div></div>
    <div class="ref-line">${d.matches} Premier League games, ${sign(d.pct)} cards vs expected</div>
    ${ground ? html`<div class="ref-line">${Math.round(d.miles)} miles from ${ground.stadium}</div>` : ""}
    <div class="ref-hint">${d.referee === refPick ? "Click again to clear" : "Click to see the grounds they visit most"}</div>
    ${photo ? html`<div class="ref-credit">Photo: ${photo.credit}</div>` : ""}`);
  card.style.display = "block";
});
plot.addEventListener("pointermove", (e) => {
  const box = wrap.getBoundingClientRect();
  const left = e.clientX - box.left + 16, top = e.clientY - box.top + 16;
  card.style.left = Math.min(left, box.width - 270) + "px";
  card.style.top = top + "px";
});
plot.addEventListener("pointerleave", () => (card.style.display = "none"));
const wrap = html`<div style="position:relative">${plot}${card}</div>`;
display(wrap);
```

<p class="caption">Each dot is a referee. Bigger dots have refereed more Premier League games. Coral means they give more cards than expected and teal fewer, and the stronger the colour, the bigger the gap. A solid white edge means we know where they grew up; a dotted edge means we only know where they were born. Pick a referee and lines run to the grounds of every club they've refereed eight or more times: thicker for more games, coral if that club gets more cards than normal under them, teal if fewer.</p>

```js
if (ref) {
  display(html`<h3>${ref.full_name}: clubs refereed eight or more times</h3>`);
  display(Inputs.table(refClubs.map((d) => ({Club: fullName(d.club), Ground: d.stadium, Games: d.games,
    "Cards vs normal": sign(d.pct), "Miles from home": Math.round(d.miles)})), {select: false, rows: 20}));
}
```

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
