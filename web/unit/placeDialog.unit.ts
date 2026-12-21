import { test, expect } from "@playwright/test";
import * as fc from "fast-check";
import { DIALOG_MARGIN, placeDialog, type Rect } from "../src/ui/tour/placeDialog";

// Feature: trialshift-revision, Property 17: The Tour dialog never covers its target
// Validates: Requirements 1.4

const inflate = (r: Rect, m: number): Rect => ({ top: r.top - m, left: r.left - m, width: r.width + 2 * m, height: r.height + 2 * m });
const overlaps = (a: Rect, b: Rect) =>
  a.left < b.left + b.width && b.left < a.left + a.width && a.top < b.top + b.height && b.top < a.top + a.height;

const scenario = fc
  .record({
    vw: fc.integer({ min: 375, max: 1440 }),
    vh: fc.integer({ min: 500, max: 1000 }),
    dw: fc.integer({ min: 280, max: 400 }),
    dh: fc.integer({ min: 120, max: 260 }),
    tw: fc.integer({ min: 10, max: 1400 }),
    th: fc.integer({ min: 10, max: 900 }),
    tx: fc.double({ min: 0, max: 1, noNaN: true }),
    ty: fc.double({ min: 0, max: 1, noNaN: true }),
  })
  .map((s) => {
    const tw = Math.min(s.tw, s.vw);
    const th = Math.min(s.th, s.vh);
    const target: Rect = { left: Math.round(s.tx * (s.vw - tw)), top: Math.round(s.ty * (s.vh - th)), width: tw, height: th };
    return { target, dialog: { width: s.dw, height: s.dh }, viewport: { width: s.vw, height: s.vh } };
  });

test("Property 17: the dialog never covers its target and stays in the viewport", () => {
  let checked = 0;
  fc.assert(
    fc.property(scenario, ({ target, dialog, viewport }) => {
      const r = placeDialog(target, dialog, viewport);
      if (r.placement === "fallback") {
        // Allowed only when no side and no sheet could hold the dialog without touching the target.
        const w = Math.min(dialog.width, viewport.width);
        const t = inflate(target, DIALOG_MARGIN);
        const room = [
          viewport.height - (t.top + t.height) >= dialog.height,
          t.top >= dialog.height,
          viewport.width - (t.left + t.width) >= w,
          t.left >= w,
        ];
        const sheets = viewport.width < 640 ? [viewport.height - (t.top + t.height) >= dialog.height, t.top >= dialog.height] : [];
        // right/left also need the dialog height to fit the viewport.
        const sideOk = dialog.height <= viewport.height;
        const exists = room[0] || room[1] || (sideOk && (room[2] || room[3])) || sheets.some(Boolean);
        expect(exists).toBe(false);
        return;
      }
      checked++;
      expect(overlaps(r, inflate(target, DIALOG_MARGIN))).toBe(false);
      expect(overlaps(r, target)).toBe(false);
      expect(r.left).toBeGreaterThanOrEqual(0);
      expect(r.top).toBeGreaterThanOrEqual(0);
      expect(r.left + r.width).toBeLessThanOrEqual(viewport.width);
      expect(r.top + r.height).toBeLessThanOrEqual(viewport.height);
      expect(r.height).toBeLessThanOrEqual(viewport.height);
    }),
    { numRuns: 500 },
  );
  expect(checked).toBeGreaterThan(0);
});

test("placeDialog prefers below and reports a fallback when nothing fits", () => {
  const below = placeDialog({ top: 100, left: 100, width: 200, height: 100 }, { width: 300, height: 150 }, { width: 1280, height: 800 });
  expect(below.placement).toBe("below");
  expect(below.top).toBe(208);
  const blocked = placeDialog({ top: 100, left: 5, width: 360, height: 300 }, { width: 340, height: 150 }, { width: 375, height: 500 });
  expect(blocked.placement).toBe("fallback");
});
