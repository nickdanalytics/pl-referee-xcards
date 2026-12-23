// Shared colours and helpers. Colours: the project palette (README), with the teal one
// step deeper (#0D9488 instead of #14B8A6) for marks on white, so it passes contrast
// and colour-blind checks next to coral.
export const CORAL = "#FF5A36";   // above normal / against
export const TEAL = "#0D9488";    // below normal / in favour
export const GREY = "#AEB4BE";    // no clear difference / context
export const INK = "#1F2937";

// "2019/20" -> 2019
export const startYear = (season) => +String(season).slice(0, 4);
export const seasonLabel = (y) => `${y}/${String((y + 1) % 100).padStart(2, "0")}`;

// "58:11" -> 58.183 minutes, and back
export const mmssToMin = (s) => { if (!s) return null; const [m, ss] = s.split(":").map(Number); return m + ss / 60; };
export const minToMmss = (x) => { const m = Math.floor(x); const s = Math.round((x - m) * 60); return `${m}:${String(s).padStart(2, "0")}`; };

// Season rows may be split by VAR period (2019/20 has a with-crowds and a no-crowds part):
// combine them into one row per season, weighting by matches.
export function bySeason(rows, cols) {
  const groups = new Map();
  for (const r of rows) {
    const g = groups.get(r.Season) ?? {Season: r.Season, year: startYear(r.Season), Matches: 0, ...Object.fromEntries(cols.map((c) => [c, 0]))};
    g.Matches += +r.Matches;
    for (const c of cols) g[c] += +r[c] * +r.Matches;
    groups.set(r.Season, g);
  }
  return [...groups.values()].map((g) => ({...g, ...Object.fromEntries(cols.map((c) => [c, g[c] / g.Matches]))}))
    .sort((a, b) => a.year - b.year);
}

// Shared x axis for season charts: one tick per season, labelled "15/16"
const shortSeason = (y) => `${String(y % 100).padStart(2, "0")}/${String((y + 1) % 100).padStart(2, "0")}`;
export const seasonAxis = {label: null, tickFormat: shortSeason, ticks: 12};
// On narrow screens label every other season, keeping 2019/20 (VAR) and 2023/24 (the
// stoppage-time change) among them
export const seasonAxisFor = (width) => width < 560
  ? {label: null, tickFormat: shortSeason, ticks: [2015, 2017, 2019, 2021, 2023, 2025]}
  : seasonAxis;

// Vertical markers for the two changes the page is about
export const markers = [
  {year: 2019, label: "VAR arrives"},
  {year: 2023, label: "Full added-time rule"}
];
