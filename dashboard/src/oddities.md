---
title: Odd, or just luck?
---

```js
// DRAFT preview (24 Dec 2026): four sample cards for Nick to react to. Not in the menu yet.
// Figures: results/oddities/pens_droughts.csv, late_goals_referees.csv, extra_collapses.csv (5,000 simulated
// league histories each). "this" = chance luck alone does it to this club or referee;
// "anyone" = chance luck does it to at least one of them (the look-elsewhere check).
const cards = [
  {
    who: "Chelsea", kind: "club",
    when: "May 2016 to September 2021",
    big: "100", unit: "home games",
    stat: "in a row without conceding a penalty.",
    usual: "A typical club concedes a home penalty about every 9 games.",
    thisN: 8, thisWhat: "gave Chelsea a home run this long", anyN: 113, anyWhat: "did something this unusual to at least one club", anyone: 2,
    verdict: "Odd", note: "Hard to put down to luck, even for the whole league. Odd doesn't mean unfair, though: it may simply be how Chelsea defended their box in those years."
  },
  {
    who: "Jon Moss", kind: "referee",
    when: "2014/15 to 2021/22, 216 games",
    big: "8.7 %", unit: "of goals",
    stat: "in his games came after the 90th minute, against about 6 % in other games.",
    usual: "That's 52 stoppage-time goals where about 33 would be normal.",
    thisN: 3, thisWhat: "gave Jon Moss this many late goals", anyN: 154, anyWhat: "did something this unusual to at least one referee", anyone: 3,
    verdict: "Odd", note: "Hard to put down to luck. More added time, or just more open games late on? The data can't say which."
  },
  {
    who: "Southampton", kind: "club",
    when: "10 seasons between 2014/15 and 2024/25",
    big: "102", unit: "points",
    stat: "thrown away from winning positions at half time, in the 105 games they led at the break.",
    usual: "From those same half-time leads, a typical side would drop about 68.",
    thisN: 7, thisWhat: "made Southampton throw away this many points", anyN: 184, anyWhat: "did something this unusual to at least one club", anyone: 4,
    verdict: "Odd", note: "Hard to put down to luck. This one is about the team, not the referee."
  },
  {
    who: "Tottenham", kind: "club",
    when: "May 2023 to the end of 2025/26, still going",
    big: "58", unit: "away games",
    stat: "in a row without winning a penalty.",
    usual: "A typical club wins an away penalty about every 9 games.",
    thisN: 65, thisWhat: "gave Spurs an away drought this long", anyN: 4337, anyWhat: "did something this unusual to at least one club", anyone: 87,
    verdict: "Just luck", note: "Unlucky for Spurs, but in most replays some club suffers a drought like this. Someone was always going to have it."
  }
];
```

<div class="odd-intro">

# Odd, or just luck?

<p class="lede">Every fanbase has a stat that feels like proof. Here are a few of the strangest in twelve seasons of data. Make your call on each one, then flip it.</p>

<p class="odd-how">How we tell: a computer replayed all twelve seasons 5,000 times. Every club and referee kept its normal habits, so the only thing changing was luck. Each card shows how often the replays came up with the same thing.</p>

</div>

```js
function dots(pct) {
  // 100 dots, one per simulated league history; filled = luck produced it for someone
  const s = document.createElement("div");
  s.className = "odd-dots";
  for (let i = 0; i < 100; i++) {
    const d = document.createElement("i");
    if (i < pct) d.className = "on";
    d.style.setProperty("--i", i);
    s.append(d);
  }
  return s;
}

function card(c, i) {
  const el = html`<article class="odd-card ${c.verdict === "Odd" ? "is-odd" : "is-luck"}" style="--n:${i}">
    <div class="odd-inner">
      <div class="odd-face odd-front">
        <div class="odd-eyebrow">${c.who}<span>${c.when}</span></div>
        <div class="odd-big">${c.big} <span>${c.unit}</span></div>
        <p class="odd-stat">${c.stat}</p>
        <p class="odd-usual">${c.usual}</p>
        <div class="odd-ask">
          <button data-pick="Odd">Odd</button>
          <button data-pick="Just luck">Just luck</button>
        </div>
      </div>
      <div class="odd-face odd-back">
        <div class="odd-eyebrow">${c.who}</div>
        <div class="odd-result"><span class="odd-tick"></span><b>${c.verdict}</b></div>
        <div class="odd-lead">Out of 5,000 replays, luck alone…</div>
        <div class="odd-figs">
          <div><div class="odd-fig">${c.thisN.toLocaleString("en-GB")}</div><div class="odd-lab">${c.thisWhat}</div></div>
          <div><div class="odd-fig">${c.anyN.toLocaleString("en-GB")}</div><div class="odd-lab">${c.anyWhat}</div></div>
        </div>
        ${dots(c.anyone)}
        <div class="odd-dots-lab">That second number is ${c.anyone} in every 100, lit up here.</div>
        <p class="odd-note">${c.note}</p>
        <button class="odd-again">Flip back</button>
      </div>
    </div>
  </article>`;
  el.querySelectorAll("[data-pick]").forEach((b) => b.addEventListener("click", () => {
    const right = b.dataset.pick === c.verdict;
    el.querySelector(".odd-tick").textContent = right ? "You called it:" : "Not quite:";
    el.classList.toggle("got-it", right);
    el.classList.add("flipped");
  }));
  el.querySelector(".odd-again").addEventListener("click", () => el.classList.remove("flipped"));
  return el;
}

display(html`<div class="odd-grid">${cards.map(card)}</div>`);
```

<p class="small odd-foot">Why two numbers? The first is luck doing it to that particular club or referee. The second counts replays where any club or referee ended up with something this unusual, which matters because with 20 clubs and dozens of referees, something odd is bound to happen to someone. We checked 2,331 stats in total. About 23 of those would look rarer than 1 in 100 by luck alone, and 31 did. None of this points to bias: it shows what's genuinely strange, and what only feels it.</p>
