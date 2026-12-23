import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test, expect } from "@playwright/test";
import * as fc from "fast-check";
import {
  AGREEMENT_LABEL,
  CLIMATE_MODELS,
  agreementCounts,
  classifyAgreement,
  validateAgreementInputs,
  type AgreementClass,
  type AgreementInputs,
  type ModelSide,
} from "../src/data/agreement";
import { validateLandingSummary, type LandingSummary } from "../src/data/landingSummary";
import { parseCsv } from "../src/data/csv";
import { checkManifest, exportValidationPlugin } from "../vite/exportValidationPlugin.mjs";

const data = (p: string) => join(process.cwd(), "public/data", p);

// Feature: codex-design-completion, Property 1: Agreement classification is idempotent and model-order symmetric
test("Property 1: classification is idempotent and independent of model order", () => {
  const sides = fc.subarray([...CLIMATE_MODELS], { minLength: 0, maxLength: 2 }).chain((ms) =>
    fc.tuple(...ms.map((model) => fc.boolean().map((above): ModelSide => ({ model, above })))),
  );
  fc.assert(
    fc.property(sides, (s) => {
      const c = classifyAgreement(s);
      return classifyAgreement(s) === c && classifyAgreement([...s].reverse()) === c;
    }),
    { numRuns: 200 },
  );
});

test("classes follow the confirmed definitions and have labels", () => {
  const side = (model: string, above: boolean): ModelSide => ({ model, above });
  expect(classifyAgreement([])).toBe("no_data");
  expect(classifyAgreement([side("GFDL-ESM4", true), side("ACCESS-CM2", true)])).toBe("both_above");
  expect(classifyAgreement([side("GFDL-ESM4", false), side("ACCESS-CM2", false)])).toBe("both_below");
  expect(classifyAgreement([side("GFDL-ESM4", true), side("ACCESS-CM2", false)])).toBe("disagree");
  expect(Object.values(AGREEMENT_LABEL)).toEqual(["Both above threshold", "Both below threshold", "Models disagree", "No model data"]);
  const m = new Map<string, AgreementClass>([["a", "disagree"], ["b", "disagree"], ["c", "no_data"]]);
  expect(agreementCounts(m)).toEqual({ both_above: 0, both_below: 0, disagree: 2, no_data: 1 });
});

// Valid inputs generated from counties, thresholds and distances.
const validInputs = fc
  .tuple(fc.integer({ min: 1, max: 6 }), fc.double({ min: 0.1, max: 2, noNaN: true }))
  .chain(([n, threshold]) =>
    fc.array(fc.tuple(fc.double({ min: 0, max: 3, noNaN: true }), fc.double({ min: 0, max: 3, noNaN: true })), { minLength: n, maxLength: n }).map((ds): AgreementInputs => {
      const ids = ds.map((_, i) => String(10000 + i));
      const rows: Record<string, string>[] = [];
      ds.forEach(([a, b], i) =>
        CLIMATE_MODELS.forEach((model, k) => {
          const d = k === 0 ? a : b;
          rows.push({ region_id: ids[i], pathway: "ssp245", model, coverage_distance: String(d), above_threshold: d > threshold ? "1" : "0", threshold: String(threshold) });
        }),
      );
      return {
        coverageRows: rows,
        countyCounts: ids.map((id) => ({ id, source: "county_gap_ssp245.geojson", nModels: 4, nModelsAbove: 2 })),
        analysisIds: new Set(ids),
      };
    }),
  );

// Feature: codex-design-completion, Property 8: Validators accept their own accepted output
test("Property 8: validator accepts its own accepted output", () => {
  fc.assert(
    fc.property(validInputs, (v) => {
      const r = validateAgreementInputs(v);
      if (!r.ok) return false;
      const again = validateAgreementInputs(r.value);
      return again.ok && JSON.stringify(again.value.coverageRows) === JSON.stringify(v.coverageRows);
    }),
    { numRuns: 100 },
  );
});

// Feature: codex-design-completion, Property 9: Validators reject a single corrupted field and name it
test("Property 9: one corrupted field is rejected and named", () => {
  const corrupt: [string, (v: AgreementInputs) => AgreementInputs, RegExp][] = [
    ["n_models_above > n_models", (v) => ({ ...v, countyCounts: [{ ...v.countyCounts[0], nModelsAbove: 5 }, ...v.countyCounts.slice(1)] }), /n_models_above 5 exceeds n_models 4/],
    ["unknown model", (v) => ({ ...v, coverageRows: [{ ...v.coverageRows[0], model: "CESM2" }, ...v.coverageRows.slice(1)] }), /unknown climate model "CESM2"/],
    ["county outside the analysis set", (v) => ({ ...v, coverageRows: [{ ...v.coverageRows[0], region_id: "99999" }, ...v.coverageRows.slice(1)] }), /county 99999 is not an analysis county/],
    ["above_threshold contradicts distance", (v) => {
      const r = v.coverageRows[0];
      return { ...v, coverageRows: [{ ...r, above_threshold: r.above_threshold === "1" ? "0" : "1" }, ...v.coverageRows.slice(1)] };
    }, /above_threshold \d disagrees with coverage_distance/],
    ["non-finite distance", (v) => ({ ...v, coverageRows: [{ ...v.coverageRows[0], coverage_distance: "NaN" }, ...v.coverageRows.slice(1)] }), /coverage_distance is not a finite number/],
    ["missing column", (v) => {
      const { threshold: _t, ...rest } = v.coverageRows[0];
      return { ...v, coverageRows: [rest, ...v.coverageRows.slice(1)] };
    }, /missing column threshold/],
  ];
  fc.assert(
    fc.property(validInputs, fc.constantFrom(...corrupt), (v, [, f, re]) => {
      const r = validateAgreementInputs(f(v));
      return !r.ok && r.errors.some((e) => re.test(e) && /^(coverage_projected\.csv|county_gap_ssp245\.geojson): row 1:/.test(e));
    }),
    { numRuns: 100 },
  );
});

