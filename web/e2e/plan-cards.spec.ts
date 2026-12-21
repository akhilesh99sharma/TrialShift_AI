import { expect, ready, test } from "./helpers";
// Task 5.3 (Req 4.3, 4.4, 4.5): the Planner cards and sentence show the default Matched_Budget_Result
// (SSP2-4.5, medium cost, budget 20): greedy 39.6%, random mean 19.3%, spend 20.0, 10 counties.
test("default plan cards equal the export and carry one data-plan-key", async ({ page }) => {
  await page.goto("/#/planner");
  await ready(page);
  const cmp = page.locator('[data-plan-view="cards"]');
  await expect(cmp).toBeVisible();
  await expect(cmp.locator('[data-compare="Greedy plan"]')).toContainText("39.6%");
  await expect(cmp.locator('[data-compare="Random mean"]')).toContainText("19.3%");
  await expect(cmp.locator('[data-compare="Random mean"]')).toContainText("5th to 95th percentile");
  await expect(cmp.locator('[data-compare="Random mean"]')).toContainText("5th to 95th percentile 10.9% to 25.4%");
  const plan = page.locator("p", { hasText: "hypothetical budget units selects" });
  await expect(plan).toContainText("20.0");
  await expect(plan).toContainText("10 counties");
  const keys = await page.locator('[data-plan-view="cards"][data-plan-key]').evaluateAll((els) => els.map((e) => e.getAttribute("data-plan-key")));
  expect(keys.length).toBe(1);
  expect(keys[0]).toContain("|ssp245|medium|20|greedy");
  const sentence = page.locator("p[data-plan-key]");
  await expect(sentence).toHaveAttribute("data-plan-key", keys[0]!);
  await expect(sentence).toContainText("39.6%");
  await expect(sentence).toContainText("starting distance of the SSP2-4.5 pathway");
});
test("a baseline without an exported row reads Not evaluated yet, never 0", async ({ page }) => {
  await page.goto("/#/planner");
  await ready(page);
  for (const label of ["Equal spread (stratified)", "Coverage only"]) {
    const row = page.locator(`[data-plan-view="cards"] [data-compare="${label}"]`);
    await expect(row).toBeVisible();
    const missing = (await row.locator(".not-evaluated").count()) > 0;
    if (missing) await expect(row).toContainText("Not evaluated yet");
    else await expect(row).not.toContainText(/(^|\s)0(\.0)?%/);
  }
});
