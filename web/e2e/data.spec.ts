import type { Page } from "@playwright/test";
import {
  distinct,
  expect,
  expectLegendMatches,
  fmt,
  getCsv,
  getJson,
  kpi,
  kpiValue,
  leadingNumber,
  navTo,
  num,
  open,
  openWhatIf,
  pick,
  plannerTab,
  range,
  test,
} from "./helpers";

// Req 25.14, 23.15, 18.5, 18.10: the legend range equals the plotted data range (MapPanel exposes
// data-legend-min and data-legend-max), a metric shown on more than one page has one value on every page,
// KPI cards equal the exports, and the budget control offers only precomputed levels.
// Expected values are computed from the exports the preview serves; no metric appears in this file.

interface Feature {
  properties: Record<string, unknown>;
}
async function features(page: Page, slug: string): Promise<Feature[]> {
  return (await getJson<{ features: Feature[] }>(page, slug)).features;
}
const asNum = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);
/** One decimal, as the Overview formats a share. */
const pct1 = (x: number) => (x * 100).toFixed(1);
/** One decimal with no trailing zero, as the map page formats a share. */
const pctMap = (x: number) => `${(x * 100).toLocaleString("en-US", { maximumFractionDigits: 1 })}%`;
const mean = (v: number[]) => v.reduce((a, b) => a + b, 0) / v.length;

