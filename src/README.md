# Python code

Runs in GitHub Codespaces (see `.devcontainer/`).

- `download_data.py`: downloads the 12 Football-Data season CSVs into `data/raw/`.
- `schema_check.py`: checks the raw CSVs have the expected columns and types before Alteryx touches them.
- `qa/`: the post-ETL QA agent (about 10 checks: nulls, ranges, duplicates, drift, xCards calibration) that runs before anything is loaded into Tableau.

Tests for this code live in `tests/` and run with `pytest`.
