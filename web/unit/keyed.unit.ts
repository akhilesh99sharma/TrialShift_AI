import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test, expect } from "@playwright/test";
import { parseCsv } from "../src/data/csv";
import type { Manifest } from "../src/data/loadExport";
import { matchedAdapter, selectionAdapter } from "../src/data/keyed";

const dir = join(process.cwd(), "public", "data", "allocation");
const read = (f: string) => readFileSync(join(dir, f), "utf-8");
const manifest = JSON.parse(read("matched_budget_comparison.manifest.json")) as Manifest;
const assumptions = JSON.parse(read("assumptions.json"));

test("matched_budget_comparison: ssp245/medium/20 by key", () => {
  const t = matchedAdapter(parseCsv(read("matched_budget_comparison.csv")).rows, manifest, assumptions);
  const key = { run: manifest.run_id, mode: "budget" as const, pathway: "ssp245", cost: "medium", level: 20 };
  const g = t.get({ ...key, strategy: "greedy" });
  const r = t.get({ ...key, strategy: "random" });
  expect(g.status === "found" && g.value.fraction).toBe(0.396001);
  expect(r.status === "found" && r.value.fraction).toBe(0.192604);
  expect(t.get({ ...key, level: 21, strategy: "greedy" }).status).toBe("not_evaluated");
});

test("selected_counties keyed by step", () => {
  const sm = JSON.parse(read("selected_counties.manifest.json")) as Manifest;
  const t = selectionAdapter(parseCsv(read("selected_counties.csv")).rows, sm, assumptions);
  const hit = t.get({ run: sm.run_id, mode: "budget", pathway: "ssp245", cost: "high", level: 5, strategy: "greedy", item: "step:1" });
  expect(hit.status).toBe("found");
});
