// Landing_Route network budget (Req 16.3, task 15.1): what "/" and "#/overview" may request at 390 and 1440 px.
import { test, expect, type Request } from "@playwright/test";

const CARTO = /(^|\.)cartocdn\.com$/;
const TILE_PATH = /\/(tiles?|basemaps?)\/|\/\d+\/\d+\/\d+(@2x)?\.(png|pbf|mvt|webp|jpg)$/i;
/** Chunks the Landing route may load at start: core index, the Overview/Landing page, and the shared image table. */
const ALLOWED_JS = /\/assets\/(index|Overview|Landing|images|Picture)-[\w-]+\.js$/;
/**
 * Initial JavaScript budget in bytes: measured 252971 bytes (index + Overview + images, uncompressed) plus 10 percent.
 * Also recorded in the revision tracker (item 15.1).
 */
const INITIAL_JS_BUDGET = 278268;

const VIEWPORTS = [
  { width: 390, height: 844 },
  { width: 1440, height: 900 },
];
const ENTRIES = ["/", "/#/overview"];

for (const viewport of VIEWPORTS) {
  for (const entry of ENTRIES) {
    test(`landing budget ${viewport.width}px ${entry}`, async ({ browser, baseURL }, info) => {
      test.skip(info.project.name !== "desktop-1280", "viewport is set by this spec, so one project is enough");
      const context = await browser.newContext({ viewport });
      const page = await context.newPage();
      const requests: Request[] = [];
      const jsBytes: Record<string, number> = {};
      page.on("request", (r) => requests.push(r));
      page.on("response", async (res) => {
        const u = new URL(res.url());
        if (u.pathname.endsWith(".js")) jsBytes[u.pathname] = (await res.body().catch(() => Buffer.alloc(0))).length;
      });
      await page.goto(`${baseURL}${entry}`);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await page.waitForLoadState("networkidle");
      await context.close();

      const urls = requests.map((r) => new URL(r.url()));
      expect(urls.filter((u) => u.pathname.includes("/data/")).map(String)).toEqual([]);
      expect(urls.filter((u) => CARTO.test(u.hostname) || TILE_PATH.test(u.pathname)).map(String)).toEqual([]);

      const images = requests.filter((r) => r.resourceType() === "image").map((r) => new URL(r.url()).pathname);
      expect(images.filter((p) => !/\/drone-corn-plots-\d+\.\w+$/.test(p))).toEqual([]);
      // The hero video is requested only after load and only from 1024 px; phones never request it.
      const media = requests.filter((r) => r.resourceType() === "media").map((r) => new URL(r.url()).pathname);
      if (viewport.width < 1024) expect(media).toEqual([]);
      else expect(media.filter((p) => !/\/video\/drone-corn-plots-900\.(webm|mp4)$/.test(p))).toEqual([]);

      const js = Object.keys(jsBytes);
      expect(js.filter((p) => !ALLOWED_JS.test(p))).toEqual([]);
      const total = Object.values(jsBytes).reduce((a, b) => a + b, 0);
      console.log(`initial JS ${viewport.width}px ${entry}: ${total} bytes`);
      expect(total).toBeLessThanOrEqual(INITIAL_JS_BUDGET);
    });
  }
}
