# Python code

Runs in GitHub Codespaces (see `.devcontainer/`).

- `schema_check.py` (Stage 1, next step): checks the raw CSVs have the expected columns and types before Alteryx touches them.
- `qa/`: the post-ETL QA agent (about 10 checks: nulls, ranges, duplicates, drift, xCards calibration) that runs before anything is loaded into Tableau.

Tests for this code live in `tests/` and run with `pytest`.
