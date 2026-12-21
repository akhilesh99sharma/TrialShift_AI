import { expect, openMetricSwitch, ready, test } from "./helpers";
import type { Page } from "@playwright/test";

// Visual regression (Req 26.7): full-page screenshots of the four pages at 1440 and 390 px, eight baselines in
// `e2e/visual.spec.ts-snapshots/`. They are generated on the development machine (Windows, Microsoft Edge) and are
// platform-specific. A test fails when more than 1 percent of the pixels differ (`maxDiffPixelRatio` in
// playwright.config.ts). After an intended visual change run `npm run test:visual:update`, look at every changed
// image, and keep the images with the change that caused them.
//
// The pictures are deterministic because: the CARTO basemap is the local stub (blank tiles), motion is reduced and
// CSS animation and transitions are switched off, the caret is hidden, the viewport and device scale factor are
// fixed, fonts, images, charts and the map settle before the capture, and the Planner is on its first tab.
// The baselines share the preview server only for reading, so they could run in parallel, but they are kept
// serial so one slow capture never skews another one's timing.
test.describe.configure({ mode: "serial" });

const PAGES = [
  { id: "overview", hash: "#/overview" },
  { id: "map", hash: "#/map" },
  { id: "prediction", hash: "#/prediction" },
  { id: "planner", hash: "#/planner" },
] as const;

const VIEWPORTS = [
  // The project names stay desktop-1280 and mobile-375 (they only set the starting viewport); each test resizes to 1440 or 390.
  { width: 1440, height: 900, project: "desktop-1280" },
  { width: 390, height: 844, project: "mobile-375" },
] as const;

/** Scroll the whole page so lazy images load, then wait for fonts, images, charts and the map to settle. */
async function settle(page: Page): Promise<void> {
  await page.evaluate(async () => {
    const step = Math.max(400, window.innerHeight - 100);
    for (let y = 0; y < document.documentElement.scrollHeight; y += step) {
      window.scrollTo(0, y);
      await new Promise((r) => setTimeout(r, 60));
    }
    window.scrollTo(0, 0);
    await document.fonts.ready;
    await Promise.all(
      Array.from(document.images)
        .filter((i) => !i.complete)
        .map((i) => new Promise((r) => { i.addEventListener("load", r, { once: true }); i.addEventListener("error", r, { once: true }); })),
    );
  });
  // Charts finish their first paint and the map draws its county layers and the stub tiles.
  await page.waitForLoadState("networkidle");
  await page.waitForTimeout(1200);
}

for (const vp of VIEWPORTS) {
  for (const pg of PAGES) {
    test(`${pg.id} at ${vp.width} px matches its baseline`, async ({ page, problems }, info) => {
      test.skip(info.project.name !== vp.project, `${vp.width} px baselines are taken in the ${vp.project} project`);
      await page.setViewportSize({ width: vp.width, height: vp.height });
      await page.emulateMedia({ reducedMotion: "reduce", colorScheme: "light" });
      await page.goto(pg.hash);
      await ready(page);
      if (pg.id === "map" || pg.id === "planner") {
        await expect(page.locator("canvas.maplibregl-canvas").first()).toBeVisible();
        expect(problems.stub.style, "the map asked for the stubbed basemap style").toBeGreaterThan(0);
      }
      if (pg.id === "map") {
        // The production measure appears when county_production.csv has loaded; wait so the capture is deterministic.
        // The metric switch sits behind the "Colour by" disclosure (Requirement 22.4), so it is opened before choosing.
        await openMetricSwitch(page);
        await expect(page.getByRole("radio", { name: "Maize production" })).toBeAttached();
        await page.getByRole("group", { name: "Metric", exact: true }).getByText("Maize production", { exact: true }).first().click();
        await expect(page.getByRole("radio", { name: "Maize production" })).toBeChecked();
      }
      await page.addStyleTag({
        content: "*,*::before,*::after{animation:none!important;transition:none!important;caret-color:transparent!important;scroll-behavior:auto!important}",
      });
      await settle(page);
      await expect(page).toHaveScreenshot(`${pg.id}-${vp.width}.png`, { fullPage: true });
    });
  }
}
