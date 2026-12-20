import { expect, openWhatIf, ready, test, wide } from "./helpers";
import type { Page } from "@playwright/test";

// Trial Planner section tabs (task 22.1, Req 26.1 and 26.2). The repo has no web unit-test setup, so the
// SectionTabs behaviour is checked here in the browser.

const TABS = [
  { id: "ranked", name: "Ranked locations" },
  { id: "coverage", name: "Coverage gain" },
  { id: "costs", name: "Cost what-if" },
  { id: "past", name: "Past seasons" },
  { id: "table", name: "Table and download" },
] as const;

/**
 * Page-height limit for one tab at 1440 px (Req 27.8, which tightens Req 26.2): 3,500 px, with the opener, KPI strip and
 * HowWeKnow included. The check fails above it, with no tolerance. The limit is not to be raised: shorten the page or
 * move content to another tab instead.
 */
const MAX_TAB_HEIGHT = 3500;
async function openPlanner(page: Page, query = ""): Promise<void> {
  await page.goto(`/#/planner${query}`);
  await ready(page);
  await expect(page.getByRole("tablist", { name: "Trial Planner sections" })).toBeVisible();
}

const LAST = TABS[TABS.length - 1];
const tab = (page: Page, name: string) => page.getByRole("tab", { name, exact: true });

test("tab semantics: five tabs, roving tabindex, one panel labelled by its tab", async ({ page }) => {
  await openPlanner(page);
  const tabs = page.getByRole("tablist", { name: "Trial Planner sections" }).getByRole("tab");
  await expect(tabs).toHaveText(TABS.map((t) => t.name));
  await expect(tab(page, TABS[0].name)).toHaveAttribute("aria-selected", "true");
  await expect(tab(page, TABS[0].name)).toHaveAttribute("tabindex", "0");
  for (const t of TABS.slice(1)) {
    await expect(tab(page, t.name)).toHaveAttribute("aria-selected", "false");
    await expect(tab(page, t.name)).toHaveAttribute("tabindex", "-1");
  }
  // Only the active panel is rendered, and it is named by its tab and controlled by it.
  await expect(page.getByRole("tabpanel")).toHaveCount(1);
  await expect(page.getByRole("tabpanel", { name: TABS[0].name })).toBeVisible();
  const controls = await tab(page, TABS[0].name).getAttribute("aria-controls");
  expect(await page.getByRole("tabpanel").getAttribute("id")).toBe(controls);
});

test("keyboard: arrow keys move and wrap, Home and End jump, focus is visible and the hash follows", async ({ page }) => {
  await openPlanner(page);
  await tab(page, TABS[0].name).focus();
  await page.keyboard.press("ArrowRight");
  await expect(tab(page, TABS[1].name)).toBeFocused();
  await expect(tab(page, TABS[1].name)).toHaveAttribute("aria-selected", "true");
  await expect(page).toHaveURL(/#\/planner\?tab=coverage$/);
  await expect(page.getByRole("tabpanel", { name: TABS[1].name })).toBeVisible();

  await page.keyboard.press("End");
  await expect(tab(page, LAST.name)).toBeFocused();
  await expect(page).toHaveURL(/tab=table/);
  await page.keyboard.press("ArrowRight");
  await expect(tab(page, TABS[0].name)).toBeFocused();
  await page.keyboard.press("ArrowLeft");
  await expect(tab(page, LAST.name)).toBeFocused();
  await page.keyboard.press("Home");
  await expect(tab(page, TABS[0].name)).toBeFocused();
  await expect(tab(page, TABS[0].name)).toHaveAttribute("aria-selected", "true");

  // Visible focus: the focused tab has a non-zero outline.
  const outline = await tab(page, TABS[0].name).evaluate((el) => {
    const s = getComputedStyle(el);
    return { style: s.outlineStyle, width: parseFloat(s.outlineWidth) };
  });
  expect(outline.style).not.toBe("none");
  expect(outline.width).toBeGreaterThan(0);
  // Tab leaves the list: only the selected tab is in the tab order.
  await page.keyboard.press("Tab");
  await expect(page.getByRole("tab").and(page.locator(":focus"))).toHaveCount(0);
});

test("deep link: ?tab= opens that tab and renders only its panel", async ({ page }) => {
  await openPlanner(page, "?tab=costs");
  await expect(tab(page, "Cost what-if")).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("tabpanel", { name: "Cost what-if" })).toBeVisible();
  await expect(page.locator("#assumptions")).toBeVisible();
  await expect(page.locator("#selected")).toHaveCount(0);
  await expect(page.locator("#coverage")).toHaveCount(0);
  await expect(page.locator("#candidates")).toHaveCount(0);
  await expect(page.locator("#retrospective")).toHaveCount(0); // the past-seasons check has its own tab
});
test("deep link: ?tab=past opens the past-seasons check and only that panel", async ({ page }) => {
  await openPlanner(page, "?tab=past");
  await expect(tab(page, "Past seasons")).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("tabpanel", { name: "Past seasons" })).toBeVisible();
  await expect(page.locator("#retrospective")).toBeVisible();
  await expect(page.locator("#assumptions")).toHaveCount(0);
});

