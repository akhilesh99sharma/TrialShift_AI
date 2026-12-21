// Shared golden fixture: keyed.ts must accept and reject the same cases as the Python export contract.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test, expect } from "@playwright/test";
import { parseCsv } from "../src/data/csv";
import type { Manifest } from "../src/data/loadExport";
import { buildKeyedTable, DuplicateKeyError, ManifestMismatchError, keyString, type Mode } from "../src/data/keyed";

const dir = join(process.cwd(), "..", "tests", "fixtures", "export_contract");
const read = (f: string) => readFileSync(join(dir, f), "utf-8");
const spec = JSON.parse(read("cases.json")) as {
  mode: Mode;
  declared_pathways: string[];
  declared_costs: string[];
  cases: { file: string; accept: boolean; mentions?: string[] }[];
};
const manifest = JSON.parse(read("golden.manifest.json")) as Manifest;

function build(file: string) {
  const rows = parseCsv(read(file)).rows;
  return buildKeyedTable(rows, {
    manifest,
    mode: spec.mode,
    declared: { pathways: spec.declared_pathways, costs: spec.declared_costs },
    rowRun: (r) => r.run_id ?? null,
    toKey: (r) => ({
      mode: r.mode as Mode,
      pathway: r.pathway,
      cost: r.cost_assumption,
      level: Number(r.budget),
      strategy: r.strategy,
    }),
    toValue: (r) => Number(r.coverage),
  });
}

for (const c of spec.cases) {
  test(`golden ${c.file}: ${c.accept ? "accepted" : "rejected"}`, () => {
    if (c.accept) {
      const t = build(c.file);
      expect(t.size).toBe(4);
      const hit = t.get({ run: "golden-run", mode: "count", pathway: "ssp585", cost: "unit", level: 10, strategy: "greedy" });
      expect(hit.status === "found" && hit.value).toBe(0.6);
      return;
    }
    let err: unknown;
    try {
      build(c.file);
    } catch (e) {
      err = e;
    }
    expect(err, "expected a rejection").toBeInstanceOf(Error);
    const msg = (err as Error).message;
    for (const token of c.mentions ?? []) expect(msg).toContain(token);
    if (c.file === "duplicate_key.csv") {
      expect(err).toBeInstanceOf(DuplicateKeyError);
      expect(msg).toContain(
        keyString({ run: "golden-run", mode: "count", pathway: "ssp245", cost: "unit", level: 5, strategy: "greedy" }),
      );
    } else {
      expect(err).toBeInstanceOf(ManifestMismatchError);
    }
  });
}
