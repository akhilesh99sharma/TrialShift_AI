import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test, expect } from "@playwright/test";
import * as fc from "fast-check";
import { parseCsv } from "../src/data/csv";
import type { SplitMeta } from "../src/pages/prediction/data";
import { populations, type TaskPopulations } from "../src/pages/prediction/populations";

const dir = join(process.cwd(), "public", "data", "prediction");
const split = JSON.parse(readFileSync(join(dir, "split_metadata.json"), "utf-8")) as SplitMeta;
const metrics = parseCsv(readFileSync(join(dir, "metrics.csv"), "utf-8")).rows;

const EXPECTED: Record<string, TaskPopulations> = {
  primary: {
    full: { plots: 35836, hybrids: 4615, envs: 54 },
    evaluated: { plots: 35808, hybrids: 4596, envs: 54 },
  },
  future_like: {
    full: { plots: 18274, hybrids: 556, envs: 27 },
    evaluated: { plots: 18164, hybrids: 549, envs: 27 },
  },
};

test("real exports give the four expected populations", () => {
  for (const p of Object.keys(EXPECTED)) expect(populations(split, metrics, p)).toEqual(EXPECTED[p]);
});

// Property 23: Benchmark counts follow the selected task.
test("Property 23: counts of the selected partition only", () => {
  fc.assert(
    fc.property(fc.constantFrom(...Object.keys(EXPECTED)), (p) => {
      const got = populations(split, metrics, p) as TaskPopulations;
      const other = Object.keys(EXPECTED).find((q) => q !== p) as string;
      expect(got).toEqual(EXPECTED[p]);
      expect(got).not.toEqual(EXPECTED[other]);
    }),
  );
});

test("Property 23: random partitions map to their own exported values", () => {
  const pop = fc.record({ a: fc.nat(100000), b: fc.nat(10000), c: fc.nat(200), d: fc.nat(100000), e: fc.nat(10000) });
  fc.assert(
    fc.property(pop, pop, ({ a, b, c, d, e }, o) => {
      const s: SplitMeta = {
        split_id: "x",
        group_key: "g",
        partitions: {
          t1: { n_groups: { test: c }, n_records: { test: a }, holdout_years: [], test_years: [], n_test_hybrids: b },
          t2: { n_groups: { test: o.c }, n_records: { test: o.a }, holdout_years: [], test_years: [], n_test_hybrids: o.b },
        },
      };
      const row = (partition: string, n: number, h: number, env: number) => ({
        partition, n_test: String(n), n_test_hybrids: String(h), n_test_envs: String(env),
      });
      const m = [row("t1", d, e, c), row("t1", d, e, c), row("t2", o.d, o.e, o.c)];
      expect(populations(s, m, "t1")).toEqual({ full: { plots: a, hybrids: b, envs: c }, evaluated: { plots: d, hybrids: e, envs: c } });
      expect(populations(s, m, "t2")).toEqual({ full: { plots: o.a, hybrids: o.b, envs: o.c }, evaluated: { plots: o.d, hybrids: o.e, envs: o.c } });
    }),
  );
});

test("disagreeing rows or unknown partition are not evaluated", () => {
  const bad = metrics.map((r, i) => (i === 0 ? { ...r, n_test: "1" } : r));
  expect(populations(split, bad, "primary")).toMatchObject({ status: "not_evaluated" });
  expect(populations(split, metrics, "unseen")).toMatchObject({ status: "not_evaluated" });
});
