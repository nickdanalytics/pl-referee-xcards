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
   title: "Referees and clubs", blurb: "Who's strict, who's lenient, and whether the crowd sways them.",
   facts: ["32 referees", "Home and away", "Derbies and Big Six"]},
  {name: "YOUR CLUB", num: 12, href: "./clubs", body: "#FF5A36", trim: "#1F2937", text: "#FFFFFF",
   title: "Your club's referees", blurb: "Current referees ranked by how they treat your club.",
   facts: ["Pick any club", "Toughest and kindest", "Cards, reds, fouls"]},
  {name: "MAP", num: 9, href: "./map", body: "#0D9488", trim: "#F2F3F5", text: "#FFFFFF",
   title: "Referee map", blurb: "Where every referee grew up, and how far they are from each ground.",
   facts: ["Home towns", "Distance to grounds", "Tap a referee"]},
  {name: "VAR", num: 23, href: "./var", body: "#EEF0F3", trim: "#0D9488", text: "#1F2937",
   title: "VAR and stoppage time", blurb: "What VAR changed, and why games got longer in 2023.",
   facts: ["Penalties and reds", "Stoppage time", "Late goals"]}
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

const slides = SHIRTS.map((s, i) => { const a = html`<a class="kit" href=${s.href} data-i=${i} aria-label=${s.title}></a>`; a.innerHTML = kit(s, i); return a; });
const track = html`<div class="kit-track" tabindex="0" aria-label="Shirts, scroll sideways">${slides}</div>`;
const prev = html`<button class="kit-arrow prev" aria-label="Previous shirt">‹</button>`;
const next = html`<button class="kit-arrow next" aria-label="Next shirt">›</button>`;
const dots = html`<div class="kit-dots">${SHIRTS.map((s, i) => html`<button data-i=${i} aria-label=${s.title}></button>`)}</div>`;
const info = html`<div class="kit-info" aria-live="polite"></div>`;
const room = html`<div class="room">
  <div class="room-glow"></div>
  <div class="room-rail"></div>
  ${track}${prev}${next}
  <div class="room-floor">${dots}${info}</div>
</div>`;
display(room);

let active = -1;
function setInfo(i) {
  if (i === active) return;
  active = i;
  const s = SHIRTS[i];
  info.replaceChildren(html`<div class="kit-info-inner">
    <div class="kit-count">${String(i + 1).padStart(2, "0")} / ${String(SHIRTS.length).padStart(2, "0")}</div>
    <div class="kit-title">${s.title}</div>
    <div class="kit-blurb">${s.blurb}</div>
    <div class="kit-facts">${s.facts.map((f) => html`<span>${f}</span>`)}</div>
    <a class="kit-open" href=${s.href}>Open page <span>→</span></a>
  </div>`);
  dots.querySelectorAll("button").forEach((b, j) => b.classList.toggle("on", j === i));
  slides.forEach((el, j) => el.classList.toggle("is-active", j === i));
  prev.disabled = i === 0; next.disabled = i === SHIRTS.length - 1;
}
function update() {
  const r = track.getBoundingClientRect(), mid = r.left + r.width / 2;
  let best = 0, bestD = Infinity;
  slides.forEach((el, j) => {
    const b = el.getBoundingClientRect();
    const d = (b.left + b.width / 2 - mid) / b.width;     // -1 = one shirt to the left
    const a = Math.min(Math.abs(d), 1.6);
    el.style.setProperty("--d", d.toFixed(3));
    el.style.setProperty("--a", a.toFixed(3));
    if (Math.abs(d) < bestD) bestD = Math.abs(d), best = j;
  });
  setInfo(best);
}
function go(i) {
  i = Math.max(0, Math.min(SHIRTS.length - 1, i));
  const el = slides[i];
  track.scrollTo({left: el.offsetLeft - (track.clientWidth - el.offsetWidth) / 2, behavior: "smooth"});
}
let raf = 0;
track.addEventListener("scroll", () => { cancelAnimationFrame(raf); raf = requestAnimationFrame(update); }, {passive: true});
slides.forEach((el, j) => el.addEventListener("click", (e) => { if (j !== active) { e.preventDefault(); go(j); } }));
prev.onclick = () => go(active - 1);
next.onclick = () => go(active + 1);
dots.querySelectorAll("button").forEach((b, j) => (b.onclick = () => go(j)));
track.addEventListener("keydown", (e) => {
  if (e.key === "ArrowRight") { e.preventDefault(); go(active + 1); }
  if (e.key === "ArrowLeft") { e.preventDefault(); go(active - 1); }
});
const ro = new ResizeObserver(update); ro.observe(track);
invalidation.then(() => ro.disconnect());
requestAnimationFrame(() => { track.scrollLeft = 0; update(); });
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
const W = Math.min(width, 980), H = narrow ? W * 1.45 : W * 0.5;
// Positions along the pitch in 0-1 units (attacking left to right, or top to bottom on phones)
const along = [0.1, 0.26, 0.42, 0.58, 0.74, 0.9], across = [0.5, 0.25, 0.72, 0.3, 0.7, 0.5];
const pos = STEPS.map((s, i) => narrow ? {x: across[i] * W, y: along[i] * H} : {x: along[i] * W, y: across[i] * H});

