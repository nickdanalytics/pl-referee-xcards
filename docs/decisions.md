# Decision log

A dated record of analysis choices, so anyone (including future me) can see what was decided and why, and that it was decided **before** seeing results where it matters.

| Date | Decision | Why |
|---|---|---|
| 2026-10-29 | Seasons 2014/15 to 2025/26. | Long enough window either side of VAR (2019/20). |
| 2026-10-29 | `Is_Top6` = fixed Big Six for all seasons. | Simple, stable, widely understood definition. |
| 2026-10-29 | Derby list fixed in `data/reference/derby_lookup.csv` before seeing card data. | Avoids choosing derbies that happen to show big effects. |
| 2026-10-29 | VAR periods labelled by match date (see README). | COVID restart means VAR and empty stadiums overlap; three periods separate them. |
| 2026-11-04 | Staged build order; Stage 1 = core bias analysis. | Finish each stage fully before starting the next. |
| 2026-12-16 | `other_london` derby tier = **every pairing of two London clubs** that played in the PL between 2014/15 and 2025/26 (Arsenal, Brentford, Chelsea, Crystal Palace, Fulham, QPR, Tottenham, West Ham), unless the pairing is already in the `local` tier. 23 pairings. | A rule instead of hand-picking, and it reduces the overlap between `Is_Derby` and `Is_Top6`. Some pairings never met in the PL in this window (e.g. Brentford v QPR); they simply never match. |
| 2026-12-16 | Referee names: 5 one-off spellings merged into the main spelling (O Oliver, l Mason, K Kavanagh, A Moss, S Scott); 3 same-surname pairs kept separate (Madley, Smith, Jones). See `data/reference/referee_name_map.csv`. | Evidence in `docs/referee_names_report.txt` (snapshot of `src/referee_names.py` output, 16/12/2026): each typo appears once, inside the main referee's career, with no same-day clash. Kept as an audit trail; rerun the script if the raw data is re-downloaded. |
| 2026-12-16 | First Alteryx workflow (`01_ingest_features.yxmd` + batch macro `read_season_csv.yxmc`) reads seasons with **Auto Configure by Name**. | Football-Data adds, drops and renames columns between seasons; matching by position would silently shift odds under the wrong headings. |
| 2026-12-16 | One fully blank trailing row in the raw files is dropped (filter on `HomeTeam`). 4,560 matches remain. | A blank "match" would count as a game with 0 cards and pull averages down. |
| 2026-12-16 | `Rule_ManagerCards` starts the same day as VAR (Aug 2019), so the two can never be separated; they are never put in the same model. | Perfect collinearity: any 2019/20 change is VAR and the manager-card rule together. Stated as a limitation. |
| 2026-12-16 | `Is_Blowout` (full-time margin > 3) is cross-checked with `HT_Margin`. | The full-time score is partly caused by cards (a red card can produce the big margin): reverse causality. |
| 2026-12-16 | `Total_Reds` = all reds; second yellows cannot be separated from straight reds in Football-Data. | Needs FBref (Stage 4). |
| 2026-12-16 | Market-average odds merged into `MktAvgH/D/A` (`BbAv*` up to 2018/19, `Avg*` from 2019/20). | One consistent column for every season. |
| 2026-12-16 | `matches_features*.csv` (full feature tables) are not committed. | They contain Football-Data's data; a slim derived table can be published later. |
| 2026-12-16 | Python and Alteryx outputs compared with `src/build_features.py --compare`. Only difference: one raw referee name `"J Gillett "` (trailing space, 2023/24), which Alteryx's CSV reader trims on input. Cleaned `Referee` agrees in both. | Independent rebuild as a check on the ETL; shows why `Trim` is applied before the name map. |
