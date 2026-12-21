import type { Locator, Page } from "@playwright/test";
import { DEFAULT_RAMP, NODATA_FILL, NODATA_STROKE, NO_VALUE } from "../src/ui/map/colours";
import { SCENARIO_LABEL, expect, expectLegendMatches, getJson, open, openMetricSwitch, pick, range, test } from "./helpers";

// Req 25.7, 25.8, 25.9: the Climate Gap Map draws every U.S. county as an outline with state borders, shows the 997
// analysis counties with their data, shows the others in near white (--map-nodata-fill, Req 27) and labels them "Not in analysis", and offers a
// county search, a state zoom, a compare mode, a rich tooltip and a county profile, all by keyboard as well.

interface BgFeature {
  properties: { fips: string; name: string; state_abbr: string; state_fips: string; in_analysis: boolean };
}
async function counties(page: Page): Promise<BgFeature[]> {
  return (await getJson<{ features: BgFeature[] }>(page, "exports/us_counties.json")).features;
}

const figure = (page: Page) => page.locator("#county-map figure[data-bg-county-count]");
/** At 640 px and below the legend details start collapsed behind a button; open them so the entries can be read. */
async function openLegend(scope: Page | Locator): Promise<void> {
  const toggle = scope.locator("[data-legend-toggle]").first();
  if ((await toggle.isVisible()) && (await toggle.getAttribute("aria-expanded")) === "false") await toggle.click();
}

async function mapReady(page: Page): Promise<void> {
  await expect(page.locator("canvas.maplibregl-canvas").first()).toBeVisible();
  await expect(figure(page)).toHaveAttribute("data-map-zoom", /\d/);
  await page.waitForTimeout(500);
}

/** Pointer position of the last successful hoverUntil, used to sample canvas pixels. */
let lastHover = { x: 0, y: 0 };
/** Moves the mouse over the first map in a grid until a tooltip with the wanted text appears. */
async function hoverUntil(page: Page, want: RegExp, avoid?: RegExp): Promise<string | null> {
  await page.locator("#county-map [data-map-canvas]").first().scrollIntoViewIfNeeded();
  const box = (await page.locator("#county-map [data-map-canvas]").first().boundingBox())!;
  const tip = page.locator("[data-map-tooltip]");
  for (const fy of [0.45, 0.3, 0.6, 0.2, 0.7, 0.5, 0.35, 0.8]) {
    for (const fx of [0.12, 0.2, 0.28, 0.36, 0.44, 0.52, 0.6, 0.68, 0.76, 0.84]) {
      await page.mouse.move(box.x + box.width * fx, box.y + box.height * fy);
      await page.waitForTimeout(110); // a longer pause keeps the tooltip lookup steady when three workers share the CPU
      if ((await tip.count()) === 0) continue;
      const text = (await tip.first().innerText()).trim();
      if (want.test(text) && !(avoid && avoid.test(text))) {
        lastHover = { x: box.x + box.width * fx, y: box.y + box.height * fy };
        return text;
      }
    }
  }
  return null;
}

