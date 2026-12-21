import AxeBuilder from "@axe-core/playwright";
import { readFileSync } from "node:fs";
import type { Locator, Page } from "@playwright/test";
import { parseCsv } from "../src/data/csv";
import { SCENARIO_LABEL, expect, fmt, getCsv, getJson, num, open, openMetricSwitch, ready, test, wide } from "./helpers";

// Task 26.3 (Req 28.3, 28.5, 28.6, 28.7): the maize production measure, the county climate profile, compare two counties
// and the county report. Every expected value is read from the served exports, never typed.

const WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"];
const PROFILE = "climate_gap/county_climate_profile.csv";
const PRODUCTION = "climate_gap/county_production.csv";
const STORY = "19169";
const POLK = "19153";
const VARS = ["tmax_mean", "tmin_mean", "precip_total", "gdd_monthly_approx"] as const;
const DIGITS: Record<(typeof VARS)[number], number> = { tmax_mean: 2, tmin_mean: 2, precip_total: 1, gdd_monthly_approx: 0 };
const PATHWAYS = ["ssp245", "ssp585"] as const;
const SCENARIOS = [
  { label: SCENARIO_LABEL.observed, slug: "climate_gap/county_gap_observed.geojson" },
  { label: SCENARIO_LABEL.ssp245, slug: "climate_gap/county_gap_ssp245.geojson" },
  { label: SCENARIO_LABEL.ssp585, slug: "climate_gap/county_gap_ssp585.geojson" },
];

interface Manifest {
  run_id: string;
  evidence_type: string;
  units: string;
  limitations: string;
  period: string;
}
const manifestOf = (page: Page, slug: string) => getJson<Manifest>(page, slug.replace(/\.[^./]+$/, "") + ".manifest.json");
const bushels = (v: number) => v.toLocaleString("en-US", { maximumFractionDigits: 0 });
const climate = (v: number, digits: number, signed: boolean) => {
  const s = v.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
  return signed && v > 0 ? `+${s}` : s;
};

async function mapReady(page: Page): Promise<void> {
  await expect(page.locator("canvas.maplibregl-canvas").first()).toBeVisible();
  await expect(page.locator("#county-map figure[data-bg-county-count]")).toHaveAttribute("data-map-zoom", /\d/);
  await page.waitForTimeout(400);
}
async function openLegend(page: Page): Promise<void> {
  const toggle = page.locator("#county-map [data-legend-toggle]").first();
  if ((await toggle.isVisible()) && (await toggle.getAttribute("aria-expanded")) === "false") await toggle.click();
}
/** Search by the five-digit FIPS (the county search matches it) and press Enter. */
async function selectCounty(page: Page, fips: string, heading: RegExp): Promise<Locator> {
  await page.getByRole("combobox", { name: "Search for a county" }).fill(fips);
  await page.keyboard.press("Enter");
  const profile = page.locator("[data-county-profile]");
  await expect(profile.locator("h3")).toContainText(heading);
  return profile;
}
async function compareWith(page: Page, query: string, name: RegExp): Promise<void> {
  const profile = page.locator("[data-county-profile]");
  await profile.getByRole("button", { name: "Compare with another county" }).click();
  await profile.getByRole("searchbox", { name: "Search for the second county" }).fill(query);
  await profile.getByRole("button", { name }).click();
  await expect(profile.locator("[data-compare-table]")).toBeVisible();
}
async function csvRowsOf(page: Page, path: string, fips: string): Promise<Record<string, string>> {
  const t = await getCsv(page, path);
  const row = t.rows.find((r) => r.fips === fips);
  expect(row, `${path} has ${fips}`).toBeDefined();
  return row!;
}
async function countyProps(page: Page, slug: string, fips: string): Promise<Record<string, unknown>> {
  const fc = await getJson<{ features: { properties: Record<string, unknown> }[] }>(page, slug);
  const f = fc.features.find((x) => x.properties.region_id === fips);
  expect(f, `${slug} has ${fips}`).toBeDefined();
  return f!.properties;
}

