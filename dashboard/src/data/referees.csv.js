// Data loader: copies ../results/bias/referee_effects.csv (committed project output) into the dashboard at build time.
import {readFileSync} from "node:fs";
process.stdout.write(readFileSync("../results/bias/referee_effects.csv"));
