import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test, expect } from "@playwright/test";
import * as fc from "fast-check";
import { parseCsv } from "../src/data/csv";
import { matchedAdapter, selectionAdapter } from "../src/data/keyed";
import type { Manifest } from "../src/data/loadExport";
import { DEFAULT_PLAN, horizonLabel, randomRange, reductionSentence, resolvePlan, type PlanTables } from "../src/pages/next/plan";

const DIR = join(process.cwd(), "public", "data", "allocation");
const read = (f: string) => readFileSync(join(DIR, f), "utf8");
const manifest = JSON.parse(read("matched_budget_comparison.manifest.json")) as Manifest;
const assumptions = JSON.parse(read("assumptions.json"));
const matchedRows = parseCsv(read("matched_budget_comparison.csv")).rows;
const tables: PlanTables = {
  manifest,
  matched: matchedAdapter(matchedRows, manifest, assumptions),
  selection: selectionAdapter(parseCsv(read("selected_counties.csv")).rows, manifest, assumptions),
};
const def = { pathway: DEFAULT_PLAN.pathway, cost: DEFAULT_PLAN.cost, level: DEFAULT_PLAN.budget, mode: "budget" as const };

test("default plan matches the exported values", () => {
  const r = resolvePlan(tables, def);
  if (r.status !== "ready") throw new Error("default plan not ready");
  expect((r.plan.greedy.fraction * 100).toFixed(1)).toBe("39.6");
  expect((r.plan.random.meanFraction * 100).toFixed(1)).toBe("19.3");
  expect(r.plan.greedy.spend.toFixed(1)).toBe("20.0");
  expect(r.plan.greedy.nSelected).toBe(10);
  expect(r.plan.greedy.steps).toHaveLength(10);
  expect(r.plan.period).toBe("2041-2060");
  expect(r.plan.costLabel).toBe("hypothetical");
});

test("default plan random range is 10.9% to 25.4% and p5 <= mean <= p95", () => {
  const r = resolvePlan(tables, def);
  if (r.status !== "ready") throw new Error("default plan not ready");
  const { lo, hi } = randomRange(r.plan);
  expect((lo * 100).toFixed(1)).toBe("10.9");
  expect((hi * 100).toFixed(1)).toBe("25.4");
  expect(lo).toBeLessThanOrEqual(r.plan.random.meanFraction);
  expect(r.plan.random.meanFraction).toBeLessThanOrEqual(hi);
});
test("labels", () => {
  expect(horizonLabel()).toBe("Simulation of a 2041 to 2060 network");
  const s = reductionSentence(0.396001, "SSP2-4.5");
  expect(s).toContain("39.6%");
  expect(s).toContain("production-weighted climate distance");
  expect(s).toContain("starting distance");
});

// Feature: trialshift-revision, Property 20: A plan resolves to exactly the requested export row
test("Property 20: a plan resolves to exactly the requested export row", () => {
  const greedy = matchedRows.filter((r) => r.strategy === "greedy");
  fc.assert(
    fc.property(
      fc.constantFrom(...greedy),
      (row) => {
        const k = { pathway: row.pathway, cost: row.cost_assumption, level: Number(row.budget), mode: "budget" as const };
        const r = resolvePlan(tables, k);
        if (r.status !== "ready") throw new Error("expected ready");
        expect(r.plan.greedy.spend).toBeCloseTo(Number(row.total_cost), 9);
        expect(r.plan.greedy.nSelected).toBe(Number(row.n_selected));
        expect(r.plan.greedy.fraction * 100).toBeCloseTo((Number(row.coverage) / Number(row.baseline_weighted_distance)) * 100, 2);
      },
    ),
    { numRuns: 100 },
  );
  fc.assert(
    fc.property(
      fc.constantFrom("ssp245", "ssp585", "ssp126"),
      fc.constantFrom("low", "medium", "high", "extreme"),
      fc.constantFrom(5, 10, 20, 40, 7, 0, 999),
      (pathway, cost, level) => {
        const present = matchedRows.some(
          (r) => r.strategy === "greedy" && r.pathway === pathway && r.cost_assumption === cost && Number(r.budget) === level,
        );
        const r = resolvePlan(tables, { pathway, cost, level, mode: "budget" });
        if (present) {
          expect(r.status).toBe("ready");
        } else {
          expect(r.status).toBe("not_evaluated");
        }
      },
    ),
    { numRuns: 200 },
  );
});
