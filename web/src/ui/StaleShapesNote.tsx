/**
 * The climate-gap export text (manifest limitations and methodology description) still says that county
 * polygons are not available and maps show centroids. That wording is from before the county boundary
 * export (D-025, task 16.1). The export is not edited, so the UI adds a note wherever the text is shown.
 */
const STALE_SHAPES = /county polygons are not available/i;
export const STALE_SHAPES_NOTE =
  "Note: this sentence comes from an earlier export. County shapes are now drawn from the U.S. Census boundary file (D-025, task 16.1), so the maps on this site show county areas, not centroid points.";
export function hasStaleShapesText(...texts: (string | null | undefined)[]): boolean {
  return texts.some((t) => typeof t === "string" && STALE_SHAPES.test(t));
}
/** Renders the note only when one of the given texts contains the outdated sentence. */
export function StaleShapesNote({ texts, as: Tag = "span" }: { texts: (string | null | undefined)[]; as?: "span" | "p" }) {
  if (!hasStaleShapesText(...texts)) return null;
  return <Tag className="mt-1 block text-xs italic text-charcoal-muted" data-stale-shapes-note>{STALE_SHAPES_NOTE}</Tag>;
}
