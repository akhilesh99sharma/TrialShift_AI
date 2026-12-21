import { expect, ready, test } from "./helpers";

// Task 14.2 (Requirement 23): carry the scenario and county from the map county profile into the trial planner.
test("map county profile links to the planner with scenario and county", async ({ page }) => {
  await page.goto("/#/map?scenario=ssp585&county=19169");
  await ready(page);
  const link = page.getByTestId("see-in-planner");
  await expect(link).toBeVisible();
  await expect(link).toHaveAttribute("href", "#/planner?scenario=ssp585&county=19169");
});

test("historical scenario defaults the planner link to ssp245 and says so", async ({ page }) => {
  await page.goto("/#/map?county=19169");
  await ready(page);
  await expect(page.getByTestId("see-in-planner")).toHaveAttribute("href", "#/planner?scenario=ssp245&county=19169");
  await expect(page.getByText("opens with Intermediate emissions (SSP2-4.5)")).toBeVisible();
});

test("planner says a selected county is step N of the plan", async ({ page }) => {
  await page.goto("/#/planner?scenario=ssp245&county=18157");
  await ready(page);
  await expect(page.getByTestId("county-in-plan")).toContainText("Tippecanoe County, IN is step 1 of this plan");
});

test("planner says a county outside the plan is not in it, with exported rank only", async ({ page }) => {
  await page.goto("/#/planner?scenario=ssp245&county=01033");
  await ready(page);
  const note = page.getByTestId("county-in-plan");
  await expect(note).toContainText("Colbert County is not in this plan.");
  await expect(note).toContainText("standalone gain ranks 773 of");
});
