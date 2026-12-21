// Data loader: copies ../results/bias/referee_team_pairs.csv (committed project output) into the dashboard at build time.
// One row per referee-club pairing with 8+ matches, 2015/16 to 2025/26.
import {readFileSync} from "node:fs";
process.stdout.write(readFileSync("../results/bias/referee_team_pairs.csv"));
