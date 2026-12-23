---
title: "Referee map: home towns"
---

```js
import {CORAL, TEAL, INK} from "./components/common.js";
import {CLUBS, fullName} from "./components/clubs.js";
import {animate} from "./components/animate.js";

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
const cities = [
  {name: "Manchester", lat: 53.48, lon: -2.24}, {name: "Liverpool", lat: 53.41, lon: -2.98}, {name: "Leeds", lat: 53.80, lon: -1.55},
  {name: "Sheffield", lat: 53.38, lon: -1.47}, {name: "Newcastle", lat: 54.98, lon: -1.61}, {name: "Birmingham", lat: 52.49, lon: -1.89},
  {name: "Nottingham", lat: 52.95, lon: -1.15}, {name: "Bristol", lat: 51.45, lon: -2.59}, {name: "London", lat: 51.51, lon: -0.13},
  {name: "Cardiff", lat: 51.48, lon: -3.18}, {name: "Southampton", lat: 50.91, lon: -1.40}
];
const frame = {type: "MultiPoint", coordinates: [[-5.6, 50.0], [1.8, 50.0], [-5.6, 55.4], [1.8, 55.4]]};
```

# Not one Premier League referee is a Londoner

<p class="lede">Where the 32 referees in this project grew up, or where they were born if their upbringing isn't public. Most come from the North and the Midlands, and the North West alone produced a third of them. Click a referee, or pick one from the list, to see every Premier League ground and how they've refereed each club.</p>

```js
const currentOnly = view(Inputs.toggle({label: "Only referees active in 2025/26", value: true}));
const refInput = Inputs.select([null, ...onMap.slice().sort((a, b) => d3.ascending(a.full_name.split(" ").at(-1), b.full_name.split(" ").at(-1))).map((d) => d.referee)],
  {label: "Referee", value: null, format: (r) => (r ? refs.find((d) => d.referee === r).full_name : "No referee picked")});
const refPick = view(refInput);
const mapIntro = {done: false};
```