test.describe("full U.S. county layer", () => {
  test("every county is drawn, 997 are in the analysis, and the legend labels the white ones", async ({ page }) => {
    const feats = await counties(page);
    const inAnalysis = feats.filter((f) => f.properties.in_analysis).length;
    expect(inAnalysis, "analysis counties in the export").toBe(997);
    // The landing page has no map by design (Requirement 14), so the background layer is checked on the two map routes.
    for (const route of ["map", "planner"]) {
      await open(page, route);
      const fig = page.locator("figure[data-bg-county-count]").first();
      await expect(fig, `${route}: background county layer`).toHaveAttribute("data-bg-county-count", String(feats.length));
      await expect(fig).toHaveAttribute("data-bg-analysis-count", String(inAnalysis));
      await openLegend(fig);
      const legend = fig.locator("[data-legend-outside]");
      await expect(legend).toBeVisible();
      await expect(legend).toContainText("Not in analysis");
      await expect(legend).toContainText("95%");
    }
  });

  test("a county outside the analysis shows 'Not in analysis' in its tooltip and no value", async ({ page }) => {
    await open(page, "map");
    await mapReady(page);
    const text = await hoverUntil(page, /Not in analysis/);
    expect(text, "a no-data county tooltip appeared").not.toBeNull();
    expect(text).toMatch(/Not in analysis \(outside top 95% of production\)/);
    expect(text).not.toMatch(/Gap score|Coverage distance|Above threshold/);
  });

  test("an analysis county shows its name, FIPS, value, unit and evidence label in its tooltip", async ({ page }) => {
    await open(page, "map");
    await mapReady(page);
    const text = await hoverUntil(page, /FIPS \d{5}/, /Not in analysis/);
    expect(text, "an analysis county tooltip appeared").not.toBeNull();
    // The map opens on coverage distance (Req 26.3), so that is the value the tooltip shows.
    expect(text).toMatch(/Coverage distance/);
    expect(text).toMatch(/Evidence: OBSERVED/);
  });

  test("clicking the map opens a county profile with the evidence label", async ({ page }) => {
    await open(page, "map");
    await mapReady(page);
    await page.locator("#county-map [data-map-canvas]").first().scrollIntoViewIfNeeded();
    const box = (await page.locator("#county-map [data-map-canvas]").first().boundingBox())!;
    const profile = page.locator("[data-county-profile]");
    let clicked = false;
    for (const fy of [0.45, 0.35, 0.55, 0.65, 0.3]) {
      for (const fx of [0.5, 0.56, 0.62, 0.68, 0.44, 0.38]) {
        await page.mouse.click(box.x + box.width * fx, box.y + box.height * fy);
        await page.waitForTimeout(150);
        if ((await profile.locator("h3").count()) > 0) {
          clicked = true;
          break;
        }
      }
      if (clicked) break;
    }
    expect(clicked, "a county profile opened").toBe(true);
    await expect(profile).toContainText("County profile");
    await expect(profile.locator(".evidence-badge")).toHaveCount(1);
  });
});

test.describe("county search", () => {
  test("typing a county name and pressing Enter selects it and shows its profile", async ({ page }) => {
    await open(page, "map");
    await mapReady(page);
    const search = page.getByRole("combobox", { name: "Search for a county" });
    await search.fill("Story, IA");
    await expect(page.getByRole("listbox", { name: "Matching counties" }).getByRole("option").first()).toContainText("Story");
    await search.press("Enter");
    const profile = page.locator("[data-county-profile]");
    await expect(profile.locator("h3")).toContainText("Story");
    await expect(profile.locator("h3")).toContainText("IA");
    await expect(profile.locator("[data-profile-fields], p").first()).toBeVisible();
  });

  test("a county outside the analysis can be found and its profile says so, without a value", async ({ page }) => {
    const feats = await counties(page);
    const outside = feats.find((f) => !f.properties.in_analysis && f.properties.state_abbr === "NV")!;
    const label = `${outside.properties.name}, ${outside.properties.state_abbr}`;
    await open(page, "map");
    await mapReady(page);
    const search = page.getByRole("combobox", { name: "Search for a county" });
    await search.fill(label);
    await expect(page.getByRole("option", { name: new RegExp(`${outside.properties.name}.*Not in analysis`) }).first()).toBeVisible();
    await search.press("Enter");
    const profile = page.locator("[data-county-profile]");
    await expect(profile).toContainText("Not in analysis");
    await expect(profile).toContainText(outside.properties.name);
    await expect(profile.locator("[data-profile-fields]")).toHaveCount(0);
  });

  test("the search is operable with the keyboard alone", async ({ page }) => {
    await open(page, "map");
    await mapReady(page);
    const search = page.getByRole("combobox", { name: "Search for a county" });
    await search.focus();
    await page.keyboard.type("Polk");
    await expect(page.getByRole("listbox", { name: "Matching counties" })).toBeVisible();
    await page.keyboard.press("ArrowDown");
    await page.keyboard.press("Enter");
    await expect(page.locator("[data-county-profile]")).toContainText(/Polk/);
    await expect(page.getByRole("listbox", { name: "Matching counties" })).toHaveCount(0);
  });
});