// ---------------------------------------------------------------- legends
test.describe("legend range equals plotted data range", () => {
  test("Climate Gap Map: every scenario and metric", async ({ page }) => {
    await open(page, "map");
    const layers = [
      { slug: "climate_gap/county_gap_observed.geojson", label: "Baseline" },
      { slug: "climate_gap/county_gap_ssp245.geojson", label: "SSP245" },
      { slug: "climate_gap/county_gap_ssp585.geojson", label: "SSP585" },
    ];
    const measures = [
      { label: "Gap score", key: "gap_weighted" },
      { label: "Coverage distance", key: "coverage_distance" },
      { label: "Above threshold", key: "above_threshold" },
    ];
    let checked = 0;
    for (const layer of layers) {
      const feats = await features(page, layer.slug);
      await pick(page, "Scenario", layer.label);
      for (const m of measures) {
        const r = range(feats.map((f) => asNum(f.properties[m.key])));
        if (r === null) continue; // the metric is not offered when the export has no value for it
        await pick(page, "Metric", m.label);
        await expectLegendMatches(page, r, `${layer.slug} ${m.key}`, page.locator("#county-map"));
        checked++;
      }
    }
    expect(checked, "at least the three scenarios were compared").toBeGreaterThanOrEqual(3);
  });

  test("Overview preview map: every scenario", async ({ page }) => {
    await open(page, "overview");
    const panel = page.locator("#preview-panel");
    for (const [label, slug] of [
      ["Observed", "climate_gap/county_gap_observed.geojson"],
      ["ssp245", "climate_gap/county_gap_ssp245.geojson"],
      ["ssp585", "climate_gap/county_gap_ssp585.geojson"],
    ]) {
      await pick(panel, "Scenario", label);
      const feats = await features(page, slug);
      await expectLegendMatches(page, range(feats.map((f) => asNum(f.properties.coverage_distance))), `overview ${slug}`, panel);
    }
  });

  test("Trial Planner candidates: default view, strictest model filter and a state filter", async ({ page }) => {
    await open(page, "planner");
    await plannerTab(page, "Table and download");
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
      await pick(page, /Climate pathway/, p.toUpperCase());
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
  test("climate-gap shares: Overview equals Climate Gap Map equals the export", async ({ page }) => {
    const summary = await getJson<{
      threshold: number;
      observed_baseline: { n_regions: number; share_above_weighted: number };
      scenario_models: Record<string, { share_above_weighted: number }>;
    }>(page, "climate_gap/summary_metrics.json");
    const shares = (p: string) =>
      Object.entries(summary.scenario_models)
        .filter(([k]) => k.split("/")[0] === p)
        .map(([, b]) => b.share_above_weighted);
    await open(page, "overview");
    const ov: Record<string, string> = {};
    for (const p of ["ssp245", "ssp585"]) {
      ov[p] = await kpiValue(page, `Beyond threshold, ${p}`);
      expect(ov[p], `Overview ${p} equals export mean`).toBe(pct1(mean(shares(p))));
    }
    await expect(kpi(page, "Beyond threshold, ssp245")).toContainText(`Observed baseline: ${pct1(summary.observed_baseline.share_above_weighted)}%`);
    expect(leadingNumber(await kpiValue(page, "Counties analysed"))).toBe(summary.observed_baseline.n_regions);
    const finding = await page.locator("#findings article").filter({ hasText: "Climate gap" }).first().innerText();
    expect(finding).toContain(`${pct1(mean(shares("ssp585")))}%`);
    expect(finding).toContain(`${pct1(mean(shares("ssp245")))}%`);
    await navTo(page, "Climate Gap Map");
    expect(await kpiValue(page, "Above threshold, baseline")).toBe(pctMap(summary.observed_baseline.share_above_weighted));
    for (const [id, label] of [["ssp245", "SSP245"], ["ssp585", "SSP585"]] as const) {
      const lo = Math.min(...shares(id));
      const hi = Math.max(...shares(id));
      const lo1 = lo === hi ? pctMap(lo) : `${pctMap(lo)} to ${pctMap(hi)}`;
      expect(await kpiValue(page, `Above threshold, ${label}`), `map page ${id} range equals export`).toBe(lo1);
      expect(Number(pct1(lo)) <= Number(ov[id]) && Number(ov[id]) <= Number(pct1(hi)), `Overview ${id} mean lies inside the map page range`).toBe(true);
    }
    expect(leadingNumber(await kpiValue(page, "Counties scored"))).toBe(summary.observed_baseline.n_regions);
    expect(await kpiValue(page, "Coverage threshold")).toBe(fmt(summary.threshold));
  });

  test("candidate counties: Overview equals Trial Planner equals the export", async ({ page }) => {
    const feats = await features(page, "climate_gap/county_gap_ssp245.geojson");
    const candidates = feats.filter((f) => asNum(f.properties.candidate_rank) !== null).length;
    const csv = await getCsv(page, "climate_gap/candidate_regions.csv");
    expect(csv.rows.length, "candidate_regions.csv has the same count as the map export").toBe(candidates);
    await open(page, "overview");
    expect(leadingNumber(await kpiValue(page, "Candidate counties"))).toBe(candidates);
    await navTo(page, "Trial Planner");
    await plannerTab(page, "Table and download");
    expect(leadingNumber(await kpiValue(page, "Candidates shown"))).toBe(candidates);
  });

  test("model error: Overview equals Variety Prediction equals the export", async ({ page }) => {
    const t = await getCsv(page, "exports/tables/model_comparison_table.csv");
    const rows = t.rows.filter((r) => r.partition === "primary");
    const base = rows.find((r) => r.role === "baseline")!;
    const ml = rows.filter((r) => r.role === "ml" && num(r.mae) !== null).sort((a, b) => num(a.mae)! - num(b.mae)!)[0];
    const want = `${num(ml.mae)!.toFixed(2)} vs ${num(base.mae)!.toFixed(2)}`;
    await open(page, "overview");
    const finding = page.locator("#findings article").filter({ hasText: "Yield prediction" }).first();
    await expect(finding.locator("span.tabular-nums").first()).toHaveText(want);
    await navTo(page, "Variety Prediction");
    const shown = await kpiValue(page, /^Best model vs baseline, MAE/);
    const [a, b] = shown.split(" vs ").map(Number);
    expect(a.toFixed(2), "Prediction best ML error equals Overview").toBe(num(ml.mae)!.toFixed(2));
    expect(b.toFixed(2), "Prediction baseline error equals Overview").toBe(num(base.mae)!.toFixed(2));
    expect(leadingNumber(await kpiValue(page, "Test records"))).toBe(num(base.n_test));
    expect(leadingNumber(await kpiValue(page, "Test environments"))).toBe(num(base.n_test_envs));
  });

  test("model error: the leaderboard table equals the export for every model and measure", async ({ page }) => {
    const t = await getCsv(page, "exports/tables/model_comparison_table.csv");
    await open(page, "prediction");
    const board = page.locator("#model-leaderboard");
    const details = board.locator("details").first();
    await details.locator("summary").click();
    const header = await details.locator("thead th").allInnerTexts();
    const body = await details.locator("tbody tr").evaluateAll((trs) =>
      trs.map((tr) => Array.from(tr.querySelectorAll("th,td")).map((c) => (c.textContent ?? "").trim())),
    );
    expect(body.length, "leaderboard rows").toBeGreaterThan(0);
    // Every number in the table is a number of the export (to the shown precision), for the first test set.
    const primary = t.rows.filter((r) => r.partition === "primary");
    const exportValues = primary.flatMap((r) => [num(r.mae), num(r.rmse), num(r.r2)]).filter((v): v is number => v !== null);
    const shownNumbers = body.flatMap((r) => r.slice(1).map((c) => Number(c.replace(/,/g, "")))).filter((v) => Number.isFinite(v));
    expect(shownNumbers.length, `numbers in the table (${header.join(" | ")})`).toBeGreaterThan(0);
    for (const v of shownNumbers) {
      const hit = exportValues.some((e) => Math.abs(e - v) <= Math.max(Math.abs(e) * 0.01, 0.006));
      expect(hit, `table value ${v} is in the export`).toBe(true);
    }
  });

  test("greedy and random coverage: Overview equals Trial Planner equals the export", async ({ page }) => {
    const cov = await getCsv(page, "exports/tables/coverage_vs_budget_table.csv");
    const p = "ssp245";
    const top = Math.max(...distinct(cov.rows, "budget").map(Number));
    const atTop = (strategy: string) =>
      cov.rows
        .filter((r) => r.pathway === p && Number(r.budget) === top && r.strategy === strategy)
        .map((r) => num(r.coverage_fraction_of_baseline_distance))
        .filter((x): x is number => x !== null);
    await open(page, "overview");
    expect(await kpiValue(page, "Greedy coverage")).toBe(`${pct1(mean(atTop("greedy")))}%`);
    await expect(kpi(page, "Greedy coverage")).toContainText(`Random: ${pct1(mean(atTop("random")))}%`);
    await navTo(page, "Trial Planner");
    await pick(page, /Climate pathway/, p.toUpperCase());
    await openWhatIf(page);
    const slider = page.getByRole("slider", { name: /Budget/ });
    await slider.focus();
    await page.keyboard.press("End");
    await expect(slider).toHaveAttribute("aria-valuetext", new RegExp(`^Budget ${top} `));
    const perCost: number[] = [];
    for (const c of distinct(cov.rows, "cost_assumption")) {
      await pick(page, /Cost assumption/, new RegExp(`^${c}`, "i"));
      const row = cov.rows.find((r) => r.pathway === p && r.cost_assumption === c && Number(r.budget) === top && r.strategy === "greedy")!;
      const rnd = cov.rows.find((r) => r.pathway === p && r.cost_assumption === c && Number(r.budget) === top && r.strategy === "random")!;
      expect(await kpiValue(page, "Greedy coverage"), `${c} cost: greedy card equals export`).toBe(`${pct1(num(row.coverage_fraction_of_baseline_distance)!)}%`);
      expect(await kpiValue(page, "Random mean"), `${c} cost: random card equals export`).toBe(`${pct1(num(rnd.coverage_fraction_of_baseline_distance)!)}%`);
      perCost.push(num(row.coverage_fraction_of_baseline_distance)!);
    }
    expect(pct1(mean(perCost)), "Overview average equals the mean of the per-cost cards").toBe(pct1(mean(atTop("greedy"))));
  });
});

// ---------------------------------------------------------------- traceability
test.describe("KPI cards are traceable to the exports", () => {
  test("Variety Prediction: hybrids in test equal the split metadata", async ({ page }) => {
    const split = await getJson<{ partitions: Record<string, { n_test_hybrids?: number }> }>(page, "prediction/split_metadata.json");
    const first = Object.values(split.partitions)[0];
    await open(page, "prediction");
    expect(leadingNumber(await kpiValue(page, "Hybrids in test"))).toBe(first.n_test_hybrids);
  });

  test("Trial Planner: retrospective reference error and evaluation site-years", async ({ page }) => {
    const r = await getJson<{
      reference_all_selection_panel: { mae: number };
      panels: { n_evaluation_site_years: number };
    }>(page, "allocation/retrospective_metrics.json");
    await open(page, "planner");
    await plannerTab(page, "Past seasons");
    expect(await kpiValue(page, "Reference error")).toBe(fmt(r.reference_all_selection_panel.mae));
    expect(leadingNumber(await kpiValue(page, "Evaluation site-years"))).toBe(r.panels.n_evaluation_site_years);
  });

  test("Trial Planner: counties chosen equal the selection export at the chosen setting (what-if view)", async ({ page }) => {
    await open(page, "planner");
    await openWhatIf(page);
    const sel = await getCsv(page, "allocation/selected_counties.csv");
    const slider = page.getByRole("slider", { name: /Budget/ });
    const budget = leadingNumber(((await slider.getAttribute("aria-valuetext")) as string).replace(/^Budget /, ""));
    const pathway = (await page.getByRole("group", { name: /Climate pathway/ }).locator("input:checked").getAttribute("value")) as string;
    const cost = (await page.getByRole("group", { name: /Cost assumption/ }).locator("input:checked").getAttribute("value")) as string;
    const n = sel.rows.filter((r) => r.pathway === pathway && r.cost_assumption === cost && Number(r.budget) === budget).length;
    expect(leadingNumber(await kpiValue(page, "Counties chosen"))).toBe(n);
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
    await expect(page.getByText(/the slider offers only the budgets in the export/)).toBeVisible();
  });
});

// ---------------------------------------------------------------- charts
test.describe("charts", () => {
  test("every chart has axis titles with units and a table alternative", async ({ page }) => {
    for (const id of ["map", "prediction", "planner", "planner-past"]) {
      await open(page, id.startsWith("planner") ? "planner" : id);
      // The Planner charts sit in two tabs: the coverage chart and the past-seasons check.
      if (id === "planner") await plannerTab(page, "Coverage gain");
      if (id === "planner-past") await plannerTab(page, "Past seasons");
      const charts = page.locator("figure").filter({ has: page.locator("[role=img][aria-describedby]") });
      const n = await charts.count();
      expect(n, `${id} has charts`).toBeGreaterThan(0);
      for (let i = 0; i < n; i++) {
        await expect(charts.nth(i).getByText("View as table"), `${id} chart ${i} table alternative`).toHaveCount(1);
      }
    }
  });
});


// ---------------------------------------------------------------- count view (task 26.2, Req 28.1)
test.describe("count view: number of new trial sites", () => {
  const sitesSlider = (page: Page) => page.getByRole("slider", { name: /new trial sites/ });
  const nSel = (r: Record<string, string>) => num(r.n_selected);
  /** The site counts the greedy rule was evaluated at, per pathway, read from the export. */
  const countsOf = (rows: Record<string, string>[], p: string) =>
    [...new Set(rows.filter((r) => r.pathway === p && r.strategy === "greedy").map(nSel).filter((x): x is number => x !== null))].sort((a, b) => a - b);

  test("is the default, offers only the precomputed site counts and has no free-entry field", async ({ page }) => {
    await open(page, "planner");
    const cov = await getCsv(page, "exports/tables/coverage_vs_budget_table.csv");
    await expect(page.getByRole("heading", { name: /^New trial sites/ })).toBeVisible();
    await expect(page.getByRole("slider", { name: /Budget/ })).toHaveCount(0);
    await expect(page.getByRole("group", { name: /Cost assumption/ })).toHaveCount(0);
    for (const p of distinct(cov.rows, "pathway")) {
      await pick(page, /Climate pathway/, p.toUpperCase());
      const counts = countsOf(cov.rows, p);
      const slider = sitesSlider(page);
      await expect(slider).toHaveAttribute("min", "0");
      await expect(slider).toHaveAttribute("max", String(counts.length - 1));
      await expect(slider).toHaveAttribute("step", "1");
      await slider.focus();
      await page.keyboard.press("Home");
      const seen: number[] = [];
      for (let i = 0; i < counts.length; i++) {
        if (i > 0) await page.keyboard.press("ArrowRight");
        seen.push(leadingNumber((await slider.getAttribute("aria-valuetext")) as string));
      }
      expect(seen, `${p}: the slider visits exactly the exported site counts`).toEqual(counts);
      await page.keyboard.press("ArrowRight");
      expect(leadingNumber((await slider.getAttribute("aria-valuetext")) as string)).toBe(counts[counts.length - 1]);
    }
    await expect(page.locator('input[type="number"], textarea, [contenteditable="true"]')).toHaveCount(0);
    await expect(page.locator('input[type="range"]')).toHaveCount(1);
  });

  test("shown values equal the export rows and a count without a row says Not evaluated yet", async ({ page }) => {
    await open(page, "planner");
    const cov = await getCsv(page, "exports/tables/coverage_vs_budget_table.csv");
    const sel = await getCsv(page, "allocation/selected_counties.csv");
    const mapSection = page.locator("#selection-map");
    const wideScreen = page.viewportSize()!.width >= 768;
    let notEvaluated = 0;
    for (const p of distinct(cov.rows, "pathway")) {
      await pick(page, /Climate pathway/, p.toUpperCase());
      const feats = await features(page, `allocation/county_selection_${p}.geojson`);
      const counts = countsOf(cov.rows, p);
      const slider = sitesSlider(page);
      await slider.focus();
      await page.keyboard.press("Home");
      for (let i = 0; i < counts.length; i++) {
        if (i > 0) await page.keyboard.press("ArrowRight");
        const k = counts[i];
        const at = (s: string) => cov.rows.find((r) => r.pathway === p && r.strategy === s && nSel(r) === k);
        expect(leadingNumber(await kpiValue(page, "New trial sites")), `${p} k=${k}`).toBe(k);
        const g = at("greedy")!;
        expect(await kpiValue(page, "Greedy coverage"), `${p} k=${k}: greedy`).toBe(pctMap(num(g.coverage_fraction_of_baseline_distance)!));
        for (const [label, s] of [["Equal spread", "stratified"], ["Coverage only", "coverage_only"]] as const) {
          const row = at(s);
          if (row) expect(await kpiValue(page, label), `${p} k=${k}: ${s}`).toBe(pctMap(num(row.coverage_fraction_of_baseline_distance)!));
          else {
            await expect(kpi(page, label), `${p} k=${k}: ${s} has no exported row`).toContainText("Not evaluated yet");
            notEvaluated++;
          }
        }
        await expect(kpi(page, "Random mean")).toContainText("Not evaluated yet");
        // The selected counties are the exported step rows of the cell that chose exactly k counties.
        const cells = new Map<string, Record<string, string>[]>();
        for (const r of sel.rows.filter((x) => x.pathway === p)) cells.set(`${r.cost_assumption}|${r.budget}`, [...(cells.get(`${r.cost_assumption}|${r.budget}`) ?? []), r]);
        const cell = [...cells.entries()].filter(([, rows]) => rows.length === k).sort(([a], [b]) => a.localeCompare(b));
        expect(cell.length, `${p} k=${k}: a selection cell with exactly ${k} steps exists`).toBeGreaterThan(0);
        const steps = cell[0][1].sort((a, b) => Number(a.step) - Number(b.step));
        const last = steps[steps.length - 1];
        expect(Math.abs(num(last.cumulative_coverage)! - num(g.coverage)!), `${p} k=${k}: step coverage equals the greedy coverage row`).toBeLessThan(1e-9);
        const rows = wideScreen ? page.locator("#selected-counties tbody tr") : page.locator("#selected-counties ol > li");
        await expect(rows).toHaveCount(k);
        if (wideScreen) await expect(rows.last().locator("td").last()).toHaveText(fmt(num(last.cumulative_coverage)));
        const [cost, budget] = cell[0][0].split("|");
        const key = `step_${cost}_b${Number(budget)}`;
        await expectLegendMatches(page, range(feats.map((f) => asNum(f.properties[key]))), `${p} k=${k}`, mapSection);
      }
    }
    expect(notEvaluated, "at least one count without an exported baseline row was checked").toBeGreaterThan(0);
  });

  test("the coverage chart table holds only exported rows and leaves other counts empty", async ({ page }) => {
    test.skip((page.viewportSize()?.width ?? 0) < 768, "table view is checked at desktop width");
    await open(page, "planner");
    const cov = await getCsv(page, "exports/tables/coverage_vs_budget_table.csv");
    const p = distinct(cov.rows, "pathway")[0];
    await pick(page, /Climate pathway/, p.toUpperCase());
    await plannerTab(page, "Coverage gain");
    await page.getByText("View as table").first().click();
    const table = page.getByRole("table", { name: /number of new trial sites/ });
    const strategies = ["greedy", "stratified", "coverage_only"];
    const ks = [...new Set(cov.rows.filter((r) => r.pathway === p && strategies.includes(r.strategy)).map((r) => num(r.n_selected)).filter((x): x is number => x !== null))].sort((a, b) => a - b);
    await expect(table.locator("tbody tr")).toHaveCount(ks.length);
    for (let i = 0; i < ks.length; i++) {
      const cells = await table.locator("tbody tr").nth(i).locator("th, td").allTextContents();
      expect(Number(cells[0].replace(/,/g, ""))).toBe(ks[i]);
      strategies.forEach((s, j) => {
        const row = cov.rows.find((r) => r.pathway === p && r.strategy === s && nSel(r) === ks[i]);
        const want = row ? num(row.coverage_fraction_of_baseline_distance)!.toLocaleString("en-US", { maximumFractionDigits: 4 }) : "no value";
        expect(cells[j + 1].trim(), `${p} k=${ks[i]} ${s}`).toBe(want);
      });
    }
  });
});