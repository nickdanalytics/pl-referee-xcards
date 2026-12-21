// Data loader: copies ../data/reference/geo/stadiums.csv (hand-researched reference data) into the dashboard at build time.
import {readFileSync} from "node:fs";
process.stdout.write(readFileSync("../data/reference/geo/stadiums.csv"));
