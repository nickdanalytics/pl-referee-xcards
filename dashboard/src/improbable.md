---
title: Improbable Premier League stats
---

```js
// Improbable Premier League stats: the ten findings, ordered by how rare they are for any club or referee.
// Sources: results/oddities/{extra_collapses, late_goals_referees, pens_droughts, pens_referee_club_pairs,
// pens_club_counts, bogey_referees, extra_comebacks, one_way_reds}.csv. 5,000 replays each.
// p = chance luck alone does it to this club/referee; any = chance it happens to at least one of them.
const cards = [
  {big: "102", unit: "points", stat: "thrown away by Southampton from winning positions at half time",
   when: "105 games they led at the break · 2014/15 to 2024/25", usual: "A typical side would have dropped about 68 from those leads.",
   who: "Southampton", p: 0.0016, any: 0.0370, pool: "club", note: "One about the team, not the referee."},
  {big: "8.7 %", unit: "of goals", stat: "in Jon Moss's games came after the 90th minute",
   when: "216 games · 2014/15 to 2021/22", usual: "About 6 % is normal: 52 late goals where 33 would be expected.",
   who: "Jon Moss", p: 0.0008, any: 0.0310, pool: "referee", note: "More added time, or just more open finishes? The data can't tell."},
  {big: "100", unit: "home games", stat: "in a row without Chelsea conceding a penalty",
   when: "May 2016 to September 2021", usual: "A typical club concedes a home penalty about every 9 games.",
   who: "Chelsea", p: 0.0018, any: 0.0228, pool: "club", note: "Could simply be how well they defended their box in those years."},
  {big: "19 of 23", unit: "red cards", stat: "shown by Stuart Attwell went to the away side",
   when: "200 games · 2014/15 to 2025/26", usual: "Across the league, it's a little over half.",
   who: "Stuart Attwell", p: 0.0042, any: 0.0770, pool: "referee", note: ""},
  {big: "35", unit: "away penalties", stat: "won by Leicester",
   when: "190 away games · 2014/15 to 2024/25", usual: "About 19 would be normal for those games.",
   who: "Leicester", p: 0.0012, any: 0.1180, pool: "club", note: ""},
  {big: "93", unit: "points", stat: "thrown away by Spurs from winning positions at half time",
   when: "174 games they led at the break · 2014/15 to 2025/26", usual: "About 62 would be normal. They also won 83 from losing positions, where 58 is normal.",
   who: "Spurs", p: 0.0058, any: 0.1456, pool: "club", note: "Spurs games swing both ways more than most."},
  {big: "54", unit: "points", stat: "won by Wolves from losing positions at half time",
   when: "113 games they trailed at the break · 2018/19 to 2025/26", usual: "A typical side would have won about 33 from those games.",
   who: "Wolves", p: 0.0064, any: 0.1710, pool: "club", note: ""},
  {big: "7", unit: "penalties", stat: "for Crystal Palace in 19 games refereed by Andy Madley",
   when: "2014/15 to 2025/26", usual: "About 1.6 would be normal for those games.",
   who: "Palace under Madley", p: 0.0008, any: 0.2895, pool: "club and referee pairing", note: "Only 19 games, so a couple of penalties either way changes a lot."},
  {big: "1.71", unit: "points a game", stat: "for Burnley when Martin Atkinson refereed",
   when: "21 games · 2014/15 to 2021/22", usual: "The betting odds suggested about 0.96.",
   who: "Burnley under Atkinson", p: 0.0022, any: 0.5389, pool: "club and referee pairing", note: ""},
  {big: "58", unit: "away games", stat: "in a row without Spurs winning a penalty",
   when: "May 2023 to the end of 2025/26, still going", usual: "A typical club wins an away penalty about every 9 games.",
   who: "Spurs", p: 0.0132, any: 0.8674, pool: "club", note: "Over twelve seasons, some club almost always has a run like this."}
];
// "1 in 625" (nearest 5 above 100); "9 in 10" for likely events
const oneIn = (p) => { const n = 1 / p; return n < 100 ? Math.round(n) : Math.round(n / 5) * 5; };
const oddsText = (p) => p >= 0.5 ? `${Math.round(p * 10)} in 10` : `1 in ${oneIn(p).toLocaleString("en-GB")}`;
const heads = (p) => Math.round(Math.log2(1 / p));
```

<div class="odd-intro">

# Improbable Premier League stats

<p class="lede">A collection of unlikely stats between 2014/15 and 2025/26, and whether luck can explain them. Some are genuinely hard to put down to chance. Others look unusual for one club, but with 20 clubs in the league, you'd expect someone to end up with one. Tap a card to see which is which.</p>

<p class="odd-how">How we know: a computer replayed all twelve seasons 5,000 times, with every club and referee keeping its normal habits, so only luck changed. Each card shows how often the replays matched the stat, first for that club or referee, then for any of them. Something can be rare for your club and still be normal for the league.</p>

