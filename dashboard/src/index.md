---
title: Premier League refereeing, measured
sidebar: false
toc: false
pager: null
---

<div class="landing">

<div class="hero">
  <div class="kicker">A personal data project · 12 Premier League seasons · 4,560 matches</div>
  <h1 class="hero-title">Premier League refereeing, <span>measured</span></h1>
  <p class="hero-intro">There's no shortage of football data, but almost all of it is about players and teams. Refereeing gets the arguments, not the analysis. This project takes twelve seasons of Premier League matches and tests the things fans shout about every weekend: are some referees harsher, does your club get a raw deal, does the crowd sway the ref, and what did VAR really change?</p>
</div>

## Pick a shirt

<p class="section-intro">Swipe along the rail. Each shirt opens a part of the project, and once you're inside, the sidebar takes you anywhere else.</p>

```js
const SHIRTS = [
  {name: "REFEREES", num: 1, href: "./referees", body: "#2A3341", trim: "#FF5A36", text: "#FFFFFF",
   title: "Referees and clubs", blurb: "Who's strict, who's lenient, and whether the crowd sways them."},
  {name: "YOUR CLUB", num: 12, href: "./clubs", body: "#FF5A36", trim: "#1F2937", text: "#FFFFFF",
   title: "Your club's referees", blurb: "Current referees ranked by how they treat your club."},
  {name: "MAP", num: 9, href: "./map", body: "#0D9488", trim: "#F2F3F5", text: "#FFFFFF",
   title: "Referee map", blurb: "Where every referee grew up, and how far they are from each ground."},
  {name: "VAR", num: 23, href: "./var", body: "#EEF0F3", trim: "#0D9488", text: "#1F2937",
   title: "VAR and stoppage time", blurb: "What VAR changed, and why games got longer in 2023."}
];

const SHIRT_PATH = "M84 34 C98 42 142 42 156 34 L203 50 C213 54 219 60 223 70 L238 114 L201 129 L191 106 L191 236 C150 246 90 246 49 236 L49 106 L39 129 L2 114 L17 70 C21 60 27 54 37 50 Z";

function kit(s, i) {
  const g = `k${i}`;
  return `<svg viewBox="0 -8 240 262" class="kit-svg" aria-hidden="true">
    <defs>
      <linearGradient id="${g}l" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#fff" stop-opacity="0.22"/>
        <stop offset="0.45" stop-color="#fff" stop-opacity="0"/>
        <stop offset="1" stop-color="#000" stop-opacity="0.28"/>
      </linearGradient>
      <linearGradient id="${g}s" x1="0" y1="0" x2="1" y2="0">
        <stop offset="0.17" stop-color="#000" stop-opacity="0.28"/>
        <stop offset="0.3" stop-color="#000" stop-opacity="0"/>
        <stop offset="0.7" stop-color="#000" stop-opacity="0"/>
        <stop offset="0.83" stop-color="#000" stop-opacity="0.28"/>
      </linearGradient>
      <clipPath id="${g}c"><path d="${SHIRT_PATH}"/></clipPath>
    </defs>
    <path class="hook" d="M120 36 V14 a8 8 0 1 0 -8 -8" fill="none" stroke="#C9D0D8" stroke-width="3" stroke-linecap="round"/>
    <path class="hanger-bar" d="M34 54 L120 26 L206 54" fill="none" stroke="#C9D0D8" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
    <g clip-path="url(#${g}c)">
      <rect x="0" y="0" width="240" height="260" fill="${s.body}"/>
      <rect x="0" y="0" width="240" height="260" fill="url(#${g}s)"/>
      <rect x="0" y="0" width="240" height="260" fill="url(#${g}l)"/>
      <path d="M2 114 L39 129 L41 122 L5 107 Z M238 114 L201 129 L199 122 L235 107 Z" fill="${s.trim}"/>
      <path d="M84 34 C98 42 142 42 156 34 L160 36 C144 48 96 48 80 36 Z" fill="${s.trim}"/>
    </g>
    <path d="${SHIRT_PATH}" fill="none" stroke="rgba(255,255,255,0.14)" stroke-width="1.2"/>
    <text x="120" y="96" text-anchor="middle" fill="${s.text}" class="kit-name" font-size="${s.name.length > 6 ? 24 : 28}">${s.name}</text>
    <text x="120" y="205" text-anchor="middle" fill="${s.text}" class="kit-num">${s.num}</text>
  </svg>`;
}

// Endless rail: two copies of the shirts on a loop, placed by a continuous position so the
// first shirt follows the last with no rewind. Desktop: the current shirt lines up under the
// heading; phones: it sits in the middle.
const N = SHIRTS.length, COPIES = 2, M = N * COPIES;
const slides = d3.range(M).map((j) => {
  const s = SHIRTS[j % N];
  const a = html`<a class="kit" href=${s.href} data-i=${j % N} aria-label=${s.title} tabindex=${j < N ? 0 : -1}></a>`;
  a.innerHTML = kit(s, j);
  return a;
});
const track = html`<div class="kit-track" tabindex="0" aria-label="Shirts: swipe or use the arrow keys">${slides}</div>`;
const prev = html`<button class="kit-arrow prev" aria-label="Previous shirt">‹</button>`;
const next = html`<button class="kit-arrow next" aria-label="Next shirt">›</button>`;
const dots = html`<div class="kit-dots">${SHIRTS.map((s, i) => html`<button data-i=${i} aria-label=${s.title}></button>`)}</div>`;
const info = html`<div class="kit-info" aria-live="polite"></div>`;
const room = html`<div class="room">
  <div class="room-rail"></div>
  ${track}
  <div class="room-floor"><div class="kit-nav">${prev}${dots}${next}</div>${info}</div>
