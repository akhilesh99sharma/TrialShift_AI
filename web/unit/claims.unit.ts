import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test, expect } from "@playwright/test";
import * as fc from "fast-check";
import { parseCsv } from "../src/data/csv";
import { benchmarkClaims, mae3, type Claim, type Evidence, type ModelMetric } from "../src/pages/prediction/claims";

const rows = parseCsv(readFileSync(join(process.cwd(), "public", "data", "prediction", "metrics.csv"), "utf-8")).rows;
const metricsFor = (partition: string): ModelMetric[] =>
  rows
    .filter((r) => r.partition === partition)
    .map((r) => ({ key: r.model, role: r.role as ModelMetric["role"], mae: Number(r.mae) }));
const exportRows = (file: string) => parseCsv(readFileSync(join(process.cwd(), "public", "data", file), "utf-8")).rows;
const evidence = (): Evidence => ({
  validation: exportRows("validation_model_summary.csv").map((r) => ({
    design: r.design,
    model: r.model,
    n_units: Number(r.n_units),
    mean_mae_plot_weighted: Number(r.mean_mae_plot_weighted),
    units_lowest_mae_of_main_models: r.units_lowest_mae_of_main_models === "" ? null : Number(r.units_lowest_mae_of_main_models),
  })),
  paired: exportRows("paired_uncertainty_site_clustered.csv").map((r) => ({
    partition: r.partition,
    model: r.model,
    reference: r.reference,
    weighting: r.weighting,
    mean_difference: Number(r.mean_difference),
    ci_low: Number(r.ci_low),
    ci_high: Number(r.ci_high),
  })),
});
const text = (cs: Claim[], id: Claim["id"]) => cs.find((c) => c.id === id)?.text ?? "";

test("real exports give the expected statements and values", () => {
  const primary = metricsFor("primary");
  const holdout = metricsFor("future_like");
  const mae = (rs: ModelMetric[], k: string) => rs.find((r) => r.key === k)?.mae as number;
  expect(mae3(mae(primary, "ridge"))).toBe("2.392");
  expect(mae3(mae(primary, "genomic_ridge_env_only"))).toBe("2.386");
  expect(mae3(mae(primary, "genomic_ridge"))).toBe("2.400");
  expect(mae3(mae(primary, "hgb"))).toBe("2.444");
  expect(mae3(mae(holdout, "ridge"))).toBe("2.451");
  expect(mae3(mae(holdout, "genomic_ridge"))).toBe("2.310");
  expect(mae3(mae(holdout, "hgb"))).toBe("2.160");
  const cs = benchmarkClaims(primary, holdout, "ridge", evidence());
  expect(cs.map((c) => c.id)).toEqual(["full_vs_ridge", "split_dependence", "env_only_vs_ridge", "holdout_2023"]);
  expect(text(cs, "split_dependence")).toBe(
    "Model performance depends on how validation is conducted. Neither full model outperformed ridge on the original grouped split. Genomic ridge achieved lower average prediction error across ten repeated grouped splits, while ridge performed best among the three main models in all three rolling-year evaluations.",
  );
  expect(text(cs, "env_only_vs_ridge")).toContain("within noise (mean -0.006 Mg/ha, site-clustered 95% interval -0.016 to +0.005 Mg/ha)");
  expect(text(cs, "env_only_vs_ridge")).not.toContain("no paired uncertainty");
  expect(text(cs, "full_vs_ridge")).toContain("Neither full genotype-plus-environment model beat ridge on primary plot MAE");
  expect(text(cs, "env_only_vs_ridge")).toContain("not claimed as an improvement");
  expect(text(cs, "env_only_vs_ridge")).toContain("0.006 Mg/ha lower than ridge");
  expect(text(cs, "holdout_2023")).toContain("Both full genotype-plus-environment models beat ridge on the 2023 holdout");
  expect(text(cs, "holdout_2023")).toContain("genomic ridge 2.310 and HGB 2.160 against ridge 2.451");
  console.log(cs.map((c) => c.text).join("\n"));
});

test("no holdout means no 2023 statement", () => {
  expect(benchmarkClaims(metricsFor("primary"), null).map((c) => c.id)).not.toContain("holdout_2023");
});

const mk = (ridge: number, g: number, h: number, env: number): ModelMetric[] => [
  { key: "ridge", role: "baseline", mae: ridge },
  { key: "genomic_ridge", role: "ml", mae: g },
  { key: "hgb", role: "ml", mae: h },
  { key: "genomic_ridge_env_only", role: "ablation", mae: env },
];
const val = fc.double({ min: 1, max: 4, noNaN: true });
const three = (s: string) => [...s.matchAll(/\d+\.\d+/g)].every((m) => /^\d+\.\d{3}$/.test(m[0]));

// Property 24: Benchmark statements agree with the exported metrics.
test("Property 24: statements flip with the metrics and keep one precision", () => {
  fc.assert(
    fc.property(val, val, val, val, val, val, val, (r, g, h, env, r23, g23, h23) => {
      const cs = benchmarkClaims(mk(r, g, h, env), mk(r23, g23, h23, env));
      const full = text(cs, "full_vs_ridge");
      expect(full.startsWith("Neither full genotype-plus-environment model beat ridge")).toBe(g >= r && h >= r);
      expect(full.startsWith("Both")).toBe(g < r && h < r);
      expect(full).toContain(`ridge ${mae3(r)}`);
      expect(full).toContain(`genomic ridge ${mae3(g)}`);
      expect(full).toContain(`HGB ${mae3(h)}`);
      const envText = text(cs, "env_only_vs_ridge");
      expect(envText).toContain("not claimed as an improvement");
      expect(envText).toContain("paired uncertainty result is not available");
      expect(envText).not.toMatch(/beat|better|improves|outperform/i);
      const h23t = text(cs, "holdout_2023");
      expect(h23t.startsWith("Both")).toBe(g23 < r23 && h23 < r23);
      expect(h23t.startsWith("Neither")).toBe(g23 >= r23 && h23 >= r23);
      expect(h23t).toContain(`ridge ${mae3(r23)}`);
      for (const c of cs) expect(three(c.text)).toBe(true);
    }),
  );
});

test("Property 24: with the validation exports the split-dependent and paired statements follow them", () => {
  const ev = evidence();
  const cs = benchmarkClaims(mk(2.5, 2.4, 2.6, 2.5), null, "ridge", ev);
  expect(text(cs, "split_dependence")).toContain("Only genomic ridge outperformed ridge on the original grouped split.");
  const flipped: Evidence = {
    ...ev,
    validation: ev.validation.map((r) => (r.design === "rolling_years" && r.model === "ridge" ? { ...r, units_lowest_mae_of_main_models: 1 } : r)),
  };
  expect(text(benchmarkClaims(mk(2.5, 2.4, 2.6, 2.5), null, "ridge", flipped), "split_dependence")).toContain("performed best among the three main models in one of three rolling-year");
  expect(text(benchmarkClaims(mk(2.5, 2.4, 2.6, 2.5), null, "ridge", { ...ev, paired: ev.paired.map((p) => ({ ...p, ci_low: 0.01, ci_high: 0.02 })) }), "env_only_vs_ridge")).toContain("interval excludes zero");
});
test("Property 24: a lone winner is named and a tie is not a win", () => {
  expect(text(benchmarkClaims(mk(2.5, 2.4, 2.6, 2.5), null), "full_vs_ridge")).toMatch(/^Only genomic ridge beat ridge/);
  expect(text(benchmarkClaims(mk(2.5, 2.5, 2.5, 2.5), null), "full_vs_ridge")).toMatch(/^Neither/);
});
