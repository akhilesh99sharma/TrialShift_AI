import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";
import { AGREEMENT_CLASSES, AGREEMENT_LABEL, CLIMATE_MODELS, type AgreementClass } from "../src/data/agreement";
import { SCENARIO_LABEL, expect, getCsv, getJson, open, pick, test, wide } from "./helpers";

// Task 2.4 (Req 2.2, 2.8, 2.9, 2.10, 2.12, 6.1, 6.2, 6.3): the exploratory model-agreement view of the Climate map.
// Expected class counts are counted here, independently of src/data/agreement.ts, from the served exports. No result number is typed.
const WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"];
const COVERAGE = "climate_gap/coverage_projected.csv";
const COVERAGE_URL = /coverage_projected\.csv/;
const PATHWAYS = [
  { id: "ssp245", label: SCENARIO_LABEL.ssp245, slug: "climate_gap/county_gap_ssp245.geojson" },
  { id: "ssp585", label: SCENARIO_LABEL.ssp585, slug: "climate_gap/county_gap_ssp585.geojson" },
] as const;
const VIEW_AGREEMENT = "Model agreement (exploratory)";

interface Gap {
  features: { properties: { region_id: string; region_name: string; state: string } }[];
}

/** Independent per-county classes: side of the threshold for each of the two named models, read from the CSV text. */
async function expectedClasses(page: Page, pathway: string, slug: string): Promise<Map<string, AgreementClass>> {
  const ids = (await getJson<Gap>(page, slug)).features.map((f) => f.properties.region_id);
  const sides = new Map<string, boolean[]>();
  for (const r of (await getCsv(page, COVERAGE)).rows) {
    if (r.pathway !== pathway || !(CLIMATE_MODELS as readonly string[]).includes(r.model)) continue;
    const list = sides.get(r.region_id) ?? [];
    list.push(Number(r.coverage_distance) > Number(r.threshold));
    sides.set(r.region_id, list);
  }
  const out = new Map<string, AgreementClass>();
  for (const id of ids) {
    const s = sides.get(id) ?? [];
    out.set(id, s.length < 2 ? "no_data" : s.every(Boolean) ? "both_above" : s.some(Boolean) ? "disagree" : "both_below");
  }
  return out;
}
function tally(m: Map<string, AgreementClass>): Record<AgreementClass, number> {
  const t: Record<AgreementClass, number> = { both_above: 0, both_below: 0, disagree: 0, no_data: 0 };
  for (const c of m.values()) t[c] += 1;
  return t;
}

const mapRoot = (page: Page) => page.locator("#county-map");
async function mapReady(page: Page): Promise<void> {
  await expect(page.locator("canvas.maplibregl-canvas").first()).toBeVisible();
  await expect(page.locator("#county-map figure[data-bg-county-count]")).toHaveAttribute("data-map-zoom", /\d/);
  await page.waitForTimeout(400);
}
/** At 640 px and below the legend details start collapsed behind a button. */
async function openLegend(page: Page): Promise<void> {
  const toggle = mapRoot(page).locator("[data-legend-toggle]").first();
  if ((await toggle.isVisible()) && (await toggle.getAttribute("aria-expanded")) === "false") await toggle.click();
}
/** Opens the map, chooses a projected scenario and the agreement view, and waits for the legend. */
async function agreementView(page: Page, pathwayIndex = 0): Promise<void> {
  await open(page, "map");
  await mapReady(page);
  await pick(page, "Scenario", PATHWAYS[pathwayIndex].label);
  await pick(page, "Map view", VIEW_AGREEMENT);
  await expect(mapRoot(page).locator("[data-legend-categories]")).toBeAttached();
  await openLegend(page);
}
/** Selects a county that has both models in the export, through the county search, and waits for its agreement detail. */
async function selectCountyWithBothModels(page: Page): Promise<string> {
  const county = (await getCsv(page, COVERAGE)).rows.find((r) => r.pathway === PATHWAYS[0].id && (CLIMATE_MODELS as readonly string[]).includes(r.model))!.region_id;
  await page.getByRole("combobox", { name: "Search for a county" }).fill(county);
  await page.keyboard.press("Enter");
  await expect(page.locator("[data-county-profile] [data-agreement-detail]")).toBeVisible();
  return county;
}
/** On a phone the county profile is a bottom sheet over the page, so the table is opened first. */
const openTable = (page: Page) => mapRoot(page).locator("details[data-map-table] summary").click();
const overflow = (page: Page) => page.evaluate(() => ({ doc: document.documentElement.scrollWidth, win: window.innerWidth }));

