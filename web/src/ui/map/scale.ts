/** Values that set a map's colour scale: its own plotted values, or the shared `scaleValues` when given. */
export interface ScaleDomain {
  values: number[];
  min: number;
  max: number;
  any: boolean;
}

/**
 * Colour-scale domain for one map. `own` is every plotted value on the map (both maps when compare mode is on).
 * `scaleValues`, when present, replaces `own`, so two panels given the same `scaleValues` get identical ranges and bins.
 * Non-finite numbers are ignored.
 */
export function scaleDomain(own: number[], scaleValues?: number[]): ScaleDomain {
  const values = (scaleValues ?? own).filter((v) => Number.isFinite(v));
  let min = Infinity;
  let max = -Infinity;
  for (const v of values) {
    if (v < min) min = v;
    if (v > max) max = v;
  }
  return { values, min, max, any: values.length > 0 };
}

/** The values two maps shown together should both pass as `scaleValues`: the union of both maps' values. */
export function sharedScaleValues(a: number[], b: number[]): number[] {
  return [...a, ...b].filter((v) => Number.isFinite(v));
}
