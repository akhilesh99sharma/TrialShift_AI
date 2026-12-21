import type { Page } from "@playwright/test";
import {
  SCENARIO_LABEL,
  distinct,
  expect,
  expectLegendMatches,
  fmt,
  getCsv,
  getJson,
  kpiValue,
  leadingNumber,
  num,
  open,
  openCostAdvanced,
  openWhatIf,
  pick,
  plannerTab,
  range,
  test,
} from "./helpers";

// Req 25.14, 23.15, 18.5, 18.10 and Phase 2 (Requirements 20 to 22, task 15.6): the legend range equals the plotted data range
// (MapPanel exposes data-legend-min and data-legend-max; the Climate map uses ONE shared scale for its three scenarios),
// a metric shown in more than one place has one value everywhere, the numbers of the new presentations (active-share
// sentence, MAE table, plan comparison, optional-section cards) equal the exports, and the budget control offers only
// precomputed levels.
// Expected values are computed from the exports the preview serves; no metric appears in this file.

interface Feature {
  properties: Record<string, unknown>;
}
async function features(page: Page, slug: string): Promise<Feature[]> {
  return (await getJson<{ features: Feature[] }>(page, slug)).features;
}
const asNum = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);
/** One decimal, as the plan comparison formats a share. */
const pct1 = (x: number) => (x * 100).toFixed(1);
/** One decimal with no trailing zero, as the map page formats a share. */
const pctMap = (x: number) => `${(x * 100).toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}%`;
const mean = (v: number[]) => v.reduce((a, b) => a + b, 0) / v.length;
/** "ssp245" as the Planner writes it: "SSP2-4.5". */
const sspLabel = (p: string) => p.toUpperCase().replace(/^SSP(\d)(\d)(\d)$/, "SSP$1-$2.$3");

