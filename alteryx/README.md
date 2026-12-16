# Alteryx workflows

Built and run in Alteryx Designer on the Windows lab PCs.

- `workflows/`: the main `.yxmd` workflows (numbered in run order, e.g. `01_ingest_union.yxmd`, `02_features_xcards.yxmd`).
- `macros/`: any reusable `.yxmc` macros.

Tips for keeping workflows Git-friendly:
- Use **relative paths** (e.g. `..\..\data\raw\`) in Input/Output Data tools so the workflow runs from any clone, not only `C:\Users\...`.
- Save workflows with a short comment in the commit message saying what changed, because `.yxmd` diffs (XML) are hard to read.
- Outputs go to `data/processed/`.