// ---------------------------------------------------------------- production layer
test.describe("maize production measure", () => {
  test("is the fourth measure, the default stays coverage distance, and the legend runs from the data minimum to its maximum", async ({ page }) => {
    const prod = await getCsv(page, PRODUCTION);
    const values = prod.rows.map((r) => num(r.production_bu_mean_annual)).filter((v): v is number => v !== null);
    const min = Math.min(...values);
    const max = Math.max(...values);
    const m = await manifestOf(page, PRODUCTION);
    await open(page, "map");
    // The metric switch sits behind "Colour by" (Requirement 22.4); the button names the default measure while it is closed.
    await expect(page.getByRole("button", { name: /^Colour by: Coverage distance/ })).toBeVisible();
    await openMetricSwitch(page);
    const group = page.getByRole("group", { name: "Metric" });
    await expect(group.getByRole("radio")).toHaveCount(4);
    await expect(group.getByRole("radio", { name: "Coverage distance" })).toBeChecked();
    await group.getByText("Maize production", { exact: true }).click();
    await expect(group.getByRole("radio", { name: "Maize production" })).toBeChecked();
    await mapReady(page);
    await openLegend(page);
    const fig = page.locator("#county-map figure[data-bg-county-count]");
    await expect(fig.locator("[data-legend-min]")).toHaveText(bushels(min));
    await expect(fig.locator("[data-legend-max]")).toHaveText(bushels(max));
    // The bin edges run from the same minimum to the same maximum, on a quantile scale.
    const bins = fig.locator("[data-legend-bin]");
    await expect(bins.first()).toContainText(bushels(min));
    await expect(bins.last()).toContainText(bushels(max));
    expect(await bins.count()).toBeGreaterThanOrEqual(4);
    // Unit and evidence label come from the export manifest; the glossary tip is there.
    const legend = fig.getByRole("region", { name: "Legend" });
    await expect(legend).toContainText("Maize production");
    expect(m.units).toContain("production_bu_mean_annual in bushels per year");
    await expect(legend).toContainText("bushels per year");
    await expect(legend.getByRole("button", { name: "About Maize production" })).toBeVisible();
    expect(m.evidence_type).toBe("OBSERVED");
    // Outside counties stay white and labelled.
    await expect(fig.locator("[data-legend-outside]")).toContainText("Not in analysis");
  });

  test("a deep link opens on production, and the county panel explains the production weight", async ({ page }) => {
    const row = await csvRowsOf(page, PRODUCTION, STORY);
    const m = await manifestOf(page, PRODUCTION);
    await page.goto(`/#/map?metric=production_bu_mean_annual&county=${STORY}`);
    await ready(page);
    await mapReady(page);
    const profile = page.locator("[data-county-profile]");
    await expect(profile.locator("h3")).toContainText("Story");
    const block = profile.locator("[data-county-production]");
    await expect(block.locator("[data-production-value]")).toHaveText(bushels(Number(row.production_bu_mean_annual)));
    await expect(block).toContainText("bushels per year");
    await expect(block).toContainText(`Production weight ${row.production_weight_normalized}`);
    await expect(block).toContainText("share of the total production");
    await expect(block.locator('[data-evidence-label="OBSERVED"]')).toHaveCount(1);
    await expect(block.locator("[data-source-line]")).toContainText("county production export");
  });
});