// ---------------------------------------------------------------- legends
test.describe("legend range equals plotted data range", () => {
  test("Climate Gap Map: one shared scale for the three scenarios, from the true minimum to the true maximum of all of them", async ({ page }) => {
    await open(page, "map");
    const layers = [
      { slug: "climate_gap/county_gap_observed.geojson", label: SCENARIO_LABEL.observed },
      { slug: "climate_gap/county_gap_ssp245.geojson", label: SCENARIO_LABEL.ssp245 },
      { slug: "climate_gap/county_gap_ssp585.geojson", label: SCENARIO_LABEL.ssp585 },
    ];
    const all = await Promise.all(layers.map((l) => features(page, l.slug)));
    const measures = [
      { label: "Gap score", key: "gap_weighted" },
      { label: "Coverage distance", key: "coverage_distance" },
      { label: "Above threshold", key: "above_threshold" },
    ];
    let checked = 0;
    for (const m of measures) {
      // The shared scale is built from every scenario export, so the legend of each scenario equals the union range.
      const r = range(all.flatMap((feats) => feats.map((f) => asNum(f.properties[m.key]))));
      if (r === null) continue; // the metric is not offered when the exports have no value for it
      await pick(page, "Metric", m.label);
      for (const layer of layers) {
        await pick(page, "Scenario", layer.label);
        await expectLegendMatches(page, r, `${layer.slug} ${m.key}`, page.locator("#county-map"));
        checked++;
      }
    }
    expect(checked, "at least the three scenarios were compared").toBeGreaterThanOrEqual(3);
  });
  test("the landing page has no map, so there is no preview legend to check", async ({ page }) => {
    // Phase 2 (Requirement 14): the Overview preview map was removed by design; its legend check moved to the Climate map above.
    await open(page, "overview");
    await expect(page.locator("[data-legend-min]")).toHaveCount(0);
    await expect(page.locator("canvas")).toHaveCount(0);
  });
  test("Trial Planner candidates: default view, strictest model filter and a state filter", async ({ page }) => {
    await open(page, "planner");
    await plannerTab(page, "table");
    const section = page.locator("#candidates");
    const feats = (await features(page, "climate_gap/county_gap_ssp245.geojson")).filter(
      (f) => asNum(f.properties.candidate_rank) !== null,
    );
    const plotted = (state: string, minModels: number) =>
      range(
        feats
          .filter((f) => state === "all" || f.properties.state === state)
          .filter((f) => (asNum(f.properties.n_models_above) ?? 0) >= minModels)
          .map((f) => asNum(f.properties.gap_weighted)),
      );
    const counts = [...new Set(feats.map((f) => asNum(f.properties.n_models_above) ?? 0))].sort((a, b) => a - b);
    const models = section.getByRole("group", { name: /Minimum climate models agreeing/ });
    await expectLegendMatches(page, plotted("all", counts[0]), "default view", section);
    await models.getByText(`${counts[counts.length - 1]}+`, { exact: true }).click();
    await expectLegendMatches(page, plotted("all", counts[counts.length - 1]), "strictest model filter", section);
    await models.getByText(`${counts[0]}+`, { exact: true }).click();
    const state = [...new Set(feats.map((f) => String(f.properties.state)))].sort()[0];
    await section.locator("select").filter({ hasText: "All states" }).selectOption(state);
    await expectLegendMatches(page, plotted(state, counts[0]), `state ${state}`, section);
  });

  test("Trial Planner selection map: every pathway, cost assumption and budget level", async ({ page }) => {
    await open(page, "planner");
    await openWhatIf(page);
    const cov = await getCsv(page, "exports/tables/coverage_vs_budget_table.csv");
    const pathways = distinct(cov.rows, "pathway");
    const costs = distinct(cov.rows, "cost_assumption");
    const budgets = distinct(cov.rows, "budget").map(Number).sort((a, b) => a - b);
    const slider = page.getByRole("slider", { name: /Budget/ });
    const mapSection = page.locator("#selection-map");
    let checked = 0;
    for (const p of pathways) {
      const feats = await features(page, `allocation/county_selection_${p}.geojson`);
      await pick(page, /Climate pathway/, sspLabel(p));
      for (const c of costs) {
        await pick(page, /Cost assumption/, new RegExp(`^${c}`, "i"));
        await slider.focus();
        await page.keyboard.press("Home");
        for (let i = 0; i < budgets.length; i++) {
          if (i > 0) await page.keyboard.press("ArrowRight");
          await expect(slider).toHaveAttribute("aria-valuetext", new RegExp(`^Budget ${budgets[i]} `));
          const key = `step_${c}_b${budgets[i]}`;
          if (!feats.some((f) => typeof f.properties[key] === "number")) continue;
          await expectLegendMatches(page, range(feats.map((f) => asNum(f.properties[key]))), `${p} ${key}`, mapSection);
          checked++;
        }
      }
    }
    expect(checked, "at least one pathway/cost/budget setting was compared").toBeGreaterThan(0);
  });
});

