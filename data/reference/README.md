# Reference tables

Small, hand-made lookup tables that the Alteryx workflows and Python scripts join onto the match data. These are our own work, so they are committed to the repo.

| File | What it is | Join key |
|---|---|---|
| `derby_lookup.csv` | Fixtures counted as derbies or rivalries, with a `derby_type` (`local`, `other_london`, `regional`, `historic`). Used to build `Is_Derby`. | Unordered team pair: sort the two team names alphabetically, then match on `team_a` + `team_b`. |
| `referee_name_map.csv` | Maps every spelling of a referee's name in the raw files (e.g. `M Oliver`, `Michael Oliver`) to one clean name. Filled in during Stage 1 once the CSVs are downloaded. | `raw_name` |

## Rules for the derby list

- The list was **chosen from football knowledge before looking at any card data**, so it cannot be tuned to make results look interesting. Do not change it after seeing results; if it must change, record why in `docs/decisions.md`.
- Team names use **Football-Data.co.uk spellings** (`Man United`, `Nott'm Forest`, `Tottenham`). The schema check will flag any name that does not appear in the match data.
- Deliberately excluded: Southampton v Bournemouth and Arsenal v Man United.
- The `other_london` tier is set by a rule, not hand-picked: every pairing of two London clubs in the PL 2014/15 to 2025/26 that is not already `local` (see `docs/decisions.md`, 2026-12-16). It is analysed both with and without, as a sensitivity check.
- `Is_Top6` does not need a table: it is the fixed "Big Six" (Arsenal, Chelsea, Liverpool, Man City, Man United, Tottenham) for every season.
