// Landing page menu: an orange icon button, top right, that opens a small list of pages.
// Injected into every page's <head> by observablehq.config.js (the sidebar is switched off).
// On the landing page it fades in once you scroll past the intro (on phones, as you reach the last finding); elsewhere it fades in as the page opens.
(() => {
  const PAGES = [["Home", "./"], ["Are referees consistent?", "./referees"], ["How your club is refereed", "./clubs"], ["Referee map: home towns", "./map"], ["VAR and stoppage time", "./var"], ["Improbable Premier League stats", "./improbable"]];
  function build() {
    if (document.querySelector(".lp-menu")) return;
    const here = location.pathname.replace(/\/$/, "/index").split("/").pop().replace(/\.html$/, "") || "index";
    if (here !== "index") return;   // other pages keep the sidebar
    const nav = document.createElement("nav");
    nav.className = "lp-menu";
    nav.innerHTML = `<button class="lp-menu-btn" aria-expanded="false" aria-label="Menu"><span class="lp-ico"></span></button>
      <div class="lp-panel" role="menu">${PAGES.map(([t, h]) => {
        const key = h === "./" ? "index" : h.slice(2);
        return `<a href="${h}" role="menuitem"${key === here ? ' aria-current="page"' : ""}>${t}<span>→</span></a>`;
      }).join("")}</div>`;
    document.body.append(nav);
    const btn = nav.querySelector("button");
    const toggle = (open) => { nav.classList.toggle("open", open); btn.setAttribute("aria-expanded", String(open)); };
    btn.addEventListener("click", (e) => { e.stopPropagation(); toggle(!nav.classList.contains("open")); });
    document.addEventListener("click", (e) => { if (!nav.contains(e.target)) toggle(false); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") toggle(false); });
    // when to show it
    const show = (on) => { nav.classList.toggle("shown", on); if (!on) toggle(false); };
    const watchHero = () => {
      const hero = document.querySelector(".hero");
      if (!hero) return false;
      // Phones (findings stacked under the title): show it as the last finding scrolls up into the top half of the screen
      const last = hero.querySelector(".findings li:last-child");
      if (last && matchMedia("(max-width: 860px)").matches) {
        const check = () => show(last.getBoundingClientRect().top < innerHeight * 0.45);
        addEventListener("scroll", check, {passive: true}); check();
        return true;
      }
      new IntersectionObserver(([e]) => show(!e.isIntersecting && e.boundingClientRect.top < 0)).observe(hero);
      return true;
    };
    if (here === "index") {
      if (!watchHero()) { const mo = new MutationObserver(() => { if (watchHero()) mo.disconnect(); }); mo.observe(document.body, {childList: true, subtree: true}); }
    } else requestAnimationFrame(() => requestAnimationFrame(() => show(true)));
    // phones: one nudge when the reader reaches the end of a page
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
      let done = false;
      addEventListener("scroll", () => {
        if (done || innerWidth >= 700 || !nav.classList.contains("shown")) return;
        if (scrollY > 200 && scrollY >= document.documentElement.scrollHeight - innerHeight - 120) {
          done = true; btn.classList.add("sb-nudge"); setTimeout(() => btn.classList.remove("sb-nudge"), 3000);
        }
      }, {passive: true});
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", build); else build();
})();