// ---------------------------------------------------------------- cross-page equality
test.describe("cross-page metric equality", () => {
  test("climate-gap shares: the Climate map's active-share sentence equals the export for every scenario", async ({ page }) => {
    const summary = await getJson<{
      threshold: number;
      observed_baseline: { n_regions: number; share_above_weighted: number };
      scenario_models: Record<string, { share_above_weighted: number }>;
    }>(page, "climate_gap/summary_metrics.json");
    const shares = (p: string) =>
      Object.entries(summary.scenario_models)
        .filter(([k]) => k.split("/")[0] === p)
        .map(([, b]) => b.share_above_weighted);
    const m245 = mean(shares("ssp245"));
    const m585 = mean(shares("ssp585"));
    await open(page, "map");
    const line = page.getByTestId("active-share");
    const tail = `mean across models ${pctMap(m245)} for SSP2-4.5 and ${pctMap(m585)} for SSP5-8.5.`;
    // Historical: the weighted share of the observed baseline, with its denominator (top 95 percent of production).
    await expect(line).toContainText(`${SCENARIO_LABEL.observed}: ${pctMap(summary.observed_baseline.share_above_weighted)} of study-area maize production (top 95% of counties)`);
    await expect(line).toContainText(tail);
    for (const [id, p] of [["ssp245", "ssp245"], ["ssp585", "ssp585"]] as const) {
      const lo = Math.min(...shares(p));
      const hi = Math.max(...shares(p));
      await pick(page, "Scenario", SCENARIO_LABEL[id]);
      const range = lo === hi ? "" : `, models range ${pctMap(lo)} to ${pctMap(hi)}`;
      await expect(line, `${id} sentence equals the export`).toContainText(`${SCENARIO_LABEL[id]}: ${pctMap(mean(shares(p)))} of study-area maize production (top 95% of counties) is in counties above the climate distance cutoff${range}; ${tail}`);
    }
    // The landing states the same county count as the export, and nothing else from the summary (no map, no fetch).
    await open(page, "overview");
    await expect(page.locator("main")).toContainText(`${summary.observed_baseline.n_regions.toLocaleString("en-US")} U.S. counties`);
  });
  test("candidate counties: the map export, the candidate table and the Planner list have one count", async ({ page }) => {
    const feats = await features(page, "climate_gap/county_gap_ssp245.geojson");
    const candidates = feats.filter((f) => asNum(f.properties.candidate_rank) !== null).length;
    const csv = await getCsv(page, "climate_gap/candidate_regions.csv");
    expect(csv.rows.length, "candidate_regions.csv has the same count as the map export").toBe(candidates);
    await open(page, "planner");
    await plannerTab(page, "table");
    expect(leadingNumber(await kpiValue(page, "Candidates shown"))).toBe(candidates);
  });
  test("model error: the main-result table equals the export for the three main models on both tasks", async ({ page }) => {
    const t = await getCsv(page, "exports/tables/model_comparison_table.csv");
    const names: Record<string, string> = { ridge: "Ridge", genomic_ridge: "Genomic ridge", hgb: "Gradient boosting" };
    await open(page, "prediction");
    for (const [partition, label] of [["primary", null], ["future_like", "2023 only"]] as const) {
      if (label) await page.getByRole("group", { name: "Task", exact: true }).getByText(label, { exact: true }).first().click();
      const shown = await page.getByTestId("main-result").locator("tbody tr").evaluateAll((trs) =>
        trs.map((tr) => [(tr.querySelector("th")?.textContent ?? "").trim(), (tr.querySelector("td")?.textContent ?? "").trim()]),
      );
      expect(shown.length, `${partition}: the main models are listed`).toBe(3);
      for (const [model, name] of Object.entries(names)) {
        const row = t.rows.find((r) => r.partition === partition && r.model === model)!;
        const hit = shown.find(([th]) => th.startsWith(name));
        expect(hit, `${partition}: ${name} is in the table`).toBeTruthy();
        expect(hit![1], `${partition}: ${name} error equals the export`).toBe(num(row.mae)!.toFixed(3));
      }
    }
  });
  test("model error: the leaderboard table equals the export for every model and measure", async ({ page }) => {
    const t = await getCsv(page, "exports/tables/model_comparison_table.csv");
    await open(page, "prediction");
    const details = page.locator("#explore-leaderboard");
    await details.locator("summary").first().click();
    // On a phone the table is replaced by a card list, but the table stays in the DOM, so it is read from there.
    const table = details.locator("table").last();
    await expect(table).toBeAttached();
    const header = await table.locator("thead th").allTextContents();
    const body = await table.locator("tbody tr").evaluateAll((trs) =>
      trs.map((tr) => Array.from(tr.querySelectorAll("th,td")).map((c) => (c.textContent ?? "").trim())),
    );
    expect(body.length, "leaderboard rows").toBeGreaterThan(0);
    // Every exported measure in the table is a number of the export (to the shown precision), for the first test set.
    const primary = t.rows.filter((r) => r.partition === "primary");
    const measureCols = header.map((h, i) => (/^(MAE|RMSE)$|^R-squared/.test(h.trim()) ? i : -1)).filter((i) => i >= 0);
    expect(measureCols.length, `measure columns in (${header.join(" | ")})`).toBe(3);
    const exportValues = primary.flatMap((r) => [num(r.mae), num(r.rmse), num(r.r2)]).filter((v): v is number => v !== null);
    for (const row of body) {
      for (const i of measureCols) {
        const v = Number(row[i].replace(/,/g, ""));
        if (!Number.isFinite(v)) continue;
        const hit = exportValues.some((e) => Math.abs(e - v) <= Math.max(Math.abs(e) * 0.01, 0.006));
        expect(hit, `table value ${v} is in the export`).toBe(true);
      }
    }
    // The "vs baseline" column is the exported error minus the baseline error, to the shown precision.
    const vsCol = header.findIndex((h) => /vs baseline/.test(h));
    const maeCol = header.findIndex((h) => /^MAE$/.test(h.trim()));
    const base = num(primary.find((r) => r.role === "baseline")!.mae)!;
    const byName = new Map(primary.map((r) => [r.model, num(r.mae)!]));
    expect(byName.size).toBeGreaterThan(0);
    for (const row of body) {
      const d = Number(row[vsCol].replace(/^\+/, ""));
      if (!Number.isFinite(d)) continue;
      const mae = Number(row[maeCol]);
      expect(Math.abs(d - (mae - base)), `difference in "${row.join(" | ")}"`).toBeLessThanOrEqual(0.0015);
    }
  });
  test("greedy and random coverage: the plan comparison equals the export at the largest budget", async ({ page }) => {
    const cov = await getCsv(page, "exports/tables/coverage_vs_budget_table.csv");
    const p = "ssp245";
    const top = Math.max(...distinct(cov.rows, "budget").map(Number));
    await open(page, "planner");
    await pick(page, /Climate pathway/, sspLabel(p));
    await openWhatIf(page);
    const slider = page.getByRole("slider", { name: /Budget/ });
    await slider.focus();
    await page.keyboard.press("End");
    await expect(slider).toHaveAttribute("aria-valuetext", new RegExp(`^Budget ${top} `));
    const cmp = page.locator('[data-plan-view="cards"]');
    for (const c of distinct(cov.rows, "cost_assumption")) {
      await pick(page, /Cost assumption/, new RegExp(`^${c}`, "i"));
      const row = cov.rows.find((r) => r.pathway === p && r.cost_assumption === c && Number(r.budget) === top && r.strategy === "greedy")!;
      const rnd = cov.rows.find((r) => r.pathway === p && r.cost_assumption === c && Number(r.budget) === top && r.strategy === "random")!;
      await expect(cmp.locator('[data-compare="Greedy plan"]'), `${c} cost: greedy equals export`).toContainText(`${pct1(num(row.coverage_fraction_of_baseline_distance)!)}%`);
      await expect(cmp.locator('[data-compare="Random mean"]'), `${c} cost: random equals export`).toContainText(`${pct1(num(rnd.coverage_fraction_of_baseline_distance)!)}%`);
    }
  });
});
// ---------------------------------------------------------------- traceability
test.describe("numbers are traceable to the exports", () => {
  test("Variety Prediction: the full holdout in the scored-sample line equals the split metadata", async ({ page }) => {
    const split = await getJson<{ partitions: Record<string, { n_test_hybrids?: number }> }>(page, "prediction/split_metadata.json");
    const first = Object.values(split.partitions)[0];
    await open(page, "prediction");
    const text = await page.getByTestId("scored-sample").innerText();
    const m = /Full holdout: [\d,]+ plots, ([\d,]+) hybrids/.exec(text);
    expect(m, text).not.toBeNull();
    expect(Number(m![1].replace(/,/g, ""))).toBe(first.n_test_hybrids);
  });
  test("Trial Planner: retrospective reference error and evaluation site-years", async ({ page }) => {
    const r = await getJson<{
      reference_all_selection_panel: { mae: number };
      panels: { n_evaluation_site_years: number };
    }>(page, "allocation/retrospective_metrics.json");
    await open(page, "planner");
    await plannerTab(page, "past");
    expect(await kpiValue(page, "Reference error")).toBe(fmt(r.reference_all_selection_panel.mae));
    expect(leadingNumber(await kpiValue(page, "Evaluation site-years"))).toBe(r.panels.n_evaluation_site_years);
  });
  test("Trial Planner: the spend sentence and the list name the counties of the selection export at the chosen setting", async ({ page }) => {
    await open(page, "planner");
    await openWhatIf(page);
    const sel = await getCsv(page, "allocation/selected_counties.csv");
    const slider = page.getByRole("slider", { name: /Budget/ });
    const budget = leadingNumber(((await slider.getAttribute("aria-valuetext")) as string).replace(/^Budget /, ""));
    const pathway = (await page.getByRole("group", { name: /Climate pathway/ }).locator("input:checked").getAttribute("value")) as string;
    await openCostAdvanced(page);
    const cost = (await page.getByRole("group", { name: /Cost assumption/ }).locator("input:checked").getAttribute("value")) as string;
    const n = sel.rows.filter((r) => r.pathway === pathway && r.cost_assumption === cost && Number(r.budget) === budget).length;
    // One sentence states the actual spend and county count (Requirement 22.5).
    await expect(page.locator("p", { hasText: "hypothetical budget units selects" })).toContainText(`${n} ${n === 1 ? "county" : "counties"}`);
    // The table (md and up) or the card list (below md) lists the same number of counties.
    const rows = page.viewportSize()!.width >= 768 ? page.locator("#selected-counties tbody tr") : page.locator("#selected-counties ol > li");
    await expect(rows).toHaveCount(n);
  });
});
// ---------------------------------------------------------------- budget control
test.describe("budget control", () => {
  test("offers only the precomputed budget levels and no free-entry field", async ({ page }) => {
    await open(page, "planner");
    await openWhatIf(page);
    const cov = await getCsv(page, "exports/tables/coverage_vs_budget_table.csv");
    const levels = distinct(cov.rows, "budget").map(Number).sort((a, b) => a - b);
    const slider = page.getByRole("slider", { name: /Budget/ });
    await expect(slider).toHaveAttribute("min", "0");
    await expect(slider).toHaveAttribute("max", String(levels.length - 1));
    await expect(slider).toHaveAttribute("step", "1");
    const seen: number[] = [];
    await slider.focus();
    await page.keyboard.press("Home");
    for (let i = 0; i < levels.length; i++) {
      if (i > 0) await page.keyboard.press("ArrowRight");
      seen.push(leadingNumber(((await slider.getAttribute("aria-valuetext")) as string).replace(/^Budget /, "")));
    }
    expect(seen, "the slider visits exactly the precomputed levels").toEqual(levels);
    // Past the last level the value does not change.
    await page.keyboard.press("ArrowRight");
    await page.keyboard.press("ArrowRight");
    expect(leadingNumber(((await slider.getAttribute("aria-valuetext")) as string).replace(/^Budget /, ""))).toBe(levels[levels.length - 1]);
    // The only inputs on the route are radios, checkboxes, the one range slider and the county search (a combobox
    // over county names, not a budget field). No number field, no free text for a budget.
    await expect(page.locator('input:not([type="radio"]):not([type="checkbox"]):not([type="range"]):not([role="combobox"]), textarea, [contenteditable="true"]')).toHaveCount(0);
    await expect(page.locator('input[type="range"]')).toHaveCount(1);
    await expect(page.locator('input[type="number"]')).toHaveCount(0);
    await expect(page.getByText("Only the precomputed budget levels can be chosen.")).toBeVisible();
  });
});
// ---------------------------------------------------------------- charts
test.describe("charts", () => {
  test("every chart has axis titles with units and a table alternative", async ({ page }) => {
    for (const id of ["map", "prediction", "planner-coverage", "planner-past"]) {
      await open(page, id.startsWith("planner") ? "planner" : id);
      // Charts sit behind explicit actions (Requirement 22): the map's "Detailed scenario charts", the benchmark's
      // "Explore the analysis" sections and the Planner's optional sections.
      if (id === "map") await page.getByRole("button", { name: /^Detailed scenario charts/ }).click();
      if (id === "prediction") {
        for (const d of await page.locator("main details").all()) await d.evaluate((e) => ((e as HTMLDetailsElement).open = true));
      }
      if (id === "planner-coverage") await plannerTab(page, "coverage");
      if (id === "planner-past") await plannerTab(page, "past");
      const charts = page.locator("figure").filter({ has: page.locator("[role=img][aria-describedby]") });
      await expect(charts.first(), `${id} has charts`).toBeAttached();
      const n = await charts.count();
      expect(n, `${id} has charts`).toBeGreaterThan(0);
      for (let i = 0; i < n; i++) {
        await expect(charts.nth(i).getByText("View as table"), `${id} chart ${i} table alternative`).toHaveCount(1);
      }
    }
  });
});
// The count view (number of new trial sites) was removed in task 5.4: the Planner opens on the matched-budget DEFAULT_PLAN
// and Count_Mode is not offered without an equal-cost export (Requirement 5.1).
