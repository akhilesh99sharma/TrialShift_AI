import type { Page } from "@playwright/test";
import { expect, ready, test } from "./helpers";

// Task 11.6 (Req 19.6, 21.3, 21.6): legacy Methods links, Back without loops, anchor focus, landing without Methods text.
const hashOf = (page: Page) => page.evaluate(() => window.location.hash);
const methodsReady = async (page: Page) => {
  await expect(page.locator("#methods-title")).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: /^Loading/ })).toHaveCount(0);
};
const focusedId = (page: Page) => page.evaluate(() => document.activeElement?.id ?? "");

const LEGACY = [
  { from: "#/overview#faq", to: "#/overview#faq", heading: "faq-title" },
  { from: "#/overview#about", to: "#/overview#about", heading: "about-title" },
  { from: "#/overview#credits", to: "#/overview#credits", heading: "credits-title" },
  { from: "#/methods#faq", to: "#/overview#faq", heading: "faq-title" },
  { from: "#/methods", to: "#/overview#data-and-methods", heading: "data-and-methods-title" },
];

test.describe("legacy Methods links", () => {
  for (const c of LEGACY) {
    test(`${c.from} opens Methods with its heading focused`, async ({ page }) => {
      await page.goto(`/${c.from}`);
      await methodsReady(page);
      expect(await hashOf(page)).toBe(c.to);
      await expect(page.locator(`#${c.heading}`)).toBeVisible();
      await expect.poll(() => focusedId(page)).toBe(c.heading);
    });
  }
});

test("Back from the #/methods alias returns to #/map without a loop", async ({ page }) => {
  await page.goto("/#/map");
  await ready(page);
  await page.evaluate(() => {
    window.location.hash = "#/methods";
  });
  await methodsReady(page);
  expect(await hashOf(page)).toBe("#/overview#data-and-methods");
  await page.goBack();
  await expect.poll(() => hashOf(page)).toBe("#/map");
  await ready(page);
  await expect(page.locator("#methods-title")).toHaveCount(0);
});

test("moving between Methods anchors focuses the new section heading", async ({ page }) => {
  await page.goto("/#/overview#faq");
  await methodsReady(page);
  await expect.poll(() => focusedId(page)).toBe("faq-title");
  await page.evaluate(() => {
    window.location.hash = "#/overview#credits";
  });
  await expect.poll(() => focusedId(page)).toBe("credits-title");
  await expect(page.locator("#credits-title")).toBeInViewport();
  await page.evaluate(() => {
    window.location.hash = "#/overview#about";
  });
  await expect.poll(() => focusedId(page)).toBe("about-title");
  await expect(page.locator("#about-title")).toBeInViewport();
});

test("leaving Methods for #/overview shows the landing page", async ({ page }) => {
  await page.goto("/#/overview#faq");
  await methodsReady(page);
  await page.evaluate(() => {
    window.location.hash = "#/overview";
  });
  await ready(page);
  await expect(page.locator("#methods-title")).toHaveCount(0);
  await expect(page.locator("#faq")).toHaveCount(0);
});

test("the landing route has exactly one H1 and no Methods text", async ({ page }) => {
  await page.goto("/#/overview");
  await ready(page);
  await expect(page.locator("h1")).toHaveCount(1);
  await expect(page.locator("#methods-title")).toHaveCount(0);
  const main = page.locator("main");
  await expect(main.getByText("Frequently asked questions")).toHaveCount(0);
  await expect(main.getByText("How sites and counties were compared")).toHaveCount(0);
  await expect(main.getByText("Photo credits")).toHaveCount(0);
  await expect(main.getByText("About this project")).toHaveCount(0);
});
