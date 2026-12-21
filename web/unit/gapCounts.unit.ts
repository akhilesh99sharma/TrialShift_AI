import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test, expect } from "@playwright/test";
import { parseCsv } from "../src/data/csv";
import { gapCounts, GAP_COUNTS_SLUG } from "../src/pages/next/gapCounts";
const rows = parseCsv(readFileSync(join(process.cwd(), "public", "data", GAP_COUNTS_SLUG), "utf8")).rows;
test("997, 201 and 78 come from the projected-coverage export", () => {
  const c = gapCounts(rows);
  expect(c.eligible).toBe(997);
  expect(c.flaggedAny).toBe(201);
  expect(c.flaggedAll).toBe(78);
  expect(c.combinations).toBe(4);
});
test("counts follow the export rows, not constants", () => {
  const mk = (id: string, model: string, pathway: string, a: number) => ({ region_id: id, model, pathway, above_threshold: String(a) });
  const combos: Array<[string, string]> = [["A", "ssp245"], ["A", "ssp585"], ["B", "ssp245"], ["B", "ssp585"]];
  const synth = [
    ...combos.map(([m, p]) => mk("1", m, p, 1)),
    ...combos.map(([m, p], i) => mk("2", m, p, i === 0 ? 1 : 0)),
    ...combos.map(([m, p]) => mk("3", m, p, 0)),
    ...combos.map(([m, p]) => mk("3", "ensemble_mean", p, 1)),
  ];
  expect(gapCounts(synth)).toEqual({ eligible: 3, flaggedAny: 2, flaggedAll: 1, combinations: 4 });
});