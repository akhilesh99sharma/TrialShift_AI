// Data layer for the Variety Prediction page: one hook that reads the prediction exports and the pure helpers
// that turn their rows into display rows. No value is typed in here; every number comes from an export.
import { distinct, num } from "../../data/csv";
import { SLUG, useModelComparison } from "../../data/exports";
import { csvContract, jsonContract, stringListContract, useSlice } from "../../data/useSlice";
import { REQUIRED_COLUMNS as PAIRED_COLUMNS, validatePairedRidge } from "./ridgeDiff";

export const METRICS_SLUG = "prediction/metrics.csv";
export const SPLIT_SLUG = "prediction/split_metadata.json";
export const VALIDATION_SLUG = "validation_model_summary.csv";
export const PAIRED_SLUG = "paired_uncertainty_site_clustered.csv";

export interface PartitionMeta {
  n_groups: Record<string, number>;
  n_records: Record<string, number>;
  holdout_years: number[];
  test_years: number[];
  n_test_hybrids: number;
}
export interface SplitMeta {
  split_id: string;
  group_key: string;
  partitions: Record<string, PartitionMeta>;
  /** Tasks the pipeline did not run, each with the exported reason (for example the unseen-hybrid minimum). */
  skipped_tasks?: { task: string; partition: string; reason: string; status?: string }[];
}

const calibrationContract = csvContract([
  "partition",
  "model",
  "role",
  "conformal_target_coverage",
  "interval_empirical_coverage",
  "interval_calibrated",
  "mean_interval_width",
]);
const metricsContract = csvContract(["partition", "model", "spearman_within_env_mean", "topk_precision_mean", "leakage_checks_passed"]);

const validationContract = csvContract(["design", "model", "n_units", "mean_mae_plot_weighted", "units_lowest_mae_of_main_models"]);
const pairedColumns = csvContract([...PAIRED_COLUMNS]);
/** Columns, then the ridge rows: structure, ranges and the difference check. Throws with every failed check. */
const pairedContract = (raw: unknown) => {
  const t = pairedColumns(raw);
  const v = validatePairedRidge(t.rows, PAIRED_SLUG, t.columns);
  if (!v.ok) throw new Error(v.errors.join("; "));
  return t;
};

export function usePredictionData() {
  const models = useModelComparison();
  const calib = useSlice(SLUG.calibration, calibrationContract);
  const metrics = useSlice(METRICS_SLUG, metricsContract);
  const split = useSlice(SPLIT_SLUG, jsonContract<SplitMeta>(["split_id", "partitions"]));
  const limits = useSlice(SLUG.limitations, stringListContract);
  const validation = useSlice(VALIDATION_SLUG, validationContract);
  const paired = useSlice(PAIRED_SLUG, pairedContract);
  return { models, calib, metrics, split, limits, validation, paired };
}

export type Role = "baseline" | "ml" | "ablation";
export const ROLE_NAME: Record<string, string> = { baseline: "Baseline", ml: "Full model", ablation: "Ablation" };
export const ROLE_LONG: Record<string, string> = {
  baseline: "Baseline",
  ml: "Full genotype-plus-environment model",
  ablation: "Ablation (one input set removed)",
};
/** Bar fill and a label colour that keeps 4.5:1 contrast on that fill. */
export const ROLE_FILL: Record<string, { fill: string; text: string }> = {
  baseline: { fill: "#c9a227", text: "#14201b" },
  ml: { fill: "#0f3d2e", text: "#ffffff" },
  ablation: { fill: "#b9c9c0", text: "#14201b" },
};

/** Plain display names for the model keys in the exports (text only). */
export function modelName(key: string): string {
  const base: Record<string, string> = { ridge: "Ridge", genomic_ridge: "Genomic ridge", hgb: "Gradient boosting" };
  const m = /^(.*?)(_env_only|_genotype_only)?$/.exec(key);
  const stem = base[m?.[1] ?? key] ?? key;
  if (m?.[2] === "_env_only") return `${stem}, weather only`;
  if (m?.[2] === "_genotype_only") return `${stem}, genotype only`;
  return stem;
}

export function partitionLabelOf(meta: SplitMeta | null, p: string): string {
  const m = meta?.partitions[p];
  if (m && m.holdout_years.length > 0) return `${m.holdout_years.join(", ")} holdout`;
  return p === "primary" ? "Primary split" : p;
}

export interface ModelRow {
  key: string;
  name: string;
  role: string;
  info: string;
  mae: number | null;
  rmse: number | null;
  r2: number | null;
  nTest: number | null;
  nEnvs: number | null;
}

export function modelRowsOf(table: { rows: Record<string, string>[] }, partition: string): ModelRow[] {
  return table.rows
    .filter((r) => r.partition === partition)
    .map((r) => ({
      key: r.model,
      name: modelName(r.model),
      role: r.role,
      info: r.feature_information_label,
      mae: num(r.mae),
      rmse: num(r.rmse),
      r2: num(r.r2),
      nTest: num(r.n_test),
      nEnvs: num(r.n_test_envs),
    }));
}

export function bestMl(rows: ModelRow[]): ModelRow | undefined {
  return rows.filter((r) => r.role === "ml" && r.mae !== null).sort((a, b) => (a.mae as number) - (b.mae as number))[0];
}

export interface CalRow {
  key: string;
  name: string;
  role: string;
  target: number | null;
  observed: number | null;
  ok: boolean;
  width: number | null;
}

export function calRowsOf(table: { rows: Record<string, string>[] }, partition: string): CalRow[] {
  return table.rows
    .filter((r) => r.partition === partition)
    .map((r) => ({
      key: r.model,
      name: modelName(r.model),
      role: r.role,
      target: num(r.conformal_target_coverage),
      observed: num(r.interval_empirical_coverage),
      ok: r.interval_calibrated.toLowerCase() === "true",
      width: num(r.mean_interval_width),
    }));
}

export { distinct };
