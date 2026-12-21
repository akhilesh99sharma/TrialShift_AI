import { test, expect } from "@playwright/test";
import * as fc from "fast-check";
import { TOUR_CLOSED, tourReducer, pickFocus, type TourEffect, type TourEvent, type TourResult, type TourState, type TourStart } from "../src/ui/tour/tourState";

// Feature: trialshift-revision, Property 16: The Tour reducer never navigates or opens by itself
// Validates: Requirements 1.1, 1.3, 1.5, 1.6
const STEPS = 4;
const startArb: fc.Arbitrary<TourStart> = fc.record({
  hash: fc.constantFrom("#/overview", "#/planner?tab=past", "#/prediction", "#/map?scenario=ssp245&county=19169"),
  scrollY: fc.integer({ min: 0, max: 5000 }),
  opener: fc.constantFrom("footer-button", "menu-button", null),
});
const moveArb: fc.Arbitrary<TourEvent> = fc.oneof(
  fc.constant<TourEvent>({ type: "NEXT", steps: STEPS }),
  fc.constant<TourEvent>({ type: "BACK" }),
  fc.constant<TourEvent>({ type: "TARGET_MISSING" }),
);
const storedArb = fc.constantFrom<string | null>(null, "done", "garbage");

function run(state: TourState, events: TourEvent[]): { state: TourState; effects: TourEffect[] } {
  let s = state;
  const effects: TourEffect[] = [];
  for (const e of events) {
    const r: TourResult = tourReducer(s, e);
    s = r.state;
    effects.push(...r.effects);
  }
  return { state: s, effects };
}

test("Property 16: LOAD leaves the Tour closed for any storage state", () => {
  fc.assert(
    fc.property(storedArb, fc.array(moveArb, { maxLength: 6 }), (stored, moves) => {
      const r = run(TOUR_CLOSED, [{ type: "LOAD", stored }, ...moves]);
      expect(r.state.open).toBe(false);
      expect(r.effects).toEqual([]);
    }),
    { numRuns: 200 },
  );
});

test("Property 16: START, NEXT and BACK emit no navigation and only START opens", () => {
  fc.assert(
    fc.property(startArb, fc.array(moveArb, { maxLength: 20 }), (start, moves) => {
      const r = run(TOUR_CLOSED, [{ type: "START", start }, ...moves]);
      expect(r.state.open).toBe(true);
      expect(r.state.index).toBeGreaterThanOrEqual(0);
      expect(r.state.index).toBeLessThan(STEPS);
      expect(r.effects).toEqual([]);
    }),
    { numRuns: 200 },
  );
});

test("Property 16: SKIP, ESC and DONE restore the stored start and close", () => {
  fc.assert(
    fc.property(startArb, fc.array(moveArb, { maxLength: 20 }), fc.constantFrom<TourEvent["type"]>("SKIP", "ESC", "DONE"), (start, moves, closer) => {
      const r = run(TOUR_CLOSED, [{ type: "START", start }, ...moves, { type: closer } as TourEvent]);
      expect(r.state.open).toBe(false);
      expect(r.effects).toEqual([{ type: "markDone" }, { type: "restore", start }]);
      expect(r.effects.some((e) => e.type === "navigate")).toBe(false);
    }),
    { numRuns: 200 },
  );
});

test("Property 16: GO is the only event that navigates and it does not restore", () => {
  fc.assert(
    fc.property(startArb, fc.array(moveArb, { maxLength: 10 }), fc.constantFrom("#/map", "#/planner"), (start, moves, hash) => {
      const r = run(TOUR_CLOSED, [{ type: "START", start }, ...moves, { type: "GO", hash }]);
      expect(r.state.open).toBe(false);
      expect(r.effects).toEqual([{ type: "markDone" }, { type: "navigate", hash }]);
    }),
    { numRuns: 100 },
  );
});

test("Property 16: events on a closed Tour never open it or emit effects", () => {
  const closedEvents: fc.Arbitrary<TourEvent> = fc.oneof(
    moveArb,
    storedArb.map((stored): TourEvent => ({ type: "LOAD", stored })),
    fc.constantFrom<TourEvent>({ type: "DONE" }, { type: "SKIP" }, { type: "ESC" }, { type: "GO", hash: "#/map" }),
  );
  fc.assert(
    fc.property(fc.array(closedEvents, { maxLength: 20 }), (events) => {
      const r = run(TOUR_CLOSED, events);
      expect(r.state).toEqual(TOUR_CLOSED);
      expect(r.effects).toEqual([]);
    }),
    { numRuns: 200 },
  );
});

test("Property 16: START opens from memory when storage throws", () => {
  const g = globalThis as { window?: unknown };
  const saved = g.window;
  g.window = { localStorage: { getItem: () => { throw new Error("blocked"); }, setItem: () => { throw new Error("blocked"); } } };
  try {
    const r = run(TOUR_CLOSED, [{ type: "LOAD", stored: null }, { type: "START", start: { hash: "#/overview", scrollY: 0, opener: null } }]);
    expect(r.state.open).toBe(true);
  } finally {
    g.window = saved;
  }
});

test("Task 2.4: focus returns to the opener while usable, else to the fallback", () => {
  const usable = (o: unknown): o is string => typeof o === "string" && o !== "gone";
  expect(pickFocus("footer-button", usable, "page-title")).toBe("footer-button");
  expect(pickFocus("gone", usable, "page-title")).toBe("page-title");
  expect(pickFocus(null, usable, "page-title")).toBe("page-title");
});

test("Task 2.4: a repeated close on a closed Tour emits no second restore", () => {
  const start: TourStart = { hash: "#/planner?tab=past", scrollY: 420, opener: "footer-button" };
  const open = tourReducer(TOUR_CLOSED, { type: "START", start }).state;
  const closed = tourReducer(open, { type: "ESC" });
  expect(closed.effects).toEqual([{ type: "markDone" }, { type: "restore", start }]);
  expect(tourReducer(closed.state, { type: "DONE" }).effects).toEqual([]);
});