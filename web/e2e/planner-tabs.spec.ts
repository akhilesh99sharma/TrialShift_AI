import { PLANNER_SECTIONS, PLANNER_TAB_IDS, expect, getCsv, openCostAdvanced, ready, test } from "./helpers";
import type { Page } from "@playwright/test";
// Trial Planner sections (Requirement 22.7, task 15.6). The planner no longer has a tab list: the plan itself ("ranked")
// is always shown, and four optional sections are labelled `<details>` that mount their content when opened. The old
// `?tab=` links still work and open the matching section. Deep links, the hypothetical labels, the cost controls and the
// export-backed gap counts are kept from the tab version; the tablist, roving tabindex, arrow-key, sticky sub-navigation and
// sideways-scrolling tab-list checks were removed because that widget no longer exists (decision-log row of task 15.6).
const OPTIONAL = PLANNER_TAB_IDS.filter((id) => id !== "ranked");
async function openPlanner(page: Page, query = ""): Promise<void> {
  await page.goto(`/#/planner${query}`);
  await ready(page);
  await expect(page.locator("#selected")).toBeVisible();
}
const details = (page: Page, id: (typeof OPTIONAL)[number]) => page.locator(PLANNER_SECTIONS[id].details);
const isOpen = (page: Page, id: (typeof OPTIONAL)[number]) => details(page, id).evaluate((d) => (d as HTMLDetailsElement).open);
test("semantics: no tab widget, four labelled optional sections, all closed and unmounted by default", async ({ page }) => {
  await openPlanner(page);
  await expect(page.getByRole("tablist")).toHaveCount(0);
  await expect(page.getByRole("tab")).toHaveCount(0);
  await expect(page.getByRole("tabpanel")).toHaveCount(0);
  for (const id of OPTIONAL) {
    const d = details(page, id);
    await expect(d, id).toHaveCount(1);
    await expect(d.locator("summary").first()).toContainText(PLANNER_SECTIONS[id].title);
    await expect(d.locator("summary").first()).toContainText("Optional.");
    expect(await isOpen(page, id), `${id} starts closed`).toBe(false);
    // The content mounts only once opened, so a closed section costs nothing.
    await expect(page.locator(PLANNER_SECTIONS[id].inner), `${id} content is not mounted`).toHaveCount(0);
  }
  // The plan itself is not optional.
  await expect(page.locator("#selected")).toBeVisible();
});
test("keyboard: a summary opens with Enter and Space, closes again, and shows a visible focus outline", async ({ page }) => {
  await openPlanner(page);
  const summary = details(page, "coverage").locator("summary").first();
  await summary.focus();
  const outline = await summary.evaluate((el) => {
    const s = getComputedStyle(el);
    return { style: s.outlineStyle, width: parseFloat(s.outlineWidth) };
  });
  expect(outline.style).not.toBe("none");
  expect(outline.width).toBeGreaterThan(0);
  await page.keyboard.press("Enter");
  await expect(page.locator("#coverage")).toBeVisible();
  expect(await isOpen(page, "coverage")).toBe(true);
  await page.keyboard.press("Space");
  expect(await isOpen(page, "coverage")).toBe(false);
  await page.keyboard.press("Space");
  expect(await isOpen(page, "coverage")).toBe(true);
});
test("deep link: ?tab= opens that section, and only that one", async ({ page }) => {
  await openPlanner(page, "?tab=costs");
  expect(await isOpen(page, "costs")).toBe(true);
  await expect(page.locator("#assumptions")).toBeVisible();
  for (const id of OPTIONAL.filter((x) => x !== "costs")) {
    expect(await isOpen(page, id), `${id} stays closed`).toBe(false);
    await expect(page.locator(PLANNER_SECTIONS[id].inner), `${id} not mounted`).toHaveCount(0);
  }
  // The plan above is still there.
  await expect(page.locator("#selected")).toBeVisible();
});
test("deep link: ?tab=past opens the past-seasons check and only that section", async ({ page }) => {
  await openPlanner(page, "?tab=past");
  expect(await isOpen(page, "past")).toBe(true);
  await expect(page.locator("#retrospective")).toBeVisible();
  await expect(page.locator("#assumptions")).toHaveCount(0);
});
test("every ?tab= id opens its own section", async ({ page }) => {
  for (const id of OPTIONAL) {
    await openPlanner(page, `?tab=${id}`);
    expect(await isOpen(page, id), `?tab=${id}`).toBe(true);
    await expect(page.locator(PLANNER_SECTIONS[id].inner).first(), `?tab=${id}`).toBeVisible();
  }
});
test("fallback: an unknown or empty tab value, or none, opens no optional section and keeps the plan", async ({ page }) => {
  for (const q of ["?tab=nonsense", "?tab=", "?scenario=ssp245"]) {
    await openPlanner(page, q);
    for (const id of OPTIONAL) expect(await isOpen(page, id), `${q} ${id}`).toBe(false);
    await expect(page.locator("#selected"), q).toBeVisible();
  }
});
test("the tab coexists with other hash-query parameters and a manual hash change is followed", async ({ page }) => {
  await openPlanner(page, "?scenario=ssp245&county=19001&tab=coverage");
  expect(await isOpen(page, "coverage")).toBe(true);
  await expect(page).toHaveURL(/#\/planner\?scenario=ssp245&county=19001&tab=coverage$/);
  await page.evaluate(() => {
    window.location.hash = "#/planner?tab=costs";
  });
  await expect(page.locator("#assumptions")).toBeVisible();
  expect(await isOpen(page, "costs")).toBe(true);
});
test("opening and closing sections does not add history entries and the planner controls keep their state", async ({ page }) => {
  await openPlanner(page);
  const before = await page.evaluate(() => history.length);
  await details(page, "coverage").locator("summary").first().click();
  await details(page, "costs").locator("summary").first().click();
  await expect(page.locator("#assumptions")).toBeVisible();
  await details(page, "costs").locator("summary").first().click();
  expect(await page.evaluate(() => history.length)).toBe(before);
  await expect(page.getByRole("slider", { name: /Budget/ })).toBeVisible();
  await expect(page.locator("#selected")).toBeVisible();
});
test("every section that shows costs or budgets keeps its hypothetical label inside the section", async ({ page }) => {
  // The candidates table shows climate rankings only, with no cost or budget, so it is not in this list.
  for (const id of PLANNER_TAB_IDS.filter((x) => x !== "table")) {
    await openPlanner(page, `?tab=${id}`);
    const scope = id === "ranked" ? page.locator("#selected") : details(page, id as (typeof OPTIONAL)[number]);
    await expect(scope.getByText(/hypothetical/i).first(), `section ${id}`).toBeVisible();
  }
});
test("Planner keeps its controls and the plan above the optional sections and the limitations below them", async ({ page }) => {
  await openPlanner(page, "?tab=table");
  const y = async (sel: string) => (await page.locator(sel).first().boundingBox())!.y;
  const planY = await y("#plan");
  const selectedY = await y("#selected");
  const optY = await y("#opt-coverage");
  expect(planY, "controls come before the plan").toBeLessThan(selectedY);
  expect(selectedY, "the plan comes before the optional sections").toBeLessThan(optY);
  const last = (await page.locator("#opt-table").boundingBox())!;
  expect(await y("#next-limits"), "limitations sit below the optional sections").toBeGreaterThan(last.y + last.height - 1);
});
test("375 px: the section summaries are 44 px targets and the page does not overflow with every section open", async ({ page }, info) => {
  test.skip(info.project.name !== "mobile-375", "mobile layout");
  await openPlanner(page);
  for (const id of OPTIONAL) {
    const box = (await details(page, id).locator("summary").first().boundingBox())!;
    expect(box.height, `${id} summary height`).toBeGreaterThanOrEqual(44);
    expect(box.width, `${id} summary width`).toBeGreaterThanOrEqual(44);
  }
  for (const id of OPTIONAL) await details(page, id).locator("summary").first().click();
  await expect(page.locator("#retrospective")).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(0);
});
test("the cost and budget controls are shown by default, labelled hypothetical, with no count view", async ({ page }) => {
  await openPlanner(page);
  await expect(page.getByRole("button", { name: /^What if costs differ\?/ })).toHaveCount(0);
  await expect(page.getByRole("slider", { name: /new trial sites/ })).toHaveCount(0);
  // Default view names the cost assumption; the switcher sits under the advanced disclosure (Requirement 4.8).
  await expect(page.getByTestId("cost-named")).toContainText(/Medium.*hypothetical/);
  await expect(page.getByTestId("cost-default").getByText("Hypothetical", { exact: false }).first()).toBeVisible();
  await expect(page.getByRole("group", { name: /Cost assumption/ })).toBeHidden();
  await openCostAdvanced(page);
  await expect(page.getByRole("group", { name: /Cost assumption/ })).toBeVisible();
  await expect(page.getByRole("slider", { name: /Budget/ })).toBeVisible();
  await expect(page.getByText("Hypothetical units")).toBeVisible();
});
test("a ?cost= deep link opens the advanced disclosure; the summary is keyboard operable", async ({ page }) => {
  await page.goto("/#/planner?cost=high");
  await ready(page);
  await expect(page.getByRole("group", { name: /Cost assumption/ })).toBeVisible();
  await expect(page.getByTestId("cost-named")).toContainText(/High/);
  await openPlanner(page);
  await page.reload();
  await ready(page);
  await expect(page.getByRole("group", { name: /Cost assumption/ })).toBeHidden();
  const summary = page.getByText("Advanced: compare cost assumptions");
  await summary.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("group", { name: /Cost assumption/ })).toBeVisible();
});
test("the gap panel counts come from the projected-coverage export", async ({ page }) => {
  await openPlanner(page, "?tab=costs");
  const rows = (await getCsv(page, "climate_gap/coverage_projected.csv")).rows.filter((r) => r.model !== "ensemble_mean");
  const eligible = new Set(rows.map((r) => r.region_id)).size;
  const any = new Set(rows.filter((r) => Number(r.above_threshold) > 0).map((r) => r.region_id)).size;
  const combos = new Set(rows.map((r) => `${r.model}|${r.pathway}`)).size;
  const per = new Map<string, Set<string>>();
  for (const r of rows) if (Number(r.above_threshold) > 0) per.set(r.region_id, (per.get(r.region_id) ?? new Set()).add(`${r.model}|${r.pathway}`));
  const all = [...per.values()].filter((s) => s.size === combos).length;
  const panel = page.getByTestId("gap-panel");
  await expect(panel.locator('[data-count="eligible"]')).toHaveText(String(eligible));
  await expect(panel.locator('[data-count="any"]')).toHaveText(String(any));
  await expect(panel.locator('[data-count="all"]')).toHaveText(String(all));
  await expect(page.getByTestId("multiplier-note")).toContainText(/x1\.5/);
});
