import { useEffect, useState } from "react";
import type { Feature, FeatureCollection, Geometry } from "geojson";
import { loadExport } from "../../data/loadExport";
import { boundsOfFeatures, LOWER_48, type Bounds } from "./geo";

export type BgCollection = FeatureCollection<Geometry, Record<string, unknown> | null>;

export interface BgCounty {
  fips: string;
  name: string;
  stateAbbr: string;
  stateFips: string;
  inAnalysis: boolean;
  feature: Feature<Geometry, Record<string, unknown> | null>;
}

export interface BgState {
  fips: string;
  abbr: string;
  name: string;
  bounds: Bounds;
}

/** Every U.S. county outline and the state borders, loaded once from the local exports. */
export interface Background {
  counties: BgCollection;
  states: BgCollection;
  byFips: Map<string, BgCounty>;
  list: BgCounty[];
  stateList: BgState[];
}

const COUNTIES_SLUG = "exports/us_counties.json";
const STATES_SLUG = "exports/us_states.json";

function asCollection(raw: unknown): BgCollection {
  const fc = raw as BgCollection | null;
  if (!fc || fc.type !== "FeatureCollection" || !Array.isArray(fc.features) || fc.features.length === 0) {
    throw new Error("expected a non-empty FeatureCollection");
  }
  return fc;
}

async function build(): Promise<Background | null> {
  try {
    const [c, s] = await Promise.all([loadExport(COUNTIES_SLUG), loadExport(STATES_SLUG)]);
    if (!c.ok) return null;
    const counties = asCollection(c.data);
    const states: BgCollection = s.ok ? asCollection(s.data) : { type: "FeatureCollection", features: [] };
    const list: BgCounty[] = [];
    for (const f of counties.features) {
      const p = f.properties ?? {};
      if (typeof p.fips !== "string") continue;
      list.push({
        fips: p.fips,
        name: String(p.name ?? "County"),
        stateAbbr: String(p.state_abbr ?? ""),
        stateFips: String(p.state_fips ?? ""),
        inAnalysis: p.in_analysis === true,
        feature: f,
      });
    }
    const byFips = new Map(list.map((x) => [x.fips, x]));
    const stateList: BgState[] = states.features
      .map((f) => {
        const p = f.properties ?? {};
        return {
          fips: String(p.state_fips ?? ""),
          abbr: String(p.state_abbr ?? ""),
          name: String(p.name ?? ""),
          bounds: boundsOfFeatures([f], LOWER_48, true),
        };
      })
      .filter((x) => x.fips !== "" && x.name !== "")
      .sort((a, b) => a.name.localeCompare(b.name));
    return { counties, states, byFips, list, stateList };
  } catch {
    return null;
  }
}

let cache: Promise<Background | null> | null = null;
function loadBackground(): Promise<Background | null> {
  if (!cache) cache = build();
  return cache;
}

/** The county and state background layers. `null` while loading, when disabled or when the files are unavailable. */
export function useMapBackground(enabled: boolean): Background | null {
  const [bg, setBg] = useState<Background | null>(null);
  useEffect(() => {
    if (!enabled) return;
    let live = true;
    void loadBackground().then((b) => {
      if (live) setBg(b);
    });
    return () => {
      live = false;
    };
  }, [enabled]);
  return enabled ? bg : null;
}
