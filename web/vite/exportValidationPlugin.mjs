import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { parseCsv } from "../src/data/csv";
import { CLIMATE_MODELS } from "../src/data/agreement";
import { validateAllocation } from "../src/pages/next/pairing";
import { validatePairedRidge } from "../src/pages/prediction/ridgeDiff";

/**
 * Shared manifest check. Returns every failed check; empty when the manifest is usable.
 * `name` is the export path, so each message names the export.
 */
export function checkManifest(manifest, name) {
  if (typeof manifest !== "object" || manifest === null || Array.isArray(manifest)) {
    return [`${name}: manifest is not an object`];
  }
  return manifest.status === "computed" ? [] : [`${name}: manifest status is "${String(manifest.status)}", expected "computed"`];
}

const GAP = "climate_gap";
const PATHWAYS = ["ssp245", "ssp585"];
const COVERAGE_COLUMNS = ["region_id", "pathway", "model", "coverage_distance", "above_threshold", "threshold"];
const finite = (s) => typeof s === "string" && s.trim() !== "" && Number.isFinite(Number(s));
const countOk = (v) => v === null || v === undefined || (typeof v === "number" && Number.isInteger(v) && v >= 0);

/** Structure and range checks of coverage_projected.csv. Aggregate rows (ensemble_mean) are allowed here. */
function checkCoverage(table, name) {
  const errors = [];
  const missing = COVERAGE_COLUMNS.filter((c) => !table.columns.includes(c));
  if (missing.length > 0) return [`${name}: missing column ${missing.join(", ")}`];
  if (table.rows.length === 0) return [`${name}: no rows`];
  table.rows.forEach((r, i) => {
    const where = `${name}: row ${i + 1}`;
    if (r.region_id === "") errors.push(`${where}: region_id is empty`);
    if (!PATHWAYS.includes(r.pathway)) errors.push(`${where}: unknown pathway "${r.pathway}"`);
    if (!CLIMATE_MODELS.includes(r.model) && r.model !== "ensemble_mean") errors.push(`${where}: unknown model "${r.model}"`);
    if (!finite(r.coverage_distance) || Number(r.coverage_distance) < 0) errors.push(`${where}: coverage_distance must be a finite number of at least 0`);
    if (!finite(r.threshold)) errors.push(`${where}: threshold must be a finite number`);
    if (!finite(r.above_threshold) || Number(r.above_threshold) < 0 || Number(r.above_threshold) > 1) errors.push(`${where}: above_threshold must be between 0 and 1`);
    else if (r.model !== "ensemble_mean" && Number(r.above_threshold) !== 0 && Number(r.above_threshold) !== 1) errors.push(`${where}: above_threshold must be 0 or 1 for a single model`);
  });
  return errors;
}

/** Structure and range checks of county_gap_*.geojson. */
function checkCountyGap(fc, name) {
  if (typeof fc !== "object" || fc === null || fc.type !== "FeatureCollection" || !Array.isArray(fc.features)) {
    return [`${name}: expected a FeatureCollection`];
  }
  if (fc.features.length === 0) return [`${name}: no features`];
  const errors = [];
  fc.features.forEach((f, i) => {
    const where = `${name}: row ${i + 1}`;
    const p = f?.properties;
    if (typeof p !== "object" || p === null) return errors.push(`${where}: feature has no properties`);
    if (typeof p.region_id !== "string" || p.region_id === "") errors.push(`${where}: region_id must be a non-empty string`);
    if (!countOk(p.n_models)) errors.push(`${where}: n_models must be a non-negative integer or blank`);
    if (!countOk(p.n_models_above)) errors.push(`${where}: n_models_above must be a non-negative integer or blank`);
    if (typeof p.n_models === "number" && typeof p.n_models_above === "number" && p.n_models_above > p.n_models) {
      errors.push(`${where}: n_models_above exceeds n_models`);
    }
  });
  return errors;
}

/** Structure and range checks of allocation/selected_counties.csv. */
function checkAllocation(table, name) {
  const r = validateAllocation(table.rows, name, table.columns);
  return r.ok ? [] : r.errors;
}
/** Structure and range checks of paired_uncertainty_site_clustered.csv (ridge rows, intervals, difference). */
function checkPairedRidge(table, name) {
  const r = validatePairedRidge(table.rows, name, table.columns);
  return r.ok ? [] : r.errors;
}
/** One entry per required export: path under public/data, kind of file, structure check. */
const REQUIRED = [
  { path: "allocation/selected_counties.csv", kind: "csv", check: checkAllocation },
  { path: "paired_uncertainty_site_clustered.csv", kind: "csv", check: checkPairedRidge },
  { path: `${GAP}/coverage_projected.csv`, kind: "csv", check: checkCoverage },
  ...["observed", "ssp245", "ssp585"].map((p) => ({ path: `${GAP}/county_gap_${p}.geojson`, kind: "json", check: checkCountyGap })),
];

/**
 * Validates required exports at buildStart: structure, value ranges and manifest status "computed".
 * Throws one Error that lists every failed check. Embeds nothing and makes no network call.
 */
export function exportValidationPlugin(root = process.cwd()) {
  const base = resolve(root, "public/data");
  const read = (rel) => readFileSync(resolve(base, rel), "utf8");
  const validate = () => {
    const errors = [];
    for (const e of REQUIRED) {
      let data;
      try {
        const text = read(e.path);
        data = e.kind === "csv" ? parseCsv(text) : JSON.parse(text);
      } catch (err) {
        errors.push(`${e.path}: cannot read or parse: ${err instanceof Error ? err.message : String(err)}`);
        continue;
      }
      const manifestPath = e.path.replace(/\.[^./]+$/, ".manifest.json");
      try {
        errors.push(...checkManifest(JSON.parse(read(manifestPath)), e.path));
      } catch (err) {
        errors.push(`${e.path}: manifest ${manifestPath} missing or unreadable: ${err instanceof Error ? err.message : String(err)}`);
      }
      errors.push(...e.check(data, e.path));
    }
    if (errors.length > 0) throw new Error(`export validation failed (${errors.length}):\n  ${errors.join("\n  ")}`);
  };
  return {
    name: "export-validation",
    buildStart() {
      validate();
    },
  };
}
