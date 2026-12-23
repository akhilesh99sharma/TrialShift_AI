import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test, expect } from "@playwright/test";
import * as fc from "fast-check";
import { parseCsv, parseRecords, toCsv } from "../src/data/csv";
import {
  compareScenarios,
  countiesOf,
  greatCircleKm,
  scenariosOf,
  validateAllocation,
  withinCounts,
  type CountyPoint,
} from "../src/pages/next/pairing";
import { COMPARISON_CSV_HEADER, comparisonCsv } from "../src/pages/next/comparisonCsv";

const RUNS = { numRuns: 150 };
const KMS = [50, 100, 150] as const;

// ---- generators -------------------------------------------------------------------------------
const lat = fc.double({ min: -90, max: 90, noNaN: true, noDefaultInfinity: true });
const lon = fc.double({ min: -180, max: 180, noNaN: true, noDefaultInfinity: true });
const point = fc.record({ lat, lon });

/** Counties with unique ids drawn from a small shared pool, so two lists often overlap. */
const countyList = fc
  .uniqueArray(fc.integer({ min: 0, max: 30 }), { maxLength: 12 })
  .chain((ids) =>
    fc.tuple(...ids.map(() => point)).map((pts) =>
      ids.map<CountyPoint>((n, i) => ({ id: `c${n}`, name: `County ${n}`, state: "XX", lat: pts[i].lat, lon: pts[i].lon })),
    ),
  );

const specialChars = [",", '"', "\r", "\n", "a", "b", " ", "é", "日", "😀", "\u00a0"];
const field = fc.oneof(
  fc.string({ maxLength: 8 }),
  fc.array(fc.constantFrom(...specialChars), { maxLength: 8 }).map((a) => a.join("")),
);
/** At least two columns, so a record is never a single empty field (the parser skips blank lines). */
const table = fc.integer({ min: 2, max: 5 }).chain((w) =>
  fc.array(fc.array(field, { minLength: w, maxLength: w }), { minLength: 1, maxLength: 6 }),
);

const validRows = fc
  .array(
    fc.record({
      pathway: fc.constantFrom("ssp245", "ssp585"),
      cost: fc.constantFrom("low", "high"),
      budget: fc.integer({ min: 1, max: 50 }),
      lat,
      lon,
    }),
    { minLength: 1, maxLength: 10 },
  )
  .map((rs) =>
    rs.map((r, i) => ({
      pathway: r.pathway,
      cost_assumption: r.cost,
      budget: String(r.budget),
      step: String(i + 1),
      region_id: `r${i}`, // unique, so no duplicate within any Scenario
      region_name: `County ${i}`,
      state: "XX",
      lat: String(r.lat),
      lon: String(r.lon),
    })),
  );

const errorsOf = (r: ReturnType<typeof validateAllocation>) => (r.ok ? [] : r.errors);

// Feature: codex-design-completion, Property 3: Overlap equals the intersection and is symmetric
test("Property 3: overlap equals the ID intersection and is symmetric", () => {
  fc.assert(
    fc.property(countyList, countyList, (a, b) => {
      const bIds = new Set(b.map((c) => c.id));
      const expected = a.map((c) => c.id).filter((id) => bIds.has(id));
      const ab = compareScenarios(a, b);
      const ba = compareScenarios(b, a);
      expect(ab.overlap.length).toBe(expected.length);
      expect(new Set(ab.overlap)).toEqual(new Set(expected));
      expect(new Set(ba.overlap)).toEqual(new Set(ab.overlap));
      expect(ba.overlap.length).toBe(ab.overlap.length);
    }),
    RUNS,
  );
});

// Feature: codex-design-completion, Property 4: Distances are symmetric and zero for overlaps
test("Property 4: distances are symmetric, non-negative, zero for identical points and for overlaps", () => {
  const mk = (p: { lat: number; lon: number }): CountyPoint => ({ id: "x", name: "", state: "", ...p });
  fc.assert(
    fc.property(point, point, (p, q) => {
      const d = greatCircleKm(mk(p), mk(q));
      expect(d).toBeGreaterThanOrEqual(0);
      expect(Number.isFinite(d)).toBe(true);
      expect(d).toBeCloseTo(greatCircleKm(mk(q), mk(p)), 6);
      expect(greatCircleKm(mk(p), mk(p))).toBe(0);
    }),
    RUNS,
  );
  fc.assert(
    fc.property(countyList, countyList, (a, b) => {
      const c = compareScenarios(a, b);
      const overlap = new Set(c.overlap);
      // An overlap carries no distance entry, so none of them is reported with a non-zero km.
      for (const e of [...c.aOnly, ...c.bOnly]) expect(overlap.has(e.c.id)).toBe(false);
      // A county of A that sits at the exact coordinates of a county of B (different id) is at distance 0.
      for (const e of c.aOnly) {
        if (e.km !== null && b.some((o) => o.lat === e.c.lat && o.lon === e.c.lon)) expect(e.km).toBe(0);
      }
    }),
    RUNS,
  );
});

