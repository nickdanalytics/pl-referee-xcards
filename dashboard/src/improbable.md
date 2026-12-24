---
title: Improbable Premier League stats
---

```js
// Improbable Premier League stats (draft, 24 Dec 2026): four cards, tap to reveal.
// Figures: results/oddities/pens_droughts.csv, late_goals_referees.csv, extra_collapses.csv (5,000 simulated
// league histories each). "this" = chance luck alone does it to this club or referee;
// "anyone" = chance luck does it to at least one of them (the look-elsewhere check).
const cards = [
  {
    who: "Chelsea", thisIn: 560, anyIn: 44, anyLit: 1, short: "Chelsea", thisOdds: "1 in 560", anyOdds: "1 in 44", pool: "any of the 20 clubs", kind: "club",
    when: "May 2016 to September 2021",
    big: "100", unit: "home games",
    stat: "in a row without conceding a penalty.",
    usual: "A typical club concedes a home penalty about every 9 games.",
    anyone: 2,
    verdict: "Odd", headline: "Luck rarely does this", note: "Unusual doesn't mean unfair, though: it may simply be how Chelsea defended their box in those years."
  },
  {
    who: "Jon Moss", thisIn: 1250, anyIn: 32, anyLit: 1, short: "Jon Moss", thisOdds: "1 in 1,250", anyOdds: "1 in 32", pool: "any referee", kind: "referee",
    when: "2014/15 to 2021/22, 216 games",
    big: "8.7 %", unit: "of goals",
    stat: "in his games came after the 90th minute, against about 6 % in other games.",
    usual: "That's 52 stoppage-time goals where about 33 would be normal.",
    anyone: 3,
    verdict: "Odd", headline: "Luck rarely does this", note: "More added time, or just more open games late on? The data can't say which."
  },
  {
    who: "Southampton", thisIn: 625, anyIn: 27, anyLit: 1, short: "Southampton", thisOdds: "1 in 625", anyOdds: "1 in 27", pool: "any of the 20 clubs", kind: "club",
    when: "10 seasons between 2014/15 and 2024/25",
    big: "102", unit: "points",
    stat: "thrown away from winning positions at half time, in the 105 games they led at the break.",
    usual: "From those same half-time leads, a typical side would drop about 68.",
    anyone: 4,
    verdict: "Odd", headline: "Luck rarely does this", note: "This one is about the team, not the referee."
  },
  {
    who: "Tottenham", thisIn: 76, anyIn: 10, anyLit: 9, short: "Spurs", thisOdds: "1 in 76", anyOdds: "9 in 10", pool: "any of the 20 clubs", kind: "club",
    when: "May 2023 to the end of 2025/26, still going",
    big: "58", unit: "away games",
    stat: "in a row without winning a penalty.",
    usual: "A typical club wins an away penalty about every 9 games.",
    anyone: 87,
    verdict: "Just luck", headline: "Rare for Spurs, but likely to happen to someone", note: "Rare for Spurs, but in nine replays out of ten, some club has a drought this long at some point."
  }
];
```

<div class="odd-intro">

# Improbable Premier League stats

<p class="lede">A collection of unlikely stats between 2014/15 and 2025/26, and whether luck can explain them. Some are genuinely hard to put down to chance. Others look unusual for one club, but with 20 clubs in the league, you'd expect someone to end up with one. Tap a card to see which is which.</p>

<p class="odd-how">How we know: a computer replayed all twelve seasons 5,000 times, with every club and referee keeping its normal habits, so only luck changed. Each card shows how often the replays matched the stat, first for that club or referee, then for any of them. Something can be rare for your club and still be normal for the league.</p>

</div>

```js
function dots(total, lit, size) {
  // One dot per chance: e.g. 1 in 560 = 560 dots with one lit
  const g = document.createElement("div");
  g.className = `odd-dots odd-dots-${size}`;
  for (let i = 0; i < total; i++) {
    const d = document.createElement("i");
    if (i < lit) d.className = "on";
    if (i >= lit) d.style.animationDelay = `${(350 + i * 700 / total).toFixed(1)}ms`;   // a wave across the grid, after the turn
    g.append(d);
  }
  return g;
}

function card(c, i) {
  const el = html`<article class="odd-card ${c.verdict === "Odd" ? "is-odd" : "is-luck"}" style="--n:${i}">
    <div class="odd-inner">
      <div class="odd-face odd-front">
        <div class="odd-eyebrow">${c.who}<span>${c.when}</span></div>
        <div class="odd-big"><b class="odd-count">${c.big}</b> <span>${c.unit}</span></div>
        <p class="odd-stat">${c.stat}</p>
        <p class="odd-usual">${c.usual}</p>
        <button class="odd-open"><span class="odd-open-t">How unlikely is this?</span><span class="odd-chip" aria-hidden="true"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg></span></button>
      </div>
      <div class="odd-face odd-back">
        <div class="odd-eyebrow">${c.who}</div>
        <div class="odd-result"><b>${c.headline}</b></div>
        <div class="odd-lead">How likely by luck alone?</div>
        <div class="odd-row">
          <div class="odd-lab">For ${c.short}</div><div class="odd-fig odd-odds">${c.thisOdds}</div>
          ${dots(c.thisIn, 1, "s")}
        </div>
        <div class="odd-row">
          <div class="odd-lab">For ${c.pool}</div><div class="odd-fig">${c.anyOdds}</div>
        </div>
        <p class="odd-note">${c.note}</p>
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
    setTimeout(() => { el.classList.add("flipped"); fit(); countUp(el.querySelector(".odd-odds"), 900, 350); }, 280);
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
