// Keyed lookup for exported result tables (design C9, Requirements 7.1 to 7.4).
// Values are found by ResultKey, never by row position, and an absent key is "not_evaluated".
import { num } from "./csv";
import type { Manifest } from "./loadExport";

export type Mode = "budget" | "count";

export interface ResultKey {
  run: string;
  mode: Mode;
  pathway: string;
  cost: string;
  level: number;
  strategy: string;
  item?: string;
}

/** run|mode|pathway|cost|level|strategy|item ; level normalised with Number(). */
export function keyString(k: ResultKey): string {
  return [k.run, k.mode, k.pathway, k.cost, String(Number(k.level)), k.strategy, k.item ?? ""].join("|");
}

export class DuplicateKeyError extends Error {
  readonly key: ResultKey;
  readonly rows: [number, number];
  constructor(key: ResultKey, rows: [number, number]) {
    super(`duplicate result key ${keyString(key)} at rows ${rows[0]} and ${rows[1]}`);
    this.name = "DuplicateKeyError";
    this.key = key;
    this.rows = rows;
  }
}

export class ManifestMismatchError extends Error {
  readonly field: "run" | "pathway" | "cost" | "mode";
  readonly row: number;
  readonly expected: string;
  readonly actual: string;
  constructor(field: "run" | "pathway" | "cost" | "mode", row: number, expected: string, actual: string) {
    super(`row ${row}: ${field} "${actual}" does not match the manifest (${expected})`);
    this.name = "ManifestMismatchError";
    this.field = field;
    this.row = row;
    this.expected = expected;
    this.actual = actual;
  }
}

export class MalformedRowError extends Error {
  readonly row: number;
  readonly column: string;
  constructor(row: number, column: string) {
    super(`row ${row}: missing or malformed column "${column}"`);
    this.name = "MalformedRowError";
    this.row = row;
    this.column = column;
  }
}

export type Lookup<V> =
  | { status: "found"; value: V }
  | { status: "not_evaluated"; key: ResultKey; reason: "no_row" | "empty_value" };

export interface KeyedTable<V> {
  readonly run: string;
  get(key: ResultKey): Lookup<V>;
  keys(): ResultKey[];
  readonly size: number;
}

export interface BuildContext<V> {
  manifest: Manifest;
  mode: Mode;
  declared: { pathways: readonly string[]; costs: readonly string[] };
  /** Row index is 0-based over data rows. Throws MalformedRowError for unusable key columns. */
  toKey(row: Record<string, string>, index: number): Omit<ResultKey, "run">;
  /** null means an empty exported value. */
  toValue(row: Record<string, string>): V | null;
  /** The row's own run_id column, when the file has one. */
  rowRun?(row: Record<string, string>): string | null;
}

export function buildKeyedTable<V>(rows: Record<string, string>[], ctx: BuildContext<V>): KeyedTable<V> {
  const run = ctx.manifest.run_id;
  const map = new Map<string, { key: ResultKey; value: V | null; row: number }>();
  rows.forEach((row, index) => {
    const partial = ctx.toKey(row, index);
    const own = ctx.rowRun ? ctx.rowRun(row) : null;
    if (own !== null && own !== run) throw new ManifestMismatchError("run", index, run, own);
    if (!ctx.declared.pathways.includes(partial.pathway)) {
      throw new ManifestMismatchError("pathway", index, ctx.declared.pathways.join(","), partial.pathway);
    }
    if (!ctx.declared.costs.includes(partial.cost)) {
      throw new ManifestMismatchError("cost", index, ctx.declared.costs.join(","), partial.cost);
    }
    if (partial.mode !== ctx.mode) throw new ManifestMismatchError("mode", index, ctx.mode, partial.mode);
    const key: ResultKey = { run, ...partial };
    const ks = keyString(key);
    const prior = map.get(ks);
    if (prior) throw new DuplicateKeyError(key, [prior.row, index]);
    map.set(ks, { key, value: ctx.toValue(row), row: index });
  });
  return {
    run,
    get(key: ResultKey): Lookup<V> {
      const hit = map.get(keyString(key));
      if (!hit) return { status: "not_evaluated", key, reason: "no_row" };
      if (hit.value === null) return { status: "not_evaluated", key, reason: "empty_value" };
      return { status: "found", value: hit.value };
    },
    keys: () => Array.from(map.values()).map((e) => e.key),
    get size() {
      return map.size;
    },
  };
}

// ---------------------------------------------------------------- adapters

export interface Declared {
  pathways: readonly string[];
  costs: readonly string[];
}

