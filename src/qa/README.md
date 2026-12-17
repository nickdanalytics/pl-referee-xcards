# Post-ETL QA agent

`qa_agent.py` is the data quality gate between Alteryx and Tableau. It reads `data/processed/matches_xcards.csv` (the output of `alteryx/workflows/02_xcards.yxmd`) and runs 13 checks:

| # | Check | What it catches |
|---|---|---|
| 1 | Columns | a column dropped or renamed in Alteryx |
| 2 | Row counts | a season missing or not 380 matches |
| 3 | Unique matches | duplicated rows (e.g. from a join) |
| 4 | Teams | not 20 teams with 19 home + 19 away games |
| 5 | Missing values | blanks where there should be none |
| 6 | Dates & periods | dates outside their season; wrong VAR period |
| 7 | Value ranges | impossible counts, odds or xCards values; text in number columns |
| 8 | Derived columns | totals, margins and xCards that do not add up |
| 9 | Flags | 0/1 flags with other values or contradicting each other |
| 10 | Burn-in | xCards in 2014/15 (leakage) or missing later |
| 11 | Season drift | a season jumping far from the one before, unless explained |
| 12 | xCards calibration | the baseline drifting away from actual cards |
| 13 | Referee sample | how many referees reach N >= 30 matches |

Each check prints PASS, WARN (worth knowing) or FAIL (fix first). Any FAIL makes the script exit with code 1.

```bash
python src/qa/qa_agent.py          # print the report
python src/qa/qa_agent.py --save   # also save it to docs/qa_report.txt
```

Tests (`tests/test_qa_agent.py`) build a small made-up league that passes every check, then break one thing at a time to prove each check really fails.