test.describe("model agreement legend", () => {
  for (const p of PATHWAYS) {
    test(`${p.label}: four classes, each with a definition, a pattern name and the count taken from the exports`, async ({ page }) => {
      const want = tally(await expectedClasses(page, p.id, p.slug));
      await agreementView(page, PATHWAYS.indexOf(p));
      const legend = mapRoot(page).locator("[data-legend-categories]");
      await expect(legend.locator("[data-legend-class]")).toHaveCount(4);
      for (const id of AGREEMENT_CLASSES) {
        const item = legend.locator(`[data-legend-class="${id}"]`);
        await expect(item, id).toBeVisible();
        await expect(item).toContainText(AGREEMENT_LABEL[id]);
        const n = want[id];
        await expect(item, `${id} count`).toContainText(`(${n.toLocaleString("en-US")} ${n === 1 ? "county" : "counties"};`);
        // A definition sentence follows the name, so no class is explained by colour alone.
        expect(((await item.innerText()).split("\n").pop() ?? "").trim().length, `${id} definition`).toBeGreaterThan(20);
      }
      expect(Object.values(want).reduce((a, b) => a + b, 0), "classes cover every analysis county").toBe(
        (await getJson<Gap>(page, p.slug)).features.length,
      );
    });
  }

  test("'exploratory' appears in the control, the legend note and the accessible name of the map", async ({ page }) => {
    await agreementView(page);
    await expect(page.getByRole("group", { name: "Map view" }).getByRole("radio", { name: VIEW_AGREEMENT })).toBeChecked();
    const note = mapRoot(page).locator("[data-legend-category-note]");
    await expect(note).toContainText(/exploratory/i);
    await expect(note).toContainText(CLIMATE_MODELS[0]);
    await expect(note).toContainText(CLIMATE_MODELS[1]);
    await expect(note).toContainText(/not a probability/);
    await expect(mapRoot(page).locator('[aria-label*="County model agreement (exploratory)"]').first()).toBeAttached();
  });
});

test.describe("map view control", () => {
  test("keyboard: Tab reaches the Map view group, Arrow keys switch to the agreement view and back", async ({ page }) => {
    await open(page, "map");
    await mapReady(page);
    await pick(page, "Scenario", PATHWAYS[0].label);
    const group = page.getByRole("group", { name: "Map view" });
    const metric = group.getByRole("radio", { name: "Metric values" });
    const agreement = group.getByRole("radio", { name: VIEW_AGREEMENT });
    await expect(metric).toBeChecked();
    // Tab from the top of the page until focus lands inside the group.
    await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());
    let reached = false;
    for (let i = 0; i < 120 && !reached; i++) {
      await page.keyboard.press("Tab");
      reached = await page.evaluate(() => (document.activeElement as HTMLInputElement | null)?.name === "where-view");
    }
    expect(reached, "Tab reaches the Map view radio group").toBe(true);
    await expect(metric).toBeFocused();
    await page.keyboard.press("ArrowRight");
    await expect(agreement).toBeChecked();
    await expect(agreement).toBeFocused();
    await expect(mapRoot(page).locator("[data-legend-categories]")).toBeAttached();
    await page.keyboard.press("ArrowLeft");
    await expect(metric).toBeChecked();
    await expect(mapRoot(page).locator("[data-legend-categories]")).toHaveCount(0);
  });

  test("on the Historical scenario the option is disabled and a hint says why", async ({ page }) => {
    await open(page, "map");
    await mapReady(page);
    await pick(page, "Scenario", SCENARIO_LABEL.observed);
    const radio = page.getByRole("group", { name: "Map view" }).getByRole("radio", { name: VIEW_AGREEMENT });
    await expect(radio).toBeDisabled();
    const hint = page.getByText("Model agreement needs a projected scenario (SSP2-4.5 or SSP5-8.5).");
    await expect(hint).toBeVisible();
    await expect(radio).toHaveAttribute("aria-describedby", (await hint.getAttribute("id"))!);
    // A projected scenario enables it and hides the hint.
    await pick(page, "Scenario", PATHWAYS[0].label);
    await expect(radio).toBeEnabled();
    await expect(hint).toBeHidden();
  });

  test("the per-model CSV is not requested before the agreement view is chosen", async ({ page }) => {
    const hits: string[] = [];
    page.on("request", (r) => {
      if (COVERAGE_URL.test(r.url())) hits.push(r.url());
    });
    await open(page, "map");
    await mapReady(page);
    await pick(page, "Scenario", PATHWAYS[0].label);
    await pick(page, "Metric", "Gap score");
    await page.waitForTimeout(500);
    expect(hits, "no request for the per-model CSV before the view is chosen").toEqual([]);
    await pick(page, "Map view", VIEW_AGREEMENT);
    await expect.poll(() => hits.length, { timeout: 10_000 }).toBeGreaterThan(0);
  });
});

