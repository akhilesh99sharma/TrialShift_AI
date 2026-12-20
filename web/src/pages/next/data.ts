import type { GlossaryKey } from "../../ui";
import { csvContract, jsonContract } from "../../data/useSlice";

// Exports read by this page that have no entry in the shared SLUG table.
export const MATCHED_SLUG = "allocation/matched_budget_comparison.csv";
export const RETRO_SLUG = "allocation/retrospective_metrics.json";
export const SELECTION_SLUG = {
  ssp245: "allocation/county_selection_ssp245.geojson",
  ssp585: "allocation/county_selection_ssp585.geojson",
} as const;

export const matchedContract = csvContract([
  "pathway",
  "cost_assumption",
  "cost_value",
  "budget",
  "strategy",
  "coverage",
  "coverage_p5",
  "coverage_p95",
  "baseline_weighted_distance",
  "coverage_fraction_of_baseline_distance",
]);

export const selectedContract = csvContract([
  "pathway",
  "cost_assumption",
  "cost_label",
  "budget",
  "step",
  "region_id",
  "region_name",
  "state",
  "lat",
  "lon",
  "candidate_cost",
  "marginal_gain",
  "cumulative_coverage",
  "label",
  "operational_status",
]);

export interface AssumptionsJson {
  decision_unit: string;
  cost_assumptions: Record<string, { value: number; label: string }>;
  cost_structure?: { new_state_multiplier?: number; label?: string };
  budget_levels: number[];
  random_baseline_seeds?: number;
  baselines?: string[];
  trial_locations?: number;
  trial_states_with_g2f_location?: string[];
  candidate_pool?: Record<string, { n_candidates: number }>;
  genotype_aware_extension?: string;
}
export const assumptionsContract = jsonContract<AssumptionsJson>(["decision_unit", "cost_assumptions", "budget_levels"]);

export interface Dist {
  mean: number | null;
  p5: number | null;
  p95: number | null;
}
export interface RetroBudget {
  budget: number;
  greedy_coverage: { mae: number | null; spearman_within_env: number | null; n_site_years: number };
  stratified_by_year: { mae: number | null };
  random: { mae: Dist; spearman_within_env: Dist };
  greedy_mae_lower_than_share_of_random_draws: number | null;
}
export interface RetroJson {
  benefit: string;
  panels: {
    reason: string | null;
    evaluation_years: number[];
    n_evaluation_site_years: number;
    n_selection_site_years?: number;
  };
  n_random_seeds?: number;
  per_budget: RetroBudget[];
  reference_all_selection_panel?: { mae: number | null };
}
export const retroContract = (raw: unknown): RetroJson => {
  const r = jsonContract<RetroJson>(["benefit", "panels", "per_budget"])(raw);
  if (!Array.isArray(r.per_budget)) throw new Error("per_budget must be a list");
  return r;
};

export interface StrategyStyle {
  label: string;
  short: string;
  term: GlossaryKey;
  color: string;
}

export const STRATEGY_ORDER = ["greedy", "stratified", "coverage_only", "random"];
export const STRATEGIES: Record<string, StrategyStyle> = {
  greedy: { label: "Greedy (targets the gap)", short: "Greedy", term: "greedy_allocation", color: "#0f3d2e" },
  stratified: { label: "Equal spread by state", short: "Equal spread", term: "stratified_baseline", color: "#a8841a" },
  coverage_only: { label: "Coverage only (ignores production)", short: "Coverage only", term: "coverage_only_baseline", color: "#5f8f78" },
  random: { label: "Random picks (average)", short: "Random average", term: "random_baseline", color: "#4a5a52" },
};

export const styleOf = (s: string): StrategyStyle =>
  STRATEGIES[s] ?? { label: s, short: s, term: "allocation", color: "#46524d" };

export const pct = (v: number | null | undefined): string | null =>
  v === null || v === undefined || !Number.isFinite(v)
    ? null
    : `${(v * 100).toLocaleString("en-US", { maximumFractionDigits: 1 })}%`;