</div>

```js
function card(c, i) {
  const n = oneIn(c.p), pos = Math.min(1, Math.log10(n) / 4);   // scale: 1 in 1 to 1 in 10,000
  const el = html`<article class="odd-card" style="--n:${i}; --pos:${pos}">
    <div class="odd-inner">
      <div class="odd-face odd-front">
        <div class="odd-big"><b class="odd-count">${c.big}</b> <span>${c.unit}</span></div>
        <p class="odd-stat">${c.stat}</p>
        <div class="odd-when">${c.when}</div>
        <p class="odd-usual">${c.usual}</p>
        <button class="odd-open"><span class="odd-open-t">How unlikely is this?</span><span class="odd-chip" aria-hidden="true"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg></span></button>
      </div>
      <div class="odd-face odd-back">
        <div class="odd-lab">Chance of this by luck alone, for ${c.who}</div>
        <div class="odd-fig odd-odds">1 in ${n.toLocaleString("en-GB")}</div>
        <div class="odd-scale" aria-hidden="true">
          <div class="odd-track"><div class="odd-fill"></div><div class="odd-mark"></div></div>
          <div class="odd-ticks"><span>1 in 10</span><span>100</span><span>1,000</span><span>10,000</span></div>
        </div>
        <p class="odd-coin">About as likely as tossing a coin and getting heads <b>${heads(c.p)} times in a row</b>.</p>
        <div class="odd-any"><span>For any ${c.pool}</span><b>${oddsText(c.any)}</b></div>
        ${c.note ? html`<p class="odd-note">${c.note}</p>` : ""}
        <button class="odd-again">Flip back</button>
      </div>
    </div>
  </article>`;
  // Each card is as tall as the side showing, and grows or shrinks as it flips
  const inner = el.querySelector(".odd-inner"), front = el.querySelector(".odd-front"), back = el.querySelector(".odd-back");
  const fit = () => { inner.style.height = (el.classList.contains("flipped") ? back : front).offsetHeight + "px"; };
  new ResizeObserver(fit).observe(front);
  new ResizeObserver(fit).observe(back);
  // Button: the arrow chip floods the button, then the card turns over
  el.querySelector(".odd-open").addEventListener("click", (e) => {
    e.currentTarget.classList.add("go");
    setTimeout(() => { el.classList.add("flipped"); fit(); countUp(el.querySelector(".odd-odds"), 1100, 350); }, 280);
  });
  el.querySelector(".odd-again").addEventListener("click", () => { el.classList.remove("flipped"); el.querySelector(".odd-open").classList.remove("go"); fit(); });
  return el;
}

// Count the number inside a piece of text up from zero, keeping its format ("8.7 %", "1 in 1,250")
function countUp(node, ms = 900, delay = 0) {
  const text = node.dataset.text ?? (node.dataset.text = node.textContent);
  const m = text.match(/[\d,]+(\.\d+)?(?!.*\d)/);   // the last number in the text
  if (!m || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const end = +m[0].replace(/,/g, ""), dp = (m[1] ?? "").length - (m[1] ? 1 : 0);
  const start = performance.now() + delay;
  const fmt = (v) => text.slice(0, m.index) + v.toLocaleString("en-GB", {minimumFractionDigits: dp, maximumFractionDigits: dp}) + text.slice(m.index + m[0].length);
  node.textContent = fmt(0);
  const step = (t) => {
    const k = Math.min(1, Math.max(0, (t - start) / ms)), e = 1 - Math.pow(1 - k, 3);
    node.textContent = fmt(dp ? end * e : Math.round(end * e));
    if (k < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

const grid = html`<div class="odd-grid">${cards.map(card)}</div>`;
display(grid);

// Reveal each card as it scrolls into view, and count its big number up. Checked on scroll
// rather than with IntersectionObserver, which some phones only fire after a touch.
const pending = new Set(grid.querySelectorAll(".odd-card"));
function reveal() {
  let n = 0;
  for (const el of pending) {
    if (el.getBoundingClientRect().top < innerHeight * 0.9) {
      el.style.setProperty("--n", n++);
      el.classList.add("in");
      countUp(el.querySelector(".odd-count"), 1000, 150 + (n - 1) * 90);
      pending.delete(el);
    }
  }
  if (!pending.size) removeEventListener("scroll", reveal);
}
addEventListener("scroll", reveal, {passive: true});
requestAnimationFrame(reveal);
setTimeout(reveal, 400);
invalidation.then(() => removeEventListener("scroll", reveal));
```

<p class="small odd-foot">Why two numbers? The first is luck doing it to that particular club or referee. The second counts replays where any club or referee ended up with something this unusual, which matters because with 20 clubs and dozens of referees, something unusual is bound to happen to someone. We checked 2,331 stats in total. About 23 of those would look rarer than 1 in 100 by luck alone, and 31 did. None of this points to bias: it shows what's genuinely strange, and what only feels it.</p>
