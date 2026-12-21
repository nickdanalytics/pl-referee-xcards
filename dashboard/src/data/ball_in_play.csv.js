// Data loader: copies ../data/reference/opta_ball_in_play.csv (committed project output) into the dashboard at build time.
import {readFileSync} from "node:fs";
process.stdout.write(readFileSync("../data/reference/opta_ball_in_play.csv"));
