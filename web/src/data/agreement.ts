// Exploratory model agreement per county and pathway (Confirmed Definitions A).
// Pure functions over exported rows. No climate or coverage result is computed here.
export type Pathway = "ssp245" | "ssp585";
export const CLIMATE_MODELS = ["GFDL-ESM4", "ACCESS-CM2"] as const;
export type AgreementClass = "both_above" | "both_below" | "disagree" | "no_data";
export const AGREEMENT_CLASSES: readonly AgreementClass[] = ["both_above", "both_below", "disagree", "no_data"];
export const AGREEMENT_LABEL: Record<AgreementClass, string> = {
  both_above: "Both above threshold",
  both_below: "Both below threshold",
  disagree: "Models disagree",
  no_data: "No model data",
};

/** Side of the coverage threshold for one climate model: true above, false at or below. */
export type ModelSide = { model: string; above: boolean };

/**
 * Class from the per-model sides. Depends only on the multiset of sides, so model order is irrelevant.
 * Fewer than two sides is "no_data": agreement needs both models. Validation rejects such rows earlier.
 */
export function classifyAgreement(sides: readonly ModelSide[]): AgreementClass {
  if (sides.length < 2) return "no_data";
  const above = sides.filter((s) => s.above).length;
  if (above === sides.length) return "both_above";
  if (above === 0) return "both_below";
  return "disagree";
}

/** Count of counties per class; every class is present, zero when absent. */
export function agreementCounts(m: ReadonlyMap<string, AgreementClass>): Record<AgreementClass, number> {
  const out: Record<AgreementClass, number> = { both_above: 0, both_below: 0, disagree: 0, no_data: 0 };
  for (const c of m.values()) out[c] += 1;
  return out;
}

export interface AgreementInputs {
  /** Per-model rows of coverage_projected.csv (CSV cells as text). Aggregate rows such as ensemble_mean are not passed here. */
  coverageRows: Record<string, string>[];
  /** Per-county counts from county_gap_*.geojson; null when the export leaves them blank. */
  countyCounts: { id: string; source: string; nModels: number | null; nModelsAbove: number | null }[];
  /** The analysis counties (all county IDs of the map export). */
  analysisIds: ReadonlySet<string>;
}
export type AgreementResult = { ok: true; value: AgreementInputs } | { ok: false; errors: string[] };

const COVERAGE = "coverage_projected.csv";
const REQUIRED = ["region_id", "pathway", "model", "coverage_distance", "above_threshold", "threshold"];
const PATHWAYS: readonly string[] = ["ssp245", "ssp585"];
const isRecord = (x: unknown): x is Record<string, unknown> => typeof x === "object" && x !== null && !Array.isArray(x);
const numOf = (s: unknown): number | null => {
  if (typeof s !== "string" || s.trim() === "") return null;
  const x = Number(s);
  return Number.isFinite(x) ? x : null;
};

