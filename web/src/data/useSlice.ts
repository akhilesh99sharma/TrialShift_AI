// Loads one export through loadExport, applies a data contract check, and shares results
// between routes so a metric shown on several pages comes from one load (Req 17.4, 18.8, 18.10).
import { useEffect, useRef, useState } from "react";
import { loadExport, type LoadResult, type Manifest } from "./loadExport";
import { parseCsv, type Table } from "./csv";

export type Slice<T> =
  | { status: "loading" }
  | { status: "ready"; manifest: Manifest; data: T }
  | { status: "unavailable"; reason: string; manifest: Manifest | null };

const cache = new Map<string, Promise<LoadResult>>();

function cached(slug: string): Promise<LoadResult> {
  let p = cache.get(slug);
  if (!p) {
    p = loadExport(slug);
    cache.set(slug, p);
  }
  return p;
}

/** Fetch a manifest and payload and run `parse`; a throw from `parse` marks the slice unavailable. */
export function useSlice<T>(slug: string | null, parse: (raw: unknown) => T): Slice<T> {
  const parseRef = useRef(parse);
  parseRef.current = parse;
  const [state, setState] = useState<Slice<T>>({ status: "loading" });
  useEffect(() => {
    let live = true;
    if (slug === null) {
      setState({ status: "unavailable", reason: "no export for this slice", manifest: null });
      return;
    }
    setState({ status: "loading" });
    cached(slug).then((res) => {
      if (!live) return;
      if (!res.ok) {
        setState({ status: "unavailable", reason: res.reason, manifest: res.manifest });
        return;
      }
      if (res.manifest.evidence_type === "ILLUSTRATIVE") {
        // Demo fixtures never appear in the research view (Req 17.11).
        setState({ status: "unavailable", reason: "demo fixture", manifest: res.manifest });
        return;
      }
      try {
        setState({ status: "ready", manifest: res.manifest, data: parseRef.current(res.data) });
      } catch (e) {
        setState({
          status: "unavailable",
          reason: `data contract check failed: ${e instanceof Error ? e.message : String(e)}`,
          manifest: res.manifest,
        });
      }
    });
    return () => {
      live = false;
    };
  }, [slug]);
  return state;
}

/** Contract: CSV text with every required column and at least one row. */
export function csvContract(required: string[]): (raw: unknown) => Table {
  return (raw) => {
    if (typeof raw !== "string") throw new Error("expected CSV text");
    const t = parseCsv(raw);
    const missing = required.filter((c) => !t.columns.includes(c));
    if (missing.length > 0) throw new Error(`missing columns: ${missing.join(", ")}`);
    if (t.rows.length === 0) throw new Error("no rows");
    return t;
  };
}

export interface GeoFeature {
  geometry: { type: string; coordinates: number[] };
  properties: Record<string, unknown>;
}

/** Contract: GeoJSON FeatureCollection of Points, each with the required properties. */
export function geoContract(required: string[]): (raw: unknown) => GeoFeature[] {
  return (raw) => {
    const fc = raw as { type?: string; features?: GeoFeature[] };
    if (!fc || fc.type !== "FeatureCollection" || !Array.isArray(fc.features)) {
      throw new Error("expected a FeatureCollection");
    }
    if (fc.features.length === 0) throw new Error("no features");
    for (const f of fc.features) {
      const ok =
        f.geometry?.type === "Point" &&
        Array.isArray(f.geometry.coordinates) &&
        f.geometry.coordinates.length >= 2 &&
        required.every((k) => f.properties && k in f.properties);
      if (!ok) throw new Error("feature does not match the contract");
    }
    return fc.features;
  };
}

/** Contract: parsed JSON object with the required top-level keys. */
export function jsonContract<T>(required: string[]): (raw: unknown) => T {
  return (raw) => {
    if (typeof raw !== "object" || raw === null) throw new Error("expected a JSON object");
    const missing = required.filter((k) => !(k in (raw as Record<string, unknown>)));
    if (missing.length > 0) throw new Error(`missing keys: ${missing.join(", ")}`);
    return raw as T;
  };
}

/** Contract: parsed JSON array of strings. */
export function stringListContract(raw: unknown): string[] {
  if (!Array.isArray(raw) || raw.length === 0 || !raw.every((x) => typeof x === "string")) {
    throw new Error("expected a non-empty list of strings");
  }
  return raw;
}

/** Contract: image export, loadExport returns its URL. */
export function urlContract(raw: unknown): string {
  if (typeof raw !== "string" || raw === "") throw new Error("expected an image URL");
  return raw;
}
