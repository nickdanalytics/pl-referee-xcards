// Subtle entrance animations for Observable Plot charts.
// Each chart plays once, when it first scrolls into view. People who ask their device
// to reduce motion get the static chart, exactly as before.
//
//   animate(plot)                  time charts: the line draws left to right, and dots,
//                                  bars, labels and markers appear as it passes them
//   animate(plot, {mode: "rows"})  ranked bar charts: bars grow out from zero, row by row
//   animate(plot, {mode: "map", pop: ".refdot", draw: true})
//                                  map: dots in the named marks pop in, lines draw out
//   countUp("+39%")                a number that counts up when it scrolls into view

const reduce = typeof matchMedia !== "undefined" && matchMedia("(prefers-reduced-motion: reduce)").matches;
const EASE = "cubic-bezier(.22,1,.36,1)";
const SPRING = "cubic-bezier(.34,1.56,.64,1)";

function mainSvg(plot) {
  if (plot instanceof SVGSVGElement) return plot;
  return plot.querySelector(":scope > svg") || plot.querySelector("svg");
}

// Run fn once the element is in the page; play once its top is comfortably on screen
function whenReady(el, fn) {
  let tries = 0;
  const wait = () => {
    if (el.isConnected) return fn();
    if (++tries < 120) requestAnimationFrame(wait);
    else el.style.opacity = "";
  };
  requestAnimationFrame(wait);
}
// `edge`: how far down the screen the element's top must be before it plays (1 = anywhere
// on screen). Phone browsers report a shorter window while their toolbars settle, and
// some only report the first intersection after a touch, so check directly as well
function onVisible(el, play, edge = 0.9) {
  let done = false;
  const stop = () => { io.disconnect(); removeEventListener("scroll", check); removeEventListener("resize", check); visualViewport?.removeEventListener("resize", check); };
  const go = () => { if (done) return; done = true; stop(); play(); };
  const check = () => {
    if (done || !el.isConnected) return;
    const r = el.getBoundingClientRect();
    const h = Math.max(innerHeight, document.documentElement.clientHeight, visualViewport?.height || 0);
    if (r.height > 0 && r.top < h * edge && r.bottom > 0) go();
  };
  const io = new IntersectionObserver((entries) => { if (entries.some((e) => e.isIntersecting)) go(); },
    {threshold: 0, rootMargin: `0px 0px -${Math.round((1 - edge) * 100)}% 0px`});
  io.observe(el);
  addEventListener("scroll", check, {passive: true});
  addEventListener("resize", check);
  visualViewport?.addEventListener("resize", check);
  [0, 100, 250, 500, 800, 1200, 1600, 2500, 4000].forEach((t) => setTimeout(check, t));
}

const centre = (b) => ({x: b.x + b.width / 2, y: b.y + b.height / 2});
// Centre of an element in the chart's own units. getBBox ignores an element's transform
// attribute (how Plot places text), so measure on screen and scale back
function at(svg, el) {
  const s = svg.getBoundingClientRect(), r = el.getBoundingClientRect();
  const k = (svg.viewBox.baseVal?.width || s.width) / (s.width || 1);
  return {x: (r.x + r.width / 2 - s.x) * k, y: (r.y + r.height / 2 - s.y) * k};
}
const marks = (svg, label, extra = "") => [...svg.querySelectorAll(`:scope > g[aria-label="${label}"]${extra}`)];
const kids = (groups, sel) => groups.flatMap((g) => [...g.querySelectorAll(sel)]);

// Plot places text and symbols with a transform attribute, which a CSS transform would
// override, so those only fade
const placed = (el) => el.hasAttribute("transform");
function pop(el, delay, list) {
  if (placed(el)) return void list.push(el.animate([{opacity: 0}, {opacity: 1}], {duration: 380, delay, easing: EASE, fill: "backwards"}));
  el.style.transformBox = "fill-box";
  el.style.transformOrigin = "center";
  list.push(el.animate([{transform: "scale(0)", opacity: 0}, {transform: "scale(1)", opacity: 1}],
    {duration: 420, delay, easing: SPRING, fill: "backwards"}));
}
function fade(el, delay, list, dy = -6, duration = 450) {
  // Text placed by a transform attribute gets opacity only: any CSS transform, even
  // "none", replaces that attribute in Safari and piles the labels up in a corner
  const frames = placed(el) || !dy ? [{opacity: 0}, {opacity: 1}]
    : [{opacity: 0, transform: `translateY(${dy}px)`}, {opacity: 1, transform: "translateY(0px)"}];
  list.push(el.animate(frames, {duration, delay, easing: "cubic-bezier(.33,0,.2,1)", fill: "backwards"}));
}
function draw(path, duration, delay, easing, list) {
  const len = path.getTotalLength();
  if (!len) return;
  path.style.strokeDasharray = `${len} ${len}`;
  const a = path.animate([{strokeDashoffset: len}, {strokeDashoffset: 0}], {duration, delay, easing, fill: "backwards"});
  a.onfinish = () => (path.style.strokeDasharray = "");
  list.push(a);
}

