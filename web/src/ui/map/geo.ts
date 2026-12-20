import type { Geometry, Position } from "geojson";

export type Bounds = [[number, number], [number, number]];

/** Lower 48 states, the default view. Alaska, Hawaii and Puerto Rico may sit outside the frame. */
export const LOWER_48: Bounds = [
  [-125, 24],
  [-66.5, 49.8],
];

export function eachPosition(g: Geometry | null | undefined, fn: (p: Position) => void) {
  if (!g) return;
  if (g.type === "GeometryCollection") {
    g.geometries.forEach((x) => eachPosition(x, fn));
    return;
  }
  const walk = (c: unknown): void => {
    if (Array.isArray(c) && typeof c[0] === "number") fn(c as Position);
    else if (Array.isArray(c)) c.forEach(walk);
  };
  walk(g.coordinates);
}

/**
 * Bounds of features. `westOnly` ignores longitudes east of the prime meridian, which in U.S. data are the
 * Aleutian Islands across the antimeridian and would stretch the box around the globe.
 */
export function boundsOfFeatures(
  features: { geometry: Geometry | null }[],
  fallback: Bounds,
  westOnly = false,
): Bounds {
  let w = Infinity;
  let s = Infinity;
  let e = -Infinity;
  let n = -Infinity;
  for (const f of features) {
    eachPosition(f.geometry, ([x, y]) => {
      if (westOnly && x > 0) return;
      if (x < w) w = x;
      if (x > e) e = x;
      if (y < s) s = y;
      if (y > n) n = y;
    });
  }
  return Number.isFinite(w) ? [[w, s], [e, n]] : fallback;
}
