// Data loader: England's nine regions and Wales (NUTS 1, ONS via martinjc/UK-GeoJSON), from ../data/reference/geo/.
import {readFileSync} from "node:fs";
process.stdout.write(readFileSync("../data/reference/geo/england_wales_regions.geojson"));
