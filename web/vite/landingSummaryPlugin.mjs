import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { validateLandingSummary } from "../src/data/landingSummary";
const ID = "virtual:landing-summary";
const RESOLVED = "\0" + ID;
/** Reads the climate-gap exports at build time, validates them and exposes `virtual:landing-summary`. Throws (fails the build) when anything is missing or invalid. */
export function landingSummaryPlugin(root = process.cwd()) {
  const dir = resolve(root, "public/data/climate_gap");
  const readJson = (name) => {
    try {
      return JSON.parse(readFileSync(resolve(dir, name), "utf8"));
    } catch (e) {
      throw new Error(`landing summary: cannot read ${name}: ${e instanceof Error ? e.message : e}`);
    }
  };
  let cached = null;
  const load = () => {
    if (cached) return cached;
    const summary = readJson("summary_metrics.json");
    const manifest = readJson("gap_map_ssp245.manifest.json");
    const method = readJson("methodology_metadata.json");
    const result = validateLandingSummary({
      nCounties: summary?.observed_baseline?.n_regions,
      projectedPeriod: manifest?.period,
      baselineYears: method?.baseline?.years,
    });
    if (!result.ok) throw new Error("landing summary invalid: " + result.errors.join("; "));
    cached = result.value;
    return cached;
  };
  return {
    name: "landing-summary",
    buildStart() {
      load();
    },
    resolveId(id) {
      return id === ID ? RESOLVED : null;
    },
    load(id) {
      return id === RESOLVED ? `export const landingSummary = ${JSON.stringify(load())};\nexport default landingSummary;` : null;
    },
  };
}