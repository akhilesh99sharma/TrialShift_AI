import { expect, ready, test } from "./helpers";
// Task 5.8 (Req 5.6): the equal-cost first pick matches step 1 of the displayed plan, so the explanation is shown.
test("first-pick explanation sits under the plan and names the first county", async ({ page }) => {
  await page.goto("/#/planner");
  await ready(page);
  const box = page.getByTestId("first-pick");
  await expect(box).toBeVisible();
  await expect(box).toHaveAttribute("data-plan-key", /\|ssp245\|medium\|20\|greedy/);
  await expect(box).toContainText("Tippecanoe County, IN");
  await expect(box).toContainText("SIMULATED");
  await expect(box).toContainText("9.8% of the starting weighted distance");
  await expect(box).toContainText("improves 150 target counties");
  await expect(box).toContainText("Vermilion County, IL");
});