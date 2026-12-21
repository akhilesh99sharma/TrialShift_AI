import { expect, open, openView, PLANNER_TAB_IDS, test, wide } from "./helpers";
import type { Locator, Page } from "@playwright/test";

// Req 27.4 to 27.8 (M5f, task 24.2): the phone map fits its frame, the county profile is balanced with the map and wide tables
// become stacked cards on a phone. Phase 2 (task 15.6, D-039): the page-height limits are replaced by Requirement 20 (the landing
// is at most about two phone screens) and by a check that each number has one primary presentation on the tools.
const MAX_LANDING_PHONE_HEIGHT = 1800;
const MAX_BAND = 0.05;

const isPhone = (page: Page) => (page.viewportSize()?.width ?? 1280) <= 640;

async function mapSettled(page: Page, scope: Locator): Promise<void> {
  await scope.locator("canvas.maplibregl-canvas").first().scrollIntoViewIfNeeded();
  await expect(scope.locator("canvas.maplibregl-canvas").first()).toBeVisible();
  await expect(scope).toHaveAttribute("data-map-zoom", /\d/);
  await page.waitForLoadState("networkidle");
  await page.waitForTimeout(1500);
}

/** Share of the frame height, top and bottom, in which the canvas shows nothing but the empty background. */
async function emptyBands(page: Page, canvas: Locator): Promise<{ top: number; bottom: number; height: number }> {
  await page.addStyleTag({ content: ".maplibregl-control-container,[data-map-tooltip]{visibility:hidden!important}" });
  const bgCss = await canvas.locator("xpath=..").evaluate((e) => getComputedStyle(e).backgroundColor);
  const shot = await canvas.screenshot();
  if (process.env.LAYOUT_DEBUG) (await import("node:fs")).writeFileSync(`scratch-shots/band-${Date.now()}.png`, shot);
  const png = shot.toString("base64");
  return page.evaluate(async ([b64, bgCss]) => {
    const bin = atob(b64);
    const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0));
    const bmp = await createImageBitmap(new Blob([bytes], { type: "image/png" }));
    const c = document.createElement("canvas");
    c.width = bmp.width;
    c.height = bmp.height;
    const ctx = c.getContext("2d")!;
    ctx.drawImage(bmp, 0, 0);
    const d = ctx.getImageData(0, 0, c.width, c.height).data;
    const m = /rgba?\((\d+),\s*(\d+),\s*(\d+)/.exec(bgCss);
    // The bottom-right of the frame is open water (Gulf of Mexico) at every phone size, so it holds the background.
    const k = ((c.height - 12) * c.width + (c.width - 12)) * 4;
    const bg = [d[k], d[k + 1], d[k + 2]];
    void m;
    const rowHasInk = (y: number) => {
      // The outer 10 px are skipped: the frame has rounded corners that show the page behind it.
      for (let x = 10; x < c.width - 10; x++) {
        const i = (y * c.width + x) * 4;
        if (Math.abs(d[i] - bg[0]) + Math.abs(d[i + 1] - bg[1]) + Math.abs(d[i + 2] - bg[2]) > 12) return true;
      }
      return false;
    };
    let first = 0;
    while (first < c.height && !rowHasInk(first)) first++;
    let last = c.height - 1;
    while (last > first && !rowHasInk(last)) last--;
    return { top: first / c.height, bottom: (c.height - 1 - last) / c.height, height: c.height };
  }, [png, bgCss] as const);
}

