# Raw data (not committed)

Everything in this folder except this README is ignored by Git. The files belong to their sources, so we download them rather than redistribute them.

## Football-Data.co.uk (primary source)

Premier League match results, match statistics (fouls, cards), referee names and betting odds, one CSV per season.

- Website: https://www.football-data.co.uk/englandm.php
- Column guide: https://www.football-data.co.uk/notes.txt
- Seasons used: **2014/15 to 2025/26** (12 seasons)
- File URL pattern: `https://www.football-data.co.uk/mmz4281/<SEASON>/E0.csv`, where `<SEASON>` is the two-digit start and end year, e.g. `1415` for 2014/15 and `2526` for 2025/26. `E0` is the Premier League.

Save each file here as `E0_<SEASON>.csv`, for example `data/raw/E0_1415.csv`. The script does this for you:

```bash
python src/download_data.py   # downloads the 12 files (skips any already there)
python src/schema_check.py    # checks them before they go into Alteryx
```

> Football-Data.co.uk occasionally corrects past files. Record the download date in `docs/decisions.md` so results can be reproduced.

## FBref (Stage 4 only)

Used later for penalties and for splitting second yellows from straight reds. **Raw FBref files must never be committed**, even outside this folder; `.gitignore` blocks anything with `fbref` in its name.

## Understat (oddities hunt, part 2)

Penalties (scored or missed) and goal minutes, which Football-Data does not have. Downloaded with the `soccerdata` package from [Understat](https://understat.com); the raw files stay in this folder and are **not committed**.

```bash
pip install soccerdata
python src/download_understat.py    # saves understat_matches.csv and understat_events.csv
```
