---
title: Improbable Premier League stats
---

```js
// Improbable Premier League stats: the ten findings, roughly by how rare they are for any club or referee (Moss last: Nick finds it the least interesting).
// Sources: results/oddities/{extra_collapses, late_goals_referees, pens_droughts, pens_referee_club_pairs,
// pens_club_counts, bogey_referees, extra_comebacks, one_way_reds}.csv. 5,000 replays each.
// p = chance luck alone does it to this club/referee; any = chance it happens to at least one of them.
const cards = [
  {big: "100", key: "home games in a row without Chelsea conceding a penalty", when: "May 2016 to September 2021",
   usual: "A typical club concedes a home penalty about every 9 games.",
   who: "Chelsea", p: 0.0018, any: 0.0228, pool: "club"},
  {big: "58", key: "away games in a row without Spurs winning a penalty", when: "May 2023 to the end of 2025/26",
   usual: "A typical club wins an away penalty about every 9 games.",
   who: "Spurs", p: 0.0132, any: 0.8674, pool: "club"},
  {big: "102", key: "points thrown away from winning positions at half time by Southampton", when: "over their 10 seasons, 2014/15 to 2024/25",
   usual: "They led at the break 105 times. Given those scores and the betting odds, about 68 dropped points would be expected.",
   who: "Southampton", p: 0.0016, any: 0.0370, pool: "club"},
  {big: "19 of 23", key: "red cards shown by Stuart Attwell went to the away side", when: "200 games, 2014/15 to 2025/26",
   usual: "League-wide, it's a little over half.",
   who: "Stuart Attwell", p: 0.0042, any: 0.0770, pool: "referee"},
  {big: "35", key: "away penalties won by Leicester", when: "190 away games, 2014/15 to 2024/25",
   usual: "About 19 would be normal for those games.",
   who: "Leicester", p: 0.0012, any: 0.1180, pool: "club"},
  {big: "93", key: "points thrown away from winning positions at half time by Spurs", when: "2014/15 to 2025/26",
   usual: "They led at the break 174 times. Given those scores and the betting odds, about 62 dropped points would be expected. They also won 83 from losing positions, where about 58 would be expected.",
   who: "Spurs", p: 0.0058, any: 0.1456, pool: "club"},
  {big: "54", key: "points won from losing positions at half time by Wolves", when: "2018/19 to 2025/26",
   usual: "They trailed at the break 113 times. Given those scores and the betting odds, about 33 points would be expected.",
   who: "Wolves", p: 0.0064, any: 0.1710, pool: "club"},
  {big: "7", key: "penalties for Crystal Palace in 19 games refereed by Andy Madley", when: "2014/15 to 2025/26",
   usual: "About 1.6 would be normal for those games.",
   who: "Palace with Madley", p: 0.0008, any: 0.2895, pool: "club and referee pairing"},
  {big: "1.71", key: "points a game for Burnley when Martin Atkinson refereed", when: "21 games, 2014/15 to 2021/22",
   usual: "The betting odds suggested about 0.96. With other referees, Burnley took about 0.97 a game, right in line with the odds.",
   who: "Burnley with Atkinson", p: 0.0022, any: 0.5389, pool: "club and referee pairing"},
  {big: "8.7 %", key: "of goals in Jon Moss's games came after the 90th minute", when: "216 games, 2014/15 to 2021/22",
   usual: "About 6 % is normal: 52 late goals where 33 would be expected.",
   who: "Jon Moss", p: 0.0008, any: 0.0310, pool: "referee"}
];
// "1 in 625" (nearest 5 above 100); "9 in 10" for likely events
const oneIn = (p) => { const n = 1 / p; return n < 100 ? Math.round(n) : Math.round(n / 5) * 5; };
const oddsText = (p) => p >= 0.5 ? `${Math.round(p * 10)} in 10` : `1 in ${oneIn(p).toLocaleString("en-GB")}`;
```

<div class="odd-intro">

# Improbable Premier League stats

<p class="lede">A collection of unlikely stats between 2014/15 and 2025/26, and whether luck can explain them. Some are genuinely hard to put down to chance. Others look unusual for one club, but with 20 clubs in the league, you'd expect someone to end up with one. Tap a card to see which is which.</p>

<p class="odd-how">How we know: a computer replayed all twelve seasons 5,000 times, with every club and referee keeping its normal habits, so only luck changed. Each card shows how often the replays matched the stat, first for that club or referee, then for any of them. Something can be rare for your club and still be normal for the league.</p>

</div>