export function animate(plot, {mode = "sweep", pop: popSel = null, draw: drawLinks = true, duration = 1100, last = null} = {}) {
  if (reduce || !plot) return plot;
  const svg = mainSvg(plot);
  if (!svg) return plot;
  svg.style.opacity = "0";
  whenReady(svg, () => {
    const list = [];
    try {
      if (mode === "sweep") setupSweep(plot, svg, list, duration);
      else if (mode === "rows") setupRows(plot, svg, list, last);
      else if (mode === "map") setupMap(svg, list, popSel, drawLinks);
    } catch (e) {
      list.forEach((a) => a.cancel());
      list.length = 0;
    }
    list.forEach((a) => a.pause());
    svg.style.opacity = "";
    onVisible(svg, () => list.forEach((a) => a.play()));
  });
  return plot;
}

// Time charts: everything keyed to its position along the x axis
function setupSweep(plot, svg, list, D) {
  const [x0, x1] = plot.scale("x").range;
  const frac = (el) => Math.max(0, Math.min(1, (at(svg, el).x - x0) / (x1 - x0)));
  for (const p of kids(marks(svg, "line"), "path")) draw(p, D, 0, "linear", list);
  for (const r of kids([...marks(svg, "rect"), ...marks(svg, "bar")], "rect")) {
    r.style.transformBox = "fill-box";
    r.style.transformOrigin = "center bottom";
    list.push(r.animate([{transform: "scaleY(0)"}, {transform: "scaleY(1)"}],
      {duration: 650, delay: frac(r) * D * 0.8, easing: EASE, fill: "backwards"}));
  }
  for (const c of kids(marks(svg, "dot"), "circle, path")) pop(c, frac(c) * D, list);
  for (const t of kids([...marks(svg, "text"), ...marks(svg, "rule")], "text, line")) fade(t, frac(t) * D + 120, list);
}

// Ranked horizontal bars: grow out from the zero line, top row first
// `last`: a fill colour whose bars wait until the rest have grown, as the punchline
function setupRows(plot, svg, list, last) {
  const zero = plot.scale("x").apply(0);
  const bars = kids(marks(svg, "bar", ":not(.no-anim)"), "rect").map((r) => ({r, b: r.getBBox()}));
  if (!bars.length) return;
  const ys = bars.map((d) => centre(d.b).y);
  const top = Math.min(...ys), bottom = Math.max(...ys), span = Math.max(1, bottom - top);
  const STEP = Math.min(45, 600 / bars.length);
  const isLast = ({r}) => last && (r.getAttribute("fill") || "").toLowerCase() === last.toLowerCase();
  const lastYs = bars.filter(isLast).map((d) => centre(d.b).y);
  const tail = STEP * bars.length + 450;
  const halfRow = span / Math.max(1, bars.length - 1) / 2 || 10;
  const rowDelay = (y) => lastYs.some((ly) => Math.abs(ly - y) < halfRow) ? tail + lastYs.findIndex((ly) => Math.abs(ly - y) < halfRow) * 160
    : ((y - top) / span) * STEP * (bars.length - 1);
  for (const {r, b} of bars) {
    const fromLeft = Math.abs(b.x - zero) < Math.abs(b.x + b.width - zero);
    r.style.transformBox = "fill-box";
    r.style.transformOrigin = `${fromLeft ? "left" : "right"} center`;
    list.push(r.animate([{transform: "scaleX(0)"}, {transform: "scaleX(1)"}],
      {duration: 900, delay: rowDelay(centre(b).y), easing: EASE, fill: "backwards"}));
  }
  for (const c of kids(marks(svg, "dot"), "circle")) pop(c, rowDelay(at(svg, c).y) + 200, list);
  for (const t of kids([...marks(svg, "text"), ...marks(svg, "rule", ":not(.no-anim)")], "text, line")) {
    const y = at(svg, t).y;
    if (y < top - 20 || y > bottom + 20) continue;   // leave axis-like labels alone
    fade(t, rowDelay(y) + 60, list, 0, 800);
  }
}

// Map: pop the chosen dots, draw the lines out from the picked referee
function setupMap(svg, list, popSel, drawLinks) {
  if (drawLinks) kids(marks(svg, "link"), "path").forEach((p, i) => draw(p, 650, i * 18, EASE, list));
  if (popSel) {
    const dots = [...svg.querySelectorAll(popSel)].flatMap((g) => [...g.querySelectorAll("circle, text")]);
    dots.forEach((el, i) => pop(el, (drawLinks ? 350 : 0) + (i % 40) * 22, list));
  }
}

// A number that counts up from zero when it scrolls into view, keeping its decimals,
// sign and units, e.g. "+39%", "+1.9 min" or "0.14 → 0.25"
export function countUp(text, {duration = 900} = {}) {
  const span = document.createElement("span");
  span.textContent = text;
  if (reduce) return span;
  const parts = String(text).split(/(\d+(?:\.\d+)?)/);
  const nums = parts.map((p, i) => (i % 2 ? {v: +p, dp: (p.split(".")[1] || "").length} : null));
  const render = (t) => {
    span.textContent = parts.map((p, i) => (i % 2 ? (nums[i].v * t).toFixed(nums[i].dp) : p)).join("");
  };
  render(0);
  // Big numbers play as soon as any part is on screen (the first card is often just
  // above a phone's floating toolbar)
  whenReady(span, () => onVisible(span, () => {
    const start = performance.now();
    const tick = (now) => {
      const t = Math.min(1, (now - start) / duration);
      render(1 - Math.pow(1 - t, 3));
      if (t < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }, 1));
  return span;
}