</div>`;
display(room);

const wrap = (d, lo) => ((((d - lo) % M) + M) % M) + lo;   // into [lo, lo + M)
let pos = 0, target = 0, active = -1, raf = 0, geo = null;
function measure() {
  const rr = room.getBoundingClientRect();
  const col = room.parentElement.getBoundingClientRect();     // the page column
  const w = slides[0].offsetWidth || 240;
  const wide = innerWidth >= 640;
  const anchor = wide ? col.left - rr.left + w / 2 : rr.width / 2;
  geo = {w, wide, anchor, gap: w * (wide ? 0.98 : 0.92), colLeft: col.left - rr.left};
  room.style.setProperty("--col", `${geo.colLeft}px`);
  room.classList.toggle("is-wide", wide);
  track.style.height = `${w * 262 / 240 + 70}px`;
}
function place() {
  if (!geo) measure();
  const {w, anchor, gap} = geo;
  slides.forEach((el, j) => {
    const d = wrap(j - pos, -M / 2 + (geo.wide ? 2 : 0));
    const a = Math.min(Math.abs(d), 1.6);
    const s = 1 - Math.min(Math.abs(d), 1) * 0.2;
    // side shirts slide in a little closer as they shrink, hooks stay on the rail
    const x = anchor - w / 2 + d * gap - Math.sign(d) * Math.min(Math.abs(d), 1) * w * 0.08;
    el.style.transform = `translateX(${x.toFixed(1)}px) scale(${s.toFixed(3)}) rotateY(${(-14 * Math.max(-1, Math.min(1, d))).toFixed(1)}deg)`;
    el.style.setProperty("--a", a.toFixed(3));
    el.style.visibility = Math.abs(d) > 3.2 ? "hidden" : "";
    el.style.zIndex = String(10 - Math.round(Math.abs(d) * 2));
  });
  const i = ((Math.round(pos) % N) + N) % N;
  setInfo(i);
}
function setInfo(i) {
  if (i === active) return;
  active = i;
  const s = SHIRTS[i];
  info.replaceChildren(html`<div class="kit-info-inner">
    <div class="kit-count">${String(i + 1).padStart(2, "0")} / ${String(N).padStart(2, "0")}</div>
    <div class="kit-title">${s.title}</div>
    <div class="kit-blurb">${s.blurb}</div>
    <a class="kit-open" href=${s.href}>Open page <span>→</span></a>
  </div>`);
  dots.querySelectorAll("button").forEach((b, j) => b.classList.toggle("on", j === i));
}
function animateTo(t) {
  target = t;
  cancelAnimationFrame(raf);
  const step = () => {
    const diff = target - pos;
    pos = Math.abs(diff) < 0.002 ? target : pos + diff * 0.16;
    place();
    if (pos !== target) raf = requestAnimationFrame(step);
    else slides.forEach((el, j) => el.classList.toggle("is-active", Math.abs(wrap(j - pos, -M / 2)) < 0.01));
  };
  slides.forEach((el) => el.classList.remove("is-active"));
  raf = requestAnimationFrame(step);
}
const go = (delta) => animateTo(Math.round(target) + delta);
// Shortest way round to shirt i
const goTo = (i) => { const cur = ((Math.round(target) % N) + N) % N; let d = i - cur; if (d > N / 2) d -= N; if (d < -N / 2) d += N; go(d); };

// Swipe and drag: horizontal moves steer the rail, vertical ones scroll the page as normal
let drag = null;
track.addEventListener("pointerdown", (e) => { drag = {x: e.clientX, y: e.clientY, p: pos, t: performance.now(), v: 0, lx: e.clientX, moved: false, id: e.pointerId}; });
track.addEventListener("pointermove", (e) => {
  if (!drag) return;
  const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
  if (!drag.moved) { if (Math.abs(dx) < 6) return; if (Math.abs(dy) > Math.abs(dx)) { drag = null; return; } drag.moved = true; track.setPointerCapture(drag.id); cancelAnimationFrame(raf); }
  const now = performance.now();
  drag.v = (e.clientX - drag.lx) / Math.max(1, now - drag.t); drag.lx = e.clientX; drag.t = now;
  pos = drag.p - dx / geo.gap; target = pos; place();
});
const end = () => {
  if (!drag) return;
  const moved = drag.moved, v = drag.v; drag = null;
  if (moved) animateTo(Math.round(pos - Math.max(-1, Math.min(1, v * 0.35))));
};
track.addEventListener("pointerup", end); track.addEventListener("pointercancel", end);
// Trackpads: sideways scrolling moves the rail too
let wheelT = 0;
track.addEventListener("wheel", (e) => {
  if (Math.abs(e.deltaX) <= Math.abs(e.deltaY)) return;
  e.preventDefault();
  const now = performance.now();
  if (now - wheelT > 350 && Math.abs(e.deltaX) > 4) { wheelT = now; go(e.deltaX > 0 ? 1 : -1); }
}, {passive: false});
slides.forEach((el, j) => el.addEventListener("click", (e) => {
  const d = wrap(j - pos, -M / 2);
  if (Math.abs(d) > 0.3) { e.preventDefault(); go(Math.round(d)); }
}));
track.addEventListener("dragstart", (e) => e.preventDefault());
prev.onclick = () => go(-1);
next.onclick = () => go(1);
dots.querySelectorAll("button").forEach((b, j) => (b.onclick = () => goTo(j)));
track.addEventListener("keydown", (e) => {
  if (e.key === "ArrowRight") { e.preventDefault(); go(1); }
  if (e.key === "ArrowLeft") { e.preventDefault(); go(-1); }
});
const ro = new ResizeObserver(() => { measure(); place(); }); ro.observe(room);
invalidation.then(() => { ro.disconnect(); cancelAnimationFrame(raf); });
requestAnimationFrame(() => { measure(); place(); slides[0].classList.add("is-active"); });
```

