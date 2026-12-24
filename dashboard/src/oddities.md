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
    thisOne: "about 1 in 550", anyone: 2, pool: "of the 20 clubs",
    verdict: "Odd", note: "Even allowing for 20 clubs over 12 seasons, a run this long turns up only 2 times in 100. Odd doesn't mean unfair: it may be how Chelsea defended their box in those years."
  },
  {
    who: "Jon Moss", kind: "referee",
    when: "2014/15 to 2021/22, 216 games",
    big: "8.7 %", unit: "of goals",
    stat: "in his games came after the 90th minute, against about 6 % in other games.",
    usual: "That's 52 stoppage-time goals where about 33 would be normal.",
    thisOne: "under 1 in 1,000", anyone: 3, pool: "of the referees",
    verdict: "Odd", note: "Luck gives some referee a stoppage-time record like this only 3 times in 100. More added time, or just open games? The data can't say which."
  },
  {
    who: "Southampton", kind: "club",
    when: "10 seasons between 2014/15 and 2024/25",
    big: "102", unit: "points",
    stat: "thrown away from winning positions at half time, in the 105 games they led at the break.",
    usual: "From those same half-time leads, a typical side would drop about 68.",
    thisOne: "about 1 in 600", anyone: 4, pool: "of the 20 clubs",
    verdict: "Odd", note: "Luck lets some club throw away this much only 4 times in 100. This one is about the team, not the referee."
  },
  {
    who: "Tottenham", kind: "club",
    when: "May 2023 to the end of 2025/26, still going",
    big: "58", unit: "away games",
    stat: "in a row without winning a penalty.",
    usual: "A typical club wins an away penalty about every 9 games.",
    thisOne: "about 1 in 75", anyone: 87, pool: "of the 20 clubs",
    verdict: "Just luck", note: "Rare for Spurs, but with 20 clubs, luck hands one of them an away drought this long 87 times in 100. Someone was always going to have it."
  }
];
```

<div class="odd-intro">

# Odd, or just luck?

<p class="lede">Every fanbase has a stat that feels like proof. Here are a few of the strangest in twelve seasons of data. Make your call on each one, then flip it to see how often luck alone would produce it.</p>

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
        <div class="odd-figs">
          <div><div class="odd-fig">${c.thisOne}</div><div class="odd-lab">Chance luck does this to ${c.who}</div></div>
          <div><div class="odd-fig">${c.anyone} in 100</div><div class="odd-lab">Chance luck does it to at least one ${c.pool}</div></div>
        </div>
        ${dots(c.anyone)}
        <div class="odd-dots-lab">Out of every 100 replays of the twelve seasons, the lit dots are the ones where luck alone gave someone a stat at least this rare.</div>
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

<p class="small odd-foot">How "luck" is measured: we replayed the twelve seasons 5,000 times, giving every club and referee its own normal rates, and counted how often the stat came up. The first figure is for that club or referee. The second asks how often it happens to someone, which matters because we checked 2,331 stats in total. About 23 of those would look rarer than 1 in 100 by luck alone, and 31 did. None of this points to bias: it shows what's genuinely strange, and what only feels it.</p>
