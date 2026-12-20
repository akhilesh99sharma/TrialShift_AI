// Export slugs (paths under outputs/, as listed in showcase_index.json) and the shared hooks
// that more than one route reads, so a metric shown on several pages has one source (Req 18.10).
import { useEffect, useState } from "react";
import {
  csvContract,
  geoContract,
  jsonContract,
  useSlice,
  type GeoFeature,
  type Slice,
} from "./useSlice";
import type { Table } from "./csv";

export const SLUG = {
  summary: "climate_gap/summary_metrics.json",
  gapObserved: "climate_gap/gap_map_observed.geojson",
  gapSsp245: "climate_gap/gap_map_ssp245.geojson",
  gapSsp585: "climate_gap/gap_map_ssp585.geojson",
  countyObserved: "climate_gap/county_gap_observed.geojson",
  countySsp245: "climate_gap/county_gap_ssp245.geojson",
  countySsp585: "climate_gap/county_gap_ssp585.geojson",
  countyClimateProfile: "climate_gap/county_climate_profile.csv",
  countyProduction: "climate_gap/county_production.csv",
  trials: "climate_gap/trial_map.geojson",
  candidates: "climate_gap/candidate_regions.csv",
  covBudget: "exports/tables/coverage_vs_budget_table.csv",
  selected: "allocation/selected_counties.csv",
  assumptions: "allocation/assumptions.json",
  modelCmp: "exports/tables/model_comparison_table.csv",
  calibration: "exports/tables/calibration_table.csv",
  methods: "exports/methods_descriptions.json",
  limitations: "prediction/limitations.json",
  figRetro: "allocation/figures/retrospective_mae_spearman.svg",
  figPca: "climate_gap/figures/climate_space_explanatory.svg",
  figCal: "prediction/figures/calibration.svg",
} as const;

export interface SummaryBlock {
  n_regions: number;
  share_above_weighted: number;
  gap_score_weighted: number;
  share_above_unweighted: number;
  gap_score_unweighted: number;
}
export interface Summary {
  threshold: number;
  observed_baseline: SummaryBlock;
  scenario_models: Record<string, SummaryBlock>;
}

const BLOCK_KEYS: (keyof SummaryBlock)[] = [
  "n_regions",
  "share_above_weighted",
  "gap_score_weighted",
  "share_above_unweighted",
  "gap_score_unweighted",
];

function checkBlock(b: unknown): SummaryBlock {
  const o = b as Record<string, unknown>;
  for (const k of BLOCK_KEYS) {
    if (typeof o?.[k] !== "number") throw new Error(`summary block missing ${k}`);
  }
  return o as unknown as SummaryBlock;
}

const summaryContract = (raw: unknown): Summary => {
  const s = jsonContract<Record<string, unknown>>(["threshold", "observed_baseline", "scenario_models"])(raw);
  const models = s.scenario_models as Record<string, unknown>;
  const out: Record<string, SummaryBlock> = {};
  for (const [k, v] of Object.entries(models)) out[k] = checkBlock(v);
  if (Object.keys(out).length === 0) throw new Error("no scenario models");
  return {
    threshold: s.threshold as number,
    observed_baseline: checkBlock(s.observed_baseline),
    scenario_models: out,
  };
};

export const useSummary = (): Slice<Summary> => useSlice(SLUG.summary, summaryContract);

export const COV_COLS = [
  "pathway",
  "cost_assumption",
  "cost_value",
  "cost_label",
  "budget",
  "strategy",
  "coverage_fraction_of_baseline_distance",
];
const covContract = csvContract(COV_COLS);
export const useCovBudget = (): Slice<Table> => useSlice(SLUG.covBudget, covContract);

export const MODEL_COLS = [
  "partition",
  "model",
  "role",
  "feature_information_label",
  "mae",
  "rmse",
  "r2",
];
const modelContract = csvContract(MODEL_COLS);
export const useModelComparison = (): Slice<Table> => useSlice(SLUG.modelCmp, modelContract);

export function geo(required: string[]) {
  return geoContract(required);
}
export type { GeoFeature };

export interface IndexEntry {
  path: string;
  files: string[];
  manifest: string;
  evidence_type: string;
  status: string;
  run_id: string;
  generated_at: string;
}

/** The copy index written by build_showcase_data.py. Only entries it lists are cleared (D-022). */
export function useIndex(): { status: "loading" | "failed" | "ready"; entries: IndexEntry[] } {
  const [s, setS] = useState<{ status: "loading" | "failed" | "ready"; entries: IndexEntry[] }>({
    status: "loading",
    entries: [],
  });
  useEffect(() => {
    let live = true;
    fetch(`${import.meta.env.BASE_URL}data/showcase_index.json`)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then((j: { entries?: IndexEntry[] }) => {
        if (!live) return;
        if (!Array.isArray(j.entries) || j.entries.length === 0) throw new Error("empty index");
        setS({ status: "ready", entries: j.entries.filter((e) => e.status === "computed") });
      })
      .catch(() => live && setS({ status: "failed", entries: [] }));
    return () => {
      live = false;
    };
  }, []);
  return s;
}

export function dataUrl(slug: string): string {
  return `${import.meta.env.BASE_URL}data/${slug}`;
}