## How it was built

<p class="section-intro">The game plan, from raw data to the charts. Tap or hover over a player to see what happens at each step.</p>

```js
const STEPS = [
  {n: 1, label: "Collect", head: "Collect the match data",
   text: "4,560 Premier League matches from 2014/15 to 2025/26 from Football-Data.co.uk: cards, fouls, referees and betting odds. Added later: ESPN's match feed for penalties, stoppage time and VAR reviews, Opta ball-in-play times, and the Premier League's own panel verdicts on big decisions."},
  {n: 2, label: "Clean", head: "Clean and join",
   text: "Built as repeatable workflows in Alteryx and KNIME, with a Python twin that must match them row for row. Referee name typos are merged and team names lined up across every source."},
  {n: 3, label: "Check", head: "Quality gate",
   text: "13 automated checks run before any analysis: missing values, impossible values, duplicate matches and sudden drifts between seasons. Nothing moves on until every check passes."},
  {n: 4, label: "Baseline", head: "Expected cards for every match",
   text: "Each match gets an expected number of cards from both teams' recent card habits, using only games played before it, so the baseline never peeks at the result. Bias means cards above or below that baseline, not raw counts."},
  {n: 5, label: "Test", head: "Fair tests",
   text: "Count models that allow for the fixture, the odds and home or away; shrinkage so small samples can't shout; corrections for testing hundreds of referee and club pairings at once; and placebo checks to see what luck alone produces."},
  {n: 6, label: "Show", head: "Show the results",
   text: "The findings are on these pages. Every method choice is logged with its date, and all the code is public on GitHub, so anyone can check the working."}
];

const narrow = width < 640;
const W = Math.min(width, 980), H = narrow ? W * 1.3 : W * 0.5;
// Positions along the pitch in 0-1 units (attacking left to right, or top to bottom on phones)
const along = [0.1, 0.26, 0.42, 0.58, 0.74, 0.9], across = [0.5, 0.25, 0.72, 0.3, 0.7, 0.5];
const pos = STEPS.map((s, i) => narrow ? {x: across[i] * W, y: along[i] * H} : {x: along[i] * W, y: across[i] * H});
// Which side of each player its label sits, clear of the passing lanes
const side = narrow ? ["right", "right", "left", "right", "left", "left"] : ["below", "below", "above", "below", "above", "below"];

const board = html`<div class="board"></div>`;
const pitchSvg = d3.select(board).append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("width", "100%");
const defs = pitchSvg.append("defs");
// Deep board with a soft vignette and a faint grain, rather than bright mown grass
const bg = defs.append("radialGradient").attr("id", "boardBg").attr("cx", "50%").attr("cy", "40%").attr("r", "75%");
bg.append("stop").attr("offset", "0%").attr("stop-color", "#1C3B33");
bg.append("stop").attr("offset", "100%").attr("stop-color", "#0F1F1C");
const grain = defs.append("pattern").attr("id", "grain").attr("width", 6).attr("height", 6).attr("patternUnits", "userSpaceOnUse");
grain.append("circle").attr("cx", 1).attr("cy", 1).attr("r", 0.6).attr("fill", "rgba(255,255,255,0.035)");
grain.append("circle").attr("cx", 4).attr("cy", 4).attr("r", 0.5).attr("fill", "rgba(255,255,255,0.025)");
const pitch = pitchSvg.append("g");
pitch.append("rect").attr("width", W).attr("height", H).attr("fill", "url(#boardBg)");
pitch.append("rect").attr("width", W).attr("height", H).attr("fill", "url(#grain)");
// Fine chalk markings, drawn in the pitch's own long/short axes then turned for phones
const L = narrow ? H : W, S = narrow ? W : H, m = 16;
const g = pitch.append("g").attr("fill", "none").attr("stroke", "rgba(255,255,255,0.22)").attr("stroke-width", 1.2)
  .attr("transform", narrow ? `translate(${W},0) rotate(90)` : null);
const box = S * 0.56, six = S * 0.26, deep = L * 0.13, sixDeep = L * 0.045, spot = L * 0.095, arcR = S * 0.14;
g.append("rect").attr("x", m).attr("y", m).attr("width", L - 2 * m).attr("height", S - 2 * m).attr("rx", 3);
g.append("line").attr("x1", L / 2).attr("x2", L / 2).attr("y1", m).attr("y2", S - m);
g.append("circle").attr("cx", L / 2).attr("cy", S / 2).attr("r", Math.min(L, S) * 0.12);
g.append("circle").attr("cx", L / 2).attr("cy", S / 2).attr("r", 2).attr("fill", "rgba(255,255,255,0.3)").attr("stroke", "none");
for (const end of [0, 1]) {
  const x0 = end ? L - m : m, dir = end ? -1 : 1;
  g.append("rect").attr("x", end ? x0 - deep : x0).attr("y", (S - box) / 2).attr("width", deep).attr("height", box);
  g.append("rect").attr("x", end ? x0 - sixDeep : x0).attr("y", (S - six) / 2).attr("width", sixDeep).attr("height", six);
  g.append("circle").attr("cx", x0 + dir * spot).attr("cy", S / 2).attr("r", 1.8).attr("fill", "rgba(255,255,255,0.3)").attr("stroke", "none");
  // the "D": the part of the penalty-spot circle outside the box
  const dx = deep - spot, a = Math.acos(Math.min(1, dx / arcR));
  const p1 = [x0 + dir * (spot + arcR * Math.cos(a)), S / 2 - arcR * Math.sin(a)], p2 = [x0 + dir * (spot + arcR * Math.cos(a)), S / 2 + arcR * Math.sin(a)];
  g.append("path").attr("d", `M${p1} A${arcR},${arcR} 0 0 ${end ? 0 : 1} ${p2}`);
}

// Passing lanes: the route so far is solid; the next pass fades in from faint to bold
const pass = d3.line().curve(d3.curveCatmullRom);
const lanes = pos.slice(0, -1).map((a, i) => {
  const b = pos[i + 1];
  const mid = {x: (a.x + b.x) / 2 + (narrow ? 16 : 0), y: (a.y + b.y) / 2 + (narrow ? 0 : -16)};
  const grad = defs.append("linearGradient").attr("id", `lane${i}`).attr("gradientUnits", "userSpaceOnUse")
    .attr("x1", a.x).attr("y1", a.y).attr("x2", b.x).attr("y2", b.y);
  grad.append("stop").attr("offset", "0%").attr("stop-color", "#FF5A36").attr("stop-opacity", 0.15);
  grad.append("stop").attr("offset", "100%").attr("stop-color", "#FF5A36").attr("stop-opacity", 1);
  const path = pitchSvg.append("path").attr("d", pass([[a.x, a.y], [mid.x, mid.y], [b.x, b.y]]))
    .attr("fill", "none").attr("stroke-width", 2.5).attr("stroke-linecap", "round").attr("class", "lane");
  return {path, grad: `url(#lane${i})`};
});

