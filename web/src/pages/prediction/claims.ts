// Benchmark statements generated from the exported metrics (Requirement 9.4 to 9.6, 9.8).
// Pure functions: every sentence is a function of the arrays passed in, and no number is typed in here.
export interface ModelMetric {
  key: string;
  role: "baseline" | "ml" | "ablation";
  mae: number;
}
export interface Claim {
  id: "full_vs_ridge" | "split_dependence" | "env_only_vs_ridge" | "holdout_2023";
  text: string;
}
const NAMES: Record<string, string> = {
  ridge: "ridge",
  genomic_ridge: "genomic ridge",
  hgb: "HGB",
  genomic_ridge_env_only: "environment-only genomic ridge",
};
const name = (key: string) => NAMES[key] ?? key;
/** One precision (3 decimals) for every model MAE and every difference. */
export const mae3 = (v: number): string => v.toFixed(3);
/** Signed difference against the baseline at the same precision. */
const diff3 = (v: number): string => {
  const s = mae3(v);
  if (Number(s) === 0) return "0.000";
  return v > 0 ? `+${s}` : s;
};
const joinNames = (parts: string[]) => (parts.length <= 2 ? parts.join(" and ") : `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}`);

function fullModels(rows: ModelMetric[]): ModelMetric[] {
  return rows.filter((r) => r.role === "ml" && Number.isFinite(r.mae));
}
function findBaseline(rows: ModelMetric[], baselineKey: string): ModelMetric | null {
  const b = rows.find((r) => r.key === baselineKey);
  return b && Number.isFinite(b.mae) ? b : null;
}
function against(models: ModelMetric[], base: ModelMetric): string {
  const vals = models.map((m) => `${name(m.key)} ${mae3(m.mae)}`);
  const diffs = models.map((m) => diff3(m.mae - base.mae));
  return `${joinNames(vals)} against ${name(base.key)} ${mae3(base.mae)} (difference ${joinNames(diffs)} Mg/ha)`;
}
/** Verdict sentence start shared by the primary and 2023 statements. */
function verdict(models: ModelMetric[], base: ModelMetric, where: string): string {
  const beat = models.filter((m) => m.mae < base.mae);
  if (beat.length === 0) return `Neither full genotype-plus-environment model beat ${name(base.key)} on ${where}`;
  if (beat.length === models.length) return `Both full genotype-plus-environment models beat ${name(base.key)} on ${where}`;
  const lost = models.filter((m) => m.mae >= base.mae);
  return `Only ${joinNames(beat.map((m) => name(m.key)))} beat ${name(base.key)} on ${where}; ${joinNames(lost.map((m) => name(m.key)))} did not`;
}

/** One row of validation_model_summary.csv (model-level aggregate; no environment or location rows). */
export interface ValidationRow {
  design: string;
  model: string;
  n_units: number;
  mean_mae_plot_weighted: number;
  units_lowest_mae_of_main_models: number | null;
}
/** One row of paired_uncertainty_site_clustered.csv. */
export interface PairedRow {
  partition: string;
  model: string;
  reference: string;
  weighting: string;
  mean_difference: number;
  ci_low: number;
  ci_high: number;
}
export interface Evidence {
  validation: ValidationRow[];
  paired: PairedRow[];
}

const WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"];
const word = (n: number): string => WORDS[n] ?? String(n);
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** Split-dependent summary: the original-split verdict, then the repeated-split and rolling-year results from the validation export. */
function splitDependence(full: ModelMetric[], base: ModelMetric, ev: Evidence): string | null {
  const find = (design: string, model: string) => ev.validation.find((r) => r.design === design && r.model === model);
  const repG = find("repeated_grouped_splits", "genomic_ridge");
  const repR = find("repeated_grouped_splits", base.key);
  const rol = find("rolling_years", base.key);
  if (!repG || !repR || !rol || rol.units_lowest_mae_of_main_models === null) return null;
  const beat = full.filter((m) => m.mae < base.mae);
  const orig =
    beat.length === 0
      ? `Neither full model outperformed ${name(base.key)} on the original grouped split.`
      : beat.length === full.length
        ? `Both full models outperformed ${name(base.key)} on the original grouped split.`
        : `Only ${joinNames(beat.map((m) => name(m.key)))} outperformed ${name(base.key)} on the original grouped split.`;
  const rep = `${cap(name(repG.model))} ${repG.mean_mae_plot_weighted < repR.mean_mae_plot_weighted ? "achieved" : "did not achieve"} lower average prediction error across ${word(repG.n_units)} repeated grouped splits`;
  const k = rol.units_lowest_mae_of_main_models;
  const years = k === rol.n_units ? `all ${word(rol.n_units)}` : `${word(k)} of ${word(rol.n_units)}`;
  const roll = `${name(base.key)} ${k === 0 ? "was not the best" : "performed best"} among the three main models in ${years} rolling-year evaluations`;
  return `Model performance depends on how validation is conducted. ${orig} ${rep}, while ${roll}.`;
}

/** Computed paired result for the environment-only model against the baseline (site-clustered, primary split). */
function pairedSentence(ev: Evidence | null | undefined, envKey: string, baseKey: string): string {
  const r = ev?.paired.find(
    (x) => x.partition === "primary" && x.model === envKey && x.reference === baseKey && x.weighting === "plot_weighted",
  );
  if (!r) return "A paired uncertainty result is not available in the exports.";
  const within = r.ci_low <= 0 && r.ci_high >= 0;
  const ci = `site-clustered 95% interval ${diff3(r.ci_low)} to ${diff3(r.ci_high)} Mg/ha`;
  return within
    ? `In the paired comparison the difference is within noise (mean ${diff3(r.mean_difference)} Mg/ha, ${ci}).`
    : `In the paired comparison the interval excludes zero (mean ${diff3(r.mean_difference)} Mg/ha, ${ci}).`;
}

export function benchmarkClaims(
  primary: ModelMetric[],
  holdout: ModelMetric[] | null,
  baselineKey = "ridge",
  evidence: Evidence | null = null,
): Claim[] {
  const claims: Claim[] = [];
  const base = findBaseline(primary, baselineKey);
  if (!base) return claims;
  const full = fullModels(primary);
  if (full.length === 2) {
    claims.push({ id: "full_vs_ridge", text: `${verdict(full, base, "primary plot MAE")}: ${against(full, base)}.` });
    const sd = evidence ? splitDependence(full, base, evidence) : null;
    if (sd) claims.push({ id: "split_dependence", text: sd });
  }
  const env = primary.find((r) => r.role === "ablation" && r.key === "genomic_ridge_env_only" && Number.isFinite(r.mae));
  if (env) {
    const d = env.mae - base.mae;
    const rel = mae3(d) === "0.000" ? "equal to" : d < 0 ? `${mae3(Math.abs(d))} Mg/ha lower than` : `${mae3(d)} Mg/ha higher than`;
    claims.push({
      id: "env_only_vs_ridge",
      text: `The ${name(env.key)} model (${mae3(env.mae)}) is ${rel} ${name(base.key)} (${mae3(base.mae)}) on primary plot MAE. This is not claimed as an improvement. ${pairedSentence(evidence, env.key, base.key)}`,
    });
  }
  const hBase = holdout ? findBaseline(holdout, baselineKey) : null;
  const hFull = holdout ? fullModels(holdout) : [];
  if (hBase && hFull.length === 2) {
    claims.push({ id: "holdout_2023", text: `${verdict(hFull, hBase, "the 2023 holdout")}: ${against(hFull, hBase)}.` });
  }
  return claims;
}
