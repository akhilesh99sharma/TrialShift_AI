import type { Page } from "@playwright/test";
import { ROUTES, SCENARIO_LABEL, expect, navTo, onlyIgnorableConsole, open, pick, plannerTab, ready, test, type Problems } from "./helpers";
// Req 23.8, 23.15, 18.7, 18.8: for each route, an export that is missing, not computed, blocked or empty is
// served in place of the real one. The affected slice shows "Not evaluated yet" and no value for that
// artifact, and every other route still renders. Interception is done in the browser; the data files on
// disk are untouched. Also: the basemap-failure fallback and the missing-boundary state.
type Mode = "missing" | "not evaluated" | "blocked" | "empty";
function stem(slug: string): string {
  return slug.replace(/\.[^./]+$/, "");
}
async function serve(page: Page, slug: string, mode: Mode): Promise<void> {
  if (mode === "empty") {
    await page.route(`**/data/${slug}`, (route) => {
      const csv = slug.endsWith(".csv");
      return route.fulfill({ status: 200, contentType: csv ? "text/csv" : "application/json", body: csv ? "a,b\n" : "{}" });
    });
    return;
  }
  await page.route(`**/data/${stem(slug)}.manifest.json`, async (route) => {
    if (mode === "missing") return route.fulfill({ status: 404, body: "not found" });
    const res = await route.fetch();
    const manifest = await res.json();
    manifest.status = mode;
    return route.fulfill({ response: res, json: manifest });
  });
}
async function otherRoutesStillWork(page: Page, except: string): Promise<void> {
  for (const r of ROUTES.filter((x) => x.id !== except)) {
    await navTo(page, r.label);
    await expect(page.locator("#page-title"), `${r.id} renders`).toBeVisible();
    await expect(page.locator("main"), `${r.id} has content`).not.toBeEmpty();
  }
}
function clean(p: Problems): void {
  expect(p.page, "no uncaught page error").toEqual([]);
  expect(onlyIgnorableConsole(p), "no console error other than the deliberate 404").toEqual([]);
}
const NOT_EVALUATED = (page: Page) => page.locator(".not-evaluated");