const r = narrow ? 19 : Math.max(18, W * 0.025);
const players = pitchSvg.selectAll("g.player").data(STEPS).join("g").attr("class", "player")
  .attr("transform", (d, i) => `translate(${pos[i].x},${pos[i].y})`).attr("tabindex", 0).attr("role", "button")
  .attr("aria-label", (d) => `Step ${d.n}: ${d.label}`);
players.append("circle").attr("class", "halo").attr("r", r);
players.append("circle").attr("class", "disc").attr("r", r);
players.append("text").attr("class", "num").text((d) => d.n).attr("text-anchor", "middle").attr("dy", "0.35em").attr("font-size", r * 0.9);
// Labels sit on a small pill the colour of the board, so no line ever runs through them
players.each(function (d, i) {
  const s = side[i], gap = r + 10;
  const lab = d3.select(this).append("g").attr("class", "tag")
    .attr("transform", s === "right" ? `translate(${gap},0)` : s === "left" ? `translate(${-gap},0)` : s === "above" ? `translate(0,${-gap - 6})` : `translate(0,${gap + 6})`);
  const t = lab.append("text").text(d.label.toUpperCase()).attr("dy", "0.35em")
    .attr("text-anchor", s === "right" ? "start" : s === "left" ? "end" : "middle");
  const bb = t.node().getComputedTextLength?.() || d.label.length * 8;
  const w = bb + 14, x = s === "right" ? -7 : s === "left" ? -w + 7 : -w / 2;
  lab.insert("rect", "text").attr("x", x).attr("y", -11).attr("width", w).attr("height", 22).attr("rx", 11);
});

