import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";
import { expect, open, ROUTES, test } from "./helpers";
// Task 15.2 (Req 24): at 375, 390, 768, 1280 and 1440 px every page and the Methods view have no horizontal overflow,
// no WCAG 2 A/AA axe violation and a visible keyboard focus ring; at 390x850 the map is in the first viewport on #/map.
// Runs only through playwright.viewports.config.ts (`npm run test:viewports`).
const WCAG = ["wcag2a", "wcag2aa"];
const VIEWS = [...ROUTES.map((r) => ({ name: r.id, hash: `/#/${r.id}` })), { name: "methods", hash: "/#/overview#data-and-methods" }];
async function load(page: Page, hash: string) {
  await page.goto(hash);
  await expect(page.locator("main h1").first()).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: /^Loading/ })).toHaveCount(0);
  await page.waitForLoadState("networkidle");
}
for (const v of VIEWS) {
  test.describe(v.name, () => {
    test("has no horizontal overflow", async ({ page }) => {
      await load(page, v.hash);
      const m = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }));
      expect(m.sw, "document scrollWidth").toBeLessThanOrEqual(m.cw + 1);
    });
    test("has no WCAG 2 A or AA axe violation", async ({ page }) => {
      await load(page, v.hash);
      const res = await new AxeBuilder({ page }).withTags(WCAG).analyze();
      expect(res.violations.map((x) => `${x.id}: ${x.nodes.slice(0, 3).map((n) => n.target.join(" ")).join(" | ")}`)).toEqual([]);
    });
    test("shows keyboard focus on the main controls", async ({ page }) => {
      await load(page, v.hash);
      await page.locator("body").click({ position: { x: 1, y: 1 } });
      const bad: string[] = [];
      for (let i = 0; i < 10; i++) {
        await page.keyboard.press("Tab");
        const r = await page.evaluate(() => {
          const e = document.activeElement as HTMLElement | null;
          if (!e || e === document.body) return null;
          const s = getComputedStyle(e);
          const ring = (s.outlineStyle !== "none" && parseFloat(s.outlineWidth) > 0) || (s.boxShadow !== "none" && s.boxShadow !== "");
          const b = e.getBoundingClientRect();
          return { ring, visible: b.width > 0 && b.height > 0, id: `${e.tagName.toLowerCase()}${e.id ? "#" + e.id : ""} ${(e.textContent ?? "").trim().slice(0, 24)}` };
        });
        if (r && r.visible && !r.ring) bad.push(r.id);
      }
      expect(bad, "focused elements without an outline or ring").toEqual([]);
    });
  });
}
test("the map is visible in the first viewport at 390x850", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 850 });
  await open(page, "map");
  const box = await page.locator("#county-map [data-map-canvas]").first().boundingBox();
  expect(box, "map canvas box").not.toBeNull();
  const visible = Math.min(box!.y + box!.height, 850) - Math.max(box!.y, 0);
  expect(box!.y, "map top inside the first viewport").toBeLessThan(850);
  expect(visible, "visible map height in px").toBeGreaterThanOrEqual(250);
});