/** Pure check of the agreement inputs. Returns every failed check as "<export>: row <n>: <check>". */
export function validateAgreementInputs(x: unknown): AgreementResult {
  const errors: string[] = [];
  if (!isRecord(x)) return { ok: false, errors: ["agreement inputs: not an object"] };
  const { coverageRows, countyCounts, analysisIds } = x;
  if (!Array.isArray(coverageRows)) errors.push(`${COVERAGE}: coverageRows is not a list`);
  if (!Array.isArray(countyCounts)) errors.push("county_gap: countyCounts is not a list");
  if (!(analysisIds instanceof Set)) errors.push("county_gap: analysisIds is not a set");
  if (errors.length > 0) return { ok: false, errors };
  const rows = coverageRows as Record<string, string>[];
  const counts = countyCounts as AgreementInputs["countyCounts"];
  const ids = analysisIds as ReadonlySet<string>;

  counts.forEach((c, i) => {
    const where = `${isRecord(c) && typeof c.source === "string" ? c.source : "county_gap"}: row ${i + 1}`;
    if (!isRecord(c)) {
      errors.push(`${where}: count entry is not an object`);
      return;
    }
    const isCount = (v: unknown) => v === null || (typeof v === "number" && Number.isInteger(v) && v >= 0);
    if (!isCount(c.nModels)) errors.push(`${where}: n_models must be a non-negative integer`);
    if (!isCount(c.nModelsAbove)) errors.push(`${where}: n_models_above must be a non-negative integer`);
    if (typeof c.nModels === "number" && typeof c.nModelsAbove === "number" && c.nModelsAbove > c.nModels) {
      errors.push(`${where}: n_models_above ${c.nModelsAbove} exceeds n_models ${c.nModels} (county ${String(c.id)})`);
    }
    if ((c.nModels === null) !== (c.nModelsAbove === null)) errors.push(`${where}: n_models and n_models_above must both be set or both be blank`);
    if (typeof c.id !== "string" || !ids.has(c.id)) errors.push(`${where}: county ${String(c.id)} is not an analysis county`);
  });

  const seen = new Map<string, number>();
  rows.forEach((r, i) => {
    const where = `${COVERAGE}: row ${i + 1}`;
    if (!isRecord(r)) {
      errors.push(`${where}: row is not an object`);
      return;
    }
    const missing = REQUIRED.filter((k) => typeof r[k] !== "string");
    if (missing.length > 0) {
      errors.push(`${where}: missing column ${missing.join(", ")}`);
      return;
    }
    if (!(CLIMATE_MODELS as readonly string[]).includes(r.model)) errors.push(`${where}: unknown climate model "${r.model}"`);
    if (!PATHWAYS.includes(r.pathway)) errors.push(`${where}: unknown pathway "${r.pathway}"`);
    if (!ids.has(r.region_id)) errors.push(`${where}: county ${r.region_id} is not an analysis county`);
    const d = numOf(r.coverage_distance);
    const t = numOf(r.threshold);
    const a = numOf(r.above_threshold);
    if (d === null) errors.push(`${where}: coverage_distance is not a finite number`);
    if (t === null) errors.push(`${where}: threshold is not a finite number`);
    if (a === null || (a !== 0 && a !== 1)) errors.push(`${where}: above_threshold must be 0 or 1`);
    else if (d !== null && t !== null && (a === 1) !== d > t) {
      errors.push(`${where}: above_threshold ${a} disagrees with coverage_distance ${d} > threshold ${t}`);
    }
    const key = `${r.region_id}|${r.pathway}|${r.model}`;
    if (seen.has(key)) errors.push(`${where}: duplicate county, pathway and model (first at row ${seen.get(key)})`);
    else seen.set(key, i + 1);
  });
  // A county with one model but not the other has no defined agreement.
  const perCounty = new Map<string, Set<string>>();
  for (const r of rows) {
    if (!isRecord(r) || typeof r.region_id !== "string") continue;
    const k = `${r.region_id}|${r.pathway}`;
    perCounty.set(k, (perCounty.get(k) ?? new Set()).add(String(r.model)));
  }
  for (const [k, models] of perCounty) {
    if (models.size === 1) errors.push(`${COVERAGE}: county|pathway ${k} has one model row, expected none or both`);
  }

  if (errors.length > 0) return { ok: false, errors };
  return { ok: true, value: { coverageRows: rows, countyCounts: counts, analysisIds: ids } };
}

/** One climate model's values for a county and pathway, as exported (numbers read from the CSV cells). */
export type ModelDetail = { model: string; distance: number; threshold: number; above: boolean };
export type AgreementEntry = { cls: AgreementClass; models: ModelDetail[] };

/**
 * Per-county class and per-model values for one pathway, from the per-model rows of coverage_projected.csv.
 * Rows of other pathways and rows of unknown models (such as the `ensemble_mean` aggregate) are skipped.
 * Counties without rows are absent from the map: the caller treats a missing county as "no_data".
 */
export function buildAgreementDetail(rows: readonly Record<string, string>[], pathway: Pathway): Map<string, AgreementEntry> {
  const byCounty = new Map<string, ModelDetail[]>();
  for (const r of rows) {
    if (r.pathway !== pathway || !(CLIMATE_MODELS as readonly string[]).includes(r.model)) continue;
    const distance = Number(r.coverage_distance);
    const threshold = Number(r.threshold);
    if (!Number.isFinite(distance) || !Number.isFinite(threshold)) continue;
    const list = byCounty.get(r.region_id) ?? [];
    list.push({ model: r.model, distance, threshold, above: Number(r.above_threshold) === 1 });
    byCounty.set(r.region_id, list);
  }
  const out = new Map<string, AgreementEntry>();
  for (const [id, models] of byCounty) {
    models.sort((a, b) => CLIMATE_MODELS.indexOf(a.model as (typeof CLIMATE_MODELS)[number]) - CLIMATE_MODELS.indexOf(b.model as (typeof CLIMATE_MODELS)[number]));
    out.set(id, { cls: classifyAgreement(models), models });
  }
  return out;
}

/** Class per county for the given county IDs; a county with no per-model rows is "no_data". */
export function buildAgreement(rows: readonly Record<string, string>[], pathway: Pathway, countyIds: Iterable<string>): Map<string, AgreementClass> {
  const detail = buildAgreementDetail(rows, pathway);
  const out = new Map<string, AgreementClass>();
  for (const id of countyIds) out.set(id, detail.get(id)?.cls ?? "no_data");
  return out;
}