test.describe("state zoom", () => {
  test("choosing a state zooms the map to it and Reset view returns to the lower 48", async ({ page }) => {
    await open(page, "map");
    await mapReady(page);
    const fig = figure(page);
    const before = Number(await fig.getAttribute("data-map-zoom"));
    const states = await getJson<{ features: { properties: { state_fips: string; name: string } }[] }>(page, "exports/us_states.json");
    const iowa = states.features.find((f) => f.properties.name === "Iowa")!;
    await page.getByRole("combobox", { name: "Zoom to a state" }).selectOption({ label: "Iowa" });
    await expect(fig).toHaveAttribute("data-state-zoom", iowa.properties.state_fips);
    await expect.poll(async () => Number(await fig.getAttribute("data-map-zoom")), { timeout: 8000 }).toBeGreaterThan(before + 0.8);
    await page.getByRole("button", { name: "Reset view" }).click();
    await expect.poll(async () => Number(await fig.getAttribute("data-map-zoom")), { timeout: 8000 }).toBeLessThan(before + 0.3);
    await expect(fig).not.toHaveAttribute("data-state-zoom", /.+/);
  });

  test("the state list holds only states from the export", async ({ page }) => {
    await open(page, "map");
    const states = await getJson<{ features: { properties: { name: string } }[] }>(page, "exports/us_states.json");
    const names = states.features.map((f) => f.properties.name).sort();
    const options = (await page.getByRole("combobox", { name: "Zoom to a state" }).locator("option").allInnerTexts()).slice(1).sort();
    expect(options).toEqual(names);
  });
});

test.describe("compare mode", () => {
  test("shows two maps on one legend scale, each with its own scenario", async ({ page }) => {
    await open(page, "map");
    await mapReady(page);
    await expect(page.locator("#county-map [data-map-canvas]")).toHaveCount(1);
    const toggle = page.getByRole("button", { name: "Compare scenarios" });
    await expect(toggle).toHaveAttribute("aria-pressed", "false");
    await toggle.click();
    await expect(toggle).toHaveAttribute("aria-pressed", "true");
    await expect(page.locator("#county-map [data-map-canvas]")).toHaveCount(2);
    await expect(page.locator("[data-compare-title='a']")).toContainText(SCENARIO_LABEL.observed);
    const second = page.getByRole("combobox", { name: "Scenario shown on the second map" });
    await expect(second).toHaveValue("ssp585");
    await second.selectOption("ssp245");
    await expect(second).toHaveValue("ssp245");
    // One shared scale for every scenario (Requirement 22.2), so the two maps are directly comparable.
    await expect(page.locator("#county-map")).toContainText(/This one scale runs from [\d.]+ to [\d.]+ across every scenario/);
    // Both maps are visible and not clipped.
    for (const i of [0, 1]) {
      const b = (await page.locator("#county-map [data-map-canvas]").nth(i).boundingBox())!;
      expect(b.width, `map ${i} width`).toBeGreaterThan(200);
      expect(b.height, `map ${i} height`).toBeGreaterThan(200);
    }
    // Back to one map.
    await toggle.click();
    await expect(page.locator("#county-map [data-map-canvas]")).toHaveCount(1);
  });

  test("the compare legend covers both scenarios", async ({ page }) => {
    await open(page, "map");
    await mapReady(page);
    await pick(page, "Metric", "Coverage distance");
    const a = await getJson<{ features: { properties: Record<string, unknown> }[] }>(page, "climate_gap/county_gap_observed.geojson");
    const b = await getJson<{ features: { properties: Record<string, unknown> }[] }>(page, "climate_gap/county_gap_ssp585.geojson");
    const all = [...a.features, ...b.features].map((f) => f.properties.coverage_distance).filter((v): v is number => typeof v === "number");
    await page.getByRole("button", { name: "Compare scenarios" }).click();
    await expect(page.locator("#county-map [data-map-canvas]")).toHaveCount(2);
    const max = Number((await page.locator("[data-legend-max]").first().innerText()).replace(/,/g, ""));
    const min = Number((await page.locator("[data-legend-min]").first().innerText()).replace(/,/g, ""));
    expect(Math.abs(max - Math.max(...all)), "legend max equals the larger range").toBeLessThanOrEqual(Math.abs(Math.max(...all)) * 0.006 + 1e-9);
    expect(Math.abs(min - Math.min(...all)), "legend min equals the smaller range").toBeLessThanOrEqual(Math.abs(Math.min(...all)) * 0.006 + 1e-9);
  });
});

