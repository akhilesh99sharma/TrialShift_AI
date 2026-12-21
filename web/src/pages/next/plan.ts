// Plan module (design C15, Requirements 4.3 to 4.7, 12.1, 12.3).
// One PlanKey resolves to exactly one exported Matched_Budget_Result, found by key and never by row position.
import type { ComparisonValue, KeyedTable, Lookup, Mode, ResultKey, SelectionValue } from "../../data/keyed";
import type { Manifest } from "../../data/loadExport";

/** The Planner opens on SSP2-4.5, the medium cost assumption and budget 20 (Requirement 4.1). */
export const DEFAULT_PLAN = { pathway: "ssp245", cost: "medium", budget: 20 } as const;

export interface PlanKey {
  pathway: string;
  cost: string;
  /** Budget in budget mode, number of sites in count mode. */
  level: number;
  mode: Mode;
}

export type SelectionStep = SelectionValue;

export interface PlanResult {
  key: ResultKey;
  costLabel: "hypothetical";
  /** Manifest period, for example "2041-2060". */
  period: string | null;
  greedy: { nSelected: number; spend: number; fraction: number; steps: SelectionStep[] };
  random: { meanFraction: number; p5: number; p95: number; nSeeds: number };
  /** Share of the starting weighted distance removed, 0 to 1. */
  stratified: Lookup<number>;
  coverageOnly: Lookup<number>;
  baselineWeightedDistance: number;
}

export interface PlanTables {
  manifest: Manifest;
  matched: KeyedTable<ComparisonValue>;
  selection: KeyedTable<SelectionValue>;
}

export type PlanResolution =
  | { status: "ready"; plan: PlanResult }
  | { status: "not_evaluated"; missing: ResultKey[] };

function rk(t: PlanTables, k: PlanKey, strategy: string, item?: string): ResultKey {
  return { run: t.matched.run, mode: k.mode, pathway: k.pathway, cost: k.cost, level: Number(k.level), strategy, item };
}

function fractionOf(l: Lookup<ComparisonValue>): Lookup<number> {
  if (l.status === "not_evaluated") return l;
  if (l.value.fraction === null) return { status: "not_evaluated", key: undefined as never, reason: "empty_value" };
  return { status: "found", value: l.value.fraction };
}

/** Resolve a plan to the exported row for exactly that pathway, cost assumption and level. */
export function resolvePlan(t: PlanTables, k: PlanKey): PlanResolution {
  const missing: ResultKey[] = [];
  const gKey = rk(t, k, "greedy");
  const rKey = rk(t, k, "random");
  const g = t.matched.get(gKey);
  const r = t.matched.get(rKey);
  if (g.status !== "found") missing.push(gKey);
  if (r.status !== "found") missing.push(rKey);
  if (g.status !== "found" || r.status !== "found") return { status: "not_evaluated", missing };

  const gv = g.value;
  const rv = r.value;
  const nSelected = gv.nSelected;
  if (gv.fraction === null || gv.totalCost === null || nSelected === null || gv.baselineWeightedDistance === null) {
    return { status: "not_evaluated", missing: [gKey] };
  }
  if (rv.fraction === null || rv.p5 === null || rv.p95 === null || rv.nSeeds === null) {
    return { status: "not_evaluated", missing: [rKey] };
  }

  const steps: SelectionStep[] = [];
  for (let n = 1; n <= nSelected; n++) {
    const sKey = rk(t, k, "greedy", `step:${n}`);
    const s = t.selection.get(sKey);
    if (s.status === "found") steps.push(s.value);
    else missing.push(sKey);
  }
  if (missing.length > 0) return { status: "not_evaluated", missing };

  const fixKey = (l: Lookup<number>, key: ResultKey): Lookup<number> =>
    l.status === "not_evaluated" ? { ...l, key } : l;
  const sKey = rk(t, k, "stratified");
  const cKey = rk(t, k, "coverage_only");
  return {
    status: "ready",
    plan: {
      key: gKey,
      costLabel: "hypothetical",
      period: t.manifest.period ?? null,
      greedy: { nSelected, spend: gv.totalCost, fraction: gv.fraction, steps },
      random: { meanFraction: rv.fraction, p5: rv.p5, p95: rv.p95, nSeeds: rv.nSeeds },
      stratified: fixKey(fractionOf(t.matched.get(sKey)), sKey),
      coverageOnly: fixKey(fractionOf(t.matched.get(cKey)), cKey),
      baselineWeightedDistance: gv.baselineWeightedDistance,
    },
  };
}

/** Random-strategy 5th to 95th percentile as shares of the baseline distance. random.p5/p95 are raw coverage values, so divide once. */
export function randomRange(plan: PlanResult): { lo: number; hi: number } {
  return { lo: plan.random.p5 / plan.baselineWeightedDistance, hi: plan.random.p95 / plan.baselineWeightedDistance };
}
/** Requirement 12.1. */
export function horizonLabel(): string {
  return "Simulation of a 2041 to 2060 network";
}

/** Requirement 4.4: one plain sentence that names the denominator. */
export function reductionSentence(fraction: number, pathwayLabel: string): string {
  const pct = (fraction * 100).toFixed(1);
  return (
    `${pct}% is how much of the production-weighted climate distance the selected counties remove, ` +
    `measured against the starting distance of the ${pathwayLabel} pathway before any new site is added.`
  );
}
