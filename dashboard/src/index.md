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
  {name: "REFEREES", num: 1, href: "./referees", body: "#1C2A4E", trim: "#ECDDBF", accent: "#FF3A1F", text: "#FBF7EE", graphic: "whistle",
   title: "Referees and clubs", blurb: "Who's strict, who's lenient, and whether the crowd sways them."},
  {name: "YOUR CLUB", num: 12, href: "./clubs", body: "#F0442A", trim: "#1C2A4E", accent: "#ECDDBF", text: "#FFFFFF", graphic: "sash",
   title: "Your club's referees", blurb: "Current referees ranked by how they treat your club."},
  {name: "MAP", num: 9, href: "./map", body: "#0E4743", trim: "#ECDDBF", accent: "#FF3A1F", text: "#FBF7EE", graphic: "contours",
   title: "Referee map", blurb: "Where every referee grew up, and how far they are from each ground."},
  {name: "VAR", num: 23, href: "./var", body: "#ECDDBF", trim: "#1C2A4E", accent: "#FF3A1F", text: "#1C2A4E", light: true, graphic: "pixels",
   title: "VAR and stoppage time", blurb: "What VAR changed, and why games got longer in 2023."}
];

// A clean, flat shirt in the style of a real replica: raglan seams, contrast cuffs and side
// panels, an arched name and a big outlined number
const SHIRT_PATH = "M96 28 C106 40 134 40 144 28 L188 40 C200 44 208 50 214 60 L235 100 C237 104 235 108 231 109 L208 118 C204 120 201 118 199 115 L186 94 C184 140 183 200 186 266 C150 274 90 274 54 266 C57 200 56 140 54 94 L41 115 C39 118 36 120 32 118 L9 109 C5 108 3 104 5 100 L26 60 C32 50 40 44 52 40 Z";

