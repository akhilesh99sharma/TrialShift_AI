import { test, expect } from "@playwright/test";
import * as fc from "fast-check";

test("unit config runs without a browser", () => {
  expect(1 + 1).toBe(2);
});

test("fast-check runs inside the unit config", () => {
  fc.assert(fc.property(fc.integer(), fc.integer(), (a, b) => a + b === b + a), { numRuns: 100 });
});
