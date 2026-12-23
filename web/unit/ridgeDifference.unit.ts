import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test, expect } from "@playwright/test";
import * as fc from "fast-check";
import { parseCsv } from "../src/data/csv";
import { PAIRED_EXPORT, REQUIRED_COLUMNS, RIDGE, roundingTolerance, selectRidgeRows, validatePairedRidge } from "../src/pages/prediction/ridgeDiff";

const RUNS = { numRuns: 150 };
type Row = Record<string, string>;

// ---- generators -------------------------------------------------------------------------------
const reference = fc.constantFrom("ridge", "genomic_ridge");
const weighting = fc.constantFrom("plot_weighted", "equal_environment");
const partition = fc.constantFrom("primary", "future_like");

/** Thousandths as a fixed-decimal string, so differences of the strings agree within the tolerance. */
const fixed3 = (k: number): string => (k / 1000).toFixed(3);

const body = fc
  .record({
    a: fc.integer({ min: 0, max: 9000 }),
    b: fc.integer({ min: 0, max: 9000 }),
    lo: fc.integer({ min: 0, max: 400 }),
    hi: fc.integer({ min: 0, max: 400 }),
    sites: fc.integer({ min: 1, max: 60 }),
    draws: fc.integer({ min: 1, max: 5000 }),
  })
  .map(({ a, b, lo, hi, sites, draws }) => ({
    mae_model: fixed3(a),
    mae_reference: fixed3(b),
    mean_difference: fixed3(a - b),
    ci_low: fixed3(a - b - lo),
    ci_high: fixed3(a - b + hi),
    n_sites: String(sites),
    n_valid_draws: String(draws),
    verdict: "within noise",
  }));

/** Rows with unique model names (index based) and any mix of reference, weighting and partition. */
const mixedRows = (withPartition: boolean) =>
  fc
    .array(fc.tuple(reference, weighting, partition, body), { minLength: 0, maxLength: 12 })
    .map((items) =>
      items.map(([ref, w, p, b], i): Row => {
        const r: Row = { model: `m${i}`, reference: ref, weighting: w, ...b };
        return withPartition ? { partition: p, ...r } : r;
      }),
    );

/** A table that validates: at least one ridge row, each model once, first row is always a ridge row. */
const validTable = fc
  .tuple(body, mixedRows(true))
  .map(([b, rest]) => {
    const first: Row = { partition: RIDGE.partition, model: "first", reference: RIDGE.reference, weighting: RIDGE.weighting, ...b };
    return [first, ...rest.map((r, i) => ({ ...r, model: `m${i}` }))];
  });

const isRidge = (r: Row) => r.reference === "ridge" && r.weighting === "plot_weighted" && r.partition === "primary";

// ---- properties -------------------------------------------------------------------------------
// Feature: codex-design-completion, Property 10: Ridge row selection returns only the confirmed rows, one per model
// Validates: Requirements 4.1, 4.2, 4.9
test("Property 10: selectRidgeRows returns exactly the ridge, plot_weighted, primary rows", () => {
  fc.assert(
    fc.property(mixedRows(true), (rows) => {
      const picked = selectRidgeRows(rows);
      expect(picked).toEqual(rows.filter(isRidge));
      for (const r of picked) {
        expect([r.reference, r.weighting, r.partition]).toEqual(["ridge", "plot_weighted", "primary"]);
      }
      // unique models in, so one row per model out
      expect(new Set(picked.map((r) => r.model)).size).toBe(picked.length);
    }),
    RUNS,
  );
});

// Feature: codex-design-completion, Property 10: Ridge row selection returns only the confirmed rows, one per model
// Validates: Requirements 4.1, 4.2, 4.9
test("Property 10: a table without a partition column counts as all primary", () => {
  fc.assert(
    fc.property(mixedRows(false), (rows) => {
      const picked = selectRidgeRows(rows);
      expect(picked).toEqual(rows.filter((r) => r.reference === "ridge" && r.weighting === "plot_weighted"));
    }),
    RUNS,
  );
});

// Feature: codex-design-completion, Property 11: The displayed difference equals the export and lies inside its interval
// Validates: Requirements 4.10, 4.11
test("Property 11: meanDifference equals the export value and lies inside [ciLow, ciHigh]", () => {
  fc.assert(
    fc.property(validTable, (rows) => {
      const res = validatePairedRidge(rows);
      expect(res.ok).toBe(true);
      if (!res.ok) return;
      const raw = selectRidgeRows(rows);
      expect(res.value.length).toBe(raw.length);
      res.value.forEach((v, i) => {
        expect(v.meanDifference).toBe(Number(raw[i].mean_difference));
        expect(v.ciLow).toBeLessThanOrEqual(v.meanDifference);
        expect(v.meanDifference).toBeLessThanOrEqual(v.ciHigh);
      });
    }),
    RUNS,
  );
});

// Feature: codex-design-completion, Property 8: Validators accept their own accepted output
// Validates: Requirements 7.9, 8.2
test("Property 8: validatePairedRidge accepts rows built from its own accepted output", () => {
  fc.assert(
    fc.property(validTable, (rows) => {
      const first = validatePairedRidge(rows);
      expect(first.ok).toBe(true);
      if (!first.ok) return;
      const again = first.value.map(
        (v): Row => ({
          partition: "primary",
          model: v.model,
          reference: "ridge",
          weighting: "plot_weighted",
          mae_model: String(v.maeModel),
          mae_reference: String(v.maeReference),
          mean_difference: String(v.meanDifference),
          ci_low: String(v.ciLow),
          ci_high: String(v.ciHigh),
          n_sites: String(v.nSites),
          n_valid_draws: String(v.nValidDraws),
          verdict: v.verdict,
        }),
      );
      const second = validatePairedRidge(again);
      expect(second).toEqual(first);
    }),
    RUNS,
  );
});