const note = html`<div class="board-note"></div>`;
let reached = 1;  // furthest step visited
function render(cur) {
  players.classed("active", (p) => p.n === cur).classed("visited", (p) => p.n <= reached).classed("next", (p) => p.n === reached + 1);
  lanes.forEach((l, i) => {
    const node = l.path.node(), len = node.getTotalLength();
    const solid = i + 2 <= reached, upcoming = i + 2 === reached + 1;
    l.path.classed("solid", solid).classed("upcoming", upcoming).classed("hidden", !solid && !upcoming)
      .attr("stroke", solid ? "rgba(255,255,255,0.75)" : l.grad);
    if (upcoming && !node.dataset.drawn) {
      node.dataset.drawn = "1";
      node.animate([{strokeDasharray: `0 ${len}`}, {strokeDasharray: `${len} 0`}], {duration: 700, easing: "cubic-bezier(.22,1,.36,1)"})
        .onfinish = () => node.style.removeProperty("stroke-dasharray");
    }
  });
}
function pick(d, user) {
  if (user) reached = Math.max(reached, d.n);
  render(d.n);
  note.replaceChildren(html`<div class="board-step">Step ${d.n} of 6</div><div class="board-head">${d.head}</div><p>${d.text}</p>`);
  // On phones the note sits above the pitch: bring it back into view if a tap left it off screen
  if (user && narrow) { const t = note.getBoundingClientRect().top; if (t < 0) note.scrollIntoView({behavior: "smooth", block: "start"}); }
}
players.on("click", (e, d) => pick(d, true)).on("keydown", (e, d) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(d, true); } });
if (!narrow) players.on("mouseenter focus", (e, d) => pick(d, true));
pick(STEPS[0], false);
display(html`<div class="board-wrap">${narrow ? [note, board] : [board, note]}</div>`);
```

<p class="small landing-foot">Full write-up, code and decision log on <a href="https://github.com/nickdanalytics/pl-referee-xcards">GitHub</a>.</p>

</div>

<style>#observablehq-pager { display: none; }</style>