test.describe("map controls and layout", () => {
  test("fullscreen opens and Escape closes it", async ({ page }) => {
    await open(page, "map");
    await mapReady(page);
    const button = page.getByRole("button", { name: "Fullscreen" });
    await button.click();
    await expect(page.getByRole("button", { name: "Exit fullscreen" })).toHaveAttribute("aria-pressed", "true");
    const box = (await page.locator("#county-map figure").boundingBox())!;
    const vp = page.viewportSize()!;
    expect(box.width).toBeGreaterThanOrEqual(vp.width - 1);
    await page.keyboard.press("Escape");
    await expect(page.getByRole("button", { name: "Fullscreen" })).toHaveAttribute("aria-pressed", "false");
  });

  test("the map is large enough to read at every width", async ({ page }) => {
    await open(page, "map");
    await mapReady(page);
    const vp = page.viewportSize()!;
    const b = (await page.locator("#county-map [data-map-canvas]").first().boundingBox())!;
    if (vp.width < 768) {
      expect(b.height, "map height at phone width").toBeGreaterThanOrEqual(400);
      expect(b.width, "map width at phone width").toBeGreaterThanOrEqual(vp.width - 60);
    } else {
      expect(b.height, "map height on desktop").toBeGreaterThanOrEqual(560);
      expect(b.width, "map width on desktop").toBeGreaterThanOrEqual(vp.width * 0.5);
    }
  });

  test("below 1024 px the county profile is a bottom sheet that can be closed", async ({ page }) => {
    test.skip((page.viewportSize()?.width ?? 1280) >= 1024, "bottom sheet is for narrow screens only");
    await open(page, "map");
    await mapReady(page);
    await page.getByRole("combobox", { name: "Search for a county" }).fill("Story, IA");
    await page.keyboard.press("Enter");
    const profile = page.locator("[data-county-profile]");
    await expect(profile.locator("h3")).toContainText("Story");
    const pos = await profile.evaluate((e) => getComputedStyle(e).position);
    expect(pos).toBe("fixed");
    const box = (await profile.boundingBox())!;
    const vp = page.viewportSize()!;
    expect(box.y + box.height).toBeLessThanOrEqual(vp.height + 1);
    expect(box.x).toBeGreaterThanOrEqual(-1);
    expect(box.x + box.width).toBeLessThanOrEqual(vp.width + 1);
    await page.getByRole("button", { name: "Close county profile" }).click();
    await expect(profile.locator("h3")).toHaveCount(0);
  });

  test("at 1024 px and wider the county profile sits beside the map, not over it", async ({ page }) => {
    test.skip((page.viewportSize()?.width ?? 1280) < 1024, "side panel is for wide screens only");
    await open(page, "map");
    await mapReady(page);
    await page.getByRole("combobox", { name: "Search for a county" }).fill("Story, IA");
    await page.keyboard.press("Enter");
    const profile = page.locator("[data-county-profile]");
    await expect(profile.locator("h3")).toContainText("Story");
    expect(await profile.evaluate((e) => getComputedStyle(e).position)).not.toBe("fixed");
    const p = (await profile.boundingBox())!;
    const m = (await page.locator("#county-map [data-map-canvas]").first().boundingBox())!;
    expect(p.x, "profile starts right of the map").toBeGreaterThanOrEqual(m.x + m.width - 1);
  });
});

