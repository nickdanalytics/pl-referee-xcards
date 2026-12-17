# Tableau-ready files

Built by `python src/dashboard/build_tableau_files.py` from the aggregated tables in `results/bias/`. One file per dashboard chart, percentages already worked out (`7.8` = 7.8 % more cards than the xCards baseline expects).

| File | One row per | Used for |
|---|---|---|
| `headline_effects.csv` | headline finding | dot-and-whisker chart: away teams by VAR period, derbies, Big Six, blowouts (95 % interval) |
| `referees.csv` | referee with >= 30 matches | referee ranking with shrunk % vs expected, interval and BH verdict |
| `referee_club_pairs.csv` | referee-club pair with >= 8 matches | heatmap showing that no pair survives the Benjamini-Hochberg correction |

Home/away rows are written from the away side's point of view (away vs home = 1 / home IRR), so "away teams +7.8 %" is the same finding as "home teams -7.2 %" in `results/bias/`.
