// Adds icons, a sliding highlight and collapsed-rail tooltips to Observable's sidebar.
// Injected into every page's <head> by observablehq.config.js. If Observable ever changes
// its sidebar markup, this quietly does nothing and the plain sidebar remains.
const ICONS = {
  referees: '<path d="M15.2 11.8A6 6 0 1 1 9 8h11.5a1 1 0 0 1 1 1v1.4a1 1 0 0 1-1 1Z"/><path d="M12.4 8V5.8h3V8"/><circle cx="9" cy="14" r="1.6"/>',
  clubs: '<path d="M12 3 4.5 6v5.5c0 4.6 3.2 8 7.5 9.5 4.3-1.5 7.5-4.9 7.5-9.5V6Z"/><path d="m9 12 2 2 4-4"/>',
  map: '<path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11Z"/><circle cx="12" cy="10" r="2.4"/>',
  var: '<rect x="2.5" y="4" width="19" height="13" rx="2.5"/><path d="M8.5 20.5h7M12 17v3.5"/><text x="12" y="13.2" text-anchor="middle" font-size="6.4" font-weight="800" font-family="Inter, sans-serif" fill="currentColor" stroke="none" letter-spacing="0.3">VAR</text>',
  improbable: '<rect x="4" y="4" width="16" height="16" rx="3.5"/><circle cx="9" cy="9" r="1.2" fill="currentColor"/><circle cx="15" cy="15" r="1.2" fill="currentColor"/><circle cx="15" cy="9" r="1.2" fill="currentColor"/><circle cx="9" cy="15" r="1.2" fill="currentColor"/><circle cx="12" cy="12" r="1.2" fill="currentColor"/>',
  home: '<path d="M4 11.5 12 5l8 6.5"/><path d="M6.5 10v9h11v-9"/>'
};
function icon(name) {
  return `<svg class="sb-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name]}</svg>`;
}
function enhance() {
  const sb = document.getElementById("observablehq-sidebar");
  if (!sb || sb.dataset.enhanced) return;
  const lists = sb.querySelectorAll(":scope > ol");
  if (lists.length < 2) return;
  sb.dataset.enhanced = "1";
  const home = lists[0].querySelector("a");
  if (home) home.innerHTML = `<span class="sb-brand-mark">${icon("home")}</span><span class="sb-label">${home.textContent}</span>`;
  const list = lists[1];
  list.classList.add("sb-list");
  for (const a of list.querySelectorAll("li > a")) {
    const key = (a.getAttribute("href") || "").replace(/^\.?\/?/, "").replace(/\.html$/, "").split(/[?#]/)[0];
    const label = a.textContent;
    a.innerHTML = `${ICONS[key] ? icon(key) : ""}<span class="sb-label">${label}</span>`;
    a.dataset.tip = label;
  }
  const pill = document.createElement("div");
  pill.className = "sb-pill";
  list.prepend(pill);
  const items = [...list.querySelectorAll("li")];
  const activeLi = list.querySelector(".observablehq-link-active");
  const moveTo = (li, instant) => {
    if (!li) { pill.style.opacity = "0"; return; }
    if (instant) pill.style.transition = "none";
    pill.style.opacity = "1";
    pill.style.transform = `translateY(${li.offsetTop}px)`;
    pill.style.height = `${li.offsetHeight}px`;
    pill.classList.toggle("is-hover", li !== activeLi);
    if (instant) requestAnimationFrame(() => (pill.style.transition = ""));
  };
  items.forEach((li) => li.addEventListener("mouseenter", () => moveTo(li)));
  list.addEventListener("mouseleave", () => moveTo(activeLi));
  moveTo(activeLi, true);
  addEventListener("resize", () => moveTo(activeLi, true));
  document.getElementById("observablehq-sidebar-toggle")?.addEventListener("change", () => setTimeout(() => moveTo(activeLi, true), 520));
}
if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", enhance);
else enhance();

// Phones: when the reader reaches the bottom of a page, nudge the Menu button once
(() => {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  let nudged = false;
  const check = () => {
    if (nudged || innerWidth >= 700) return;
    const toggle = document.getElementById("observablehq-sidebar-toggle");
    if (!toggle || toggle.checked) return;
    const end = document.documentElement.scrollHeight - innerHeight - 120;
    if (scrollY > 200 && scrollY >= end) {
      nudged = true;
      toggle.classList.add("sb-nudge");
      setTimeout(() => toggle.classList.remove("sb-nudge"), 2000);
      removeEventListener("scroll", check);
    }
  };
  addEventListener("scroll", check, {passive: true});
})();