// ---------------------------------------------------------------- Req 26.3, 26.4: default measure, zero note, legend swatches
interface GapFeature {
  properties: Record<string, unknown>;
}
const SCENARIO_EXPORTS = [
  { label: SCENARIO_LABEL.observed, slug: "climate_gap/county_gap_observed.geojson" },
  { label: SCENARIO_LABEL.ssp245, slug: "climate_gap/county_gap_ssp245.geojson" },
  { label: SCENARIO_LABEL.ssp585, slug: "climate_gap/county_gap_ssp585.geojson" },
];
/** Values of one measure over the three scenario exports: the Climate map colours all three on ONE shared scale. */
async function sharedValues(page: Page, key: string): Promise<number[]> {
  const all = await Promise.all(SCENARIO_EXPORTS.map((s) => getJson<{ features: GapFeature[] }>(page, s.slug)));
  return all.flatMap((a) => a.features.map((f) => numOrNull(f.properties[key]))).filter((v): v is number => v !== null);
}
const numOrNull = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);
const withCommas = (n: number) => n.toLocaleString("en-US");
/** The metric switch sits behind the "Colour by" button (Requirement 22.4), so it is opened before a radio is read. */
const checked = async (page: Page, name: string) => {
  await openMetricSwitch(page);
  return page.getByRole("group", { name: "Metric" }).getByRole("radio", { name }).isChecked();
};

