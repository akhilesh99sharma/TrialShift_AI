import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test, expect } from "@playwright/test";
import { parseCsv, parseRecords, toCsv } from "../src/data/csv";
import { compareScenarios, countiesOf, scenariosOf, validateAllocation, withinCounts } from "../src/pages/next/pairing";

// Minimal sanity checks for task 3.1. The property tests are task 3.3.
const table = parseCsv(readFileSync(join(process.cwd(), "public", "data", "allocation", "selected_counties.csv"), "utf8"));

test("toCsv quotes, doubles quotes and round-trips through parseRecords", () => {
  const recs = [["a,b", 'say "hi"', "line\nbreak", "cr\rx", "plain", "é"]];
  const text = toCsv(recs);
  expect(text).toContain('"a,b"');
  expect(text).toContain('"say ""hi"""');
  expect(parseRecords(text)).toEqual(recs);
  expect(toCsv([["a"], ["b"]])).toBe("a\r\nb");
});

test("the real allocation export validates and its scenarios compare consistently", () => {
  expect(validateAllocation(table.rows, "selected_counties.csv", table.columns)).toEqual({ ok: true });
  const sc = scenariosOf(table.rows);
  expect(sc.length).toBeGreaterThan(1);
  const a = countiesOf(table.rows, sc[0]);
  const same = compareScenarios(a, a);
  expect(same.sameScenario).toBe(true);
  expect(same.overlap.length).toBe(a.length);
  expect(withinCounts(same, 50)).toEqual({ a: 0, b: 0, overlap: a.length });
  const empty = compareScenarios(a, []);
  expect(empty.emptySide).toBe("B");
  const b = countiesOf(table.rows, sc[sc.length - 1]);
  const ids = new Set(b.map((c) => c.id));
  expect(compareScenarios(a, b).overlap.length).toBe(a.filter((c) => ids.has(c.id)).length);
});

test("validateAllocation reports every failed check with export, row and check", () => {
  const bad = [
    { ...table.rows[0], lat: "91" },
    { ...table.rows[0], lon: "x", budget: "" },
  ];
  const r = validateAllocation(bad, "x.csv");
  expect(r.ok).toBe(false);
  if (!r.ok) {
    expect(r.errors.some((e) => e.startsWith("x.csv: row 1") && e.includes("lat"))).toBe(true);
    expect(r.errors.some((e) => e.includes("row 2") && e.includes("lon"))).toBe(true);
    expect(r.errors.some((e) => e.includes("row 2") && e.includes("budget"))).toBe(true);
    expect(r.errors.some((e) => e.includes("row 2") && e.includes("duplicate"))).toBe(false);
  }
  const dup = validateAllocation([table.rows[0], table.rows[0]], "x.csv");
  expect(dup.ok === false && dup.errors.some((e) => e.includes("row 2") && e.includes("duplicate"))).toBe(true);
});
