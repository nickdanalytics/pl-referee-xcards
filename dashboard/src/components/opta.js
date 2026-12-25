// Ranked bar chart in the style of Opta Analyst's graphics: one bar per row from zero,
// coral to the right (more cards than normal) and teal to the left (fewer), each bar's
// strength fading with its size, a bold value label and the sample size in grey brackets.
// The likely range stays on as a thin line, so a big bar on few games still looks shaky.
import * as Plot from "npm:@observablehq/plot";
import {CORAL, TEAL, INK} from "./common.js";

const sign = (x) => (x >= 0 ? "+" : "−") + Math.abs(x).toFixed(0) + "%";

export function optaBars(rows, {y, x, lo, hi, n, nLabel = "games", domain, xLabel, xLabelShort, width, tip, ring, rowH = 34,
                          highlight, note, refLine, ends}) {
  // highlight: rows to single out (bold name, dark outline); note: short label beside a highlighted bar;
  // refLine: {x, label} dotted reference line; ends: [left, right] words at the two ends of the axis
  // Phones: narrower name column, value only on the right (games are in the tooltip and table)
  const narrow = width < 560;
  const max = Math.max(...rows.map((d) => Math.abs(d[x])), 1);
  // Every bar keeps the coral/teal shading by size; highlighted rows add a bold name, a dark outline and a label
  const strength = (d) => 0.35 + 0.65 * Math.min(1, Math.abs(d[x]) / max);
  const fill = (d) => (d[x] >= 0 ? CORAL : TEAL);
  if (highlight) ring = highlight;
  const top = refLine ? 30 : 10;
  const [x0, x1] = domain;
  return Plot.plot({
    width,
    height: 40 + top + rowH * rows.length, marginLeft: narrow ? 112 : 150, marginRight: narrow ? 50 : note ? 270 : 140, marginTop: top, marginBottom: 46,
    style: {fontSize: "13px"},
    x: {label: ends && narrow ? null : narrow ? (xLabelShort ?? xLabel) : xLabel, labelAnchor: "center", labelArrow: "none", labelOffset: 40, domain, grid: true, tickFormat: (d) => (d > 0 ? "+" : "") + d},
    y: {label: null, domain: rows.map((d) => d[y]), axis: null, padding: 0.18},
    marks: [
      Plot.barX(rows, {y, x1: x0, x2: x1, fill: "#F6F7F9", className: "no-anim"}),
      Plot.barX(rows, {y, x1: x0, x2: x0, fill: "white", insetLeft: narrow ? -108 : -146, className: "no-anim"}),
      Plot.text(rows, {y, x: x0, text: y, dx: narrow ? -8 : -12, textAnchor: "end", fill: INK, fontSize: narrow ? 12 : 13,
                       fontWeight: highlight ? (d) => (highlight(d) ? 800 : 400) : 400}),
      refLine ? Plot.ruleX([refLine.x], {stroke: INK, strokeOpacity: 0.55, strokeDasharray: "2,3", strokeWidth: 1.2, className: "no-anim"}) : null,
      refLine ? Plot.text([refLine], {x: "x", frameAnchor: "top", dy: -top + 9, text: "label", fill: INK, fontSize: 12, fontWeight: 700, className: "no-anim"}) : null,
      Plot.barX(rows, {y, x: x, fill, fillOpacity: strength, rx: 3,
                       stroke: ring ? (d) => (ring(d) ? INK : "none") : "none", strokeWidth: 2}),
      Plot.ruleY(rows, {y, x1: (d) => Math.max(x0, d[lo]), x2: (d) => Math.min(x1, d[hi]), stroke: INK, strokeOpacity: 0.35, strokeWidth: 1.2}),
      Plot.ruleX([0], {stroke: INK, strokeOpacity: 0.6}),
      // The label for a highlighted bar sits in the right-hand column, after its game count, clear of the bars
      note && !narrow ? Plot.text(rows.filter((d) => note(d)), {y, x: x1, text: note, dx: 148, textAnchor: "start", fill: INK, fontSize: 12, fontWeight: 700}) : null,
      ends ? Plot.text([ends[0]], {x: x0, frameAnchor: "bottom", dy: 40, text: (d) => `← ${d}`, textAnchor: "start", fill: "#6B7280", fontSize: 12, fontWeight: 600}) : null,
      ends ? Plot.text([ends[1]], {x: x1, frameAnchor: "bottom", dy: 40, text: (d) => `${d} →`, textAnchor: "end", fill: "#6B7280", fontSize: 12, fontWeight: 600}) : null,
      // Values in a tidy column on the right, as in a table
      Plot.text(rows, {y, x: x1, text: (d) => sign(d[x]), dx: narrow ? 6 : 10, textAnchor: "start", fill: INK, fontWeight: 800, fontSize: narrow ? 13 : 14}),
      narrow ? null : Plot.text(rows, {y, x: x1, text: (d) => `(${d[n]} ${nLabel})`, dx: 54, textAnchor: "start", fill: "#9CA3AF", fontSize: 12}),
      tip ? Plot.tip(rows, Plot.pointerY({y, x, title: tip})) : null
    ]
  });
}