test("fallback: an unknown or empty tab value opens the first tab", async ({ page }) => {
  for (const q of ["?tab=nonsense", "?tab=", "?scenario=ssp245"]) {
    await openPlanner(page, q);
    await expect(tab(page, TABS[0].name), q).toHaveAttribute("aria-selected", "true");
    await expect(page.locator("#selected"), q).toBeVisible();
  }
});

test("the tab coexists with other hash-query parameters and a manual hash change is followed", async ({ page }) => {
  await openPlanner(page, "?scenario=ssp245&county=19001&tab=coverage");
  await expect(tab(page, "Coverage gain")).toHaveAttribute("aria-selected", "true");
  await tab(page, "Table and download").click();
  await expect(page).toHaveURL(/#\/planner\?scenario=ssp245&county=19001&tab=table$/);
  await page.evaluate(() => {
    window.location.hash = "#/planner?tab=costs";
  });
  await expect(tab(page, "Cost what-if")).toHaveAttribute("aria-selected", "true");
  await expect(page.locator("#assumptions")).toBeVisible();
});

test("selecting a tab does not add history entries and the planner controls keep their state", async ({ page }) => {
  await openPlanner(page);
  const before = await page.evaluate(() => history.length);
  await tab(page, "Coverage gain").click();
  await tab(page, "Cost what-if").click();
  expect(await page.evaluate(() => history.length)).toBe(before);
  await tab(page, "Ranked locations").click();
  await expect(page.locator("#selected")).toBeVisible();
});

test("every tab that shows costs or budgets keeps its hypothetical label inside the tab", async ({ page }) => {
  await openPlanner(page);
  for (const id of ["ranked", "coverage", "costs", "past"]) {
    await openPlanner(page, `?tab=${id}`);
    const panel = page.getByRole("tabpanel");
    await expect(panel.getByText(/hypothetical/i).first(), `tab ${id}`).toBeVisible();
  }
});

test("Planner keeps its tabs, controls and KPI strip above the panels and the limitations below", async ({ page }) => {
  await openPlanner(page, "?tab=table");
  const y = async (sel: string) => (await page.locator(sel).first().boundingBox())!.y;
  const tabsY = (await page.getByRole("tablist").boundingBox())!.y;
  expect(await y("#plan")).toBeLessThan(tabsY);
  const panelBox = (await page.getByRole("tabpanel").boundingBox())!;
  const limitsY = await y("#next-limits");
  expect(limitsY).toBeGreaterThan(panelBox.y + panelBox.height - 1);
});

test("sub-navigation sticks under the header while scrolling", async ({ page }) => {
  await openPlanner(page);
  await page.evaluate(() => {
    const top = document.querySelector('[role="tablist"]')!.getBoundingClientRect().top + window.scrollY;
    window.scrollTo({ top: top + 600, behavior: "instant" });
  });
  const gap = async () => {
    const header = (await page.locator("header").first().boundingBox())!;
    const list = (await page.getByRole("tablist").boundingBox())!;
    return Math.abs(list.y - (header.y + header.height));
  };
  await expect.poll(gap).toBeLessThanOrEqual(1);
});

test("1440 px: no tab is taller than the page-length target", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop-1280", "measured once, at 1440 px");
  await wide(page, 1440, 900);
  for (const t of TABS) {
    await openPlanner(page, `?tab=${t.id}`);
    await expect(page.getByRole("tabpanel", { name: t.name })).toBeVisible();
    await page.waitForTimeout(600); // charts and lazy images settle
    const height = await page.evaluate(() => document.documentElement.scrollHeight);
    console.log(`planner tab ${t.id}: ${height}px at 1440 (limit ${MAX_TAB_HEIGHT}, no tolerance)`);
    expect(height, `tab ${t.id} is ${height}px tall`).toBeLessThanOrEqual(MAX_TAB_HEIGHT);
  }
});