// ---------------------------------------------------------------- climate profile
test.describe("county climate profile", () => {
  test("shows the observed season climate next to the SSP245 and SSP585 change, equal to the export", async ({ page }) => {
    const row = await csvRowsOf(page, PROFILE, STORY);
    const m = await manifestOf(page, PROFILE);
    await open(page, "map");
    await mapReady(page);
    const profile = await selectCounty(page, STORY, /Story/);
    const block = profile.locator("[data-county-climate]");
    await expect(block).toBeVisible();
    for (const v of VARS) {
      const tr = block.locator(`[data-climate-row="${v}"]`);
      await expect(tr.locator('[data-cell="observed"]')).toHaveText(climate(Number(row[v]), DIGITS[v], false));
      for (const p of PATHWAYS) {
        await expect(tr.locator(`[data-cell="${p}"]`)).toHaveText(climate(Number(row[`delta_${v}_${p}`]), DIGITS[v], true));
      }
      // The unit under the variable name is the one the manifest states for it.
      const unit = (await tr.locator("th span").innerText()).trim();
      expect(m.units, `unit of ${v}`).toContain(`${v} ${unit}`);
    }
    // Evidence labels: observed baseline, projected change under both pathways.
    await expect(block.locator('[data-evidence-label="OBSERVED"]')).toHaveCount(1);
    await expect(block.locator('[data-evidence-label="PROJECTED"]')).toHaveCount(2);
    expect(row.evidence_observed).toBe("OBSERVED");
    expect(row.evidence_change).toBe("PROJECTED");
    // Source line: export name and run id.
    await expect(block.locator("[data-source-line]")).toContainText("county climate profile export");
    // The standard profile keeps exactly one evidence badge.
    await expect(profile.locator(".evidence-badge")).toHaveCount(1);
  });

  test("a missing value reads 'Not evaluated yet', never zero", async ({ page }) => {
    await page.route(/county_climate_profile\.csv$/, async (route) => {
      const res = await route.fetch();
      const t = parseCsv(await res.text());
      const lines = [t.columns.join(",")];
      for (const r of t.rows) {
        const o = { ...r };
        if (o.fips === STORY) o.delta_tmax_mean_ssp585 = "";
        lines.push(t.columns.map((c) => o[c]).join(","));
      }
      await route.fulfill({ response: res, body: lines.join("\n") + "\n" });
    });
    await open(page, "map");
    await mapReady(page);
    const profile = await selectCounty(page, STORY, /Story/);
    const cell = profile.locator('[data-climate-row="tmax_mean"] [data-cell="ssp585"]');
    await expect(cell).toHaveText("Not evaluated yet");
    await expect(profile.locator('[data-climate-row="tmax_mean"] [data-cell="ssp245"]')).not.toHaveText("Not evaluated yet");
  });
});

// ---------------------------------------------------------------- compare
test.describe("compare two counties", () => {
  test("the table shows both counties' gap score, coverage distance, production and climate profile, equal to the exports", async ({ page }) => {
    const [pa, pb] = [await csvRowsOf(page, PROFILE, STORY), await csvRowsOf(page, PROFILE, POLK)];
    const [qa, qb] = [await csvRowsOf(page, PRODUCTION, STORY), await csvRowsOf(page, PRODUCTION, POLK)];
    const [ga, gb] = [await countyProps(page, SCENARIOS[0].slug, STORY), await countyProps(page, SCENARIOS[0].slug, POLK)];
    await open(page, "map");
    await mapReady(page);
    const profile = await selectCounty(page, STORY, /Story/);
    await compareWith(page, "Polk, IA", /^Polk County, IA/);
    const table = profile.locator("[data-compare-table]");
    const cell = (id: string, side: "a" | "b") => table.locator(`[data-compare-row="${id}"] [data-cell="${side}"]`);
    await expect(table.getByRole("columnheader", { name: /Story County, IA/ })).toBeVisible();
    await expect(table.getByRole("columnheader", { name: /Polk County, IA/ })).toBeVisible();
    await expect(cell("gap_weighted", "a")).toHaveText(fmt(ga.gap_weighted as number));
    await expect(cell("gap_weighted", "b")).toHaveText(fmt(gb.gap_weighted as number));
    await expect(cell("coverage_distance", "a")).toHaveText(fmt(ga.coverage_distance as number));
    await expect(cell("coverage_distance", "b")).toHaveText(fmt(gb.coverage_distance as number));
    await expect(cell("production_bu_mean_annual", "a")).toHaveText(bushels(Number(qa.production_bu_mean_annual)));
    await expect(cell("production_bu_mean_annual", "b")).toHaveText(bushels(Number(qb.production_bu_mean_annual)));
    for (const v of VARS) {
      await expect(cell(v, "a")).toHaveText(climate(Number(pa[v]), DIGITS[v], false));
      await expect(cell(v, "b")).toHaveText(climate(Number(pb[v]), DIGITS[v], false));
      for (const p of PATHWAYS) {
        const id = `delta_${v}_${p}`;
        await expect(cell(id, "a")).toHaveText(climate(Number(pa[id]), DIGITS[v], true));
        await expect(cell(id, "b")).toHaveText(climate(Number(pb[id]), DIGITS[v], true));
      }
    }
    // The hash keeps the pair, a reload restores it, and Remove clears both.
    await expect(page).toHaveURL(new RegExp(`county=${STORY}.*compare=${POLK}|compare=${POLK}.*county=${STORY}`));
    await page.reload();
    await ready(page);
    await mapReady(page);
    await expect(page.locator("[data-compare-table]")).toBeVisible();
    await page.locator("[data-compare-remove]").click();
    await expect(page.locator("[data-compare-table]")).toHaveCount(0);
    await expect(page).not.toHaveURL(/compare=/);
    await expect(page.getByRole("button", { name: "Compare with another county" })).toBeVisible();
  });

  test("clicking a second county on the map while compare is on picks it", async ({ page }, info) => {
    test.skip(info.project.name !== "desktop-1280", "map clicks are checked at desktop width");
    await open(page, "map");
    await mapReady(page);
    const profile = await selectCounty(page, STORY, /Story/);
    await profile.getByRole("button", { name: "Compare with another county" }).click();
    await page.locator("#county-map [data-map-canvas]").first().scrollIntoViewIfNeeded();
    const box = (await page.locator("#county-map [data-map-canvas]").first().boundingBox())!;
    let done = false;
    for (const fy of [0.45, 0.35, 0.55, 0.65, 0.3, 0.5]) {
      for (const fx of [0.5, 0.58, 0.66, 0.42, 0.34, 0.74]) {
        await page.mouse.click(box.x + box.width * fx, box.y + box.height * fy);
        await page.waitForTimeout(150);
        if ((await page.locator("[data-compare-table]").count()) > 0) {
          done = true;
          break;
        }
      }
      if (done) break;
    }
    expect(done, "a click picked the second county").toBe(true);
    // The first county is still the selected one.
    await expect(profile.locator("h3")).toContainText("Story");
  });

  test("works with the keyboard alone", async ({ page }) => {
    await open(page, "map");
    await mapReady(page);
    const profile = await selectCounty(page, STORY, /Story/);
    const start = profile.getByRole("button", { name: "Compare with another county" });
    await start.focus();
    await page.keyboard.press("Enter");
    const box = profile.getByRole("searchbox", { name: "Search for the second county" });
    await expect(box).toBeFocused();
    await page.keyboard.type("Polk, IA");
    await page.keyboard.press("Tab");
    await expect(profile.getByRole("button", { name: /^Polk County, IA/ })).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(profile.locator("[data-compare-table]")).toBeVisible();
    await profile.locator("[data-compare-remove]").focus();
    await page.keyboard.press("Enter");
    await expect(profile.locator("[data-compare-table]")).toHaveCount(0);
  });
});

