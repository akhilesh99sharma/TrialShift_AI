import { test, expect } from "@playwright/test";
import * as fc from "fast-check";
import { formatViewState, parseViewState, ROUTE_KEYS, type ViewState } from "../src/data/viewState";
import { ROUTES, type RouteId } from "../src/route";

// Feature: trialshift-revision, Property 19: View state survives a round trip through the URL
// Validates: Requirements 23.1, 23.4, 23.5
const token = fc.stringMatching(/^[A-Za-z0-9_.-]{1,64}$/);
const routeArb = fc.constantFrom(...ROUTES.map((r) => r.id as RouteId));
const stateArb = fc.record(
  {
    scenario: token,
    county: fc.stringMatching(/^\d{5}$/),
    metric: token,
    compare: token,
    mode: token,
    budget: fc.integer({ min: 0, max: 100000 }).map((n) => n / 100),
    k: fc.integer({ min: 0, max: 9999 }),
    cost: token,
    tab: token,
    task: token,
  },
  { requiredKeys: [] },
);
const keep = (route: RouteId, s: ViewState): ViewState =>
  Object.fromEntries(Object.entries(s).filter(([k]) => (ROUTE_KEYS[route] as readonly string[]).includes(k)));

test("parse(format(v)) equals v for valid state", () => {
  fc.assert(
    fc.property(routeArb, stateArb, (route, s) => {
      const out = parseViewState(formatViewState(route, s));
      expect(out.route).toBe(route);
      expect(out.state).toEqual(keep(route, s));
    }),
    { numRuns: 300 },
  );
});

test("format(parse(h)) is a fixed point for any hash", () => {
  fc.assert(
    fc.property(fc.string(), (h) => {
      const once = (x: string) => {
        const p = parseViewState(x);
        return formatViewState(p.route, p.state);
      };
      const a = once(h);
      expect(once(a)).toBe(a);
    }),
    { numRuns: 500 },
  );
});

test("unknown keys and invalid values are dropped", () => {
  const p = parseViewState("#/planner?scenario=ssp245&evil=1&county=abc&budget=-5&k=2.5&tab=a%20b&cost=medium");
  expect(p.route).toBe("planner");
  expect(p.state).toEqual({ scenario: "ssp245", cost: "medium" });
  expect(formatViewState("planner", p.state)).toBe("#/planner?scenario=ssp245&cost=medium");
});

test("existing page parameters are read", () => {
  expect(parseViewState("#/map?scenario=ssp245&county=19169&metric=gap_weighted&compare=19001").state).toEqual({
    scenario: "ssp245", county: "19169", metric: "gap_weighted", compare: "19001",
  });
  expect(parseViewState("#/prediction?partition=future_like").state).toEqual({ task: "future_like" });
  expect(parseViewState("#/where?county=19169")).toEqual({ route: "map", state: { county: "19169" } });
});