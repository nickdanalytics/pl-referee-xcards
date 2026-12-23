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

<p class="section-intro">Each shirt opens a part of the project. Once you're inside, the sidebar takes you anywhere else.</p>

```js
const SHIRTS = [
  {name: "REFEREES", num: 1, href: "./referees", body: "#1F2937", trim: "#FF5A36", text: "#FFFFFF",
   title: "Referees and clubs", blurb: "Who's strict, who's lenient, and whether the crowd sways them."},
  {name: "YOUR CLUB", num: 12, href: "./clubs", body: "#FF5A36", trim: "#1F2937", text: "#FFFFFF",
   title: "Your club's referees", blurb: "Current referees ranked by how they treat your club."},
  {name: "MAP", num: 9, href: "./map", body: "#0D9488", trim: "#F2F3F5", text: "#FFFFFF",
   title: "Referee map", blurb: "Where every referee grew up, and how far they are from each ground."},
  {name: "VAR", num: 23, href: "./var", body: "#F2F3F5", trim: "#0D9488", text: "#1F2937",
   title: "VAR and stoppage time", blurb: "What VAR changed, and why games got longer in 2023."}
];

// A shirt seen from the back, hanging from a hanger
function shirt(s) {
  return html`<a class="shirt" href=${s.href} aria-label=${s.title}>
    <svg viewBox="0 0 200 230" role="img">
      <path class="hanger" d="M100 8 q10 0 10 9 q0 7 -10 11 L34 52 h132 L100 28" fill="none" stroke="#9AA1AB" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
      <g class="cloth">
        <path d="M70 46 Q100 60 130 46 L178 66 L196 112 L164 124 L156 104 L156 220 Q100 228 44 220 L44 104 L36 124 L4 112 L22 66 Z"
          fill=${s.body} stroke="rgba(0,0,0,0.12)" stroke-width="1.5"/>
        <path d="M70 46 Q100 60 130 46 Q100 70 70 46 Z" fill=${s.trim} />
        <path d="M4 112 L36 124 L38 118 L7 106 Z M196 112 L164 124 L162 118 L193 106 Z" fill=${s.trim} />
        <text x="100" y="98" text-anchor="middle" fill=${s.text} font-size=${s.name.length > 6 ? 17 : 21} font-weight="800" letter-spacing="2">${s.name}</text>
        <text x="100" y="180" text-anchor="middle" fill=${s.text} font-size="68" font-weight="800">${s.num}</text>
      </g>
    </svg>
    <div class="shirt-title">${s.title}</div>
    <div class="shirt-blurb">${s.blurb}</div>
  </a>`;
}
display(html`<div class="rail"><div class="rail-bar"></div><div class="shirts">${SHIRTS.map(shirt)}</div></div>`);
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
const svg = d3.select(board).append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("width", "100%");
const pitch = svg.append("g");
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
  svg.append("path").attr("d", pass([[a.x, a.y], [mid.x, mid.y], [b.x, b.y]]))
    .attr("fill", "none").attr("stroke", "rgba(255,255,255,0.9)").attr("stroke-width", 2).attr("stroke-dasharray", "6,6")
    .attr("class", "lane");
}

const r = narrow ? 20 : Math.max(18, W * 0.026);
const players = svg.selectAll("g.player").data(STEPS).join("g").attr("class", "player")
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