```js
// The 20 clubs of 2025/26 (from the match data); with the toggle off, every club in the data
const CURRENT_CLUBS = new Set(["Arsenal", "Aston Villa", "Bournemouth", "Brentford", "Brighton", "Burnley", "Chelsea", "Crystal Palace", "Everton", "Fulham",
  "Leeds", "Liverpool", "Man City", "Man United", "Newcastle", "Nott'm Forest", "Sunderland", "Tottenham", "West Ham", "Wolves"]);
const shown = currentOnly ? onMap.filter((d) => d.current || d.referee === refPick) : onMap;
const maxAbs = Math.max(...shown.map((d) => Math.abs(d.pct)), 1);
const ref = refPick ? refs.find((d) => d.referee === refPick) : null;
const pairOf = new Map(pairs.filter((p) => ref && p.Referee === ref.referee).map((p) => [p.Team, p]));
const clubs = ref ? stadiums.filter((g) => !currentOnly || CURRENT_CLUBS.has(g.club)).map((g) => {
  const p = pairOf.get(g.club);
  const b = CLUBS[g.club] ?? {code: g.club.slice(0, 3).toUpperCase(), bg: "#E5E7EB", fg: INK};
  return {kind: "club", club: g.club, stadium: g.stadium, lat: g.lat, lon: g.lon, code: b.code, bg: b.bg, fg: b.fg,
          miles: miles(ref, g), games: p ? p.Matches : null, yellows: p ? p.Yellows / p.Matches : null,
          pct: p ? 100 * (p.Cards / (p.Expected / p.Referee_Strictness_Elsewhere) - 1) : null};
}).sort((a, b) => a.miles - b.miles) : [];
// Nudge badges apart where grounds sit close together (London, Merseyside, Manchester), keeping each near its ground
const W = Math.min(width, 760), H = W * 1.05;
const k = Math.max(0.7, W / 760); // shrink marks a little on phones
const touch = matchMedia("(pointer: coarse)").matches;
const shownCities = W < 500 ? cities.filter((c) => !["Bristol", "Sheffield", "Southampton", "Nottingham"].includes(c.name)) : cities;
const proj = d3.geoMercator().fitExtent([[10, 10], [W - 10, H - 10]], frame);
for (const c of clubs) [c.x, c.y] = [c.tx, c.ty] = proj([c.lon, c.lat]);
const sim = d3.forceSimulation(clubs).force("x", d3.forceX((d) => d.tx).strength(0.25)).force("y", d3.forceY((d) => d.ty).strength(0.25))
  .force("collide", d3.forceCollide(10.5 * k)).stop();
for (let i = 0; i < 200; ++i) sim.tick();
for (const c of clubs) [c.blon, c.blat] = proj.invert([c.x, c.y]);
const dim = () => 1;
// Once a referee is picked, the other referees drop out: the comparison is that referee against each club
const visibleRefs = ref ? shown.filter((d) => d.referee === ref.referee) : shown;

const plot = Plot.plot({
  width: W,
  height: H,
  projection: {type: "mercator", domain: frame, inset: 10},
  r: {range: [4 * k, 16 * k], domain: [0, 330]},
  marks: [
    Plot.geo(uk, {fill: "#F1F2F4", stroke: "#D5D9DF", strokeWidth: 0.8}),
    Plot.geo(regions, {fill: "#EDEFF2", stroke: "white", strokeWidth: 1.4}),
    Plot.dot(shownCities, {x: "lon", y: "lat", r: 1.6, fill: "#9AA1AB"}),
    Plot.text(shownCities, {x: "lon", y: "lat", text: "name", fill: "#9AA1AB", fontSize: 9 * k, dy: 9 * k}),
    ref ? Plot.link(clubs, {x1: ref.lon, y1: ref.lat, x2: "blon", y2: "blat", stroke: INK, strokeOpacity: 0.16, strokeWidth: 1, curve: "linear"}) : null,
    ...["grew_up", "born"].map((b) => Plot.dot(visibleRefs.filter((d) => d.basis === b), {x: "lon", y: "lat", r: "matches",
      fill: (d) => (d.pct >= 0 ? CORAL : TEAL), fillOpacity: (d) => dim(d) * (0.35 + 0.65 * Math.min(1, Math.abs(d.pct) / maxAbs)),
      stroke: b === "born" ? INK : "white", strokeOpacity: dim, strokeWidth: 1.5, strokeDasharray: b === "born" ? "2,2" : null, className: "refdot"})),
    ref ? Plot.dot([ref], {x: "lon", y: "lat", r: 19 * k, fill: "none", stroke: INK, strokeWidth: 2}) : null,
    ref ? Plot.dot(clubs, {x: "blon", y: "blat", r: 9 * k, fill: "bg", stroke: "white", strokeWidth: 1.5, className: "badge"}) : null,
    ref ? Plot.text(clubs, {x: "blon", y: "blat", text: "code", fill: "fg", fontWeight: 800, fontSize: 6.5 * k, className: "badge"}) : null,
    // Invisible pointer layer over referees and grounds: drives the hover card below
    Plot.dot([...visibleRefs.map((d) => ({...d, kind: "ref"})), ...clubs.map((d) => ({...d, lon: d.blon, lat: d.blat}))], Plot.pointer({x: "lon", y: "lat", maxRadius: 30,
      // r runs through the size scale (sqrt, 4k to 16k px over 0 to 330 games), so a club's value is
      // chosen to come out at 9k + 4 px: a ring just outside the badge rather than across it
      r: (d) => (d.kind === "club" ? 330 * Math.pow((5 * k + 4) / (12 * k), 2) : d.matches), fill: "none", stroke: INK, strokeWidth: 1.5}))
  ]
});
// Entrance: referee dots pop in the first time the map is drawn; picking a referee
// then draws the lines out to every ground and pops the club badges in after them
animate(plot, {mode: "map", pop: mapIntro.done ? ".badge" : ".refdot, .badge", draw: true});
mapIntro.done = true;
// Clicking a referee picks them in the Referee menu; clicking them again, or empty map, clears it
plot.addEventListener("click", () => {
  const d = plot.value;
  if (d?.kind === "club") return void (touch && show(d));
  refInput.value = d ? (d.referee === refPick ? null : d.referee) : null;
  refInput.dispatchEvent(new Event("input", {bubbles: true}));
});
plot.style.cursor = "pointer";

// Hover card: a referee (name, where from, two numbers) or, once a referee is picked, a club
const card = html`<div class="ref-card" style="display:none"></div>`;
const stat = (value, label, unit = "") => html`<div><div class="ref-value">${value}${unit ? html`<span class="ref-unit"> ${unit}</span>` : ""}</div><div class="ref-label">${label}</div></div>`;
function show(d) {
  if (!d) return void (card.style.display = touch && ref ? "block" : "none");
  if (d.kind === "club") {
    card.style.setProperty("--accent", d.pct == null ? "#AEB4BE" : d.pct >= 0 ? CORAL : TEAL);
    card.replaceChildren(html`<div class="ref-name">${fullName(d.club)}</div>
      <div class="ref-from">${d.stadium} · ${Math.round(d.miles)} miles from where ${ref.full_name.split(" ").at(-1)} ${ref.basis === "grew_up" ? "grew up" : "was born"}</div>
      <div class="ref-stats">
        ${d.games ? [stat(sign(d.pct), "cards vs normal"), stat(d.yellows.toFixed(2), "yellows a game")] : stat("–", "fewer than 8 games together")}
      </div>
      ${d.games ? html`<div class="ref-hint">${d.games} games with ${ref.full_name.split(" ").at(-1)} in charge</div>` : ""}`);
  } else {
    card.style.setProperty("--accent", d.pct >= 0 ? CORAL : TEAL);
    card.replaceChildren(html`<div class="ref-name">${d.full_name}</div>
      <div class="ref-from">${where(d)}</div>
      <div class="ref-stats">${stat(sign(d.pct), "cards vs expected")}${stat(d.matches, "games refereed")}</div>
      <div class="ref-hint">${d.referee === refPick ? touch ? "Tap again to clear" : "Click to clear" : touch ? "Tap to see every ground" : "Click to see every ground"}</div>`);
  }
  card.style.display = "block";
}
// On phones the card stays put after you lift your finger; it only changes on the next tap
plot.addEventListener("input", () => { if (touch && plot.value == null) return; show(plot.value); });
if (touch && ref) show({...ref, kind: "ref"});
if (!touch) plot.addEventListener("pointermove", (e) => {
  const box = wrap.getBoundingClientRect();
  const left = e.clientX - box.left + 16, top = e.clientY - box.top + 16;
  card.style.left = Math.min(left, box.width - 300) + "px";
  card.style.top = Math.min(top, box.height - 190) + "px";
});
if (!touch) plot.addEventListener("pointerleave", () => (card.style.display = "none"));
if (touch) card.classList.add("ref-card-static");
// Gentle zoom (up to 2x): buttons, pinch on a trackpad or phone, drag to move once zoomed.
// The zoom is kept when a referee is picked (the map redraws, the view stays).
const view = (globalThis.__mapView ??= {z: 1, x: 0, y: 0});
const ZMAX = 2;
const stage = html`<div class="map-stage">${plot}</div>`;
const zoomUI = html`<div class="map-zoom"><button type="button" aria-label="Zoom in">+</button><button type="button" aria-label="Zoom out">−</button><button type="button" class="map-zoom-reset" aria-label="Reset zoom" title="Reset zoom"><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12a8 8 0 1 0 2.4-5.7"/><path d="M4 4v4.5h4.5"/></svg></button></div>`;
const [zin, zout, zreset] = zoomUI.querySelectorAll("button");
const svg = plot.tagName.toLowerCase() === "svg" ? plot : plot.querySelector("svg");
let tween = 0, shownView = {z: 1, x: 0, y: 0};
function setBox(v) {
  const s = W / svg.clientWidth; // SVG units per screen pixel
  svg.setAttribute("viewBox", `${-v.x / v.z * s} ${-v.y / v.z * s} ${W / v.z} ${H / v.z}`);
  shownView = v;
}
function apply(animate) {
  const W = svg.clientWidth, H = svg.clientHeight;
  if (!W) return;
  view.z = Math.max(1, Math.min(ZMAX, view.z));
  view.x = Math.max(W * (1 - view.z), Math.min(0, view.x));
  view.y = Math.max(H * (1 - view.z), Math.min(0, view.y));
  // Zoom by changing the SVG's viewBox rather than scaling it with CSS: the browser then redraws
  // the map as crisp vectors at every zoom level (Safari blurs CSS-scaled SVGs), and hover stays accurate
  const to = {z: view.z, x: view.x, y: view.y};
  cancelAnimationFrame(tween);
  if (!animate) setBox(to);
  else {
    const from = {...shownView}, t0 = performance.now();
    const step = (now) => {
      const t = Math.min(1, (now - t0) / 280), e = 1 - Math.pow(1 - t, 3);
      setBox({z: from.z + (to.z - from.z) * e, x: from.x + (to.x - from.x) * e, y: from.y + (to.y - from.y) * e});
      if (t < 1) tween = requestAnimationFrame(step);
    };
    tween = requestAnimationFrame(step);
  }
  stage.classList.toggle("zoomed", view.z > 1.001);
  zout.disabled = zreset.disabled = view.z <= 1.001; zin.disabled = view.z >= ZMAX - 0.001;
}
function zoomAt(f, cx, cy, animate) {
  const z = Math.max(1, Math.min(ZMAX, view.z * f)), k = z / view.z;
  view.x = cx - (cx - view.x) * k; view.y = cy - (cy - view.y) * k; view.z = z; apply(animate);
}
const mid = () => [svg.clientWidth / 2, svg.clientHeight / 2];
zin.onclick = () => zoomAt(1.4, ...mid(), true);
zout.onclick = () => zoomAt(1 / 1.4, ...mid(), true);
zreset.onclick = () => { view.z = 1; view.x = view.y = 0; apply(true); };
// Trackpad pinch arrives as a wheel event with ctrlKey; plain scrolling still scrolls the page
stage.addEventListener("wheel", (e) => {
  if (!e.ctrlKey) return;
  e.preventDefault();
  const r = stage.getBoundingClientRect();
  zoomAt(Math.exp(-e.deltaY * 0.01), e.clientX - r.left, e.clientY - r.top, false);
}, {passive: false});
// Safari on a Mac doesn't send pinches as ctrl+wheel: it sends its own gesture events and, unless
// they're caught, magnifies the whole page as a blurry bitmap. Catch them and zoom the map instead.
let gesture = null;
stage.addEventListener("gesturestart", (e) => { e.preventDefault(); gesture = {z: view.z}; });
stage.addEventListener("gesturechange", (e) => {
  if (!gesture || touch) return; // on phones the two-finger pointer pinch below does the zooming
  e.preventDefault();
  const r = svg.getBoundingClientRect();
  zoomAt((gesture.z * e.scale) / view.z, e.clientX - r.left, e.clientY - r.top, false);
});
stage.addEventListener("gestureend", (e) => { e.preventDefault(); gesture = null; });
// iPhone Safari still pinch-zooms the whole page unless the two-finger touch itself is blocked
stage.addEventListener("touchmove", (e) => { if (e.touches.length > 1) e.preventDefault(); }, {passive: false});
// Pointers: one finger or the mouse drags once zoomed; two fingers pinch
const pts = new Map(); let pan = null, pinch = null, dragged = false;
stage.addEventListener("pointerdown", (e) => {
  pts.set(e.pointerId, [e.clientX, e.clientY]); dragged = false;
  if (pts.size === 2) { const [a, b] = [...pts.values()]; pinch = {d: Math.hypot(a[0] - b[0], a[1] - b[1]), z: view.z}; pan = null; }
  else if (view.z > 1.001) pan = {x: e.clientX, y: e.clientY, vx: view.x, vy: view.y};
});
stage.addEventListener("pointermove", (e) => {
  if (!pts.has(e.pointerId)) return;
  pts.set(e.pointerId, [e.clientX, e.clientY]);
  const r = stage.getBoundingClientRect();
  if (pinch && pts.size === 2) {
    const [a, b] = [...pts.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]);
    zoomAt((pinch.z * d / pinch.d) / view.z, (a[0] + b[0]) / 2 - r.left, (a[1] + b[1]) / 2 - r.top, false);
    dragged = true;
  } else if (pan) {
    const dx = e.clientX - pan.x, dy = e.clientY - pan.y;
    if (Math.hypot(dx, dy) > 4) dragged = true;
    view.x = pan.vx + dx; view.y = pan.vy + dy; apply(false);
  }
});
const lift = (e) => { pts.delete(e.pointerId); if (pts.size < 2) pinch = null; if (!pts.size) pan = null; };
stage.addEventListener("pointerup", lift); stage.addEventListener("pointercancel", lift);
// A drag or pinch shouldn't also count as clicking a referee
stage.addEventListener("click", (e) => { if (dragged) { e.stopPropagation(); e.preventDefault(); dragged = false; } }, true);
(function first() { if (!stage.isConnected || !svg.clientWidth) return requestAnimationFrame(first); apply(false); })();

