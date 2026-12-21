import { test, expect } from "@playwright/test";
import * as fc from "fast-check";
import type { Manifest } from "../src/data/loadExport";
import {
  buildKeyedTable,
  DuplicateKeyError,
  ManifestMismatchError,
  type BuildContext,
  type ResultKey,
} from "../src/data/keyed";

const RUN = "run-1";
const manifest = { run_id: RUN } as unknown as Manifest;
const PATHWAYS = ["ssp245", "ssp585"] as const;
const COSTS = ["low", "medium", "high"] as const;
const STRATEGIES = ["greedy", "random"] as const;

function ctx(over: Partial<BuildContext<number>> = {}): BuildContext<number> {
  return {
    manifest,
    mode: "budget",
    declared: { pathways: PATHWAYS, costs: COSTS },
    toKey: (r) => ({
      mode: "budget",
      pathway: r.pathway,
      cost: r.cost,
      level: Number(r.level),
      strategy: r.strategy,
    }),
    toValue: (r) => (r.value === "" ? null : Number(r.value)),
    ...over,
  };
}

type Row = Record<string, string>;
const keyArb = fc.record({
  pathway: fc.constantFrom(...PATHWAYS),
  cost: fc.constantFrom(...COSTS),
  level: fc.integer({ min: 1, max: 30 }),
  strategy: fc.constantFrom(...STRATEGIES),
});
const tableArb = fc
  .uniqueArray(keyArb, { selector: (k) => `${k.pathway}|${k.cost}|${k.level}|${k.strategy}`, minLength: 1, maxLength: 25 })
  .chain((keys) =>
    fc.array(fc.integer({ min: 0, max: 1000 }), { minLength: keys.length, maxLength: keys.length }).map((vals) =>
      keys.map((k, i): Row => ({ ...k, level: String(k.level), value: String(vals[i]) })),
    ),
  );
const rk = (r: Row): ResultKey => ({
  run: RUN,
  mode: "budget",
  pathway: r.pathway,
  cost: r.cost,
  level: Number(r.level),
  strategy: r.strategy,
});

// Feature: trialshift-revision, Property 1: Keyed lookup is independent of row order. Validates 7.1, 7.5
test("Property 1: lookup is independent of row order", () => {
  fc.assert(
    fc.property(tableArb, (rows) => {
      const shuffled = [...rows].reverse();
      const rotated = [...rows.slice(1), rows[0]];
      const a = buildKeyedTable(rows, ctx());
      for (const other of [shuffled, rotated]) {
        const b = buildKeyedTable(other, ctx());
        expect(b.size).toBe(a.size);
        for (const r of rows) expect(b.get(rk(r))).toEqual(a.get(rk(r)));
      }
      for (const r of rows) {
        const hit = a.get(rk(r));
        expect(hit.status === "found" && hit.value).toBe(Number(r.value));
      }
    }),
  );
});

// Feature: trialshift-revision, Property 1 (permutation form). Validates 7.1
test("Property 1: arbitrary permutations give identical lookups", () => {
  fc.assert(
    fc.property(
      tableArb.chain((rows) => fc.tuple(fc.constant(rows), fc.shuffledSubarray(rows, { minLength: rows.length, maxLength: rows.length }))),
      ([rows, perm]) => {
        const a = buildKeyedTable(rows, ctx());
        const b = buildKeyedTable(perm, ctx());
        for (const r of rows) expect(b.get(rk(r))).toEqual(a.get(rk(r)));
      },
    ),
  );
});

// Feature: trialshift-revision, Property 2: Duplicate keys are rejected. Validates 7.2
test("Property 2: duplicate keys are rejected", () => {
  fc.assert(
    fc.property(tableArb, fc.nat(), fc.nat(), (rows, i, j) => {
      const src = i % rows.length;
      const at = j % (rows.length + 1);
      const dup = { ...rows[src], value: "-5" };
      const withDup = [...rows.slice(0, at), dup, ...rows.slice(at)];
      expect(() => buildKeyedTable(withDup, ctx())).toThrow(DuplicateKeyError);
    }),
  );
});

// Feature: trialshift-revision, Property 2: level is normalised, so "5" and "5.0" collide. Validates 7.2
test("Property 2: numerically equal levels with different text are duplicates", () => {
  const base = { pathway: "ssp245", cost: "low", strategy: "greedy", value: "1" };
  expect(() => buildKeyedTable([{ ...base, level: "5" }, { ...base, level: "5.0" }], ctx())).toThrow(DuplicateKeyError);
});

