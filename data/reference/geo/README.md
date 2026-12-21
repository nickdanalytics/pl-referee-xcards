# Map reference data

- `referee_origins.csv`: where each of the 32 baseline referees **grew up** (`basis = grew_up`: a source says so, or they went to school or started playing or refereeing there as a teenager) or, where that isn't known, where they were **born** (`basis = born`). `unknown` and `abroad` rows are left off the map. Coordinates are the town centre, rounded. Researched 21 Dec 2026, mostly from Wikipedia; each row has its source.
- `stadiums.csv`: each club's current ground (Everton: Hill Dickinson Stadium from 2025/26).
- `uk_ireland.geojson`: UK and Ireland outlines from Natural Earth via the `world-atlas` npm package (public domain), coordinates rounded to 3 decimals.