// Feature: codex-design-completion, Property 9: Validators reject a single corrupted field and name it
// Validates: Requirements 4.16, 4.17, 7.10
test("Property 9: a single corrupted field is rejected and named", () => {
  const corruption = fc.constantFrom(
    "missing_column",
    "non_finite",
    "ci_low_above",
    "ci_high_below",
    "off_difference",
    "duplicate_model",
  );
  fc.assert(
    fc.property(
      validTable,
      corruption,
      fc.constantFrom(...REQUIRED_COLUMNS),
      fc.constantFrom("NaN", "Infinity", "-Infinity", "", "abc"),
      fc.constantFrom("mae_model", "mae_reference", "mean_difference", "ci_low", "ci_high"),
      (table, kind, column, bad, numCol) => {
        const rows = table.map((r) => ({ ...r }));
        const target = rows[0];
        const diff = Number(target.mean_difference);
        let cols: string[] | undefined;
        let expected: string;
        let rowNo = 1;
        switch (kind) {
          case "missing_column":
            cols = Object.keys(target).filter((c) => c !== column);
            expected = column;
            rowNo = 0;
            break;
          case "non_finite":
            target[numCol] = bad;
            expected = numCol;
            break;
          case "ci_low_above":
            target.ci_low = fixed3(Math.round(diff * 1000) + 1);
            expected = "ci_low";
            break;
          case "ci_high_below":
            target.ci_high = fixed3(Math.round(diff * 1000) - 1);
            expected = "ci_high";
            break;
          case "off_difference": {
            // 0.5 away from the true difference is far beyond a 0.002 tolerance; widen the interval so only this check fails
            const off = diff + 0.5;
            target.mean_difference = off.toFixed(3);
            target.ci_low = (off - 1).toFixed(3);
            target.ci_high = (off + 1).toFixed(3);
            expected = "mean_difference";
            break;
          }
          default:
            rows.push({ ...target });
            expected = "more than once";
            rowNo = rows.length;
        }
        const res = validatePairedRidge(rows, PAIRED_EXPORT, cols);
        expect(res.ok).toBe(false);
        if (res.ok) return;
        expect(res.errors.length).toBeGreaterThan(0);
        const line = res.errors.find((e) => e.startsWith(`${PAIRED_EXPORT}: row ${rowNo}:`) && e.includes(expected));
        expect(line, res.errors.join("\n")).toBeDefined();
      },
    ),
    RUNS,
  );
});

// Feature: codex-design-completion, Property 8: Validators accept their own accepted output
// Validates: Requirements 4.16
test("roundingTolerance is 2 * 10^-d for the fewest decimals d among the three strings", () => {
  const decimalString = fc
    .tuple(fc.integer({ min: 0, max: 999 }), fc.integer({ min: 0, max: 8 }))
    .map(([n, d]) => ({ d, s: d === 0 ? String(n) : (n / Math.pow(10, d)).toFixed(d) }));
  fc.assert(
    fc.property(decimalString, decimalString, decimalString, (a, b, c) => {
      const d = Math.min(a.d, b.d, c.d);
      const tol = roundingTolerance(a.s, b.s, c.s);
      expect(Math.abs(tol - 2 * Math.pow(10, -d))).toBeLessThanOrEqual(1e-12);
      expect(roundingTolerance(c.s, a.s, b.s)).toBe(tol);
    }),
    RUNS,
  );
});

// ---- real export ------------------------------------------------------------------------------
// Feature: codex-design-completion, Property 11: The displayed difference equals the export and lies inside its interval
// Validates: Requirements 4.1, 4.10, 4.11
test("real export: validatePairedRidge matches an independent filter of the raw rows", () => {
  const text = readFileSync(join(process.cwd(), "public/data", PAIRED_EXPORT), "utf8");
  const table = parseCsv(text);
  const raw = table.rows.filter((r) => r.reference === "ridge" && r.weighting === "plot_weighted" && r.partition === "primary");
  expect(raw.length).toBeGreaterThan(0);

  const res = validatePairedRidge(table.rows, PAIRED_EXPORT, table.columns);
  expect(res.ok, res.ok ? "" : res.errors.join("\n")).toBe(true);
  if (!res.ok) return;

  expect(res.value.map((v) => v.model)).toEqual(raw.map((r) => r.model));
  expect(new Set(raw.map((r) => r.model)).size).toBe(raw.length);
  expect(res.value.map((v) => v.model)).toContain("genomic_ridge_env_only");
  res.value.forEach((v, i) => {
    expect(v.meanDifference).toBe(Number(raw[i].mean_difference));
    expect(v.ciLow).toBe(Number(raw[i].ci_low));
    expect(v.ciHigh).toBe(Number(raw[i].ci_high));
    expect(v.ciLow).toBeLessThanOrEqual(v.meanDifference);
    expect(v.meanDifference).toBeLessThanOrEqual(v.ciHigh);
  });
});