test("375 px: the tab list scrolls sideways with 44 px targets and the page does not overflow", async ({ page }, info) => {
  test.skip(info.project.name !== "mobile-375", "mobile layout");
  await openPlanner(page, "?tab=table");
  const list = page.getByRole("tablist");
  const m = await list.evaluate((el) => ({ sw: el.scrollWidth, cw: el.clientWidth, left: el.scrollLeft }));
  expect(m.sw, "the tab list is wider than its container").toBeGreaterThan(m.cw);
  expect(m.left, "the selected last tab is scrolled into view").toBeGreaterThan(0);
  const sel = (await tab(page, "Table and download").boundingBox())!;
  expect(sel.x + sel.width, "selected tab right edge inside the 375 px screen").toBeLessThanOrEqual(375);
  for (const t of TABS) {
    const box = (await tab(page, t.name).boundingBox())!;
    expect(box.height, `${t.name} height`).toBeGreaterThanOrEqual(44);
    expect(box.width, `${t.name} width`).toBeGreaterThanOrEqual(44);
  }
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(0);
  // Keyboard still works inside the scrolling list.
  await tab(page, "Table and download").focus();
  await page.keyboard.press("Home");
  const first = (await tab(page, "Ranked locations").boundingBox())!;
  expect(first.x).toBeGreaterThanOrEqual(0);
});

test("the count view leads and the cost what-if is closed by default, labelled hypothetical when opened", async ({ page }) => {
  await openPlanner(page);
  await expect(page.getByRole("slider", { name: /How many new trial sites\?/ })).toBeVisible();
  const toggle = page.getByRole("button", { name: /^What if costs differ\?/ });
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
  await expect(page.getByRole("group", { name: /Cost assumption/ })).toHaveCount(0);
  await expect(page.getByRole("slider", { name: /Budget/ })).toHaveCount(0);
  await openWhatIf(page);
  const costs = page.getByRole("group", { name: /Cost assumption/ });
  await expect(costs).toBeVisible();
  await expect(costs.getByText("Hypothetical", { exact: false }).first()).toBeVisible();
  await expect(page.getByText("Hypothetical units")).toBeVisible();
  await expect(page.getByRole("slider", { name: /How many new trial sites\?/ })).toHaveCount(0);
  // Every tab keeps a hypothetical label while the what-if is open.
  for (const id of ["ranked", "coverage", "costs", "past"]) {
    await tab(page, TABS.find((x) => x.id === id)!.name).click();
    await expect(page.getByRole("tabpanel").getByText(/hypothetical/i).first(), `tab ${id}`).toBeVisible();
  }
  await toggle.click();
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
  await expect(page.getByRole("slider", { name: /How many new trial sites\?/ })).toBeVisible();
});
