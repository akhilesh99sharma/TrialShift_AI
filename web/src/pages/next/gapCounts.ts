import type { Table } from "../../data/csv";
/** Export that the Own_Gap and Marginal_Contribution counts are computed from. */
export const GAP_COUNTS_SLUG = "climate_gap/coverage_projected.csv";
export const GAP_COUNTS_COLUMNS = ["region_id", "pathway", "model", "above_threshold"];
/** The four model x pathway combinations. The ensemble-mean rows are a summary, not a fifth projection. */
export const ENSEMBLE_MODEL = "ensemble_mean";
export interface GapCounts {
  eligible: number;
  flaggedAny: number;
  flaggedAll: number;
  combinations: number;
}
/** Counts computed from the rows of the projected-coverage export. Nothing here is a constant. */
export function gapCounts(rows: Record<string, string>[]): GapCounts {
  const eligible = new Set<string>();
  const combos = new Set<string>();
  const flagged = new Map<string, Set<string>>();
  for (const r of rows) {
    if (r.model === ENSEMBLE_MODEL) continue;
    const combo = `${r.model}|${r.pathway}`;
    eligible.add(r.region_id);
    combos.add(combo);
    if (Number(r.above_threshold) > 0) {
      const s = flagged.get(r.region_id) ?? new Set<string>();
      s.add(combo);
      flagged.set(r.region_id, s);
    }
  }
  let all = 0;
  for (const s of flagged.values()) if (s.size === combos.size) all += 1;
  return { eligible: eligible.size, flaggedAny: flagged.size, flaggedAll: all, combinations: combos.size };
}
export const gapCountsOf = (t: Table) => gapCounts(t.rows);