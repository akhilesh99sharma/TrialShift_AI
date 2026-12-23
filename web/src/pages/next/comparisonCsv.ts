// CSV of the exploratory paired-scenario comparison (Requirement 3.10 to 3.12).
// Pure: builds text only. The caller creates the Blob and the download.
import { toCsv } from "../../data/csv";
import type { Comparison, CountyPoint, Scenario } from "./pairing";

export const COMPARISON_CSV_HEADER = [
  "region_id",
  "county",
  "state",
  "membership",
  "nearest_distance_km",
  "within_selected_distance",
] as const;

/** One-line description of a Scenario, e.g. "pathway ssp245, cost medium, budget 20". */
export function scenarioText(s: Scenario): string {
  return `pathway ${s.pathway}, cost ${s.cost}, budget ${s.budget}`;
}

/**
 * Records: a metadata record, the column header, then one record per county of either Scenario
 * (A only, B only, then both). `overlapCounties` supplies names for the overlap rows; without it
 * those rows carry the region_id only.
 */
export function comparisonCsv(
  c: Comparison,
  a: Scenario,
  b: Scenario,
  km: number,
  overlapCounties: readonly CountyPoint[] = [],
): string {
  const byId = new Map(overlapCounties.map((x) => [x.id, x]));
  const status = (d: number | null) => (d === null ? "not computed" : d <= km ? "within" : "beyond");
  const side = (xs: Comparison["aOnly"], label: string) =>
    xs.map(({ c: county, km: d }) => [county.id, county.name, county.state, label, d === null ? "" : String(d), status(d)]);
  const both = c.overlap.map((id) => {
    const county = byId.get(id);
    return [id, county?.name ?? "", county?.state ?? "", "both", "0", "overlap"];
  });
  const meta = [
    "Exploratory paired-scenario comparison (climate suitability only, operational status not assessed; not a recommendation)",
    `Scenario A: ${scenarioText(a)}`,
    `Scenario B: ${scenarioText(b)}`,
    `Distance control: ${km} km`,
  ];
  return toCsv([meta, [...COMPARISON_CSV_HEADER], ...side(c.aOnly, "A only"), ...side(c.bOnly, "B only"), ...both]);
}