test.describe("default measure, zero note and legend swatches", () => {
  test("the map opens on coverage distance with no gap-score note and no zero swatch", async ({ page }) => {
    await open(page, "map");
    // Closed by default: the button names the active measure, and the switch itself is not on the page.
    await expect(page.getByRole("button", { name: /^Colour by: Coverage distance/ })).toHaveAttribute("aria-expanded", "false");
    await expect(page.getByRole("group", { name: "Metric" })).toHaveCount(0);
    expect(await checked(page, "Coverage distance"), "coverage distance is the default").toBe(true);
    expect(await checked(page, "Gap score"), "gap score is not the default").toBe(false);
    // The legend runs over the shared scale of the three scenarios, not only the one shown.
    await expectLegendMatches(page, range(await sharedValues(page, "coverage_distance")), "default legend", page.locator("#county-map"));
    await expect(page.locator("#county-map [data-gap-note]")).toHaveCount(0);
    await expect(page.locator("#county-map [data-legend-zero]")).toHaveCount(0);
  });
  test("a projected scenario also opens on coverage distance, and gap score stays selectable", async ({ page }) => {
    await open(page, "map");
    for (const s of SCENARIO_EXPORTS.slice(1)) {
      await pick(page, "Scenario", s.label);
      await expect(page.getByRole("button", { name: /^Colour by: Coverage distance/ }), `${s.label}: coverage distance stays active`).toBeVisible();
      expect(await checked(page, "Coverage distance"), `${s.label}: coverage distance stays active`).toBe(true);
    }
    await pick(page, "Metric", "Gap score");
    expect(await checked(page, "Gap score")).toBe(true);
  });
  test("a metric named in the link overrides the default", async ({ page }) => {
    await page.goto("/#/map?metric=gap_weighted");
    await expect(page.locator("#page-title")).toBeVisible();
    await expect(page.locator("#county-map [data-gap-note]")).toBeVisible();
    // The link opens the metric switch and the top-ten table (Requirement 22.4: they sit behind explicit actions, and a link is one).
    await expect(page.getByRole("button", { name: /^Colour by: Gap score/ })).toHaveAttribute("aria-expanded", "true");
    expect(await checked(page, "Gap score")).toBe(true);
  });

  test("with gap score active the note and the '0 = covered' swatch carry counts computed from the export", async ({ page }) => {
    await open(page, "map");
    for (const s of SCENARIO_EXPORTS) {
      const feats = (await getJson<{ features: GapFeature[] }>(page, s.slug)).features;
      const vals = feats.map((f) => numOrNull(f.properties.gap_weighted)).filter((v): v is number => v !== null);
      const zeros = vals.filter((v) => v === 0).length;
      await pick(page, "Scenario", s.label);
      await pick(page, "Metric", "Gap score");
      const counts = `${withCommas(zeros)} of ${withCommas(vals.length)}`;
      const note = page.locator("#county-map [data-gap-note]");
      await expect(note, `${s.label}: note`).toContainText(`${counts} analysis counties`);
      await expect(note).toContainText("trial site in a matched climate already covers them");
      const swatch = page.locator("#county-map [data-legend-zero]");
      await expect(swatch, `${s.label}: swatch`).toContainText("0 = covered");
      await expect(page.locator("#county-map [data-legend-zero-count]")).toContainText(counts);
      // The scale still runs from the true minimum to the true maximum, over the three scenarios together.
      await expectLegendMatches(page, range(await sharedValues(page, "gap_weighted")), `${s.label} gap score legend`, page.locator("#county-map"));
      // Switching away removes the note and the swatch.
      await pick(page, "Metric", "Coverage distance");
      await expect(note).toHaveCount(0);
      await expect(swatch).toHaveCount(0);
    }
  });

  test("the legend keeps the 'Not in analysis' entry beside the zero swatch", async ({ page }) => {
    await open(page, "map");
    await pick(page, "Metric", "Gap score");
    await openLegend(page.locator("#county-map"));
    const outside = page.locator("#county-map [data-legend-outside]");
    await expect(outside).toBeVisible();
    await expect(outside).toContainText("Not in analysis");
    await expect(outside).toContainText("95%");
    await expect(page.locator("#county-map [data-legend-zero]")).toBeVisible();
  });

  test("legend swatches read the colour tokens and the no-data legend text is the agreed wording", async ({ page }) => {
    await open(page, "map");
    await pick(page, "Metric", "Gap score");
    await openLegend(page.locator("#county-map"));
    const css = (sel: string, prop: string) =>
      page.locator(sel).first().evaluate((el, p) => getComputedStyle(el).getPropertyValue(p), prop);
    const toHex = (rgbText: string) =>
      "#" + (rgbText.match(/\d+/g) ?? []).slice(0, 3).map((n) => Number(n).toString(16).padStart(2, "0")).join("");
    const noData = "#county-map [data-legend-swatch=\"no-data\"]";
    expect(toHex(await css(noData, "background-color"))).toBe(NODATA_FILL);
    expect(toHex(await css(noData, "border-top-color"))).toBe(NODATA_STROKE);
    expect(toHex(await css("#county-map [data-legend-swatch=\"no-value\"]", "background-color"))).toBe(NO_VALUE);
    expect(toHex(await css("#county-map [data-legend-zero] span", "background-color"))).toBe(DEFAULT_RAMP[0]);
    await expect(page.locator("#county-map [data-legend-outside]")).toContainText("Not in analysis (outside top 95% of production)");
    await expect(page.locator("#county-map [data-legend-swatch=\"no-value\"]").locator("xpath=..")).toContainText("No published value");
    // The CSS tokens carry the same values as the map paint constants.
    const tokens = await page.evaluate(() => {
      const s = getComputedStyle(document.documentElement);
      return [s.getPropertyValue("--map-nodata-fill").trim(), s.getPropertyValue("--map-nodata-stroke").trim()];
    });
    expect(tokens).toEqual([NODATA_FILL, NODATA_STROKE]);
  });
  test("a county outside the analysis is drawn white on the canvas", async ({ page }) => {
    await open(page, "map");
    await mapReady(page);
    await page.locator("#county-map [data-map-canvas]").first().scrollIntoViewIfNeeded();
    const box = (await page.locator("#county-map [data-map-canvas]").first().boundingBox())!;
    const tip = page.locator("[data-map-tooltip]");
    const pixelAt = async (x: number, y: number) => {
      const png = await page.screenshot({ clip: { x, y, width: 1, height: 1 } });
      return page.evaluate(async (b64) => {
        const img = await createImageBitmap(await (await fetch(`data:image/png;base64,${b64}`)).blob());
        const c = new OffscreenCanvas(1, 1);
        const g = c.getContext("2d")!;
        g.drawImage(img, 0, 0);
        const d = g.getImageData(0, 0, 1, 1).data;
        return "#" + [d[0], d[1], d[2]].map((n) => n.toString(16).padStart(2, "0")).join("");
      }, png.toString("base64"));
    };
    // Counties can be a few pixels wide on a phone, so try several pointer positions that report a no-data county
    // and read the canvas pixel under each. At least one must be the no-data fill (fills are opaque).
    const seen: string[] = [];
    let white = false;
    for (const fy of [0.45, 0.3, 0.6, 0.2, 0.7, 0.5, 0.35, 0.8]) {
      for (const fx of [0.12, 0.2, 0.28, 0.36, 0.44, 0.52, 0.6, 0.68, 0.76, 0.84]) {
        const x = box.x + box.width * fx;
        const y = box.y + box.height * fy;
        await page.mouse.move(x, y);
        await page.waitForTimeout(250);
        if ((await tip.count()) === 0 || !/Not in analysis/.test(await tip.first().innerText())) continue;
        const px = await pixelAt(Math.round(x), Math.round(y));
        seen.push(px);
        if (px === NODATA_FILL) white = true;
        if (white) break;
      }
      if (white) break;
    }
    expect(seen.length, "a no-data county was found under the pointer").toBeGreaterThan(0);
    expect(white, `pixels sampled under no-data counties: ${seen.join(" ")}`).toBe(true);
  });
  test("the tooltip of a zero-score county says it is covered", async ({ page }) => {
    await open(page, "map");
    await mapReady(page);
    await pick(page, "Metric", "Gap score");
    const text = await hoverUntil(page, /Score 0:/);
    expect(text, "a zero-score county tooltip appeared").not.toBeNull();
    expect(text).toMatch(/trial site in the matched climate already covers this county/);
  });
});

