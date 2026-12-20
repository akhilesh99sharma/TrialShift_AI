import { expect, test } from "@playwright/test";
import { CARTO_HOSTS } from "./helpers/cartoStub";

// Opt-in live check of the approved CARTO Positron basemap (Req 26.8). It does NOT install the offline stub.
// Run with `npm run test:e2e:live` (sets LIVE_CARTO=1). The default run skips this file and stays offline.
test.skip(process.env.LIVE_CARTO !== "1", "live CARTO check: set LIVE_CARTO=1 (npm run test:e2e:live)");

const CARTO_ALL = /^https:\/\/(basemaps|[a-z0-9-]+\.basemaps)\.cartocdn\.com\//;

test.beforeEach(async ({ context, baseURL }) => {
  // Still a guard: nothing but the local origin and the two approved CARTO hosts may be contacted.
  const origin = new URL(baseURL as string).origin;
  await context.route(
    (url) => url.origin !== origin && url.protocol !== "data:" && url.protocol !== "blob:" && !(CARTO_HOSTS as readonly string[]).includes(url.hostname),
    (route) => route.abort(),
  );
});

async function openMap(page: import("@playwright/test").Page) {
  await page.goto("/#/map");
  await expect(page.locator("#page-title")).toBeVisible();
  await expect(page.locator("[data-map-canvas]").first()).toBeVisible();
}

test("the real CARTO style and tiles load and the attribution shows", async ({ page }) => {
  const seen: string[] = [];
  page.on("response", (r) => {
    if (CARTO_ALL.test(r.url()) && r.ok()) seen.push(new URL(r.url()).hostname);
  });
  await openMap(page);
  await expect.poll(() => seen.includes("basemaps.cartocdn.com"), { timeout: 20_000, message: "style.json loaded" }).toBe(true);
  await expect
    .poll(() => seen.some((h) => h.endsWith("tiles.basemaps.cartocdn.com")), { timeout: 30_000, message: "a tile loaded" })
    .toBe(true);
  await expect(page.locator("[data-map-notice]")).toHaveCount(0);
  await expect(page.locator(".maplibregl-ctrl-attribution").first()).toContainText(/OpenStreetMap/);
  await expect(page.locator(".maplibregl-ctrl-attribution").first()).toContainText(/CARTO/);
});

test("tile failure against the live hosts keeps the county shapes and shows a notice", async ({ page }) => {
  await page.route(/^https:\/\/[a-z0-9-]+\.basemaps\.cartocdn\.com\/(?!gl\/)/, (r) => r.abort());
  await openMap(page);
  await expect(page.locator("[data-map-notice]").first()).toContainText(/basemap/i, { timeout: 30_000 });
  await expect(page.locator("[data-legend-min]").first()).toBeVisible();
});

test("style failure against the live host falls back to a plain background", async ({ page }) => {
  await page.route(CARTO_ALL, (r) => r.abort());
  await openMap(page);
  await expect(page.locator("[data-map-notice]").first()).toContainText(/basemap could not be loaded/i);
  await expect(page.locator("[data-legend-min]").first()).toBeVisible();
});
