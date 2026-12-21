# Map reference data

- `referee_origins.csv`: where each of the 32 baseline referees **grew up** (`basis = grew_up`: a source says so, or they went to school or started playing or refereeing there as a teenager) or, where that isn't known, where they were **born** (`basis = born`). `unknown` and `abroad` rows are left off the map. Coordinates are the town centre, rounded. Researched 21 Dec 2026, mostly from Wikipedia; each row has its source.
- `stadiums.csv`: the ground of every club in the data, as of 2025/26 (Everton: Hill Dickinson Stadium from 2025/26).
- `uk_ireland.geojson`: UK and Ireland outlines from Natural Earth via the `world-atlas` npm package (public domain), coordinates rounded to 3 decimals.
- `england_wales_regions.geojson`: England's nine regions and Wales (NUTS 1, 2012), from [martinjc/UK-GeoJSON](https://github.com/martinjc/UK-GeoJSON) (`json/eurostat/ew/nuts1.json`), simplified to 4 % with mapshaper, rings wound clockwise for d3. Source: Office for National Statistics, Open Government Licence v3.0. Contains OS data © Crown copyright and database right.
