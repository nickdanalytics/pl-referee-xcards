# Second dashboard (Stage 4): Observable Framework

A two-page web dashboard built with [Observable Framework](https://observablehq.com/framework/) and [Observable Plot](https://observablehq.com/plot/), published free on GitHub Pages by `.github/workflows/deploy-dashboard.yml`. The Tableau dashboard from Stage 1 stays as it is.

- `src/index.md`: VAR and stoppage time (Stage 4A results)
- `src/referees.md`: home/away card gap, referee strictness, "VAR luck" by club (Stages 1, 2 and 4B)
- `src/data/*.csv.js`: data loaders that copy the committed results in `../results/` and `../data/reference/` at build time, so the dashboard always matches the analysis
- Colours: the project palette, with teal one step deeper (`#0D9488`) for marks on white so it passes contrast and colour-blind checks next to coral (`#FF5A36`)

Preview locally (in a Codespace):

```bash
cd dashboard
npm install
npm run dev
```
