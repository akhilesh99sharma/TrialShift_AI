import { test, expect } from "@playwright/test";
import { resolveTourStart, tourReducer, TOUR_CLOSED, type TourStart } from "../src/ui/tour/tourState";

// Feature: trialshift-revision, Requirement 1.5: the restore target is the view at the press, not at chunk load.
const pressed: TourStart = { hash: "#/planner?tab=past", scrollY: 400, opener: "footer-button" };
const late = (): TourStart => ({ hash: "#/overview", scrollY: 801, opener: null });

test("the start captured at the press wins over the one read after load", () => {
  expect(resolveTourStart({ start: pressed }, late)).toEqual(pressed);
});

test("a bare event falls back to the start read at mount", () => {
  expect(resolveTourStart(null, late)).toEqual(late());
  expect(resolveTourStart({}, late)).toEqual(late());
  expect(resolveTourStart({ start: { hash: 1, scrollY: "x" } }, late)).toEqual(late());
});

test("the reducer restores exactly the press-time start on close", () => {
  const open = tourReducer(TOUR_CLOSED, { type: "START", start: resolveTourStart({ start: pressed }, late) }).state;
  for (const type of ["ESC", "SKIP", "DONE"] as const) {
    const r = tourReducer(open, { type });
    expect(r.effects).toContainEqual({ type: "restore", start: pressed });
  }
});