// Feature: trialshift-revision, Property 3: An absent key is "not evaluated". Validates 7.3, 7.5
test("Property 3: absent key is not_evaluated, never zero or a neighbour", () => {
  fc.assert(
    fc.property(tableArb, keyArb, (rows, k) => {
      const t = buildKeyedTable(rows, ctx());
      const key: ResultKey = { run: RUN, mode: "budget", ...k };
      const present = rows.some((r) => r.pathway === k.pathway && r.cost === k.cost && Number(r.level) === k.level && r.strategy === k.strategy);
      fc.pre(!present);
      const res = t.get(key);
      expect(res.status).toBe("not_evaluated");
      expect(res).not.toHaveProperty("value");
      if (res.status === "not_evaluated") expect(res.reason).toBe("no_row");
    }),
  );
});

// Feature: trialshift-revision, Property 3: wrong run or item never matches a present row. Validates 7.3
test("Property 3: a different run, mode or item is not evaluated", () => {
  fc.assert(
    fc.property(tableArb, (rows) => {
      const t = buildKeyedTable(rows, ctx());
      const k = rk(rows[0]);
      expect(t.get({ ...k, run: "other" }).status).toBe("not_evaluated");
      expect(t.get({ ...k, mode: "count" }).status).toBe("not_evaluated");
      expect(t.get({ ...k, item: "step:1" }).status).toBe("not_evaluated");
      expect(t.get(k).status).toBe("found");
    }),
  );
});

// Feature: trialshift-revision, Property 4: Rows that disagree with the Manifest are rejected. Validates 7.4
test("Property 4: undeclared pathway or cost is rejected", () => {
  fc.assert(
    fc.property(tableArb, fc.nat(), fc.constantFrom("pathway", "cost"), (rows, i, field) => {
      const at = i % rows.length;
      const bad = rows.map((r, n) => (n === at ? { ...r, [field]: "undeclared" } : r));
      try {
        buildKeyedTable(bad, ctx());
        throw new Error("expected rejection");
      } catch (e) {
        expect(e).toBeInstanceOf(ManifestMismatchError);
        expect((e as ManifestMismatchError).field).toBe(field);
        expect((e as ManifestMismatchError).row).toBe(at);
      }
    }),
  );
});

// Feature: trialshift-revision, Property 4: a row run_id or mode differing from the Manifest is rejected. Validates 7.4
test("Property 4: foreign run_id and wrong mode are rejected", () => {
  fc.assert(
    fc.property(tableArb, fc.nat(), (rows, i) => {
      const at = i % rows.length;
      const withRun = rows.map((r, n) => ({ ...r, run_id: n === at ? "other-run" : RUN }));
      expect(() => buildKeyedTable(withRun, ctx({ rowRun: (r) => r.run_id }))).toThrow(ManifestMismatchError);
      const okRun = rows.map((r) => ({ ...r, run_id: RUN }));
      expect(() => buildKeyedTable(okRun, ctx({ rowRun: (r) => r.run_id }))).not.toThrow();
      expect(() =>
        buildKeyedTable(rows, ctx({ toKey: (r) => ({ mode: "count", pathway: r.pathway, cost: r.cost, level: Number(r.level), strategy: r.strategy }) })),
      ).toThrow(ManifestMismatchError);
    }),
  );
});

// Feature: trialshift-revision, truly-missing-data fixture. Validates 7.3, 7.7
test("truly missing data: empty value and absent row both give not_evaluated", () => {
  const rows: Row[] = [
    { pathway: "ssp245", cost: "low", level: "5", strategy: "greedy", value: "" },
    { pathway: "ssp245", cost: "low", level: "10", strategy: "greedy", value: "0" },
  ];
  const t = buildKeyedTable(rows, ctx());
  const key = (level: number): ResultKey => ({ run: RUN, mode: "budget", pathway: "ssp245", cost: "low", level, strategy: "greedy" });
  const empty = t.get(key(5));
  expect(empty).toMatchObject({ status: "not_evaluated", reason: "empty_value" });
  expect(empty).not.toHaveProperty("value");
  expect(t.get(key(7))).toMatchObject({ status: "not_evaluated", reason: "no_row" });
  // a genuine zero stays a found zero, distinct from missing
  expect(t.get(key(10))).toEqual({ status: "found", value: 0 });
});