function shade(hex, k) {   // k < 0 darker, k > 0 lighter
  const n = parseInt(hex.slice(1), 16), c = [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  return "#" + c.map((v) => Math.round(k < 0 ? v * (1 + k) : v + (255 - v) * k).toString(16).padStart(2, "0")).join("");
}

// One graphic per shirt, each a nod to its page
function graphic(s, g, trim) {
  const a = s.accent;
  if (s.graphic === "whistle")   // referees: fine tonal pinstripes and a bold chevron yoke across the shoulders
    return `<pattern id="${g}pin" width="7" height="10" patternUnits="userSpaceOnUse"><rect width="1.1" height="10" fill="${trim}" fill-opacity="0.16"/></pattern>
      <rect width="240" height="290" fill="url(#${g}pin)"/>
      <path d="M30 186 L120 218 L210 186 L210 200 L120 232 L30 200 Z" fill="${a}"/>
      <path d="M30 206 L120 238 L210 206" fill="none" stroke="${trim}" stroke-width="2"/>`;
  if (s.graphic === "sash")      // your club: a classic diagonal sash with pinstripe edges
    return `<path d="M34 40 L72 40 L226 300 L188 300 Z" fill="${trim}"/>
      <path d="M76 40 L230 300 M30 40 L184 300" stroke="${a}" stroke-width="2"/>`;
  if (s.graphic === "contours")  // map: tonal contour lines, like an OS map
    return [0, 1, 2, 3, 4, 5, 6, 7, 8].map((k) => `<path d="M-10 ${150 + k * 17} C40 ${120 + k * 17} 80 ${185 + k * 17} 130 ${150 + k * 17} S210 ${118 + k * 17} 250 ${150 + k * 17}" fill="none" stroke="${trim}" stroke-opacity="${(0.1 + k * 0.025).toFixed(3)}" stroke-width="1.4"/>`).join("")
      + `<path d="M-10 ${150 + 4 * 17} C40 ${120 + 4 * 17} 80 ${185 + 4 * 17} 130 ${150 + 4 * 17} S210 ${118 + 4 * 17} 250 ${150 + 4 * 17}" fill="none" stroke="${a}" stroke-width="2"/>`;
  if (s.graphic === "pixels") {  // VAR: screen pixels that fade down from the shoulders
    let out = "";
    for (let r = 0; r < 9; r++) for (let c = 0; c < 26; c++) {
      if (((r * 7 + c * 13) % 5) > 1 + r * 0.4) continue;
      out += `<rect x="${c * 9.5}" y="${34 + r * 9.5}" width="7" height="7" rx="1" fill="${trim}" fill-opacity="${(0.26 - r * 0.028).toFixed(3)}"/>`;
    }
    return out + `<rect x="0" y="236" width="240" height="2.4" fill="${a}"/>`;
  }
  return "";
}

function kit(s, i) {
  const g = `k${i}`, light = !!s.light;
  const trim = s.trim || (light ? shade(s.body, -0.12) : shade(s.body, 0.22));
  const outline = light ? "#FFFFFF" : shade(s.body, -0.55);
  return `<svg viewBox="0 -6 240 286" class="kit-svg" aria-hidden="true">
    <defs>
      <linearGradient id="${g}sh" x1="0" x2="1">
        <stop offset="0.12" stop-color="#000" stop-opacity="${light ? 0.06 : 0.12}"/>
        <stop offset="0.3" stop-color="#000" stop-opacity="0"/>
        <stop offset="0.72" stop-color="#000" stop-opacity="0"/>
        <stop offset="0.9" stop-color="#000" stop-opacity="${light ? 0.07 : 0.14}"/>
      </linearGradient>
      <linearGradient id="${g}metal" x1="0" x2="1">
        <stop offset="0" stop-color="#8E98A4"/><stop offset="0.5" stop-color="#E4E8EC"/><stop offset="1" stop-color="#8E98A4"/>
      </linearGradient>
      <pattern id="${g}num" width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(-35)">
        <rect width="14" height="14" fill="${light ? s.text : "#FFFFFF"}"/><rect width="5" height="14" fill="#000" fill-opacity="0.07"/>
      </pattern>
      <clipPath id="${g}c"><path d="${SHIRT_PATH}"/></clipPath>
      <path id="${g}arc" d="M60 94 Q120 58 180 94"/>
    </defs>
    <path d="M120 29 V10 a6.5 6.5 0 1 0 -6.5 -6.5" fill="none" stroke="url(#${g}metal)" stroke-width="2.2" stroke-linecap="round"/>
    <path d="M60 42 C84 31 104 27 120 27 C136 27 156 31 180 42" fill="none" stroke="url(#${g}metal)" stroke-width="2.6" stroke-linecap="round"/>
    <path d="M96 28 C106 35 134 35 144 28 Z" fill="${shade(s.body, -0.3)}"/>
    <g clip-path="url(#${g}c)">
      <rect x="0" y="0" width="240" height="290" fill="${s.body}"/>
      <!-- contrast side panels and cuffs -->
      ${graphic(s, g, trim)}
      <path d="M199 115 L231 109 L240 120 L203 128 Z M41 115 L9 109 L0 120 L37 128 Z" fill="${trim}"/>
      <path d="M197 111 L229 102 L231 109 L199 115 Z M43 111 L11 102 L9 109 L41 115 Z" fill="${trim}"/>
      <!-- raglan seams from the collar to the underarm -->
      <path d="M100 32 C88 58 70 80 56 96 M140 32 C152 58 170 80 184 96" fill="none" stroke="#000" stroke-opacity="${light ? 0.1 : 0.18}" stroke-width="1"/>
      <path d="M101 34 C89 60 71 82 57 98 M139 34 C151 60 169 82 183 98" fill="none" stroke="#fff" stroke-opacity="${light ? 0.5 : 0.07}" stroke-width="1"/>
      <rect x="0" y="0" width="240" height="290" fill="url(#${g}sh)"/>
      <!-- crew collar -->
      <path d="M92 25 C104 44 136 44 148 25" fill="none" stroke="${trim}" stroke-width="8"/>
      <!-- pinstripes in the third colour -->
      <path d="M94 33 C106 48 134 48 146 33" fill="none" stroke="${s.accent}" stroke-width="1.4"/>
      <path d="M200 113 L230 105 M40 113 L10 105" fill="none" stroke="${s.accent}" stroke-width="1.6"/>
    </g>
    <path d="${SHIRT_PATH}" fill="none" stroke="#000" stroke-opacity="${light ? 0.1 : 0.15}" stroke-width="0.8"/>
    <text class="kit-name" style="font-size:17px" fill="${light ? s.text : "#FFFFFF"}" stroke="${light ? "#FFFFFF" : "#0B1220"}" stroke-width="1" paint-order="stroke" stroke-linejoin="round">
      <textPath href="#${g}arc" startOffset="50%" text-anchor="middle">${s.name}</textPath>
    </text>
    <text x="120" y="170" text-anchor="middle" class="kit-num${String(s.num).length > 1 ? " two" : ""}" fill="url(#${g}num)" stroke="${light ? "#FFFFFF" : "#0B1220"}" stroke-width="${light ? 1.6 : 1.1}" paint-order="stroke" stroke-linejoin="round">${s.num}</text>
  </svg>`;
}

// The rail holds one shirt per page, placed by a continuous position so it glides as one piece. Desktop: the current shirt lines up under the
// heading; phones: it sits in the middle.
const N = SHIRTS.length, M = N;   // one shirt per page: add a page, add a shirt
const slides = d3.range(M).map((j) => {
  const s = SHIRTS[j % N];
  const a = html`<a class="kit" href=${s.href} data-i=${j % N} aria-label=${s.title} tabindex=0></a>`;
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
  const gap = w * (wide ? 1.02 : 0.96);
  // If every shirt fits across the screen, the row sits centred; otherwise it starts under the heading and slides
  const allFit = wide && (N - 1) * gap + w <= rr.width - 48;
  const anchor = !wide ? rr.width / 2 : allFit ? rr.width / 2 - ((N - 1) * gap) / 2 : col.left - rr.left + w / 2;
  const fit = !wide ? 1 : allFit ? N : Math.max(1, Math.floor((rr.width - (anchor - w / 2) - 16) / gap));
  geo = {w, wide, anchor, gap, colLeft: col.left - rr.left, roomW: rr.width, maxOff: Math.max(0, N - fit)};
  room.style.setProperty("--col", `${geo.colLeft}px`);
  room.classList.toggle("is-wide", wide);
  track.style.height = `${w * 286 / 240 + 60}px`;
}
const floor = room.querySelector(".room-floor");
function place() {
  if (!geo) measure();
  const {w, anchor, gap, maxOff} = geo;
  const off = Math.max(0, Math.min(maxOff, pos));       // where the rail sits
  slides.forEach((el, j) => {
    const d = j - pos;                                   // distance from the chosen shirt
    const x = anchor - w / 2 + (j - off) * gap;
    // only a translate here: the browser slides the finished shirt instead of redrawing it
    el.style.transform = `translate3d(${x.toFixed(2)}px,0,0)`;
    el._near = 1 - Math.min(Math.abs(d), 1);
    el.style.zIndex = String(10 - Math.round(Math.abs(d) * 2));
  });
  // On wide screens the page name and button sit centred under the chosen shirt
  if (geo.wide) {
    const FW = 400, cx = geo.anchor + (pos - off) * gap;
    const x = Math.max(24, Math.min(geo.roomW - 24 - FW, cx - FW / 2));
    floor.style.transform = `translate3d(${x.toFixed(2)}px,0,0)`;
  } else floor.style.transform = "";
  setInfo(clampI(Math.round(pos)));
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
  prev.disabled = i === 0; next.disabled = i === N - 1;
}
function animateTo(t) {
  const from = pos, start = performance.now();
  target = t;
  const dur = Math.min(900, 420 + Math.abs(t - from) * 160);
  cancelAnimationFrame(raf);
  const ease = (x) => 1 - Math.pow(1 - x, 4);
  const step = (now) => {
    const k = Math.min(1, (now - start) / dur);
    pos = from + (target - from) * ease(k);
    place();
    if (k < 1) raf = requestAnimationFrame(step);
    else slides.forEach((el, j) => el.classList.toggle("is-active", Math.abs(j - pos) < 0.01));
  };
  slides.forEach((el) => el.classList.remove("is-active"));
  raf = requestAnimationFrame(step);
}
const clampI = (i) => Math.max(0, Math.min(N - 1, i));
const go = (delta) => animateTo(clampI(Math.round(target) + delta));
// Shortest way round to shirt i
const goTo = (i) => animateTo(clampI(i));

// Swipe and drag: horizontal moves steer the rail, vertical ones scroll the page as normal
let drag = null;
track.addEventListener("pointerdown", (e) => { drag = {x: e.clientX, y: e.clientY, p: pos, t: performance.now(), v: 0, lx: e.clientX, moved: false, id: e.pointerId}; });
track.addEventListener("pointermove", (e) => {
  if (!drag) return;
  const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
  if (!drag.moved) { if (Math.abs(dx) < 6) return; if (Math.abs(dy) > Math.abs(dx)) { drag = null; return; } drag.moved = true; track.setPointerCapture(drag.id); cancelAnimationFrame(raf); }
  const now = performance.now();
  drag.v = (e.clientX - drag.lx) / Math.max(1, now - drag.t); drag.lx = e.clientX; drag.t = now;
  let p = drag.p - dx / geo.gap;
  if (p < 0) p = -Math.pow(-p, 0.6) * 0.35; else if (p > N - 1) p = N - 1 + Math.pow(p - N + 1, 0.6) * 0.35;
  pos = p; target = pos; place();
});
const end = () => {
  if (!drag) return;
  const moved = drag.moved, v = drag.v; drag = null;
  if (moved) animateTo(clampI(Math.round(pos - Math.max(-2, Math.min(2, v * 0.5 * 200 / geo.gap)))));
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
  const d = j - pos;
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

// Hanger physics: each shirt swings from its hook, pushed by how fast the rail moves, and
// lifts and sways when you hover over it. A damped spring brings it back to rest.
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
const svgs = slides.map((el) => el.querySelector(".kit-svg"));
const phys = slides.map(() => ({th: 0, om: 0, lift: 0, hover: false}));
// Brushing past a shirt pushes it: the cursor's sideways speed becomes a swing
slides.forEach((el, j) => {
  let lx = null;
  el.addEventListener("pointerenter", (e) => { if (e.pointerType === "mouse") { phys[j].hover = true; lx = e.clientX; } });
  el.addEventListener("pointermove", (e) => {
    if (e.pointerType !== "mouse" || lx === null) return;
    const dx = e.clientX - lx; lx = e.clientX;
    phys[j].om += Math.max(-4.5, Math.min(4.5, dx * 0.25));
  });
  el.addEventListener("pointerleave", () => { phys[j].hover = false; lx = null; });
});
let lastPos = pos, lastT = performance.now(), vel = 0, physRaf = 0;
function physics(now) {
  const dt = Math.min(0.05, (now - lastT) / 1000) || 0.016;
  lastT = now;
  const v = ((pos - lastPos) * (geo?.gap || 250)) / dt;      // rail speed, px per second
  lastPos = pos;
  const acc = (v - vel) / dt; vel = v;
  phys.forEach((p, j) => {
    // the rail's acceleration tips the shirt the other way, like a real hanger
    const drive = -acc * 0.012;
    p.om += (-(34 + (j % 4) * 5) * p.th - 2.6 * p.om + drive) * dt;
    p.th += p.om * dt;
    p.th = Math.max(-9, Math.min(9, p.th));
    const idle = j >= 0 && slides[j].classList.contains("is-active") ? Math.sin(now / 900) * 0.5 : 0;
    p.lift += ((p.hover ? -3 : 0) - p.lift) * Math.min(1, dt * 4);
    const sc = 0.92 + 0.08 * (slides[j]._near ?? 1);
    svgs[j].style.transform = `translate3d(0,${p.lift.toFixed(2)}px,0) rotate(${(p.th + idle).toFixed(3)}deg) scale(${sc.toFixed(4)})`;
  });
  physRaf = requestAnimationFrame(physics);
}
if (!reduceMotion) physRaf = requestAnimationFrame(physics);
invalidation.then(() => cancelAnimationFrame(physRaf));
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
// Lane states: solid (the route so far), teaser (a faint pass that runs out to the next
// player and pulls back again, inviting the next tap) and hidden
function render(cur) {
  players.classed("active", (p) => p.n === cur).classed("visited", (p) => p.n <= reached).classed("next", (p) => p.n === reached + 1);
  lanes.forEach((l, i) => {
    const node = l.path.node(), len = node.getTotalLength();
    const was = node.dataset.state || "hidden";
    const now = i + 2 <= reached ? "solid" : i + 2 === reached + 1 ? "teaser" : "hidden";
    if (now === was) return;
    node.dataset.state = now;
    node.getAnimations().forEach((a) => a.cancel());
    const dash = `${len} ${len}`;
    if (now === "solid") {
      // the pass is played: it runs out to the new player and stays
      l.path.attr("class", "lane solid").attr("stroke", "rgba(255,255,255,0.75)");
      node.style.strokeDasharray = dash;
      node.animate([{strokeDashoffset: was === "teaser" ? len * 0.4 : len}, {strokeDashoffset: 0}], {duration: 420, easing: "cubic-bezier(.22,1,.36,1)"})
        .onfinish = () => node.style.removeProperty("stroke-dasharray");
    } else if (now === "teaser") {
      l.path.attr("class", "lane teaser").attr("stroke", l.grad);
      node.style.strokeDasharray = dash;
      node.animate([
        {strokeDashoffset: len, offset: 0}, {strokeDashoffset: 0, offset: 0.4}, {strokeDashoffset: 0, offset: 0.55},
        {strokeDashoffset: len, offset: 0.9}, {strokeDashoffset: len, offset: 1}
      ], {duration: 2200, iterations: Infinity, easing: "cubic-bezier(.45,0,.25,1)", delay: was === "solid" ? 300 : 0});
    } else {
      // going back: the pass rolls back towards the earlier player
      l.path.attr("class", "lane");
      node.style.strokeDasharray = dash;
      node.animate([{strokeDashoffset: 0}, {strokeDashoffset: len}], {duration: 380, easing: "cubic-bezier(.4,0,.2,1)", fill: "forwards"});
    }
  });
}
function pick(d, user) {
  if (user) reached = d.n;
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