/** Pathways from Manifest.scenario ("ssp245,ssp585"); costs from assumptions.json cost_assumptions. */
export function declaredFor(manifest: Manifest, assumptions: unknown): Declared {
  const pathways = (manifest.scenario ?? "")
    .split(",")
    .map((s) => s.trim())
    .filter((s) => s !== "");
  const ca = (assumptions as { cost_assumptions?: Record<string, unknown> } | null)?.cost_assumptions;
  return { pathways, costs: ca && typeof ca === "object" ? Object.keys(ca) : [] };
}

function text(row: Record<string, string>, col: string, index: number): string {
  const v = row[col];
  if (v === undefined || v === "") throw new MalformedRowError(index, col);
  return v;
}

function level(row: Record<string, string>, col: string, index: number): number {
  const v = num(row[col]);
  if (v === null) throw new MalformedRowError(index, col);
  return v;
}

export interface ComparisonValue {
  /** coverage_fraction_of_baseline_distance */
  fraction: number | null;
  coverage: number | null;
  p5: number | null;
  p95: number | null;
  nSeeds: number | null;
  nSelected: number | null;
  totalCost: number | null;
  baselineWeightedDistance: number | null;
}

function comparisonValue(row: Record<string, string>): ComparisonValue | null {
  const fraction = num(row.coverage_fraction_of_baseline_distance);
  if (fraction === null) return null;
  return {
    fraction,
    coverage: num(row.coverage),
    p5: num(row.coverage_p5),
    p95: num(row.coverage_p95),
    nSeeds: num(row.n_seeds),
    nSelected: num(row.n_selected),
    totalCost: num(row.total_cost),
    baselineWeightedDistance: num(row.baseline_weighted_distance),
  };
}

/** Legacy matched_budget_comparison.csv: no run_id column, run from the Manifest, costs from assumptions.json. */
export function matchedAdapter(
  rows: Record<string, string>[],
  manifest: Manifest,
  assumptions: unknown,
): KeyedTable<ComparisonValue> {
  return buildKeyedTable(rows, {
    manifest,
    mode: "budget",
    declared: declaredFor(manifest, assumptions),
    toKey: (r, i) => ({
      mode: "budget",
      pathway: text(r, "pathway", i),
      cost: text(r, "cost_assumption", i),
      level: level(r, "budget", i),
      strategy: text(r, "strategy", i),
    }),
    toValue: comparisonValue,
  });
}

/** equal_cost_comparison.csv: run_id column must equal the Manifest run; cost is the unit cost. */
export function equalCostAdapter(
  rows: Record<string, string>[],
  manifest: Manifest,
  assumptions: unknown,
): KeyedTable<ComparisonValue> {
  const base = declaredFor(manifest, assumptions);
  return buildKeyedTable(rows, {
    manifest,
    mode: "count",
    declared: { pathways: base.pathways, costs: ["unit"] },
    rowRun: (r) => (r.run_id === undefined ? null : r.run_id),
    toKey: (r, i) => ({
      mode: "count",
      pathway: text(r, "pathway", i),
      cost: text(r, "cost_assumption", i),
      level: level(r, "budget", i),
      strategy: text(r, "strategy", i),
    }),
    toValue: comparisonValue,
  });
}

export interface SelectionValue {
  step: number;
  regionId: string;
  regionName: string;
  state: string;
  marginalGain: number | null;
  cumulativeCoverage: number | null;
  candidateCost: number | null;
  row: Record<string, string>;
}

/** selected_counties.csv and equal_cost_selection.csv, keyed with item = "step:{n}". */
export function selectionAdapter(
  rows: Record<string, string>[],
  manifest: Manifest,
  assumptions: unknown,
  mode: Mode = "budget",
): KeyedTable<SelectionValue> {
  const base = declaredFor(manifest, assumptions);
  return buildKeyedTable(rows, {
    manifest,
    mode,
    declared: { pathways: base.pathways, costs: mode === "count" ? ["unit"] : base.costs },
    rowRun: (r) => (r.run_id === undefined ? null : r.run_id),
    toKey: (r, i) => ({
      mode,
      pathway: text(r, "pathway", i),
      cost: text(r, "cost_assumption", i),
      level: level(r, "budget", i),
      strategy: r.strategy && r.strategy !== "" ? r.strategy : "greedy",
      item: `step:${level(r, "step", i)}`,
    }),
    toValue: (r) => ({
      step: Number(r.step),
      regionId: r.region_id ?? "",
      regionName: r.region_name ?? "",
      state: r.state ?? "",
      marginalGain: num(r.marginal_gain),
      cumulativeCoverage: num(r.cumulative_coverage),
      candidateCost: num(r.candidate_cost),
      row: r,
    }),
  });
}
