// Share and count derivations for the climate-gap pages. Every number comes from summary_metrics.json.
import type { Summary } from "../../data/exports";

export const SHARE_LABEL = "Share of study-area maize production in counties above the climate distance cutoff";

export const WEIGHT_NOTE =
  "Weights use 1995 to 2014 production. Future values are exposure under fixed weights, not an estimate of lost yield.";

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

interface CountSource {
  n_regions: number;
  share_above_unweighted: number;
}

/**
 * Count of counties above the cutoff. The export rounds the share to 6 decimals, so share * n can be off
 * an integer by up to 0.5e-6 * n (0.00045 for 50 of 997). The count is reported only inside that bound.
 */
export function unweightedCount(s: { observed_baseline: CountSource }): { n: number; of: number } | null {
  const b = s.observed_baseline;
  const raw = b.share_above_unweighted * b.n_regions;
  const n = Math.round(raw);
  if (!Number.isFinite(raw) || Math.abs(raw - n) > 0.5e-6 * b.n_regions + 1e-9) return null;
  return { n, of: b.n_regions };
}

/** Mean of the per-model weighted shares for one pathway, plus the historical weighted share. */
export function projectedMeans(s: Summary): { ssp245: number; ssp585: number; historical: number } | null {
  const a = scenarioShare(s, "ssp245");
  const b = scenarioShare(s, "ssp585");
  if (!a || !b) return null;
  return { ssp245: a.mean, ssp585: b.mean, historical: s.observed_baseline.share_above_weighted };
}

/** Sentence on what the percentile fixes. The count is read from the summary, never typed in. */
export function percentileSentence(s: { observed_baseline: CountSource }): string | null {
  const c = unweightedCount(s);
  if (!c) return null;
  return `The percentile sets the unweighted share of counties near 5% (${c.n} of ${c.of} counties).`;
}