const board = html`<div class="board"></div>`;
const pitchSvg = d3.select(board).append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("width", "100%");
const pitch = pitchSvg.append("g");
const stripes = 8;
for (let i = 0; i < stripes; ++i) {
  pitch.append("rect").attr("fill", i % 2 ? "#1E7A4A" : "#22864F")
    .attr(narrow ? "y" : "x", (i * (narrow ? H : W)) / stripes).attr(narrow ? "x" : "y", 0)
    .attr(narrow ? "height" : "width", (narrow ? H : W) / stripes).attr(narrow ? "width" : "height", narrow ? W : H);
}
const line = (sel) => sel.attr("fill", "none").attr("stroke", "rgba(255,255,255,0.75)").attr("stroke-width", 2);
const m = 14;
line(pitch.append("rect").attr("x", m).attr("y", m).attr("width", W - 2 * m).attr("height", H - 2 * m).attr("rx", 4));
if (narrow) {
  line(pitch.append("line").attr("x1", m).attr("x2", W - m).attr("y1", H / 2).attr("y2", H / 2));
  line(pitch.append("rect").attr("x", W * 0.22).attr("y", m).attr("width", W * 0.56).attr("height", H * 0.13));
  line(pitch.append("rect").attr("x", W * 0.22).attr("y", H - m - H * 0.13).attr("width", W * 0.56).attr("height", H * 0.13));
} else {
  line(pitch.append("line").attr("y1", m).attr("y2", H - m).attr("x1", W / 2).attr("x2", W / 2));
  line(pitch.append("rect").attr("y", H * 0.22).attr("x", m).attr("height", H * 0.56).attr("width", W * 0.13));
  line(pitch.append("rect").attr("y", H * 0.22).attr("x", W - m - W * 0.13).attr("height", H * 0.56).attr("width", W * 0.13));
}
line(pitch.append("circle").attr("cx", W / 2).attr("cy", H / 2).attr("r", Math.min(W, H) * 0.12));

// Passing lanes between the steps
const pass = d3.line().curve(d3.curveCatmullRom);
for (let i = 0; i < pos.length - 1; ++i) {
  const a = pos[i], b = pos[i + 1];
  const mid = {x: (a.x + b.x) / 2 + (narrow ? 18 : 0), y: (a.y + b.y) / 2 + (narrow ? 0 : -18)};
  pitchSvg.append("path").attr("d", pass([[a.x, a.y], [mid.x, mid.y], [b.x, b.y]]))
    .attr("fill", "none").attr("stroke", "rgba(255,255,255,0.9)").attr("stroke-width", 2).attr("stroke-dasharray", "6,6")
    .attr("class", "lane");
}

const r = narrow ? 20 : Math.max(18, W * 0.026);
const players = pitchSvg.selectAll("g.player").data(STEPS).join("g").attr("class", "player")
  .attr("transform", (d, i) => `translate(${pos[i].x},${pos[i].y})`).attr("tabindex", 0);
players.append("circle").attr("r", r + 6).attr("fill", "rgba(0,0,0,0.18)").attr("cy", 3);
players.append("circle").attr("class", "disc").attr("r", r).attr("fill", (d, i) => (i === 3 ? "#0D9488" : "#FF5A36")).attr("stroke", "white").attr("stroke-width", 3);
players.append("text").text((d) => d.n).attr("text-anchor", "middle").attr("dy", "0.35em").attr("fill", "white").attr("font-weight", 800).attr("font-size", r * 0.95);
players.append("text").text((d) => d.label.toUpperCase()).attr("text-anchor", "middle").attr("y", r + 18)
  .attr("fill", "white").attr("font-weight", 700).attr("font-size", 12).attr("letter-spacing", "0.08em");

const note = html`<div class="board-note"></div>`;
function pick(d) {
  players.classed("active", (p) => p === d);
  note.replaceChildren(html`<div class="board-step">Step ${d.n} of 6</div><div class="board-head">${d.head}</div><p>${d.text}</p>`);
}
players.on("mouseenter focus click", (e, d) => pick(d));
pick(STEPS[0]);
display(html`<div class="board-wrap">${board}${note}</div>`);
```

<p class="small landing-foot">Full write-up, code and decision log on <a href="https://github.com/nickdanalytics/pl-referee-xcards">GitHub</a>.</p>

</div>

<style>#observablehq-pager { display: none; }</style>