test.describe("phone map fit (Req 27.4)", () => {
  test.beforeEach(({ page }) => {
    test.skip(!isPhone(page), "phone layout only");
  });

  test("the Climate Gap Map frame is at least 420 px and the outline leaves at most 5 percent empty above and below", async ({ page }) => {
    await open(page, "map");
    const fig = page.locator("#county-map figure");
    await mapSettled(page, fig);
    const canvas = fig.locator("[data-map-canvas]").first();
    const b = await emptyBands(page, canvas);
    console.log(`map page at 375: frame ${b.height}px, empty band top ${(b.top * 100).toFixed(1)}%, bottom ${(b.bottom * 100).toFixed(1)}%`);
    expect(b.height, "frame height").toBeGreaterThanOrEqual(420);
    expect(b.top, "empty band above").toBeLessThanOrEqual(MAX_BAND);
    expect(b.bottom, "empty band below").toBeLessThanOrEqual(MAX_BAND);
  });

  test("the Planner map fills its frame the same way", async ({ page }) => {
    // The landing has no preview map (Requirement 14), so only the Planner map is compared with the Climate map.
    for (const [route, view] of [["planner", "ranked"]] as const) {
      await openView(page, route, view);
      const fig = page.locator("figure[data-bg-county-count]").first();
      await mapSettled(page, fig);
      const b = await emptyBands(page, fig.locator("[data-map-canvas]").first());
      console.log(`${route}/${view ?? "-"} at 375: frame ${b.height}px, empty band top ${(b.top * 100).toFixed(1)}%, bottom ${(b.bottom * 100).toFixed(1)}%`);
      expect(b.height, `${route} ${view}: frame height`).toBeGreaterThanOrEqual(419);
      expect(b.top, `${route} ${view}: band above`).toBeLessThanOrEqual(MAX_BAND);
      expect(b.bottom, `${route} ${view}: band below`).toBeLessThanOrEqual(MAX_BAND);
    }
  });

  test("Reset view returns to the same fitted camera and a state zoom still works", async ({ page }) => {
    await open(page, "map");
    const fig = page.locator("#county-map figure");
    await mapSettled(page, fig);
    const zoom = async () => Number(await fig.getAttribute("data-map-zoom"));
    const start = await zoom();
    await page.getByRole("combobox", { name: "Zoom to a state" }).selectOption({ label: "Iowa" });
    await expect.poll(zoom, { timeout: 8000 }).toBeGreaterThan(start + 0.8);
    await page.getByRole("button", { name: "Reset view" }).click();
    await expect.poll(zoom, { timeout: 8000 }).toBeLessThan(start + 0.15);
    await expect.poll(zoom, { timeout: 8000 }).toBeGreaterThan(start - 0.15);
    const b = await emptyBands(page, fig.locator("[data-map-canvas]").first());
    expect(b.top).toBeLessThanOrEqual(MAX_BAND);
    expect(b.bottom).toBeLessThanOrEqual(MAX_BAND);
  });

  test("the fit follows a resize until the visitor moves the map", async ({ page }) => {
    await open(page, "map");
    const fig = page.locator("#county-map figure");
    await mapSettled(page, fig);
    await page.setViewportSize({ width: 360, height: 760 });
    await page.waitForTimeout(800);
    const b = await emptyBands(page, fig.locator("[data-map-canvas]").first());
    expect(b.top, "band above after resize").toBeLessThanOrEqual(MAX_BAND);
    expect(b.bottom, "band below after resize").toBeLessThanOrEqual(MAX_BAND);
  });
});

