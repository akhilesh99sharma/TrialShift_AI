import { test, expect } from "@playwright/test";
import * as fc from "fast-check";
import { scaleDomain, sharedScaleValues } from "../src/ui/map/scale";

// Feature: trialshift-revision, Property 26: Two maps shown together share one colour scale (Requirement 11.4)
const nums = fc.array(fc.double({ min: -1e6, max: 1e6, noNaN: true }), { minLength: 1, maxLength: 60 });

test("Property 26: two maps given the same scaleValues get identical domains covering both", () => {
  fc.assert(
    fc.property(nums, nums, (a, b) => {
      const shared = sharedScaleValues(a, b);
      const left = scaleDomain(a, shared);
      const right = scaleDomain(b, shared);
      expect(left.min).toBe(right.min);
      expect(left.max).toBe(right.max);
      expect(left.values).toEqual(right.values);
      expect(left.min).toBe(Math.min(...a, ...b));
      expect(left.max).toBe(Math.max(...a, ...b));
    }),
  );
});

test("without scaleValues a map keeps its own domain", () => {
  fc.assert(
    fc.property(nums, (a) => {
      const d = scaleDomain(a);
      expect(d.min).toBe(Math.min(...a));
      expect(d.max).toBe(Math.max(...a));
    }),
  );
  expect(scaleDomain([]).any).toBe(false);
});
