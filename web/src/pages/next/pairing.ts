// Exploratory paired-scenario comparison (Confirmed Definitions B).
// Pure functions over rows of allocation/selected_counties.csv. Nothing here is a forecast.

/** A Scenario is exactly pathway, cost assumption and budget. Other fields are ignored. */
export interface Scenario {
  pathway: string;
  cost: string;
  budget: number;
}
export interface CountyPoint {
  id: string;
  name: string;
  state: string;
  lat: number;
  lon: number;
}

/**
 * Mean Earth radius in km (IUGG, 6371.0088). The haversine formula treats the Earth as a sphere,
 * which is adequate for county centroids compared at 50, 100 and 150 km.
 */
export const EARTH_RADIUS_KM = 6371.0088;

export const REQUIRED_ALLOCATION_COLUMNS = ["pathway", "cost_assumption", "budget", "step", "region_id", "lat", "lon"] as const;

export function scenarioKey(s: Scenario): string {
  return `${s.pathway}|${s.cost}|${s.budget}`;
}

function scenarioOfRow(r: Record<string, string>): Scenario {
  return { pathway: r.pathway ?? "", cost: r.cost_assumption ?? "", budget: Number(r.budget) };
}

/** Distinct Scenarios present in the export, in first-seen order. */
export function scenariosOf(rows: Record<string, string>[]): Scenario[] {
  const seen = new Map<string, Scenario>();
  for (const r of rows) {
    const s = scenarioOfRow(r);
    const k = scenarioKey(s);
    if (!seen.has(k)) seen.set(k, s);
  }
  return [...seen.values()];
}

/** Distinct counties (by region_id) of one Scenario, in first-seen order. Rows are selection steps. */
export function countiesOf(rows: Record<string, string>[], s: Scenario): CountyPoint[] {
  const key = scenarioKey(s);
  const seen = new Map<string, CountyPoint>();
  for (const r of rows) {
    if (scenarioKey(scenarioOfRow(r)) !== key) continue;
    const id = r.region_id;
    if (id === undefined || id === "" || seen.has(id)) continue;
    seen.set(id, { id, name: r.region_name ?? "", state: r.state ?? "", lat: Number(r.lat), lon: Number(r.lon) });
  }
  return [...seen.values()];
}

/** Great-circle distance in km (haversine, radius EARTH_RADIUS_KM). Unrounded. */
export function greatCircleKm(a: CountyPoint, b: CountyPoint): number {
  const rad = Math.PI / 180;
  const dLat = (b.lat - a.lat) * rad;
  const dLon = (b.lon - a.lon) * rad;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(dLon / 2) ** 2;
  return 2 * EARTH_RADIUS_KM * Math.asin(Math.min(1, Math.sqrt(h)));
}

export interface Comparison {
  /** region_id present in both Scenarios (exact match). Their distance is 0. */
  overlap: string[];
  /** Counties only in A; km is the rounded (1 km) distance to the nearest county of B, null when B is empty. */
  aOnly: { c: CountyPoint; km: number | null }[];
  bOnly: { c: CountyPoint; km: number | null }[];
  /** Both sides hold the same non-empty set of counties. */
  sameScenario: boolean;
  /** "A" when A has no counties (checked first), "B" when only B has none. */
  emptySide: "A" | "B" | null;
}

function nearestKm(c: CountyPoint, others: CountyPoint[]): number {
  let best = Infinity;
  for (const o of others) best = Math.min(best, greatCircleKm(c, o));
  return Math.round(best);
}

/** Compares two county lists. O(n*m), which is adequate: a Scenario has at most its budget in counties. */
export function compareScenarios(a: CountyPoint[], b: CountyPoint[]): Comparison {
  const aIds = new Set(a.map((c) => c.id));
  const bIds = new Set(b.map((c) => c.id));
  const overlap = [...aIds].filter((id) => bIds.has(id));
  const emptySide = a.length === 0 ? "A" : b.length === 0 ? "B" : null;
  const sameScenario = emptySide === null && aIds.size === bIds.size && overlap.length === aIds.size;
  const side = (from: CountyPoint[], other: CountyPoint[], otherIds: Set<string>) =>
    from
      .filter((c) => !otherIds.has(c.id))
      .map((c) => ({ c, km: emptySide === null ? nearestKm(c, other) : null }));
  return { overlap, aOnly: side(a, b, bIds), bOnly: side(b, a, aIds), sameScenario, emptySide };
}

/**
 * Counties per Scenario whose rounded nearest distance is at most `km` (inclusive).
 * Overlaps are excluded and reported separately in `overlap`.
 */
export function withinCounts(c: Comparison, km: 50 | 100 | 150): { a: number; b: number; overlap: number } {
  const n = (xs: Comparison["aOnly"]) => xs.filter((x) => x.km !== null && x.km <= km).length;
  return { a: n(c.aOnly), b: n(c.bOnly), overlap: c.overlap.length };
}

const finiteText = (s: string | undefined) => typeof s === "string" && s.trim() !== "" && Number.isFinite(Number(s));

/**
 * Structure and range checks of selected_counties.csv. Returns every failed check as
 * "<export>: row <n>: <check>" (row is the 1-based data row; 0 for whole-file checks).
 * `columns` defaults to the keys of the first row.
 */
export function validateAllocation(
  rows: Record<string, string>[],
  name = "allocation/selected_counties.csv",
  columns?: string[],
): { ok: true } | { ok: false; errors: string[] } {
  const cols = columns ?? Object.keys(rows[0] ?? {});
  const missing = REQUIRED_ALLOCATION_COLUMNS.filter((c) => !cols.includes(c));
  if (missing.length > 0) return { ok: false, errors: [`${name}: row 0: missing column ${missing.join(", ")}`] };
  if (rows.length === 0) return { ok: false, errors: [`${name}: row 0: no rows`] };
  const errors: string[] = [];
  const seen = new Set<string>();
  rows.forEach((r, i) => {
    const where = `${name}: row ${i + 1}`;
    if (!finiteText(r.budget)) errors.push(`${where}: budget must be a finite number`);
    if (!finiteText(r.lat)) errors.push(`${where}: lat must be a finite number`);
    else if (Number(r.lat) < -90 || Number(r.lat) > 90) errors.push(`${where}: lat must be between -90 and 90`);
    if (!finiteText(r.lon)) errors.push(`${where}: lon must be a finite number`);
    else if (Number(r.lon) < -180 || Number(r.lon) > 180) errors.push(`${where}: lon must be between -180 and 180`);
    if (r.region_id === undefined || r.region_id === "") {
      errors.push(`${where}: region_id is empty`);
      return;
    }
    // Rows are selection steps, so a county repeated within a Scenario is a duplicate.
    const key = `${scenarioKey(scenarioOfRow(r))}|${r.region_id}`;
    if (seen.has(key)) errors.push(`${where}: duplicate region_id ${r.region_id} within scenario ${scenarioKey(scenarioOfRow(r))}`);
    seen.add(key);
  });
  return errors.length === 0 ? { ok: true } : { ok: false, errors };
}