// ---------------------------------------------------------------- Req 26.5: the 375 px layout
test.describe("map at phone width", () => {
  test.beforeEach(async ({ page }) => {
    test.skip((page.viewportSize()?.width ?? 1280) > 640, "phone layout only");
    await open(page, "map");
    await mapReady(page);
  });
  const overflow = (page: Page) =>
    page.evaluate(() => ({ doc: document.documentElement.scrollWidth, win: window.innerWidth }));

  test("the map frame is at least max(420px, 60svh) tall", async ({ page }) => {
    const vp = page.viewportSize()!;
    // The frame is the bordered box around the canvas container.
    const b = (await page.locator("#county-map [data-map-canvas]").first().locator("xpath=..").boundingBox())!;
    expect(b.height, "map frame height").toBeGreaterThanOrEqual(Math.max(420, vp.height * 0.6) - 1);
  });

  test("the legend is a disclosure, collapsed by default, with a 44 px target, operable by keyboard", async ({ page }) => {
    const fig = page.locator("#county-map figure");
    const toggle = fig.getByRole("button", { name: "Legend details" });
    await expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect((await toggle.boundingBox())!.height, "toggle height").toBeGreaterThanOrEqual(44);
    const body = fig.locator("[data-legend-body]");
    await expect(body).toBeHidden();
    // The title and the scale range stay visible while collapsed.
    await expect(fig.locator("[data-legend-min]").first()).toBeVisible();
    await expect(fig.locator("[data-legend-max]").first()).toBeVisible();
    await toggle.focus();
    await page.keyboard.press("Enter");
    await expect(toggle).toHaveAttribute("aria-expanded", "true");
    await expect(body).toBeVisible();
    await expect(fig.locator("[data-legend-outside]")).toBeVisible();
    await page.keyboard.press("Space");
    await expect(toggle).toHaveAttribute("aria-expanded", "false");
    await expect(body).toBeHidden();
    const o = await overflow(page);
    expect(o.doc, "no horizontal overflow, legend closed").toBeLessThanOrEqual(o.win);
    await page.keyboard.press("Enter");
    const o2 = await overflow(page);
    expect(o2.doc, "no horizontal overflow, legend open").toBeLessThanOrEqual(o2.win);
  });

  test("the zero swatch stays visible while the legend is collapsed", async ({ page }) => {
    await pick(page, "Metric", "Gap score");
    await expect(page.locator("#county-map [data-legend-toggle]")).toHaveAttribute("aria-expanded", "false");
    await expect(page.locator("#county-map [data-legend-zero]")).toBeVisible();
  });

  test("attribution and zoom controls stay visible and inside the frame", async ({ page }) => {
    const frame = (await page.locator("#county-map [data-map-canvas]").first().boundingBox())!;
    const vp = page.viewportSize()!;
    await page.locator("#county-map [data-map-canvas]").first().scrollIntoViewIfNeeded();
    for (const sel of [".maplibregl-ctrl-attrib", ".maplibregl-ctrl-zoom-in", ".maplibregl-ctrl-zoom-out"]) {
      const el = page.locator(`#county-map ${sel}`).first();
      await expect(el, sel).toBeVisible();
      const b = (await el.boundingBox())!;
      expect(b.x, `${sel} inside the frame, left`).toBeGreaterThanOrEqual(frame.x - 1);
      expect(b.x + b.width, `${sel} inside the viewport, right`).toBeLessThanOrEqual(vp.width + 1);
    }
    await expect(page.locator("#county-map [data-basemap-attribution]")).toBeVisible();
    await expect(page.locator("#county-map [data-basemap-attribution]")).toContainText("© OpenStreetMap contributors © CARTO");
    // The zoom button still works.
    const fig = figure(page);
    const before = Number(await fig.getAttribute("data-map-zoom"));
    await page.locator("#county-map .maplibregl-ctrl-zoom-in").click();
    await expect.poll(async () => Number(await fig.getAttribute("data-map-zoom")), { timeout: 8000 }).toBeGreaterThan(before + 0.5);
  });

  test("the profile bottom sheet clears the legend button and closes on Escape", async ({ page }) => {
    await page.getByRole("combobox", { name: "Search for a county" }).fill("Story, IA");
    await page.keyboard.press("Enter");
    const profile = page.locator("[data-county-profile]");
    await expect(profile.locator("h3")).toContainText("Story");
    expect(await profile.evaluate((e) => getComputedStyle(e).position)).toBe("fixed");
    const toggle = page.locator("#county-map [data-legend-toggle]");
    // Scroll to the end of the page: the space reserved for the sheet keeps the button above it.
    await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
    await page.waitForTimeout(300);
    const t = (await toggle.boundingBox())!;
    const s = (await profile.boundingBox())!;
    expect(t.y + t.height, "legend button ends above the sheet").toBeLessThanOrEqual(s.y + 1);
    const o = await overflow(page);
    expect(o.doc, "no horizontal overflow with the sheet open").toBeLessThanOrEqual(o.win);
    await page.locator("#county-map canvas.maplibregl-canvas").first().focus();
    await page.keyboard.press("Escape");
    await expect(profile.locator("h3")).toHaveCount(0);
  });
});
