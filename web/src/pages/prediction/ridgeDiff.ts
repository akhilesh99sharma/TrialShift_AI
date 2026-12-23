// Difference from the ridge baseline: row selection and validation for paired_uncertainty_site_clustered.csv.
// Pure functions over parsed rows. No result number is typed in; every value comes from the export.

export const PAIRED_EXPORT = "paired_uncertainty_site_clustered.csv";

export interface RidgeDiffRow {
  model: string;
  maeModel: number;
  maeReference: number;
  meanDifference: number;
  ciLow: number;
  ciHigh: number;
  nSites: number;
  nValidDraws: number;
  verdict: string;
}

/** The confirmed comparison: reference ridge, plot-weighted, primary partition. */
export const RIDGE = { reference: "ridge", weighting: "plot_weighted", partition: "primary" } as const;

/** Columns every row must carry. `partition` is optional: an export without it is treated as all primary. */
export const REQUIRED_COLUMNS = [
  "model",
  "reference",
  "weighting",
  "mae_model",
  "mae_reference",
  "mean_difference",
  "ci_low",
  "ci_high",
  "n_sites",
  "n_valid_draws",
  "verdict",
] as const;

const finiteText = (s: unknown): s is string => typeof s === "string" && s.trim() !== "" && Number.isFinite(Number(s));
const positiveInt = (s: unknown): boolean => finiteText(s) && Number.isInteger(Number(s)) && Number(s) > 0;

/** True when the row belongs to the RIDGE selection. A row without a partition value counts as primary. */
function isRidgeRow(r: Record<string, string>): boolean {
  const partition = r.partition === undefined ? RIDGE.partition : r.partition;
  return r.reference === RIDGE.reference && r.weighting === RIDGE.weighting && partition === RIDGE.partition;
}

/**
 * Rows of the confirmed comparison. When the export has no `partition` column, every row counts as primary.
 * Returns the rows as they are; whether there is exactly one per model is checked by `validatePairedRidge`.
 */
export function selectRidgeRows(rows: Record<string, string>[]): Record<string, string>[] {
  return rows.filter(isRidgeRow);
}

function decimals(s: string): number {
  const m = /^\s*[-+]?\d*(?:\.(\d+))?(?:[eE]([-+]?\d+))?\s*$/.exec(s);
  if (!m) return 0;
  return Math.max(0, (m[1]?.length ?? 0) - Number(m[2] ?? 0));
}

/**
 * Rounding tolerance for `mean_difference = mae_model - mae_reference`, from the decimal places in the export text.
 * With d the smallest count of decimals among the three texts, the tolerance is 2 * 10^-d.
 */
export function roundingTolerance(a: string, b: string, c: string): number {
  const d = Math.min(decimals(a), decimals(b), decimals(c));
  return 2 * Math.pow(10, -d);
}

export type PairedRidgeResult = { ok: true; value: RidgeDiffRow[] } | { ok: false; errors: string[] };

/**
 * Checks the paired-uncertainty export and returns the ridge rows, or every failed check as
 * `<export>: row <n>: <check>` (row 0 for a whole-table check). `columns` defaults to the keys of the first row.
 */
export function validatePairedRidge(rows: Record<string, string>[], name = PAIRED_EXPORT, columns?: string[]): PairedRidgeResult {
  const cols = columns ?? Object.keys(rows[0] ?? {});
  const missing = REQUIRED_COLUMNS.filter((c) => !cols.includes(c));
  if (missing.length > 0) return { ok: false, errors: [`${name}: row 0: missing column ${missing.join(", ")}`] };
  if (rows.length === 0) return { ok: false, errors: [`${name}: row 0: no rows`] };

  const errors: string[] = [];
  const value: RidgeDiffRow[] = [];
  const seen = new Map<string, number>();
  rows.forEach((r, i) => {
    if (!isRidgeRow(r)) return;
    const where = `${name}: row ${i + 1}`;
    let rowOk = true;
    const fail = (msg: string) => {
      errors.push(`${where}: ${msg}`);
      rowOk = false;
    };
    if (r.model === "") fail("model is empty");
    else if (seen.has(r.model)) fail(`model ${r.model} appears more than once (first at row ${seen.get(r.model)})`);
    else seen.set(r.model, i + 1);
    for (const c of ["mae_model", "mae_reference", "mean_difference", "ci_low", "ci_high"] as const) {
      if (!finiteText(r[c])) fail(`${c} must be a finite number`);
    }
    for (const c of ["n_sites", "n_valid_draws"] as const) {
      if (!positiveInt(r[c])) fail(`${c} must be a positive integer`);
    }
    if (r.verdict === "") fail("verdict is empty");
    if (!rowOk) return;
    const diff = Number(r.mean_difference);
    if (Number(r.ci_low) > diff) fail("ci_low is above mean_difference");
    if (Number(r.ci_high) < diff) fail("ci_high is below mean_difference");
    const tol = roundingTolerance(r.mae_model, r.mae_reference, r.mean_difference);
    if (Math.abs(diff - (Number(r.mae_model) - Number(r.mae_reference))) > tol) {
      fail("mean_difference differs from mae_model - mae_reference by more than the rounding tolerance");
    }
    if (!rowOk) return;
    value.push({
      model: r.model,
      maeModel: Number(r.mae_model),
      maeReference: Number(r.mae_reference),
      meanDifference: diff,
      ciLow: Number(r.ci_low),
      ciHigh: Number(r.ci_high),
      nSites: Number(r.n_sites),
      nValidDraws: Number(r.n_valid_draws),
      verdict: r.verdict,
    });
  });
  if (errors.length === 0 && value.length === 0) errors.push(`${name}: row 0: no row has reference ridge, plot_weighted weighting and the primary partition`);
  return errors.length > 0 ? { ok: false, errors } : { ok: true, value };
}
