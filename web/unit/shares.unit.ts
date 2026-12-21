import { expect, test } from "@playwright/test";
import * as fc from "fast-check";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import type { Summary, SummaryBlock } from "../src/data/exports";
import { projectedMeans, scenarioShare, unweightedCount } from "../src/pages/map/shares";

const block = (n: number, k: number, w: number): SummaryBlock => ({
  n_regions: n,
  share_above_unweighted: Math.round((k / n) * 1e6) / 1e6,
  share_above_weighted: w,
  gap_score_weighted: 0,
  gap_score_unweighted: 0,
});

// Feature: trialshift-revision, Property 25: Share and count derivations match their sources
test("count is round(share * n) for exports rounded to 6 decimals", () => {
  fc.assert(
    fc.property(fc.integer({ min: 1, max: 3200 }), fc.nat(), (n, r) => {
      const k = r % (n + 1);
      const c = unweightedCount({ observed_baseline: block(n, k, 0) });
      expect(c).toEqual({ n: k, of: n });
    }),
  );
});

test("count is withheld when share * n is not near an integer", () => {
  expect(unweightedCount({ observed_baseline: block(997, 50, 0) })).toEqual({ n: 50, of: 997 });
  expect(unweightedCount({ observed_baseline: { n_regions: 997, share_above_unweighted: 0.0507 } })).toBeNull();
});

test("projected mean equals the mean of the per-model weighted shares", () => {
  const w = fc.double({ min: 0, max: 1, noNaN: true });
  fc.assert(
    fc.property(fc.array(w, { minLength: 1, maxLength: 4 }), fc.array(w, { minLength: 1, maxLength: 4 }), w, (a, b, h) => {
      const models: Record<string, SummaryBlock> = {};
      a.forEach((v, i) => (models[`ssp245/M${i}`] = block(10, 1, v)));
      b.forEach((v, i) => (models[`ssp585/M${i}`] = block(10, 1, v)));
      const s: Summary = { threshold: 1, observed_baseline: block(10, 1, h), scenario_models: models };
      const m = projectedMeans(s);
      const mean = (x: number[]) => x.reduce((p, q) => p + q, 0) / x.length;
      expect(m?.ssp245).toBeCloseTo(mean(a), 9);
      expect(m?.ssp585).toBeCloseTo(mean(b), 9);
      expect(m?.historical).toBe(h);
      expect(scenarioShare(s, "ssp245")?.models).toBe(a.length);
    }),
  );
});

test("summary_metrics.json gives 50 of 997", () => {
  const s = JSON.parse(readFileSync(join(process.cwd(), "public/data/climate_gap/summary_metrics.json"), "utf8"));
  expect(unweightedCount(s)).toEqual({ n: 50, of: 997 });
});

// Source check: "set by design" must not sit near a percentage (Requirement 10.5).
function walk(dir: string, out: string[] = []): string[] {
  for (const e of readdirSync(dir)) {
    const p = join(dir, e);
    if (statSync(p).isDirectory()) walk(p, out);
    else if (/\.(ts|tsx)$/.test(e)) out.push(p);
  }
  return out;
}

test("source never says 'set by design' near a percentage", () => {
  const near = /set by design[\s\S]{0,80}(\d\s*%|pct\(|percent)|(\d\s*%|pct\(|percent)[\s\S]{0,80}set by design/i;
  const bad = walk(join(process.cwd(), "src")).filter((f) => near.test(readFileSync(f, "utf8")));
  expect(bad).toEqual([]);
});

test("the source check catches the old wording", () => {
  const near = /set by design[\s\S]{0,80}(\d\s*%|pct\(|percent)|(\d\s*%|pct\(|percent)[\s\S]{0,80}set by design/i;
  expect(near.test("Observed baseline: ${pct(base)}% (set by design)")).toBe(true);
});