test.describe("table and county detail", () => {
  test("the map table has a Class column with the class of each county", async ({ page }) => {
    await agreementView(page);
    await openTable(page);
    const details = mapRoot(page).locator("details[data-map-table]");
    if ((page.viewportSize()?.width ?? 1280) >= 768) {
      const table = details.locator("table").first();
      await expect(table.getByRole("columnheader", { name: "Class" })).toBeVisible();
      await expect(table.getByRole("columnheader", { name: /Gap score|Coverage distance/ })).toHaveCount(0);
      const first = (await table.locator("tbody tr").first().innerText()).trim();
      expect(AGREEMENT_CLASSES.some((c) => first.includes(AGREEMENT_LABEL[c])), `first row names a class: ${first}`).toBe(true);
    } else {
      // Below 768 px the table is a list of cards, each with "Class" as the label of its value.
      const card = details.locator("li").first();
      await expect(card.getByText("Class", { exact: true })).toBeVisible();
      const text = (await card.innerText()).trim();
      expect(AGREEMENT_CLASSES.some((c) => text.includes(AGREEMENT_LABEL[c])), `first card names a class: ${text}`).toBe(true);
    }
  });

  test("a county detail names both climate models with the side of the threshold each falls on", async ({ page }) => {
    await agreementView(page);
    const county = await selectCountyWithBothModels(page);
    const mine = (await getCsv(page, COVERAGE)).rows.filter((r) => r.region_id === county && r.pathway === PATHWAYS[0].id && (CLIMATE_MODELS as readonly string[]).includes(r.model));
    expect(new Set(mine.map((r) => r.model)).size, "the chosen county has both models in the export").toBe(2);
    const detail = page.locator("[data-county-profile] [data-agreement-detail]");
    await expect(detail).toContainText("exploratory");
    for (const m of CLIMATE_MODELS) await expect(detail.getByRole("rowheader", { name: m })).toBeVisible();
    for (const r of mine) {
      const row = detail.getByRole("row").filter({ has: page.getByRole("rowheader", { name: r.model }) });
      await expect(row).toContainText(Number(r.above_threshold) === 1 ? "Above threshold" : "At or below threshold");
    }
  });
});

