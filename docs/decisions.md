# Decision log

A dated record of analysis choices, so anyone (including future me) can see what was decided and why, and that it was decided **before** seeing results where it matters.

| Date | Decision | Why |
|---|---|---|
| 2026-10-29 | Seasons 2014/15 to 2025/26. | Long enough window either side of VAR (2019/20). |
| 2026-10-29 | `Is_Top6` = fixed Big Six for all seasons. | Simple, stable, widely understood definition. |
| 2026-10-29 | Derby list fixed in `data/reference/derby_lookup.csv` before seeing card data. | Avoids choosing derbies that happen to show big effects. |
| 2026-10-29 | VAR periods labelled by match date (see README). | COVID restart means VAR and empty stadiums overlap; three periods separate them. |
| 2026-11-04 | Staged build order; Stage 1 = core bias analysis. | Finish each stage fully before starting the next. |