// Feature: codex-design-completion, Property 5: Within-counts are monotonic and partition each Scenario
test("Property 5: within-counts are monotonic and overlap + within + beyond equals the Scenario size", () => {
  fc.assert(
    fc.property(countyList, countyList, (a, b) => {
      const c = compareScenarios(a, b);
      if (c.emptySide !== null) return;
      const w = KMS.map((k) => withinCounts(c, k));
      for (let i = 1; i < w.length; i++) {
        expect(w[i].a).toBeGreaterThanOrEqual(w[i - 1].a);
        expect(w[i].b).toBeGreaterThanOrEqual(w[i - 1].b);
      }
      KMS.forEach((k, i) => {
        const beyondA = c.aOnly.filter((e) => e.km !== null && e.km > k).length;
        const beyondB = c.bOnly.filter((e) => e.km !== null && e.km > k).length;
        expect(w[i].overlap + w[i].a + beyondA).toBe(a.length);
        expect(w[i].overlap + w[i].b + beyondB).toBe(b.length);
        // Overlaps never enter the within-counts.
        expect(w[i].a).toBe(c.aOnly.filter((e) => e.km !== null && e.km <= k).length);
      });
    }),
    RUNS,
  );
});

// Feature: codex-design-completion, Property 6: Identical scenarios overlap completely
test("Property 6: a Scenario compared with itself overlaps completely", () => {
  fc.assert(
    fc.property(countyList, (a) => {
      const c = compareScenarios(a, a);
      expect(c.overlap.length).toBe(a.length);
      expect(c.aOnly).toEqual([]);
      expect(c.bOnly).toEqual([]);
      expect(c.sameScenario).toBe(a.length > 0);
      for (const k of KMS) expect(withinCounts(c, k)).toEqual({ a: 0, b: 0, overlap: a.length });
    }),
    RUNS,
  );
});

// Feature: codex-design-completion, Property 7: Comparison CSV round trip and escaping
test("Property 7: toCsv output parses back to the same table", () => {
  fc.assert(
    fc.property(table, (t) => {
      expect(parseRecords(toCsv(t))).toEqual(t);
    }),
    RUNS,
  );
});

