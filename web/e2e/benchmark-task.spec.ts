import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "@playwright/test";
import { parseCsv } from "../src/data/csv";
import type { SplitMeta } from "../src/pages/prediction/data";
import { populations, type Population } from "../src/pages/prediction/populations";
import { open } from "./helpers";
// Requirement 8 and 22: the benchmark follows the selected task. The KPI grid is gone (Phase 2); the scored population is
// stated once, in the sentence data-testid="scored-sample", and the MAE table carries the numbers. Expected values are read
// from the exports (through populations.ts) and pinned to the verified numbers so a first-split sentence cannot pass for 2023.
const dir = join(process.cwd(), "public", "data", "prediction");
const split = JSON.parse(readFileSync(join(dir, "split_metadata.json"), "utf-8")) as SplitMeta;
const metrics = parseCsv(readFileSync(join(dir, "metrics.csv"), "utf-8")).rows;
function expected(partition: string): { full: Population; evaluated: Population } {
  const p = populations(split, metrics, partition);
  if (!("full" in p)) throw new Error(p.reason);
  return p;
}
/** Whole numbers with a thousands separator: counts are exact, never rounded to three figures. */
const fmt = (n: number) => n.toLocaleString("en-US");
/** The sentence the page writes, built from the exports. */
const sentence = (p: { full: Population; evaluated: Population }) =>
  `Scored on ${fmt(p.evaluated.plots)} plots of ${fmt(p.evaluated.hybrids)} previously observed hybrids in ${fmt(p.evaluated.envs)} test environments. ` +
  `Full holdout: ${fmt(p.full.plots)} plots, ${fmt(p.full.hybrids)} hybrids, ${fmt(p.full.envs)} environments.`;
const task = (page: import("@playwright/test").Page, label: string) =>
  page.getByRole("group", { name: "Task", exact: true }).getByText(label, { exact: true }).first();
/** Error (t/ha) of the main-result table by model name, as printed. */
async function maeByModel(page: import("@playwright/test").Page): Promise<Record<string, string>> {
  const rows = await page.getByTestId("main-result").locator("tbody tr").evaluateAll((trs) =>
    trs.map((tr) => [(tr.querySelector("th")?.textContent ?? "").trim(), (tr.querySelectorAll("td")[0]?.textContent ?? "").trim()]),
  );
  return Object.fromEntries(rows);
}
test.describe("The benchmark follows the selected task", () => {
  test("primary shows 4,615 and 4,596, the 2023 task shows 556 and 549, and the sentence and MAE table change with the task", async ({ page }) => {
    const primary = expected("primary");
    const y2023 = expected("future_like");
    expect([primary.full.hybrids, primary.evaluated.hybrids]).toEqual([4615, 4596]);
    expect([y2023.full.hybrids, y2023.evaluated.hybrids]).toEqual([556, 549]);
    await open(page, "prediction");
    const scored = page.getByTestId("scored-sample");
    await expect(scored, "primary task").toHaveText(sentence(primary));
    await expect(scored).toContainText("4,596");
    const first = await maeByModel(page);
    expect(Object.keys(first).length, "the MAE table lists the main models").toBeGreaterThanOrEqual(2);
    await task(page, "2023 only").click();
    await expect(scored, "2023 task").toHaveText(sentence(y2023));
    await expect(scored).toContainText("549");
    // Nothing of the first split stays on the page: no sentence number and no MAE value is reused for all models.
    await expect(scored).not.toContainText(fmt(primary.evaluated.plots));
    const second = await maeByModel(page);
    expect(second, "the MAE table changed with the task").not.toEqual(first);
    // The main result names the task it reports.
    await expect(page.locator("#main-result")).toContainText("2023 only");
  });
  test("a task deep link opens that task", async ({ page }) => {
    await page.goto("/#/prediction?task=future_like");
    await expect(page.getByTestId("scored-sample")).toHaveText(sentence(expected("future_like")));
    await expect(page.getByRole("group", { name: "Task", exact: true }).locator("input:checked")).toHaveAttribute("value", "future_like");
  });
  test("the unseen-hybrid task stays marked Not evaluated yet on both tasks", async ({ page }) => {
    await open(page, "prediction");
    const marker = page.getByTestId("unseen-hybrid-task");
    await expect(marker).toContainText("Not evaluated yet");
    await task(page, "2023 only").click();
    await expect(marker).toContainText("Not evaluated yet");
  });
});

