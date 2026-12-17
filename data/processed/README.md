# Processed data (not committed)

This folder is empty on GitHub on purpose. The match-level tables live only on your own machine (Codespace or lab PC):

| File | Made by | Rows |
|---|---|---|
| `matches_features.csv` | `alteryx/workflows/01_ingest_features.yxmd` (twin: `src/build_features.py`) | 4,560 matches |
| `matches_xcards.csv` | `alteryx/workflows/02_xcards.yxmd` (twin: `src/build_xcards.py`) | 4,560 matches |

They are row-by-row copies of Football-Data.co.uk's data, so they are not redistributed here (see [`data/raw/README.md`](../raw/README.md)). Anyone can rebuild them: download the raw CSVs, then run the two workflows (or the Python twins), then `python src/qa/qa_agent.py`.

**Looking for the results?** The aggregated outputs that ARE committed are in [`results/`](../../results/): the model tables in `results/bias/` and the Tableau-ready files in `results/tableau/`.