test.describe("county profile beside the map (Req 27.5)", () => {
  test("at 1440 px the open profile is no taller than the map frame and leaves no gap under the map", async ({ page }, info) => {
    test.skip(info.project.name !== "desktop-1280", "measured once, at 1440 px");
    await wide(page, 1440, 900);
    await open(page, "map");
    const fig = page.locator("#county-map figure");
    await mapSettled(page, fig);
    const frame = fig.locator("[data-map-canvas]").first().locator("xpath=..");
    await page.getByRole("combobox", { name: "Search for a county" }).fill("Story, IA");
    await page.keyboard.press("Enter");
    const profile = page.locator("[data-county-profile]");
    await expect(profile.locator("h3")).toContainText("Story");
    await page.waitForTimeout(800);
    const f = (await frame.boundingBox())!;
    const p = (await profile.boundingBox())!;
    const aside = (await page.locator("[data-map-aside]").boundingBox())!;
    console.log(`1440 profile open: frame ${Math.round(f.height)}px, profile ${Math.round(p.height)}px, aside ${Math.round(aside.height)}px`);
    expect(p.height, "profile height against the map frame").toBeLessThanOrEqual(f.height + 0.5);
    expect(Math.abs(p.y + p.height - (f.y + f.height)), "profile bottom meets the map bottom").toBeLessThanOrEqual(2);
    expect(aside.height, "the side column is as tall as the map frame").toBeLessThanOrEqual(f.height + 0.5);
    // A scrollable region the keyboard can reach, and every value still present.
    await expect(profile).toHaveAttribute("tabindex", "0");
    const m = await profile.evaluate((e) => ({ sh: e.scrollHeight, ch: e.clientHeight, oy: getComputedStyle(e).overflowY }));
    expect(["auto", "scroll"]).toContain(m.oy);
    await expect(profile.locator(".evidence-badge")).toHaveCount(1);
    await profile.focus();
    const outline = await profile.evaluate((e) => getComputedStyle(e).outlineStyle);
    expect(outline).not.toBe("none");
  });

  test("with no profile open the side column still ends at the bottom of the map", async ({ page }, info) => {
    test.skip(info.project.name !== "desktop-1280", "measured once, at 1440 px");
    await wide(page, 1440, 900);
    await open(page, "map");
    await mapSettled(page, page.locator("#county-map figure"));
    const frame = (await page.locator("#county-map [data-map-canvas]").first().locator("xpath=..").boundingBox())!;
    const aside = (await page.locator("[data-map-aside]").boundingBox())!;
    expect(Math.abs(aside.y + aside.height - (frame.y + frame.height))).toBeLessThanOrEqual(2);
    const legend = page.locator("#county-map [data-legend-outside]");
    await expect(legend).toBeVisible();
    // The legend is not cut off by the column.
    const l = (await legend.boundingBox())!;
    expect(l.y + l.height).toBeLessThanOrEqual(aside.y + aside.height + 1);
  });
});