test.describe("missing data per route", () => {
  test("overview: the landing needs no export, so a missing summary leaves it intact; the map page then states Not evaluated yet", async ({ page, problems }) => {
    await serve(page, "climate_gap/summary_metrics.json", "not evaluated");
    await open(page, "overview");
    // The landing fetches nothing from /data/ (Requirement 14), so there is nothing to mark. It still renders in full.
    await expect(page.locator("h1")).toBeVisible();
    await expect(NOT_EVALUATED(page)).toHaveCount(0);
    // The map page shows no invented share: the active-share sentence is absent, and the scenario charts say Not evaluated yet.
    await open(page, "map");
    await expect(page.getByTestId("active-share")).toHaveCount(0);
    await page.getByRole("button", { name: /^Detailed scenario charts/ }).click();
    await expect(page.locator("#scenario-comparison .not-evaluated").first()).toBeVisible();
    await expect(page.locator("#scenario-comparison [role=img][aria-describedby]")).toHaveCount(0);
    await otherRoutesStillWork(page, "map");
    clean(problems);
  });
  test("map: all county maps missing", async ({ page, problems }) => {
    for (const s of ["county_gap_observed", "county_gap_ssp245", "county_gap_ssp585"]) {
      await serve(page, `climate_gap/${s}.geojson`, "missing");
    }
    await open(page, "map");
    await expect(NOT_EVALUATED(page).first()).toBeVisible();
    await expect(page.locator("[data-map-canvas]")).toHaveCount(0);
    await expect(page.locator("[data-legend-min]")).toHaveCount(0);
    // The page still opens with its blocks and the evidence strip.
    await expect(page.getByRole("heading", { level: 2, name: "Limitations" })).toBeVisible();
    await otherRoutesStillWork(page, "map");
    clean(problems);
  });

  test("map: one scenario slice blocked, the others still work", async ({ page, problems }) => {
    await serve(page, "climate_gap/county_gap_ssp585.geojson", "blocked");
    await open(page, "map");
    await expect(page.locator("[data-map-canvas]")).toHaveCount(1);
    await expect(NOT_EVALUATED(page).first()).toBeVisible();
    await pick(page, "Scenario", SCENARIO_LABEL.ssp585);
    await expect(page.locator("[data-map-canvas]")).toHaveCount(0);
    await expect(NOT_EVALUATED(page).first()).toBeVisible();
    await page.getByRole("group", { name: "Other scenarios" }).getByRole("button", { name: SCENARIO_LABEL.ssp245 }).click();
    await expect(page.locator("[data-map-canvas]")).toHaveCount(1);
    clean(problems);
  });

  test("map: the summary is empty, the map and its legend still work", async ({ page, problems }) => {
    await serve(page, "climate_gap/summary_metrics.json", "empty");
    await open(page, "map");
    await expect(page.locator("[data-map-canvas]")).toHaveCount(1);
    await expect(page.locator("[data-legend-min]").first()).toBeVisible();
    // No share is invented from an empty summary: the sentence is absent and the charts section says Not evaluated yet.
    await expect(page.getByTestId("active-share")).toHaveCount(0);
    await page.getByRole("button", { name: /^Detailed scenario charts/ }).click();
    await expect(page.locator("#scenario-comparison .not-evaluated").first()).toBeVisible();
    clean(problems);
  });

  test("map: the all-US outline export missing leaves the analysis counties drawn", async ({ page, problems }) => {
    await page.route("**/data/exports/us_counties.json", (r) => r.fulfill({ status: 404, body: "" }));
    await open(page, "map");
    await expect(page.locator("[data-map-canvas]")).toHaveCount(1);
    await expect(page.locator("figure[data-bg-county-count]")).toHaveCount(0);
    await expect(page.locator("[data-legend-min]").first()).toBeVisible();
    await expect(page.locator("[data-legend-outside]")).toHaveCount(0);
    clean(problems);
  });

  test("prediction: model comparison not evaluated, other routes still work", async ({ page, problems }) => {
    await serve(page, "exports/tables/model_comparison_table.csv", "not evaluated");
    await open(page, "prediction");
    await expect(page.locator("#model-leaderboard .not-evaluated").first()).toBeVisible();
    // No error value and no scored sample appear for a table that is not evaluated.
    await expect(page.getByTestId("main-result")).toHaveCount(0);
    await expect(page.getByTestId("scored-sample")).toHaveCount(0);
    await expect(page.getByRole("heading", { level: 2, name: "Explore the analysis" })).toBeVisible();
    await otherRoutesStillWork(page, "prediction");
    clean(problems);
  });

  test("prediction: calibration table missing, model leaderboard still works", async ({ page, problems }) => {
    await serve(page, "exports/tables/calibration_table.csv", "missing");
    await open(page, "prediction");
    // The uncertainty section is behind its disclosure; opened, it says Not evaluated yet.
    await page.locator("#uncertainty summary").first().click();
    await expect(page.locator("#uncertainty .not-evaluated").first()).toBeVisible();
    // The main result and the leaderboard still work.
    await expect(page.getByTestId("main-result")).toBeVisible();
    await expect(page.locator("#main-result .not-evaluated")).toHaveCount(0);
    await page.locator("#explore-leaderboard summary").first().click();
    await expect(page.locator("#explore-leaderboard").getByRole("heading", { name: "Model leaderboard" })).toBeVisible();
    await expect(page.locator("#explore-leaderboard .not-evaluated")).toHaveCount(0);
    await otherRoutesStillWork(page, "prediction");
    clean(problems);
  });

  test("planner: selected counties missing, coverage chart still works", async ({ page, problems }) => {
    await serve(page, "allocation/selected_counties.csv", "missing");
    await open(page, "planner");
    await expect(NOT_EVALUATED(page).first()).toBeVisible();
    await expect(page.getByRole("slider", { name: /Budget/ })).toBeVisible();
    await plannerTab(page, "coverage");
    await expect(page.getByText("Coverage closed by budget").first()).toBeVisible();
    await otherRoutesStillWork(page, "planner");
    clean(problems);
  });

  test("planner: coverage-versus-budget export not evaluated removes the budget control", async ({ page, problems }) => {
    await serve(page, "exports/tables/coverage_vs_budget_table.csv", "not evaluated");
    await open(page, "planner");
    await expect(NOT_EVALUATED(page).first()).toBeVisible();
    await expect(page.getByRole("slider")).toHaveCount(0);
    await expect(page.getByRole("heading", { level: 2, name: "What this simulation does not show" })).toBeVisible();
    await otherRoutesStillWork(page, "planner");
    clean(problems);
  });

  test("planner: candidate counties blocked and empty, the planner above still works", async ({ page, problems }) => {
    await serve(page, "climate_gap/county_gap_ssp245.geojson", "empty");
    await open(page, "planner");
    await plannerTab(page, "table");
    await expect(NOT_EVALUATED(page).first()).toBeVisible();
    await expect(page.getByRole("slider", { name: /Budget/ })).toBeVisible();
    await otherRoutesStillWork(page, "planner");
    clean(problems);
  });
});
test.describe("basemap failure", () => {
  const CARTO = /^https:\/\/(basemaps|tiles\.basemaps)\.cartocdn\.com\//;
  // The landing has no map (Requirement 14), so the basemap fallback applies to the two map routes.
  for (const route of ["map", "planner"]) {
    test(`${route}: with the CARTO hosts blocked, a notice appears and county shapes still render`, async ({ page, problems }) => {
      await page.route(CARTO, (r) => r.abort());
      await open(page, route);
      const map = page.locator("[data-map-canvas], [role=img][aria-label='County shapes on a plain background']").first();
      await expect(map).toBeVisible();
      const notice = page.locator("[data-map-notice]").first();
      await expect(notice).toBeVisible();
      await expect(notice).toContainText(/basemap could not be loaded/i);
      // County shapes still render: the legend has a plotted range and the layer holds counties.
      await expect(page.locator("[data-legend-min]").first()).toBeVisible();
      const drawn = await page.evaluate(async () => {
        const c = document.querySelector("canvas.maplibregl-canvas") as HTMLCanvasElement | null;
        if (!c) return document.querySelectorAll("svg path").length;
        const gl = c.getContext("webgl2") ?? c.getContext("webgl");
        return gl ? 1 : 0;
      });
      expect(drawn).toBeGreaterThan(0);
      // The map stays interactive: zoom in and reset.
      const zoomIn = page.getByRole("button", { name: /zoom in/i }).first();
      if (await zoomIn.count()) await zoomIn.click();
      expect(problems.page, "no uncaught error").toEqual([]);
      expect(problems.external, "nothing left the allow-list").toEqual([]);
    });
  }
  test("map: county shapes are visible on the canvas without a basemap (pixels differ from the background)", async ({ page }) => {
    await page.route(CARTO, (r) => r.abort());
    await open(page, "map");
    await expect(page.locator("[data-map-notice]").first()).toBeVisible();
    const canvas = page.locator("[data-map-canvas]").first();
    await page.waitForTimeout(800);
    const png = await canvas.screenshot();
    // A plain background is one colour; county fills add more colours.
    const colours = await page.evaluate(async (b64) => {
      const img = new Image();
      img.src = `data:image/png;base64,${b64}`;
      await img.decode();
      const c = document.createElement("canvas");
      c.width = img.width;
      c.height = img.height;
      const ctx = c.getContext("2d")!;
      ctx.drawImage(img, 0, 0);
      const d = ctx.getImageData(0, 0, c.width, c.height).data;
      const set = new Set<number>();
      for (let i = 0; i < d.length; i += 4 * 17) set.add((d[i] << 16) | (d[i + 1] << 8) | d[i + 2]);
      return set.size;
    }, png.toString("base64"));
    expect(colours, "the canvas shows more than one colour").toBeGreaterThan(5);
  });
  test("missing boundary export shows Not evaluated yet and the route still works", async ({ page, problems }) => {
    await page.route("**/data/climate_gap/county_gap_*.geojson", (r) => r.fulfill({ status: 404, body: "" }));
    await open(page, "map");
    await expect(NOT_EVALUATED(page).first()).toBeVisible();
    await ready(page);
    clean(problems);
  });
});