// ---------------------------------------------------------------- report
test.describe("county report", () => {
  test("the CSV has one row per field and every value equals the exports", async ({ page }) => {
    const pr = await csvRowsOf(page, PROFILE, STORY);
    const qr = await csvRowsOf(page, PRODUCTION, STORY);
    const pm = await manifestOf(page, PROFILE);
    const qm = await manifestOf(page, PRODUCTION);
    await open(page, "map");
    await mapReady(page);
    const profile = await selectCounty(page, STORY, /Story/);
    const [download] = await Promise.all([page.waitForEvent("download"), profile.getByRole("button", { name: "Download CSV" }).click()]);
    expect(download.suggestedFilename()).toContain(STORY);
    expect(download.suggestedFilename()).toMatch(/\.csv$/);
    const text = readFileSync((await download.path())!, "utf8");
    expect(text, "no dollar text").not.toContain("$");
    const t = parseCsv(text);
    expect(t.columns).toEqual(["field", "value", "unit", "evidence_label", "run_id", "source_export"]);
    const by = new Map(t.rows.map((r) => [r.field, r]));
    expect(by.size, "one row per field").toBe(t.rows.length);
    expect(by.get("County")?.value).toBe(pr.county_name);
    expect(by.get("State")?.value).toBe(pr.state);
    expect(by.get("FIPS")?.value).toBe(STORY);
    expect(by.get("In analysis")?.value).toBe("Yes");
    for (const s of SCENARIOS) {
      const props = await countyProps(page, s.slug, STORY);
      const m = await manifestOf(page, s.slug);
      for (const [label, key] of [
        ["Gap score (production-weighted)", "gap_weighted"],
        ["Coverage distance", "coverage_distance"],
        ["Above threshold", "above_threshold"],
      ] as const) {
        const row = by.get(`${label}, ${s.label}`);
        expect(row, `${label}, ${s.label}`).toBeDefined();
        expect(Number(row!.value)).toBe(props[key]);
        expect(row!.unit).not.toBe("");
        expect(row!.evidence_label).toBe(m.evidence_type);
        expect(row!.run_id).toBe(m.run_id);
        expect(row!.source_export).toBe(s.slug);
      }
      const rank = by.get(`Candidate rank, ${s.label}`)!;
      expect(rank.value).toBe(typeof props.candidate_rank === "number" ? String(props.candidate_rank) : "Not evaluated yet");
    }
    const prod = by.get("Maize production, mean annual")!;
    expect(prod.value).toBe(qr.production_bu_mean_annual);
    expect(prod.unit).toBe("bushels per year");
    expect(prod.evidence_label).toBe(qm.evidence_type);
    expect(prod.run_id).toBe(qm.run_id);
    expect(prod.source_export).toBe(PRODUCTION);
    expect(by.get("Production weight (normalized)")?.value).toBe(qr.production_weight_normalized);
    expect(by.get("Years with a published value")?.value).toBe(qr.n_years_published);
    const names: Record<string, string> = {
      tmax_mean: "Season maximum temperature",
      tmin_mean: "Season minimum temperature",
      precip_total: "Season rainfall",
      gdd_monthly_approx: "Growing degree days",
    };
    for (const v of VARS) {
      const o = by.get(`${names[v]}, observed baseline`)!;
      expect(o.value).toBe(pr[v]);
      expect(pm.units).toContain(`${v} ${o.unit}`);
      expect(o.evidence_label).toBe("OBSERVED");
      expect(o.run_id).toBe(pm.run_id);
      expect(o.source_export).toBe(PROFILE);
      // The climate-profile block keeps the pathway codes of countyData.PATHWAYS in its labels (only the scenario picker was renamed).
      for (const [p, label] of [["ssp245", "SSP245"], ["ssp585", "SSP585"]] as const) {
        const d = by.get(`${names[v]}, change under ${label}`)!;
        expect(d.value).toBe(pr[`delta_${v}_${p}`]);
        expect(d.unit).toBe(o.unit);
        expect(d.evidence_label).toBe("PROJECTED");
      }
    }
    expect(by.get("Limitations (climate profile)")?.value).toBe(pm.limitations);
    expect(by.get("Limitations (production)")?.value).toBe(qm.limitations);
    expect(by.get("Disclaimer")?.value).toContain("Research project, not a commercial service");
  });

  test("the printable HTML report is built from the page data, with the disclaimer and no external request", async ({ page }) => {
    const qr = await csvRowsOf(page, PRODUCTION, STORY);
    const pr = await csvRowsOf(page, PROFILE, STORY);
    await open(page, "map");
    await mapReady(page);
    const profile = await selectCounty(page, STORY, /Story/);
    await profile.getByRole("button", { name: "Print or save as PDF" }).click();
    const frame = page.locator("#county-report-frame");
    await expect(frame).toBeAttached();
    await expect(frame).toHaveAttribute("title", /County report 19169/);
    const html = (await frame.getAttribute("srcdoc"))!;
    expect(html).toContain("<!doctype html>");
    expect(html).toContain("<title>County report 19169</title>");
    expect(html).toContain("@page");
    expect(html).toContain("Story County");
    expect(html).toContain(qr.production_bu_mean_annual);
    expect(html).toContain(pr.tmax_mean);
    expect(html).toContain("Research project, not a commercial service");
    expect(html, "no dollar text").not.toContain("$");
    expect(html, "no external address").not.toMatch(/https?:\/\//);
    expect(html, "no linked or scripted resource").not.toMatch(/<(script|link|img)\b/i);
  });

  test("a county outside the analysis downloads a report that says so and holds no values", async ({ page }) => {
    const all = await getJson<{ features: { properties: { fips: string; name: string; in_analysis: boolean } }[] }>(page, "exports/us_counties.json");
    const out = all.features.map((f) => f.properties).find((p) => !p.in_analysis)!;
    await open(page, "map");
    await mapReady(page);
    const profile = await selectCounty(page, out.fips, new RegExp(out.name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
    await expect(profile).toContainText("Not in analysis");
    await expect(profile.locator("[data-county-climate]")).toHaveCount(0);
    await expect(profile.locator("[data-compare-start]")).toHaveCount(0);
    const [download] = await Promise.all([page.waitForEvent("download"), profile.getByRole("button", { name: "Download CSV" }).click()]);
    expect(download.suggestedFilename()).toContain(out.fips);
    const text = readFileSync((await download.path())!, "utf8");
    expect(text).not.toContain("$");
    const t = parseCsv(text);
    const by = new Map(t.rows.map((r) => [r.field, r.value]));
    expect(by.get("FIPS")).toBe(out.fips);
    expect(by.get("In analysis")).toBe("No");
    expect(by.get("Status")).toBe("Not in analysis (outside top 95% of production)");
    for (const f of by.keys()) expect(f, "no value rows").not.toMatch(/Gap score|Coverage distance|Above threshold|production, mean|Season|Growing/);
    await profile.getByRole("button", { name: "Print or save as PDF" }).click();
    const html = (await page.locator("#county-report-frame").getAttribute("srcdoc"))!;
    expect(html).toContain("Not in analysis");
    expect(html).not.toContain("Gap score");
  });
});

// ---------------------------------------------------------------- accessibility and layout
test.describe("profile, compare and report: accessibility and fit", () => {
  test("axe A and AA report no violation with the profile and the compare table open", async ({ page }) => {
    await open(page, "map");
    await mapReady(page);
    const profile = await selectCounty(page, STORY, /Story/);
    await compareWith(page, "Polk, IA", /^Polk County, IA/);
    await profile.getByRole("button", { name: "Print or save as PDF" }).click();
    await page.waitForTimeout(300);
    const res = await new AxeBuilder({ page }).withTags(WCAG).analyze();
    expect(res.violations.map((v) => `${v.id}: ${v.nodes[0]?.target.join(" ")}`)).toEqual([]);
  });

  test("at 375 px the page does not overflow and the sheet scrolls inside itself", async ({ page }, info) => {
    test.skip(info.project.name !== "mobile-375", "phone only");
    await open(page, "map");
    await mapReady(page);
    const profile = await selectCounty(page, STORY, /Story/);
    await compareWith(page, "Polk, IA", /^Polk County, IA/);
    const m = await page.evaluate(() => ({ doc: document.documentElement.scrollWidth, vw: window.innerWidth }));
    expect(m.doc).toBeLessThanOrEqual(m.vw);
    const sheet = await profile.evaluate((e) => ({ sw: e.scrollWidth, cw: e.clientWidth, pos: getComputedStyle(e).position, oy: getComputedStyle(e).overflowY }));
    expect(sheet.pos).toBe("fixed");
    expect(sheet.sw).toBeLessThanOrEqual(sheet.cw + 1);
    expect(["auto", "scroll"]).toContain(sheet.oy);
    const box = (await profile.boundingBox())!;
    expect(box.y + box.height).toBeLessThanOrEqual(812 + 1);
    // The sheet can still be closed.
    await page.getByRole("button", { name: "Close county profile" }).click();
    await expect(profile.locator("h3")).toHaveCount(0);
  });

  test("at 1440 px the open profile with climate block and compare table is no taller than the map frame", async ({ page }, info) => {
    test.skip(info.project.name !== "desktop-1280", "measured once, at 1440 px");
    await wide(page, 1440, 900);
    await open(page, "map");
    await mapReady(page);
    const profile = await selectCounty(page, STORY, /Story/);
    await compareWith(page, "Polk, IA", /^Polk County, IA/);
    await page.waitForTimeout(500);
    const frame = (await page.locator("#county-map [data-map-canvas]").first().locator("xpath=..").boundingBox())!;
    const p = (await profile.boundingBox())!;
    expect(p.height).toBeLessThanOrEqual(frame.height + 0.5);
    const m = await profile.evaluate((e) => ({ sh: e.scrollHeight, ch: e.clientHeight, oy: getComputedStyle(e).overflowY }));
    expect(["auto", "scroll"]).toContain(m.oy);
    expect(m.sh, "the extras scroll inside the profile").toBeGreaterThan(m.ch);
  });
});