```js
function dots(total) {
  // One dot per chance (1 in 625 = 625 dots). All start lit, then go out until one is left.
  const g = document.createElement("div");
  g.className = "odd-dots";
  for (let i = 0; i < total; i++) g.append(document.createElement("i"));
  return g;
}
function lightsOut(g, ms = 3200, delay = 500) {
  const ds = [...g.children], keep = Math.floor(Math.random() * ds.length);
  ds.forEach((d) => d.className = "lit");
  const order = ds.filter((_, i) => i !== keep).sort(() => Math.random() - 0.5);
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) { order.forEach((d) => d.className = ""); ds[keep].className = "last"; return; }
  let done = 0;
  const start = performance.now() + delay;
  const step = (t) => {
    const k = Math.min(1, Math.max(0, (t - start) / ms));
    const target = Math.round(order.length * (1 - Math.pow(1 - k, 4)));   // fast at first, slowing to the last few
    while (done < target) order[done++].className = "";
    if (k < 1) requestAnimationFrame(step); else ds[keep].className = "last";
  };
  requestAnimationFrame(step);
}

// Split-flap scoreboard: each character sits on its own tile and its digits spin before settling
function board(text) {
  const b = document.createElement("div");
  b.className = "odd-board";
  b.setAttribute("aria-label", text);
  text.split(" ").forEach((word, w) => {
    if (w) b.append(Object.assign(document.createElement("span"), {className: "gap"}));
    if (!/\d/.test(word)) { b.append(Object.assign(document.createElement("span"), {className: "flap word", textContent: word})); return; }
    for (const ch of word) {
      const t = document.createElement("span");
      t.className = /\d/.test(ch) ? "flap" : "flap sep";
      t.textContent = t.dataset.ch = ch;
      b.append(t);
    }
  });
  return b;
}
function flip(b, delay = 300) {
  const tiles = [...b.querySelectorAll(".flap")].filter((t) => /\d/.test(t.dataset.ch ?? ""));
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  tiles.forEach((t, i) => {
    const stopAt = performance.now() + delay + 500 + i * 160;
    t.textContent = "0";
    const tick = () => {
      if (performance.now() >= stopAt) { t.textContent = t.dataset.ch; t.classList.remove("ticking"); void t.offsetWidth; t.classList.add("land"); return; }
      t.textContent = String(Math.floor(Math.random() * 10));
      t.classList.remove("ticking"); void t.offsetWidth; t.classList.add("ticking");
      setTimeout(tick, 70);
    };
    setTimeout(tick, delay);
  });
}

function card(c, i) {
  const n = oneIn(c.p), odds = `1 in ${n.toLocaleString("en-GB")}`;
  const el = html`<article class="odd-card" style="--n:${i}">
    <div class="odd-inner">
      <div class="odd-face odd-front">
        <h3 class="odd-key"><b class="odd-count${c.big.length > 5 ? " long" : ""}">${c.big}</b> ${c.key}</h3>
        <div class="odd-when">(${c.when})</div>
        <p class="odd-usual">${c.usual}</p>
        <button class="odd-open"><span class="odd-open-t">What are the odds?</span><span class="odd-chip" aria-hidden="true"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg></span></button>
      </div>
      <div class="odd-face odd-back">
        <div class="odd-lab">Odds of this happening to ${c.who} by chance</div>
        ${board(odds)}
        ${dots(n)}
        <p class="odd-any">Chance of at least one ${c.pool} having a ${/in a row/.test(c.key) ? "run" : "stat"} this rare, by luck alone: <b style="white-space:nowrap">${oddsText(c.any)}</b></p>
        <button class="odd-again">Flip back</button>
      </div>
    </div>
  </article>`;
  // Each card is as tall as the side showing, and grows or shrinks as it flips
  const inner = el.querySelector(".odd-inner"), front = el.querySelector(".odd-front"), back = el.querySelector(".odd-back");
  const fit = () => { inner.style.height = (el.classList.contains("flipped") ? back : front).offsetHeight + "px"; };
  new ResizeObserver(fit).observe(front);
  new ResizeObserver(fit).observe(back);
  // Button: the arrow chip floods the button, then the card turns over and the scoreboard spins
  el.querySelector(".odd-open").addEventListener("click", (e) => {
    e.currentTarget.classList.add("go");
    setTimeout(() => { el.classList.add("flipped"); fit(); flip(el.querySelector(".odd-board"), 350); lightsOut(el.querySelector(".odd-dots"), 3200, 600); }, 280);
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
