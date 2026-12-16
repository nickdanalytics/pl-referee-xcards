# Python code

Runs in GitHub Codespaces (see `.devcontainer/`).

- `download_data.py`: downloads the 12 Football-Data season CSVs into `data/raw/`.
- `referee_names.py`: profiles every referee name spelling (matches, dates, seasons) to decide which spellings are the same person; feeds `data/reference/referee_name_map.csv`.
- `schema_check.py`: checks the raw CSVs have the expected columns and types before Alteryx touches them.
- `build_features.py`: Python twin of the Alteryx workflow `01_ingest_features.yxmd`; `--compare` checks that both pipelines produce identical values.
- `build_xcards.py`: Python twin of `02_xcards.yxmd` (leakage-safe xCards); `--compare` checks both agree, and it prints mean cards, xCards and Delta per season as a sanity read-out.
- `qa/`: the post-ETL QA agent (about 10 checks: nulls, ranges, duplicates, drift, xCards calibration) that runs before anything is loaded into Tableau.

Tests for this code live in `tests/` and run with `pytest`.
