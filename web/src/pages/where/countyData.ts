// County-level exports behind the production layer, the climate profile, the compare table and the county report
// (task 26.3, Req 28.3 to 28.7). Every value is read from the served exports; only formatting lives here.
import { useMemo } from "react";
import { num, type Table } from "../../data/csv";
import { SLUG } from "../../data/exports";
import type { Manifest } from "../../data/loadExport";
import { csvContract, useSlice, type Slice } from "../../data/useSlice";
import type { Shapes } from "../../ui";

export const PRODUCTION_KEY = "production_bu_mean_annual";

export interface ClimateVar {
  key: "tmax_mean" | "tmin_mean" | "precip_total" | "gdd_monthly_approx";
  label: string;
  /** Digits after the decimal point when shown (format only). */
  digits: number;
}

export const CLIMATE_VARS: ClimateVar[] = [
  { key: "tmax_mean", label: "Season maximum temperature", digits: 2 },
  { key: "tmin_mean", label: "Season minimum temperature", digits: 2 },
  { key: "precip_total", label: "Season rainfall", digits: 1 },
  { key: "gdd_monthly_approx", label: "Growing degree days", digits: 0 },
];

export const PATHWAYS = [
  { id: "ssp245", label: "SSP245" },
  { id: "ssp585", label: "SSP585" },
] as const;
export type PathwayId = (typeof PATHWAYS)[number]["id"];

const PROFILE_COLS = [
  "fips",
  "county_name",
  "state",
  ...CLIMATE_VARS.map((v) => v.key),
  ...CLIMATE_VARS.flatMap((v) => PATHWAYS.map((p) => `delta_${v.key}_${p.id}`)),
  "evidence_observed",
  "evidence_change",
];
const PRODUCTION_COLS = ["fips", "county_name", "state", PRODUCTION_KEY, "n_years_published", "production_weight_normalized"];

/** Unit text of one climate variable, read from the manifest `units` sentence ("tmax_mean degC; ... precip_total mm per season;"). */
export function unitFromManifest(m: Manifest | null | undefined, key: string): string | null {
  const text = m?.units;
  if (!text) return null;
  const hit = new RegExp(`${key} ([A-Za-z][A-Za-z-]*(?: per [a-z]+)?)(?=[;.])`).exec(text);
  return hit ? hit[1] : null;
}

/** Unit text of the production measure, read from the manifest ("production_bu_mean_annual in bushels per year (..."). */
export function productionUnit(m: Manifest | null | undefined): string {
  const hit = m?.units ? /production_bu_mean_annual in ([a-z ]+?)(?= \(|;|\.|$)/.exec(m.units) : null;
  return hit ? hit[1] : "bushels per year";
}

export const fmtBushels = (n: number) => n.toLocaleString("en-US", { maximumFractionDigits: 0 });

/** One climate value for display. `signed` adds "+" to positive numbers (a change). Null is "Not evaluated yet". */
export function fmtClimate(v: number | null, digits: number, signed: boolean): string {
  if (v === null) return "Not evaluated yet";
  const s = v.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
  return signed && v > 0 ? `+${s}` : s;
}

export interface CountyRow {
  fips: string;
  name: string;
  state: string;
  raw: Record<string, string>;
}

export interface CountyTables {
  profile: Slice<Table>;
  production: Slice<Table>;
  profileByFips: Map<string, CountyRow>;
  productionByFips: Map<string, CountyRow>;
  /** Analysis counties in the climate profile export, for the compare search. */
  countyList: CountyRow[];
}

function index(t: Slice<Table>): Map<string, CountyRow> {
  const m = new Map<string, CountyRow>();
  if (t.status !== "ready") return m;
  for (const r of t.data.rows) m.set(r.fips, { fips: r.fips, name: r.county_name, state: r.state, raw: r });
  return m;
}

export function useCountyTables(): CountyTables {
  const profile = useSlice(SLUG.countyClimateProfile, csvContract(PROFILE_COLS));
  const production = useSlice(SLUG.countyProduction, csvContract(PRODUCTION_COLS));
  const profileByFips = useMemo(() => index(profile), [profile]);
  const productionByFips = useMemo(() => index(production), [production]);
  const countyList = useMemo(() => [...profileByFips.values()], [profileByFips]);
  return { profile, production, profileByFips, productionByFips, countyList };
}

/** Production per county as a number (null where no value is published). */
export function productionOf(row: CountyRow | undefined): number | null {
  return row ? num(row.raw[PRODUCTION_KEY]) : null;
}

/** The shapes with the mean annual production joined by FIPS, so the map can colour by it. Counties without a row get null. */
export function withProduction(shapes: Shapes | null | undefined, byFips: Map<string, CountyRow>, ready: boolean): Shapes | null {
  if (!shapes) return null;
  if (!ready) return shapes;
  return {
    ...shapes,
    features: shapes.features.map((f) => ({
      ...f,
      properties: { ...f.properties, [PRODUCTION_KEY]: productionOf(byFips.get(String(f.properties?.region_id))) },
    })),
  } as Shapes;
}

/** `hash` with one query parameter set, or removed when `value` is null. The route and the in-page anchor are kept. */
export function hashWithParam(hash: string, name: string, value: string | null): string {
  const base = hash.startsWith("#") ? hash : `#${hash}`;
  const hashAt = base.indexOf("#", 1);
  const anchor = hashAt >= 0 ? base.slice(hashAt) : "";
  const head = hashAt >= 0 ? base.slice(0, hashAt) : base;
  const q = head.indexOf("?");
  const route = q >= 0 ? head.slice(0, q) : head;
  const params = new URLSearchParams(q >= 0 ? head.slice(q + 1) : "");
  if (value === null) params.delete(name);
  else params.set(name, value);
  const qs = params.toString();
  return `${route}${qs ? `?${qs}` : ""}${anchor}`;
}
