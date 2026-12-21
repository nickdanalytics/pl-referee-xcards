// Data loader: copies ../results/var/season_period_summary.csv (committed project output) into the dashboard at build time.
import {readFileSync} from "node:fs";
process.stdout.write(readFileSync("../results/var/season_period_summary.csv"));
