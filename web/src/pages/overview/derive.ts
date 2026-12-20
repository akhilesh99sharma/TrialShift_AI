// Derivations for the Overview. Every number comes from an export; nothing is typed in.
import { distinct, num, type Table } from "../../data/csv";
import type { Summary } from "../../data/exports";

export const pct = (x: number | null | undefined): string | null =>
  x === null || x === undefined || !Number.isFinite(x) ? null : (x * 100).toFixed(1);

export const dec = (x: number | null | undefined, digits = 2): string | null =>
  x === null || x === undefined || !Number.isFinite(x) ? null : x.toFixed(digits);

export interface ScenarioShare {
  mean: number;
  min: number;
  max: number;
  models: number;
}

/** Production-weighted share above the threshold, averaged over the climate models of one pathway. */
export function scenarioShare(s: Summary, pathway: string): ScenarioShare | null {
  const vals = Object.entries(s.scenario_models)
    .filter(([k]) => k.split("/")[0] === pathway)
    .map(([, b]) => b.share_above_weighted);
  if (vals.length === 0) return null;
  return {
    mean: vals.reduce((a, b) => a + b, 0) / vals.length,
    min: Math.min(...vals),
    max: Math.max(...vals),
    models: vals.length,
  };
}

export interface ModelPair {
  partition: string;
  baselineModel: string;
  baselineMae: number;
  mlModel: string;
  mlMae: number;
  label: string;
  nTest: number | null;
  mlBeatsBaseline: boolean;
}

/** Baseline versus the lowest-MAE machine-learning model for one partition. */
export function modelPair(t: Table, partition: string): ModelPair | null {
  const rows = t.rows.filter((r) => r.partition === partition);
  const base = rows.find((r) => r.role === "baseline" && num(r.mae) !== null);
  const ml = rows
    .filter((r) => r.role === "ml" && num(r.mae) !== null)
    .sort((a, b) => (num(a.mae) as number) - (num(b.mae) as number))[0];
  if (!base || !ml) return null;
  const baselineMae = num(base.mae) as number;
  const mlMae = num(ml.mae) as number;
  return {
    partition,
    baselineModel: base.model,
    baselineMae,
    mlModel: ml.model,
    mlMae,
    label: ml.feature_information_label,
    nTest: num(ml.n_test),
    mlBeatsBaseline: mlMae < baselineMae,
  };
}

export interface BudgetCompare {
  pathway: string;
  budget: number;
  greedy: number;
  random: number;
  costLabel: string;
  nCosts: number;
}

/** Greedy versus random coverage (fraction of baseline distance) at the largest budget of one pathway. */
export function budgetCompare(t: Table, pathway: string): BudgetCompare | null {
  const rows = t.rows.filter((r) => r.pathway === pathway);
  const budgets = distinct(rows, "budget")
    .map(Number)
    .filter(Number.isFinite)
    .sort((a, b) => a - b);
  const top = budgets[budgets.length - 1];
  if (top === undefined) return null;
  const atTop = rows.filter((r) => Number(r.budget) === top);
  const mean = (strategy: string): number | null => {
    const v = atTop
      .filter((r) => r.strategy === strategy)
      .map((r) => num(r.coverage_fraction_of_baseline_distance))
      .filter((x): x is number => x !== null);
    return v.length === 0 ? null : v.reduce((a, b) => a + b, 0) / v.length;
  };
  const greedy = mean("greedy");
  const random = mean("random");
  if (greedy === null || random === null) return null;
  const costs = distinct(atTop, "cost_assumption");
  return {
    pathway,
    budget: top,
    greedy,
    random,
    costLabel: atTop[0]?.cost_label ?? "hypothetical",
    nCosts: costs.length,
  };
}