test.describe("page length and primary presentations (Requirements 20 and 22, replaces the skipped D-039 height tests)", () => {
  test("the landing is at most about two phone screens (1,800 px) tall at 390 px", async ({ browser, baseURL }, info) => {
    test.skip(info.project.name !== "desktop-1280", "the viewport is set here, so one project is enough");
    const context = await browser.newContext({ viewport: { width: 390, height: 844 } });
    const page = await context.newPage();
    await page.goto(`${baseURL}/#/overview`);
    await expect(page.locator("#page-title")).toBeVisible();
    await page.waitForLoadState("networkidle");
    await page.waitForTimeout(600); // the photograph settles
    const h = await page.evaluate(() => document.documentElement.scrollHeight);
    console.log(`landing at 390: ${h}px (limit ${MAX_LANDING_PHONE_HEIGHT})`);
    await context.close();
    expect(h, `the landing is ${h}px tall`).toBeLessThanOrEqual(MAX_LANDING_PHONE_HEIGHT);
  });
  test("the Climate map shows the map before the first scroll at 390 x 850 (Requirement 20.2)", async ({ browser, baseURL }, info) => {
    test.skip(info.project.name !== "desktop-1280", "the viewport is set here, so one project is enough");
    const context = await browser.newContext({ viewport: { width: 390, height: 850 } });
    const page = await context.newPage();
    await page.goto(`${baseURL}/#/map`);
    await expect(page.locator("#page-title")).toBeVisible();
    await expect(page.locator("#county-map [data-map-canvas]").first()).toBeVisible();
    const box = (await page.locator("#county-map [data-map-canvas]").first().boundingBox())!;
    await context.close();
    // The map frame starts inside the first screen with at least 200 px of it in view, without scrolling.
    expect(box.y, "map top").toBeLessThan(850 - 200);
  });
  test("Planner: one control set, no KPI grid, and each plan number has one primary presentation", async ({ page }) => {
    await open(page, "planner");
    // One shared pathway selector, one budget control, one cost note (Requirement 22.5), and none repeated inside the map.
    await expect(page.getByRole("group", { name: /Climate pathway/ })).toHaveCount(1);
    await expect(page.getByRole("slider", { name: /Budget/ })).toHaveCount(1);
    await expect(page.locator("#selection-map").getByRole("group", { name: /pathway|scenario/i })).toHaveCount(0);
    // The primary view has no KPI cards: KPI cards live only inside the optional sections, which are closed.
    await expect(page.locator("main article")).toHaveCount(0);
    // One comparison on one scale, one spend sentence, one reduction sentence.
    await expect(page.locator('[data-plan-view="cards"]')).toHaveCount(1);
    await expect(page.locator('[data-plan-view="cards"] li[data-compare]')).toHaveCount(4);
    await expect(page.locator("p", { hasText: "hypothetical budget units selects" })).toHaveCount(1);
    await expect(page.locator("p[data-plan-key]")).toHaveCount(1);
    // The greedy share is written once as a figure, in its comparison row.
    const greedy = (await page.locator('[data-compare="Greedy plan"]').innerText()).match(/\d+(\.\d+)?%/)![0];
    await expect(page.locator('[data-plan-view="cards"] li', { hasText: greedy }).filter({ hasText: "Greedy plan" })).toHaveCount(1);
    // Map, ranked list and download are views of one plan (Requirement 22.7).
    for (const v of ["map", "table", "download"]) await expect(page.locator(`[data-plan-view="${v}"]`).first()).toBeAttached();
  });
  test("Climate map: one scenario control, one active-share sentence, no KPI grid, one county profile", async ({ page }) => {
    await open(page, "map");
    await expect(page.getByRole("group", { name: "Scenario", exact: true })).toHaveCount(1);
    await expect(page.getByTestId("active-share")).toHaveCount(1);
    await expect(page.locator("main article")).toHaveCount(0);
    await expect(page.locator("#county-map [data-county-profile]")).toHaveCount(1);
    // The metric switch, top-ten table and scenario charts sit behind explicit actions (Requirement 22.4).
    await expect(page.getByRole("group", { name: "Metric" })).toHaveCount(0);
    await expect(page.locator("#top-counties")).toHaveCount(0);
    await expect(page.locator("#scenario-comparison")).toHaveCount(0);
    await expect(page.getByRole("button", { name: /^Top 10 counties by/ })).toHaveAttribute("aria-expanded", "false");
    await expect(page.getByRole("button", { name: /^Detailed scenario charts/ })).toHaveAttribute("aria-expanded", "false");
  });
  test("Benchmark: one MAE table for the main result, one scored-sample line, and the leaderboard is not repeated as a card grid", async ({ page }) => {
    await open(page, "prediction");
    await expect(page.getByRole("group", { name: "Task", exact: true })).toHaveCount(1);
    await expect(page.getByTestId("main-result")).toHaveCount(1);
    await expect(page.getByTestId("scored-sample")).toHaveCount(1);
    await expect(page.locator("main article")).toHaveCount(0);
    // Each of the three error values is written once, in the main-result table.
    const values = await page.getByTestId("main-result").locator("tbody tr td:nth-child(2)").allInnerTexts();
    expect(values.length).toBe(3);
    // Ranking, uncertainty, extra metrics and ablations sit under "Explore the analysis", closed by default (Requirement 22.10).
    await expect(page.getByRole("heading", { level: 2, name: "Explore the analysis" })).toBeVisible();
    for (const id of ["explore-leaderboard", "uncertainty", "ranking-band", "explore-failures", "explore-checks"]) {
      expect(await page.locator(`#${id}`).evaluate((d) => (d as HTMLDetailsElement).open), `${id} starts closed`).toBe(false);
    }
    // The stacked card list belongs to the tables inside the disclosures (a phone alternative to those tables), never to the main result.
    expect(await page.locator("[data-stacked-list]").evaluateAll((els) => els.filter((e) => !e.closest("#explore-leaderboard, #uncertainty, #ranking-band")).length)).toBe(0);
  });
});
/** Every element that scrolls sideways inside the page, apart from the tab list that is meant to. */
async function sidewaysScrollers(page: Page): Promise<string[]> {
  return page.evaluate(() =>
    Array.from(document.querySelectorAll<HTMLElement>("body *"))
      .filter((e) => {
        const s = getComputedStyle(e);
        if (s.display === "none" || e.getAttribute("role") === "tablist") return false;
        if (e.getClientRects().length === 0) return false;
        return e.scrollWidth > e.clientWidth + 1 && ["auto", "scroll"].includes(s.overflowX);
      })
      .map((e) => `${e.tagName.toLowerCase()}.${String(e.className).slice(0, 60)} ${e.scrollWidth}>${e.clientWidth}`),
  );
}

