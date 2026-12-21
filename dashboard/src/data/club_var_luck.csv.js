// Data loader: copies ../results/kmi/club_var_luck.csv (committed project output) into the dashboard at build time.
import {readFileSync} from "node:fs";
process.stdout.write(readFileSync("../results/kmi/club_var_luck.csv"));
