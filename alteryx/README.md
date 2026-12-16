# Alteryx workflows

Built and run in Alteryx Designer on the Windows lab PCs.

- `workflows/`: the main `.yxmd` workflows, numbered in run order:
  1. `01_ingest_features.yxmd`: reads the 12 season CSVs, cleans referee names, adds flags and match features -> `data/processed/matches_features.csv`.
  2. `02_xcards.yxmd`: leakage-safe Expected Cards baseline (each team's previous 20 matches only, shrunk towards last season's league average) -> `data/processed/matches_xcards.csv`. Method and reasons in `docs/decisions.md`.
- `macros/`: any reusable `.yxmc` macros.

Tips for keeping workflows Git-friendly:
- Use **relative paths** (e.g. `..\..\data\raw\`) in Input/Output Data tools so the workflow runs from any clone, not only `C:\Users\...`.
- Save workflows with a short comment in the commit message saying what changed, because `.yxmd` diffs (XML) are hard to read.
- Outputs go to `data/processed/`.
