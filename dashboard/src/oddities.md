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
    who: "Chelsea", short: "Chelsea", thisOdds: "1 in 560", anyOdds: "1 in 44", pool: "any of the 20 clubs", kind: "club",
    when: "May 2016 to September 2021",
    big: "100", unit: "home games",
    stat: "in a row without conceding a penalty.",
    usual: "A typical club concedes a home penalty about every 9 games.",
    anyone: 2,
    verdict: "Odd", note: "Hard to put down to luck, even for the whole league. Odd doesn't mean unfair, though: it may simply be how Chelsea defended their box in those years."
  },
  {
    who: "Jon Moss", short: "Jon Moss", thisOdds: "1 in 1,250", anyOdds: "1 in 32", pool: "any referee", kind: "referee",
    when: "2014/15 to 2021/22, 216 games",
    big: "8.7 %", unit: "of goals",
    stat: "in his games came after the 90th minute, against about 6 % in other games.",
    usual: "That's 52 stoppage-time goals where about 33 would be normal.",
    anyone: 3,
    verdict: "Odd", note: "Hard to put down to luck. More added time, or just more open games late on? The data can't say which."
  },
  {
    who: "Southampton", short: "Southampton", thisOdds: "1 in 625", anyOdds: "1 in 27", pool: "any of the 20 clubs", kind: "club",
    when: "10 seasons between 2014/15 and 2024/25",
    big: "102", unit: "points",
    stat: "thrown away from winning positions at half time, in the 105 games they led at the break.",
    usual: "From those same half-time leads, a typical side would drop about 68.",
    anyone: 4,
    verdict: "Odd", note: "Hard to put down to luck. This one is about the team, not the referee."
  },
  {
    who: "Tottenham", short: "Spurs", thisOdds: "1 in 76", anyOdds: "9 in 10", pool: "any of the 20 clubs", kind: "club",
    when: "May 2023 to the end of 2025/26, still going",
    big: "58", unit: "away games",
    stat: "in a row without winning a penalty.",
    usual: "A typical club wins an away penalty about every 9 games.",
    anyone: 87,
    verdict: "Just luck", note: "Unlucky for Spurs, but in most replays some club suffers a drought like this. Someone was always going to have it."
  }
];
```

<div class="odd-intro">

# Odd, or just luck?

<p class="lede">Every fanbase has a stat that feels like proof. Here are a few of the strangest from twelve seasons. For each one, you decide: is it too extreme to be chance, or the kind of thing luck throws up anyway?</p>

<p class="odd-how">How we know: a computer replayed all twelve seasons 5,000 times, with every club and referee keeping its normal habits, so only luck changed. Flip a card to see how often the replays matched the stat, first for that club or referee, then for any of them. Something can be rare for your club and still be normal for the league.</p>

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
        <div class="odd-q">Too extreme to be chance?</div>
        <div class="odd-ask">
          <button data-pick="Odd">Odd</button>
          <button data-pick="Just luck">Just luck</button>
        </div>
      </div>
      <div class="odd-face odd-back">
        <div class="odd-eyebrow">${c.who}</div>
        <div class="odd-result"><span class="odd-tick"></span><b>${c.verdict}</b></div>
        <div class="odd-lead">How likely by luck alone?</div>
        <div class="odd-figs">
          <div><div class="odd-lab">For ${c.short}</div><div class="odd-fig">${c.thisOdds}</div></div>
          <div><div class="odd-lab">For ${c.pool}</div><div class="odd-fig">${c.anyOdds}</div></div>
        </div>
        ${dots(c.anyone)}
        <div class="odd-dots-lab">For ${c.pool}: ${c.anyone} in every 100 replays</div>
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
