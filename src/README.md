# Python code

Runs in GitHub Codespaces (see `.devcontainer/`).

- `download_data.py`: downloads the 12 Football-Data season CSVs into `data/raw/`.
- `referee_names.py`: profiles every referee name spelling (matches, dates, seasons) to decide which spellings are the same person; feeds `data/reference/referee_name_map.csv`.
- `schema_check.py`: checks the raw CSVs have the expected columns and types before Alteryx touches them.
- `build_features.py`: Python twin of the Alteryx workflow `01_ingest_features.yxmd`; `--compare` checks that both pipelines produce identical values.
- `build_xcards.py`: Python twin of `02_xcards.yxmd` (leakage-safe xCards); `--compare` checks both agree, and it prints mean cards, xCards and Delta per season as a sanity read-out.
- `qa/qa_agent.py`: the post-ETL QA agent. 13 checks (columns, row counts, duplicates, teams, blanks, dates, ranges, derived columns, flags, burn-in, season drift, xCards calibration, referee sample size) on `data/processed/matches_xcards.csv`. Exits with code 1 on any FAIL, so nothing goes to Tableau until it passes. Run: `python src/qa/qa_agent.py`.

- `analysis/bias_analysis.py`: Stage 1 bias analysis. Count models against xCards (home/away, derbies, Big Six, blowouts), referee effects with shrinkage, referee-vs-club pairs, Benjamini-Hochberg correction and a referee-shuffle placebo. Run: `python src/analysis/bias_analysis.py --save` (tables to `results/bias/`, report to `docs/bias_report.txt`).
- `analysis/var_its.py`: Stage 2 VAR interrupted time series. Run: `python src/analysis/var_its.py --save`.
- `analysis/match_context.py`: pre-kick-off match context from earlier dates only (rest days, last-5 card form, league table and stakes).
- `analysis/rf_cards.py`: Stage 3 machine learning. Predicts each match's cards before kick-off; xCards vs Poisson vs Random Forest vs gradient boosting on a four-season walk-forward test, with card-fest and red-card probabilities, grouped importance, tipping points, SHAP match explanations and a home vs away side model. Run: `python src/analysis/rf_cards.py --save` (tables to `results/rf/`, report to `docs/rf_report.txt`; about 5 minutes).

Tests for this code live in `tests/` and run with `pytest`.
