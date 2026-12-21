import { num } from "../../data/csv";
/**
 * Count view of the Trial Planner ("number of new trial sites"). Everything here is read from rows that are already
 * exported (`coverage_vs_budget_table.csv`): a strategy's value at k sites is the row whose `n_selected` equals k.
 * There is no interpolation and no default. A count without an exported row returns `null`, shown as "Not evaluated yet".
 *
 * Random picks have no `n_selected` in the exports (the column is empty), so they have no count view.
 */
export type Row = Record<string, string>;
export interface CountPoint {
  k: number;
  value: number;
}
const sortedUnique = (xs: number[]) => [...new Set(xs)].sort((a, b) => a - b);
/** Site counts the greedy rule was evaluated at for a pathway. These are the only counts the control offers. */
export function greedyCounts(rows: Row[], pathway: string): number[] {
  return sortedUnique(
    rows
      .filter((r) => r.pathway === pathway && r.strategy === "greedy")
      .map((r) => num(r.n_selected))
      .filter((k): k is number => k !== null && k > 0),
  );
}
/** Exported coverage fraction of a strategy at k sites, or null when no exported row has exactly k sites. */
export function valueAtCount(rows: Row[], pathway: string, strategy: string, k: number): number | null {
  const r = rows.find((x) => x.pathway === pathway && x.strategy === strategy && num(x.n_selected) === k);
  return r ? num(r.coverage_fraction_of_baseline_distance) : null;
}
/** Every exported (k, value) pair of a strategy, sorted by k. One pair per distinct k. */
export function seriesByCount(rows: Row[], pathway: string, strategy: string): CountPoint[] {
  const out: CountPoint[] = [];
  for (const k of sortedUnique(
    rows
      .filter((r) => r.pathway === pathway && r.strategy === strategy)
      .map((r) => num(r.n_selected))
      .filter((v): v is number => v !== null),
  )) {
    const value = valueAtCount(rows, pathway, strategy, k);
    if (value !== null) out.push({ k, value });
  }
  return out;
}
/**
 * The exported greedy cell (cost assumption and budget) that selected exactly k counties, so the map, the ranked list
 * and the step rows can be read for it. The greedy order is identical across cost cells only because the costs scale uniformly.
 * States without a trial carry a 1.5x cost multiplier, which changes the order, so a cell is chosen by `costOrder` and not assumed equal to the others. `costOrder` fixes which cell is used when several exist (the first listed wins).
 */
export function cellForCount(
  rows: Row[],
  pathway: string,
  k: number,
  costOrder: string[],
): { cost: string; budget: number } | null {
  const hits = rows
    .filter((r) => r.pathway === pathway && r.strategy === "greedy" && num(r.n_selected) === k)
    .map((r) => ({ cost: r.cost_assumption, budget: Number(r.budget) }))
    .filter((c) => Number.isFinite(c.budget));
  if (hits.length === 0) return null;
  const rank = (c: string) => {
    const i = costOrder.indexOf(c);
    return i < 0 ? costOrder.length : i;
  };
  return hits.sort((a, b) => rank(a.cost) - rank(b.cost) || a.budget - b.budget)[0];
}
