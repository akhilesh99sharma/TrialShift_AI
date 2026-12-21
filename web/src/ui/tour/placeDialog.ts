export interface Rect {
  top: number;
  left: number;
  width: number;
  height: number;
}
export interface Size {
  width: number;
  height: number;
}
export type Placement = "below" | "above" | "right" | "left" | "sheet-bottom" | "sheet-top" | "fallback";
export interface DialogPlacement extends Rect {
  placement: Placement;
}

/** Gap kept between the target and the dialog, in px. */
export const DIALOG_MARGIN = 8;
/** Viewports narrower than this use a full-width sheet as the last resort. */
export const SHEET_BELOW = 640;

const overlaps = (a: Rect, b: Rect) =>
  a.left < b.left + b.width && b.left < a.left + a.width && a.top < b.top + b.height && b.top < a.top + a.height;

const inside = (r: Rect, vp: Size) => r.left >= 0 && r.top >= 0 && r.left + r.width <= vp.width && r.top + r.height <= vp.height;

const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(v, hi));

/**
 * Pure placement of the Tour dialog. Tries below, above, right and left of the target, then (viewport under 640 px)
 * a full-width sheet at the bottom or the top. Returns the first rectangle that keeps an 8 px margin from the target
 * and lies inside the viewport. When none exists it returns the bottom-right corner (`placement: "fallback"`).
 * Rectangles are in viewport coordinates.
 */
export function placeDialog(targetRect: Rect, dialogSize: Size, viewport: Size): DialogPlacement {
  const w = Math.min(dialogSize.width, viewport.width);
  const h = dialogSize.height;
  const m = DIALOG_MARGIN;
  const avoid: Rect = { top: targetRect.top - m, left: targetRect.left - m, width: targetRect.width + 2 * m, height: targetRect.height + 2 * m };
  const alignX = clamp(targetRect.left, 0, viewport.width - w);
  const alignY = clamp(targetRect.top, 0, viewport.height - h);
  const candidates: Array<[Placement, Rect]> = [
    ["below", { top: avoid.top + avoid.height, left: alignX, width: w, height: h }],
    ["above", { top: avoid.top - h, left: alignX, width: w, height: h }],
    ["right", { top: alignY, left: avoid.left + avoid.width, width: w, height: h }],
    ["left", { top: alignY, left: avoid.left - w, width: w, height: h }],
  ];
  if (viewport.width < SHEET_BELOW) {
    candidates.push(
      ["sheet-bottom", { top: viewport.height - h, left: 0, width: viewport.width, height: h }],
      ["sheet-top", { top: 0, left: 0, width: viewport.width, height: h }],
    );
  }
  for (const [placement, r] of candidates) {
    if (inside(r, viewport) && !overlaps(r, avoid)) return { ...r, placement };
  }
  return {
    top: Math.max(0, viewport.height - h - 16),
    left: Math.max(0, viewport.width - w - 16),
    width: w,
    height: h,
    placement: "fallback",
  };
}
