import { readFileSync } from "node:fs";
import { expect, getCsv, leadingNumber, pick, plannerTab, ready, test } from "./helpers";
import type { Page } from "@playwright/test";

// Task 5.4 (Req 4.2): the cards, chart, map, table and download all read one PlanResult and carry the same data-plan-key.
const VIEWS = ["cards", "sentence", "map", "table", "download", "chart"] as const;

async function keys(page: Page) {
  const cards = await page.locator('[data-plan-view="cards"][data-plan-key]').evaluateAll((els) => els.map((e) => e.getAttribute("data-plan-key")));
  const one = async (sel: string) => page.locator(sel).first().getAttribute("data-plan-key");
  return { cards, sentence: await one("p[data-plan-key]") };
}

async function assertSamePlan(page: Page, want: { pathway: string; cost: string; budget: number }) {
  const suffix = `|${want.pathway}|${want.cost}|${want.budget}|greedy|`;
  await plannerTab(page, "ranked");
  const { cards, sentence } = await keys(page);
  expect(cards.length).toBe(1);
  const key = cards[0]!;
  expect(key.endsWith(suffix) || key.includes(suffix), `card key ${key} names ${suffix}`).toBe(true);
  expect(new Set(cards).size, "the comparison carries one key").toBe(1);
  const seen: Record<string, string | null> = { cards: key, sentence };
  for (const v of ["map", "table", "download"]) {
    const el = page.locator(`[data-plan-view="${v}"]`).first();
    await el.waitFor({ state: "attached" });
    seen[v] = await el.getAttribute("data-plan-key");
  }
  await plannerTab(page, "coverage");
  const chart = page.locator('[data-plan-view="chart"]').first();
  await chart.waitFor({ state: "attached" });
  seen.chart = await chart.getAttribute("data-plan-key");
  for (const v of VIEWS) expect(seen[v], `${v} shows the plan key`).toBe(key);
  await plannerTab(page, "ranked");
  return key;
}

async function downloadedCounties(page: Page): Promise<{ key: string; ids: string[] }> {
  const [download] = await Promise.all([page.waitForEvent("download"), page.locator('[data-plan-view="download"]').first().click()]);
  const all = readFileSync((await download.path())!, "utf8").trim().split("\n");
  // Requirements 4.7, 12.1, 12.3: header comment lines record pathway, hypothetical cost, budget, period, SIMULATED and run id.
  const meta = all.filter((l) => l.startsWith("#"));
  const text = meta.join("\n");
  expect(meta[0]).toBe("# Simulation of a 2041 to 2060 network");
  expect(text).toMatch(/# pathway: ssp\d+/);
  expect(text).toMatch(/# cost_assumption: \w+ \(hypothetical\)/);
  expect(text).toMatch(/# budget: \d+/);
  expect(text).toMatch(/# period: 2041-2060/);
  expect(text).toContain("# evidence_label: SIMULATED");
  expect(text).toMatch(/# run_id: \S+/);
  expect(all[meta.length].startsWith("plan_key,")).toBe(true);
  const lines = all.filter((l) => !l.startsWith("#"));
  const head = lines[0].split(",");
  const rows = lines.slice(1).map((l) => l.split(","));
  const idCol = head.indexOf("region_id");
  const keyCol = head.indexOf("plan_key");
  expect(new Set(rows.map((r) => r[keyCol])).size).toBe(1);
  return { key: rows[0][keyCol], ids: rows.map((r) => r[idCol]) };
}

test("cards, chart, map, table and download show one plan key, at the default and after changes", async ({ page }) => {
  await page.goto("/#/planner");
  await ready(page);
  const sel = await getCsv(page, "allocation/selected_counties.csv");
  const cov = await getCsv(page, "exports/tables/coverage_vs_budget_table.csv");
  const expected = (pathway: string, cost: string, budget: number) =>
    sel.rows
      .filter((r) => r.pathway === pathway && r.cost_assumption === cost && Number(r.budget) === budget)
      .sort((a, b) => Number(a.step) - Number(b.step))
      .map((r) => r.region_id);

  // Default: SSP2-4.5, medium cost, budget 20.
  const def = await assertSamePlan(page, { pathway: "ssp245", cost: "medium", budget: 20 });
  await expect(page.locator('[data-plan-view="horizon"]')).toContainText("Simulation of a 2041 to 2060 network");
  await expect(page.locator('[data-plan-view="horizon"]')).toContainText("not a recommendation for next-season field placement");
  await expect(page.locator('[data-plan-view="download-note"]')).toContainText("2041-2060");
  await expect(page.locator('[data-plan-view="download-note"]')).toContainText(/hypothetical/i);
  const d = await downloadedCounties(page);
  expect(d.key).toBe(def);
  expect(d.ids).toEqual(expected("ssp245", "medium", 20));
  expect(d.ids.length).toBe(10);

  // Change pathway, cost and budget.
  await pick(page, /Climate pathway/, "SSP5-8.5");
  await pick(page, /Cost assumption/, /^High/);
  const levels = [...new Set(cov.rows.map((r) => Number(r.budget)))].sort((a, b) => a - b);
  const slider = page.getByRole("slider", { name: /Budget/ });
  await slider.focus();
  await page.keyboard.press("End");
  const budget = leadingNumber(((await slider.getAttribute("aria-valuetext")) as string).replace(/^Budget /, ""));
  expect(budget).toBe(levels[levels.length - 1]);
  const changed = await assertSamePlan(page, { pathway: "ssp585", cost: "high", budget });
  expect(changed).not.toBe(def);
  const c = await downloadedCounties(page);
  expect(c.key).toBe(changed);
  expect(c.ids).toEqual(expected("ssp585", "high", budget));
  // The table lists the same counties as the download.
  await plannerTab(page, "ranked");
  const rows = page.viewportSize()!.width >= 768 ? page.locator("#selected-counties tbody tr") : page.locator("#selected-counties ol > li");
  await expect(rows).toHaveCount(c.ids.length);
});
