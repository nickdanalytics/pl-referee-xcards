// Data loader: UK and Ireland outlines (Natural Earth via world-atlas), from ../data/reference/geo/.
import {readFileSync} from "node:fs";
process.stdout.write(readFileSync("../data/reference/geo/uk_ireland.geojson"));
