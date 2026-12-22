import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test, expect } from "@playwright/test";
import * as fc from "fast-check";
import { validateLandingSummary } from "../src/data/landingSummary";
import { landingSummaryPlugin } from "../vite/landingSummaryPlugin.mjs";

const year = fc.integer({ min: 1000, max: 9999 });
const validArb = fc
  .tuple(year, year)
  .filter(([a, b]) => a < b)
  .chain(([a, b]) =>
    fc.record({
      nCounties: fc.integer({ min: 1, max: 100000 }),
      projectedPeriod: fc.constant(`${a}-${b}`),
      baselineYears: fc.constant([a, b] as [number, number]),
      usableLocations: fc.integer({ min: 1, max: 5000 }),
      usableLocationYears: fc.integer({ min: 5000, max: 50000 }),
      shareAboveWeighted: fc.record({
        observed: fc.double({ min: 0, max: 1, noNaN: true }),
        ssp245: fc.double({ min: 0, max: 1, noNaN: true }),
        ssp585: fc.double({ min: 0, max: 1, noNaN: true }),
      }),
    }),
  );
const junk = fc.anything();
const badShare = fc.oneof(fc.constant(-0.01), fc.constant(1.01), fc.constant(Number.NaN), fc.constant("0.1"), fc.constant(null));
const mutatedNew = validArb.chain((v) =>
  fc.oneof(
    fc.constant({ ...v, usableLocations: 0 }),
    fc.constant({ ...v, usableLocations: 1.5 }),
    fc.constant({ ...v, usableLocationYears: v.usableLocations - 1 }),
    fc.record({ ...Object.fromEntries(Object.entries(v).map(([k, x]) => [k, fc.constant(x)])), usableLocationYears: junk }),
    badShare.map((b) => ({ ...v, shareAboveWeighted: { ...v.shareAboveWeighted, ssp585: b } })),
    badShare.map((b) => ({ ...v, shareAboveWeighted: { ...v.shareAboveWeighted, observed: b } })),
    fc.constant({ ...v, shareAboveWeighted: [v.shareAboveWeighted.observed] }),
  ),
);
const mutated = fc.oneof(
  fc.record({ nCounties: junk, projectedPeriod: junk, baselineYears: junk }),
  validArb.chain((v) =>
    fc.oneof(
      fc.record({ ...{ nCounties: fc.constant(v.nCounties), projectedPeriod: fc.constant(v.projectedPeriod) }, baselineYears: junk }),
      fc.record({ nCounties: junk, projectedPeriod: fc.constant(v.projectedPeriod), baselineYears: fc.constant(v.baselineYears) }),
      fc.record({ nCounties: fc.constant(v.nCounties), projectedPeriod: junk, baselineYears: fc.constant(v.baselineYears) }),
      fc.record({ nCounties: fc.oneof(fc.constant(0), fc.integer({ max: 0 }), fc.double({ noInteger: true })), projectedPeriod: fc.constant(v.projectedPeriod), baselineYears: fc.constant(v.baselineYears) }),
      fc.record({ nCounties: fc.constant(v.nCounties), projectedPeriod: fc.constantFrom("2060-2041", "2041-2041", "2041–2060", "2041-206", " 2041-2060"), baselineYears: fc.constant(v.baselineYears) }),
      fc.record({ nCounties: fc.constant(v.nCounties), projectedPeriod: fc.constant(v.projectedPeriod), baselineYears: fc.constantFrom([2014, 1995], [1995, 1995], [1995], [1995, 2014, 2020], [1995.5, 2014], ["1995", 2014]) }),
    ),
  ),
);
// Independent oracle for the stated rule.
function oracle(x: unknown): boolean {
  if (typeof x !== "object" || x === null || Array.isArray(x)) return false;
  const o = x as Record<string, unknown>;
  const n = o.nCounties;
  const p = o.projectedPeriod;
  const y = o.baselineYears;
  if (!(typeof n === "number" && Number.isInteger(n) && n > 0)) return false;
  if (typeof p !== "string" || !/^\d{4}-\d{4}$/.test(p)) return false;
  if (!(Number(p.slice(0, 4)) < Number(p.slice(5)))) return false;
  if (!(Array.isArray(y) && y.length === 2 && Number.isInteger(y[0]) && Number.isInteger(y[1]) && y[0] < y[1])) return false;
  const l = o.usableLocations;
  const ly = o.usableLocationYears;
  if (!(typeof l === "number" && Number.isInteger(l) && l > 0)) return false;
  if (!(typeof ly === "number" && Number.isInteger(ly) && ly >= l)) return false;
  const s = o.shareAboveWeighted as Record<string, unknown> | null;
  if (typeof s !== "object" || s === null || Array.isArray(s)) return false;
  return ["observed", "ssp245", "ssp585"].every((k) => typeof s[k] === "number" && (s[k] as number) >= 0 && (s[k] as number) <= 1);
}

// Feature: trialshift-revision, Property 27: The landing summary validator accepts exactly valid summaries
test("Property 27: validator accepts every valid summary", () => {
  fc.assert(fc.property(validArb, (s) => validateLandingSummary(s).ok === true), { numRuns: 200 });
});
test("Property 27: validator accepts a summary if and only if it is valid", () => {
  fc.assert(fc.property(fc.oneof(mutated, mutatedNew, validArb, junk), (s) => validateLandingSummary(s).ok === oracle(s)), { numRuns: 500 });
});
test("Property 27: the real exports give a valid summary with 997 counties", () => {
  const plugin = landingSummaryPlugin(process.cwd()) as unknown as { load: (id: string) => string; resolveId: (id: string) => string | null };
  const id = plugin.resolveId("virtual:landing-summary");
  expect(id).not.toBeNull();
  const code = plugin.load(id as string);
  expect(code).toContain('"nCounties":997');
  expect(code).toContain('"projectedPeriod":"2041-2060"');
  expect(code).toContain('"baselineYears":[1995,2014]');
  // The new fields equal the export itself, read independently here (no fixed result values).
  const s = JSON.parse(readFileSync(join(process.cwd(), "public/data/climate_gap/summary_metrics.json"), "utf8"));
  const value = JSON.parse(code.slice(code.indexOf("=") + 1, code.indexOf(";\n")));
  expect(value.usableLocations).toBe(s.trial.usable_locations);
  expect(value.usableLocationYears).toBe(s.trial.usable_location_years);
  expect(value.shareAboveWeighted).toEqual({
    observed: s.observed_baseline.share_above_weighted,
    ssp245: s.scenario_ensembles.ssp245.share_above_weighted,
    ssp585: s.scenario_ensembles.ssp585.share_above_weighted,
  });
});
test("Property 27: a missing export makes the plugin throw", () => {
  const plugin = landingSummaryPlugin("Z:/does-not-exist") as unknown as { buildStart: () => void };
  expect(() => plugin.buildStart()).toThrow(/landing summary/);
});