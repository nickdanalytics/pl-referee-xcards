# KNIME workflows

`var_monthly_summary.knwf` is the KNIME twin of the monthly table in `results/var/monthly_series.csv` (Stage 2, VAR analysis). It was built on a Mac in KNIME Analytics Platform 5, because Alteryx Designer only runs on Windows.

| Node | What it does |
|---|---|
| CSV Reader | Reads `data/processed/matches_xcards.csv` (4,560 matches, 222 columns) |
| String Manipulation | `Year_Month = substr($MatchDate$, 0, 7)` |
| Math Formula x3 | `Home_Cards = $HY$ + $HR$`, `Away_Cards = $AY$ + $AR$`, `Home_Goal_Margin = $FTHG$ - $FTAG$` |
| GroupBy | Group by `Year_Month`: count of `Match_ID`; mean of `Total_Yellows`, `Total_Reds`, `Total_Fouls`, `Home_Cards`, `Away_Cards`, `Home_Goal_Margin` |

Equivalent pandas (in `src/analysis/var_its.py`, `monthly_series()`):

```python
df["Year_Month"] = df["MatchDate"].str[:7]
df["Home_Cards"] = df["HY"] + df["HR"]
df["Away_Cards"] = df["AY"] + df["AR"]
df["Home_Goal_Margin"] = df["FTHG"] - df["FTAG"]
monthly = df.groupby("Year_Month").agg(
    Matches=("Match_ID", "count"),
    **{c: (c, "mean") for c in ["Total_Yellows", "Total_Reds", "Total_Fouls",
                                "Home_Cards", "Away_Cards", "Home_Goal_Margin"]})
```

**Check (21 Dec 2026):** KNIME gives 119 months, the same as Python, and the first 8 months agree with `monthly_series.csv` to 3 decimal places.

The workflow is exported with its data reset, so it contains no Football-Data rows. To run it, point the CSV Reader at your own copy of `matches_xcards.csv`.