test.describe("layout, 200 percent text, contrast and axe", () => {
  test("axe A and AA report no violation in the agreement view with a county detail open", async ({ page }) => {
    await agreementView(page);
    await openTable(page);
    await selectCountyWithBothModels(page);
    await page.waitForTimeout(300);
    const res = await new AxeBuilder({ page }).withTags(WCAG).analyze();
    expect(res.violations.map((v) => `${v.id}: ${v.nodes[0]?.target.join(" ")}`)).toEqual([]);
  });

  test("text in the legend and the county detail reaches AA contrast", async ({ page }) => {
    await agreementView(page);
    await selectCountyWithBothModels(page);
    const found = await page.evaluate(() => {
      const L = (c: number) => ((c /= 255) <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
      const Y = (c: number[]) => 0.2126 * L(c[0]) + 0.7152 * L(c[1]) + 0.0722 * L(c[2]);
      const parse = (s: string) => (s.match(/[\d.]+/g) ?? []).map(Number);
      const bgOf = (e: Element | null): number[] => {
        for (; e; e = e.parentElement) {
          const c = parse(getComputedStyle(e).backgroundColor);
          if (c.length >= 3 && (c.length === 3 || c[3] > 0.99)) return c;
        }
        return [255, 255, 255];
      };
      const out: string[] = [];
      document.querySelectorAll("[data-legend-categories] *, [data-agreement-detail] *, [data-legend-categories], [data-agreement-detail]").forEach((e) => {
        if (![...e.childNodes].some((n) => n.nodeType === 3 && (n.textContent ?? "").trim())) return;
        const s = getComputedStyle(e);
        const fg = parse(s.color);
        const a = fg.length > 3 ? fg[3] : 1;
        const bg = bgOf(e);
        const mix = [0, 1, 2].map((k) => fg[k] * a + bg[k] * (1 - a));
        const y1 = Y(mix), y2 = Y(bg);
        const r = (Math.max(y1, y2) + 0.05) / (Math.min(y1, y2) + 0.05);
        const px = parseFloat(s.fontSize), w = Number(s.fontWeight);
        const need = px >= 24 || (px >= 18.66 && w >= 700) ? 3 : 4.5;
        if (r < need) out.push(`${e.tagName.toLowerCase()} "${(e.textContent ?? "").trim().slice(0, 24)}" ${r.toFixed(2)} < ${need}`);
      });
      return out;
    });
    expect(found).toEqual([]);
  });

  test("at a 200% root font size nothing is clipped, overlaps or scrolls sideways", async ({ page }) => {
    await agreementView(page);
    const w = page.viewportSize()!.width;
    // As in text200.spec: from 768 px up a browser at 200% has a half-width layout; below that the root size is set.
    if (w >= 768) await page.setViewportSize({ width: Math.round(w / 2), height: page.viewportSize()!.height });
    else await page.addStyleTag({ content: "html{font-size:200% !important}" });
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForTimeout(500);
    await openLegend(page);
    const m = await page.evaluate(() => {
      const cw = document.documentElement.clientWidth;
      const wide = [...document.querySelectorAll("body *")]
        .filter((e) => e.getBoundingClientRect().right > cw + 1 && !e.parentElement?.closest(".overflow-x-auto, .maplibregl-map"))
        .map((e) => `${e.tagName.toLowerCase()}#${e.id}.${String(e.className).slice(0, 40)} ${Math.round(e.getBoundingClientRect().right)}`);
      return { sw: document.documentElement.scrollWidth, cw, wide: wide.slice(0, 6) };
    });
    expect(m.sw, `document scrollWidth, wide elements: ${m.wide.join(" | ")}`).toBeLessThanOrEqual(m.cw + 1);
    const clipped = await page.evaluate(() => {
      const out: string[] = [];
      document.querySelectorAll("[data-legend-categories] *, [data-agreement-detail] *, [data-tour=view] *").forEach((e) => {
        const el = e as HTMLElement;
        const s = getComputedStyle(el);
        if (el.offsetParent === null || !(el.textContent ?? "").trim() || s.display === "inline") return;
        const clips = ["hidden", "clip"].includes(s.overflowX);
        if (clips && el.scrollWidth > el.clientWidth + 1) out.push(`${el.tagName.toLowerCase()} "${(el.textContent ?? "").trim().slice(0, 20)}" ${el.scrollWidth}>${el.clientWidth}`);
      });
      return out;
    });
    expect(clipped, "clipped text in the agreement UI").toEqual([]);
    const overlaps = await page.evaluate(() => {
      const els = [...document.querySelectorAll("[data-tour=view] label, [data-legend-categories] li, [data-legend-toggle], main h1, main h2")]
        .map((e) => e as HTMLElement)
        .filter((e) => e.offsetParent !== null && (e.textContent ?? "").trim());
      const out: string[] = [];
      const boxes = els.map((e) => e.getBoundingClientRect());
      for (let i = 0; i < els.length; i++)
        for (let j = i + 1; j < els.length; j++) {
          if (els[i].contains(els[j]) || els[j].contains(els[i])) continue;
          const a = boxes[i], b = boxes[j];
          const ow = Math.min(a.right, b.right) - Math.max(a.left, b.left), oh = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
          if (ow > 2 && oh > 2) out.push(`${(els[i].textContent ?? "").trim().slice(0, 18)} x ${(els[j].textContent ?? "").trim().slice(0, 18)}`);
        }
      return out.slice(0, 8);
    });
    expect(overlaps, "overlapping elements in the agreement UI").toEqual([]);
  });

  for (const width of [390, 1440]) {
    test(`no page-level horizontal overflow at ${width} px in the agreement view`, async ({ page }) => {
      await wide(page, width, width === 390 ? 850 : 900);
      await agreementView(page);
      let o = await overflow(page);
      expect(o.doc, "legend open").toBeLessThanOrEqual(o.win);
      await openTable(page);
      await selectCountyWithBothModels(page);
      o = await overflow(page);
      expect(o.doc, "table and county detail open").toBeLessThanOrEqual(o.win);
    });
  }
});