// Feature: codex-design-completion, Property 7: Comparison CSV round trip and escaping
test("Property 7: fields with special characters are quoted with embedded quotes doubled", () => {
  fc.assert(
    fc.property(field, (f) => {
      const text = toCsv([[f, "k"]]);
      if (/[,"\r\n]/.test(f)) {
        expect(text).toBe(`"${f.replace(/"/g, '""')}",k`);
      } else {
        expect(text).toBe(`${f},k`);
      }
    }),
    RUNS,
  );
});

// Feature: codex-design-completion, Property 7: Comparison CSV round trip and escaping
test("Property 7: comparisonCsv parses to metadata, header, then exactly one correct record per county of A or B", () => {
  const scenario = fc.record({
    pathway: fc.constantFrom("ssp245", "ssp585"),
    cost: fc.constantFrom("low", "medium", "high"),
    budget: fc.integer({ min: 1, max: 50 }),
  });
  fc.assert(
    fc.property(countyList, countyList, scenario, scenario, fc.constantFrom(...KMS), (a, b, sa, sb, km) => {
      const c = compareScenarios(a, b);
      const bIds = new Set(b.map((x) => x.id));
      const aIds = new Set(a.map((x) => x.id));
      const overlapCounties = a.filter((x) => bIds.has(x.id));
      const records = parseRecords(comparisonCsv(c, sa, sb, km, overlapCounties));

      expect(records[0].join(" ")).toContain("xploratory");
      const metaText = records[0].join("\n");
      expect(metaText).toContain(`pathway ${sa.pathway}, cost ${sa.cost}, budget ${sa.budget}`);
      expect(metaText).toContain(`pathway ${sb.pathway}, cost ${sb.cost}, budget ${sb.budget}`);
      expect(metaText).toContain(`${km} km`);
      expect(records[1]).toEqual([...COMPARISON_CSV_HEADER]);

      const body = records.slice(2);
      const union = new Set([...aIds, ...bIds]);
      expect(body.length).toBe(union.size);
      expect(new Set(body.map((r) => r[0]))).toEqual(union);
      for (const r of body) {
        expect(r.length).toBe(COMPARISON_CSV_HEADER.length);
        const inA = aIds.has(r[0]);
        const inB = bIds.has(r[0]);
        expect(r[3]).toBe(inA && inB ? "both" : inA ? "A only" : "B only");
        if (inA && inB) expect(r[5]).toBe("overlap");
      }
      for (const r of body.filter((x) => x[3] !== "both")) {
        if (r[4] !== "") expect(r[5]).toBe(Number(r[4]) <= km ? "within" : "beyond");
        else expect(r[5]).toBe("not computed");
      }
    }),
    RUNS,
  );
});
// Feature: codex-design-completion, Property 8: Validators accept their own accepted output
test("Property 8: validateAllocation accepts valid rows and the same rows after a CSV round trip", () => {
  fc.assert(
    fc.property(validRows, (rows) => {
      expect(validateAllocation(rows)).toEqual({ ok: true });
      const columns = Object.keys(rows[0]);
      const again = parseCsv(toCsv([columns, ...rows.map((r) => columns.map((c) => (r as Record<string, string>)[c]))]));
      expect(again.rows).toEqual(rows);
      expect(validateAllocation(again.rows, "x.csv", again.columns)).toEqual({ ok: true });
    }),
    RUNS,
  );
});

// Feature: codex-design-completion, Property 9: Validators reject a single corrupted field and name it
test("Property 9: validateAllocation rejects one corrupted field and names it", () => {
  const corruption = fc.constantFrom("missing", "lat", "lon", "budget", "duplicate");
  const nonFinite = fc.constantFrom("NaN", "Infinity", "-Infinity", "", "abc");
  fc.assert(
    fc.property(
      validRows,
      corruption,
      fc.nat(),
      nonFinite,
      fc.constantFrom("pathway", "cost_assumption", "budget", "step", "region_id", "lat", "lon"),
      fc.double({ min: 0.001, max: 1000, noNaN: true }),
      fc.boolean(),
      (rows, kind, pick, bad, col, excess, negative) => {
        const i = pick % rows.length;
        const copy = rows.map((r) => ({ ...r }));
        let expectRow: number | null = i + 1;
        let expectText: string;
        if (kind === "missing") {
          for (const r of copy) delete (r as Record<string, string | undefined>)[col];
          expectRow = 0;
          expectText = col;
        } else if (kind === "lat") {
          copy[i].lat = String(negative ? -90 - excess : 90 + excess);
          expectText = "lat";
        } else if (kind === "lon") {
          copy[i].lon = String(negative ? -180 - excess : 180 + excess);
          expectText = "lon";
        } else if (kind === "budget") {
          copy[i].budget = bad;
          expectText = "budget";
        } else {
          copy.push({ ...copy[i] });
          expectRow = copy.length;
          expectText = "duplicate region_id";
        }
        const errs = errorsOf(validateAllocation(copy, "x.csv"));
        expect(errs.length).toBeGreaterThan(0);
        expect(errs.some((e) => e.includes(`row ${expectRow}`) && e.includes(expectText))).toBe(true);
        if (kind === "duplicate") expect(errs.some((e) => e.includes(copy[i].region_id))).toBe(true);
      },
    ),
    RUNS,
  );
});

// Real export: overlap equals an independently computed ID-set intersection (no hard-coded numbers).
test("real selected_counties.csv: overlap equals an independent ID-set intersection", () => {
  const t = parseCsv(readFileSync(join(process.cwd(), "public", "data", "allocation", "selected_counties.csv"), "utf8"));
  expect(validateAllocation(t.rows, "selected_counties.csv", t.columns)).toEqual({ ok: true });
  const scenarios = scenariosOf(t.rows);
  expect(scenarios.length).toBeGreaterThan(1);
  // Independent ID sets straight from the raw columns, not through countiesOf.
  const idSet = (s: (typeof scenarios)[number]) =>
    new Set(
      t.rows
        .filter((r) => r.pathway === s.pathway && r.cost_assumption === s.cost && Number(r.budget) === s.budget)
        .map((r) => r.region_id),
    );
  const sample = scenarios.slice(0, 6);
  let pairs = 0;
  for (const sa of sample) {
    for (const sb of sample) {
      const a = idSet(sa);
      const b = idSet(sb);
      const expected = [...a].filter((id) => b.has(id)).length;
      const c = compareScenarios(countiesOf(t.rows, sa), countiesOf(t.rows, sb));
      expect(c.overlap.length).toBe(expected);
      expect(c.aOnly.length).toBe(a.size - expected);
      expect(c.bOnly.length).toBe(b.size - expected);
      pairs++;
    }
  }
  expect(pairs).toBeGreaterThan(1);
});