test("the validator lists every failed check, not only the first", () => {
  const row = (id: string, model: string) => ({ region_id: id, pathway: "ssp245", model, coverage_distance: "1", above_threshold: "1", threshold: "0.5" });
  const v: AgreementInputs = {
    coverageRows: ["10000", "10001"].flatMap((id) => CLIMATE_MODELS.map((m) => row(id, m))),
    countyCounts: [],
    analysisIds: new Set(["10000", "10001"]),
  };
  const bad: AgreementInputs = { ...v, coverageRows: v.coverageRows.map((r) => ({ ...r, model: "CESM2" })) };
  const r = validateAgreementInputs(bad);
  expect(r.ok).toBe(false);
  if (!r.ok) expect(r.errors.filter((e) => /unknown climate model/.test(e)).length).toBe(v.coverageRows.length);
});

test("the real exports pass the validator and the plugin", () => {
  const rows = parseCsv(readFileSync(data("climate_gap/coverage_projected.csv"), "utf8")).rows.filter((r) => r.model !== "ensemble_mean");
  const counts: AgreementInputs["countyCounts"] = [];
  const ids = new Set<string>();
  for (const p of ["observed", "ssp245", "ssp585"]) {
    const fc = JSON.parse(readFileSync(data(`climate_gap/county_gap_${p}.geojson`), "utf8"));
    for (const f of fc.features) {
      ids.add(f.properties.region_id);
      counts.push({ id: f.properties.region_id, source: `county_gap_${p}.geojson`, nModels: f.properties.n_models ?? null, nModelsAbove: f.properties.n_models_above ?? null });
    }
  }
  const r = validateAgreementInputs({ coverageRows: rows, countyCounts: counts, analysisIds: ids });
  expect(r.ok ? [] : r.errors.slice(0, 20)).toEqual([]);
  const plugin = exportValidationPlugin(process.cwd()) as unknown as { buildStart: () => void };
  expect(() => plugin.buildStart()).not.toThrow();
});

test("manifest status other than computed, and a missing export, fail the plugin with every check listed", () => {
  expect(checkManifest({ status: "computed" }, "x.csv")).toEqual([]);
  expect(checkManifest({ status: "pending" }, "x.csv")[0]).toContain("x.csv");
  expect(checkManifest(null, "x.csv")).toHaveLength(1);
  const plugin = exportValidationPlugin("Z:/does-not-exist") as unknown as { buildStart: () => void };
  let msg = "";
  try {
    plugin.buildStart();
  } catch (e) {
    msg = (e as Error).message;
  }
  expect(msg).toContain("coverage_projected.csv");
  expect(msg).toContain("county_gap_ssp585.geojson");
});

// Property 2 is based on the per-model rows. The geojson n_models is 4 (both pathways combined) and often blank,
// so it cannot define the class for one pathway.
// Feature: codex-design-completion, Property 2: Agreement class matches the per-county model counts
test("Property 2: the class matches the count of models above the threshold", () => {
  const county = fc.record({ present: fc.boolean(), a: fc.boolean(), b: fc.boolean() });
  fc.assert(
    fc.property(fc.array(county, { minLength: 1, maxLength: 20 }), (cs) => {
      return cs.every((c) => {
        const sides: ModelSide[] = c.present ? [{ model: CLIMATE_MODELS[0], above: c.a }, { model: CLIMATE_MODELS[1], above: c.b }] : [];
        const above = sides.filter((s) => s.above).length;
        const expected: AgreementClass = sides.length === 0 ? "no_data" : above === 2 ? "both_above" : above === 0 ? "both_below" : "disagree";
        return classifyAgreement(sides) === expected;
      });
    }),
    { numRuns: 200 },
  );
});