const wrap = html`<div style="position:relative;width:fit-content;max-width:100%">${stage}${zoomUI}${card}</div>`;
display(wrap);
```

<p class="caption">Each dot is a referee. Bigger dots have refereed more Premier League games. Coral means they give more cards than expected and teal fewer, and the stronger the colour, the bigger the gap. A solid white edge means we know where they grew up; a dotted edge means we only know where they were born. Pick a referee and the others drop away, and every club's ground appears with a line back to where that referee grew up. Hover over a club to see how they've refereed it. Use + and − to zoom in a little, then drag to move around. Grounds shown are the 20 clubs from 2025/26, the last full season in our data. That's why West Ham, Burnley and Wolves are included and this season's promoted clubs aren't.</p>

```js
if (ref) {
  display(html`<h3>${ref.full_name}: distance to every ground</h3>`);
  display(Inputs.table(clubs.map((d) => ({Club: fullName(d.club), Ground: d.stadium, "Miles from home town": Math.round(d.miles),
    "Games together": d.games ?? "fewer than 8", "Cards vs normal": d.games ? sign(d.pct) : ""})), {select: false, rows: 30}));
}
```

<div class="fan-note"><p><b>Do referees go easy on clubs near home?</b> Referees aren't given games involving clubs from the town or city where they live. Across the 34 referee–club pairings from the same broad region with eight or more games together, those clubs got 1.02 times the cards expected, against 1.00 for every other pairing. That's no sign of a home-region soft spot.</p></div>

<p class="small">Not on the map: ${offMap.map((d) => `${d.full_name} (${d.detail})`).join("; ")}. Sources: mostly Wikipedia and local press, checked 21 December 2026; each referee's source is in the project's <a href="https://github.com/nickdanalytics/pl-referee-xcards/blob/main/data/reference/geo/referee_origins.csv">reference file</a>. Map outlines: Natural Earth.</p>
