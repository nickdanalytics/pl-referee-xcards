import {readFileSync} from "node:fs";

// Sidebar icons and highlight (sidebar-enhance.js); the landing page has its own icon menu instead (menu.js).
const sidebarScript = readFileSync(new URL("./sidebar-enhance.js", import.meta.url), "utf8");
const menuScript = readFileSync(new URL("./menu.js", import.meta.url), "utf8");

// Observable Framework settings for the second dashboard (Stage 4).
// Built by .github/workflows/deploy-dashboard.yml and served on GitHub Pages.
export default {
  title: "Premier League refereeing, measured",
  pages: [
    {name: "Are referees consistent?", path: "/referees"},
    {name: "How your club is refereed", path: "/clubs"},
    {name: "Referee map: home towns", path: "/map"},
    {name: "VAR and stoppage time", path: "/var"},
    {name: "Improbable Premier League stats", path: "/improbable"}
  ],
  root: "src",
  theme: "air",          // light only: the colours were checked against a white background
  sidebar: true,
  toc: false,
  search: false,
  pager: true,
  footer: 'Data: <a href="https://www.football-data.co.uk/">Football-Data.co.uk</a>, ESPN match feed, Opta (The Analyst), Key Match Incidents panel (via ESPN and GiveMeSport), <a href="https://resources.premierleague.pulselive.com/premierleague/document/2026/11/23/d249ac5f-d557-4a8c-9576-06253b69475b/2025-26-Premier-League-Annual-Report.pdf">Premier League Annual Report 2025/26</a>. Code: <a href="https://github.com/nickdanalytics/pl-referee-xcards">github.com/nickdanalytics/pl-referee-xcards</a>.',
  head: '<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@700;800&family=Archivo:wdth,wght@62..125,500..900&family=Inter:wght@400;600;800&display=swap" rel="stylesheet">' + `<script>/* phones: every page opens with the sidebar closed */ if (innerWidth < 700) sessionStorage.removeItem("observablehq-sidebar"); /* phones on their side: draw edge to edge, round the notch */ {const v=document.querySelector('meta[name="viewport"]'); if (v && !/viewport-fit/.test(v.content)) v.content += ", viewport-fit=cover";}</script><script type="module">${sidebarScript}</script><script type="module">${menuScript}</script>`,
  style: "style.css"
};