// Feature: codex-design-completion, Property 8: Validators accept their own accepted output (landing summary)
const validLanding = fc
  .record({
    nCounties: fc.integer({ min: 1, max: 5000 }),
    start: fc.integer({ min: 1900, max: 2100 }),
    gap: fc.integer({ min: 1, max: 100 }),
    by: fc.integer({ min: 1900, max: 2100 }),
    bgap: fc.integer({ min: 1, max: 60 }),
    usableLocations: fc.integer({ min: 1, max: 1000 }),
    extra: fc.integer({ min: 0, max: 5000 }),
    observed: fc.double({ min: 0, max: 1, noNaN: true }),
    ssp245: fc.double({ min: 0, max: 1, noNaN: true }),
    ssp585: fc.double({ min: 0, max: 1, noNaN: true }),
  })
  .map((g): LandingSummary => ({
    nCounties: g.nCounties,
    projectedPeriod: `${g.start}-${g.start + g.gap}`,
    baselineYears: [g.by, g.by + g.bgap],
    usableLocations: g.usableLocations,
    usableLocationYears: g.usableLocations + g.extra,
    shareAboveWeighted: { observed: g.observed, ssp245: g.ssp245, ssp585: g.ssp585 },
  }));

test("Property 8: validateLandingSummary accepts its own accepted output", () => {
  fc.assert(
    fc.property(validLanding, (s) => {
      const r = validateLandingSummary(s);
      if (!r.ok) return false;
      const again = validateLandingSummary(JSON.parse(JSON.stringify(r.value)));
      return again.ok && JSON.stringify(again.value) === JSON.stringify(r.value);
    }),
    { numRuns: 100 },
  );
});

// Feature: codex-design-completion, Property 9: Validators reject a single corrupted field and name it (landing summary)
test("Property 9: validateLandingSummary rejects one corrupted field and names it", () => {
  const corrupt: [(s: LandingSummary) => unknown, RegExp][] = [
    [(s) => ({ ...s, nCounties: 0 }), /nCounties/],
    [(s) => ({ ...s, nCounties: Number.NaN }), /nCounties/],
    [(s) => ({ ...s, projectedPeriod: "20xx-2100" }), /projectedPeriod/],
    [(s) => ({ ...s, baselineYears: [s.baselineYears[1], s.baselineYears[0]] }), /baselineYears/],
    [(s) => ({ ...s, usableLocations: -1 }), /usableLocations/],
    [(s) => ({ ...s, usableLocationYears: s.usableLocations - 1 }), /usableLocationYears/],
    [(s) => ({ ...s, shareAboveWeighted: { ...s.shareAboveWeighted, ssp585: 1.5 } }), /shareAboveWeighted/],
    [(s) => ({ ...s, shareAboveWeighted: { ...s.shareAboveWeighted, observed: Number.POSITIVE_INFINITY } }), /shareAboveWeighted/],
    [(s) => { const { usableLocationYears: _u, ...rest } = s; return rest; }, /usableLocationYears/],
    [(s) => { const { shareAboveWeighted: _w, ...rest } = s; return rest; }, /shareAboveWeighted/],
    [(s) => ({ ...s, nCounties: "5" }), /nCounties/],
  ];
  fc.assert(
    fc.property(validLanding, fc.constantFrom(...corrupt), (s, [f, re]) => {
      const r = validateLandingSummary(f(s));
      return !r.ok && r.errors.some((e) => re.test(e));
    }),
    { numRuns: 100 },
  );
});

test("real exports: agreement counts equal an independent count and total the analysis counties", () => {
  const rows = parseCsv(readFileSync(data("climate_gap/coverage_projected.csv"), "utf8")).rows.filter((r) => r.model !== "ensemble_mean");
  for (const p of ["ssp245", "ssp585"]) {
    const gj = JSON.parse(readFileSync(data(`climate_gap/county_gap_${p}.geojson`), "utf8"));
    const ids: string[] = gj.features.map((f: { properties: { region_id: string } }) => f.properties.region_id);
    const pr = rows.filter((r) => r.pathway === p);
    const sidesBy = new Map<string, ModelSide[]>();
    for (const r of pr) {
      const l = sidesBy.get(r.region_id) ?? [];
      l.push({ model: r.model, above: r.above_threshold === "1" });
      sidesBy.set(r.region_id, l);
    }
    const classes = new Map<string, AgreementClass>(ids.map((id) => [id, classifyAgreement(sidesBy.get(id) ?? [])]));
    // Independent count: tally rows per county directly.
    const n = new Map<string, number>();
    const up = new Map<string, number>();
    for (const r of pr) {
      n.set(r.region_id, (n.get(r.region_id) ?? 0) + 1);
      if (r.above_threshold === "1") up.set(r.region_id, (up.get(r.region_id) ?? 0) + 1);
    }
    const expected = { both_above: 0, both_below: 0, disagree: 0, no_data: 0 };
    for (const id of ids) {
      const total = n.get(id) ?? 0;
      const above = up.get(id) ?? 0;
      if (total < 2) expected.no_data++;
      else if (above === total) expected.both_above++;
      else if (above === 0) expected.both_below++;
      else expected.disagree++;
    }
    const counts = agreementCounts(classes);
    expect(counts, p).toEqual(expected);
    expect(counts.both_above + counts.both_below + counts.disagree + counts.no_data, p).toBe(ids.length);
    expect(classes.size, p).toBe(new Set(ids).size);
  }
});