test.describe("tables as stacked cards on a phone (Req 27.7)", () => {
  test.beforeEach(({ page }) => {
    test.skip(!isPhone(page), "phone layout only");
  });

  test("the leaderboard is a list of cards with every column value and no sideways scroll", async ({ page }) => {
    await open(page, "prediction");
    // The leaderboard sits under "Explore the analysis", closed by default.
    await page.locator("#explore-leaderboard summary").first().click();
    const board = page.locator("#explore-leaderboard");
    const list = board.locator('[data-stacked-list][aria-label^="Leaderboard"]');
    const cards = list.locator("[data-stacked-card]");
    const n = await cards.count();
    expect(n, "one card per leaderboard row").toBeGreaterThan(0);
    await expect(board.locator("table:visible")).toHaveCount(0);
    // Same rows as the table (read from the hidden table in the DOM).
    const rows = await board.locator("table").last().locator("tbody tr").evaluateAll((trs) =>
      trs.map((tr) => Array.from(tr.querySelectorAll("th,td")).map((c) => (c.textContent ?? "").trim())),
    );
    expect(rows.length).toBe(n);
    const heads = await board.locator("table").last().locator("thead th").evaluateAll((ths) => ths.map((t) => (t.textContent ?? "").trim()));
    for (let i = 0; i < n; i++) {
      const text = (await cards.nth(i).innerText()).replace(/\s+/g, " ");
      for (const cell of rows[i]) expect(text.toLowerCase(), `card ${i} shows "${cell}"`).toContain(cell.toLowerCase());
      expect(await cards.nth(i).locator("dt").count(), `card ${i} labels`).toBe(heads.length - 2);
    }
    const first = list;
    await first.scrollIntoViewIfNeeded();
    const m = await first.evaluate((e) => ({ sw: e.scrollWidth, cw: e.clientWidth }));
    expect(m.sw).toBe(m.cw);
    const doc = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }));
    expect(doc.sw).toBe(doc.cw);
    // The list is a real list: one list item per row.
    expect(await first.evaluate((e) => e.tagName)).toBe("UL");
  });

  test("no wide table scrolls sideways on Variety Prediction, the map page or any Planner tab", async ({ page }) => {
    await open(page, "prediction");
    for (const d of await page.locator("main details").all()) {
      await d.evaluate((e) => ((e as HTMLDetailsElement).open = true));
    }
    expect(await sidewaysScrollers(page), "prediction").toEqual([]);
    await open(page, "map");
    expect(await sidewaysScrollers(page), "map").toEqual([]);
    for (const id of PLANNER_TAB_IDS) {
      await openView(page, "planner", id);
      for (const d of await page.locator("main details").all()) {
        await d.evaluate((e) => ((e as HTMLDetailsElement).open = true));
      }
      expect(await sidewaysScrollers(page), `planner ${id}`).toEqual([]);
      const doc = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(doc, `planner ${id} page overflow`).toBeLessThanOrEqual(0);
    }
  });
});

test("from 768 px the leaderboard keeps its accessible table", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop-1280", "desktop only");
  await open(page, "prediction");
  await page.locator("#explore-leaderboard summary").first().click();
  const table = page.locator("#explore-leaderboard table:visible").last();
  await expect(table).toBeVisible();
  await expect(table.locator("caption")).toContainText("Leaderboard");
  await expect(table.locator("thead th[scope=col]").first()).toHaveText("Rank");
  expect(await table.locator("tbody th[scope=row]").count()).toBeGreaterThan(0);
  await expect(page.locator("#explore-leaderboard [data-stacked-list]").first()).toBeHidden();
});
