import AxeBuilder from "@axe-core/playwright";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import type { Page } from "@playwright/test";
import { ROUTES, TOUR_KEY, expect, open, ready, test } from "./helpers";

// Task 26.4 (Req 28.8, 28.10, 28.11, 28.12): guided tour, loading skeletons, print stylesheet, FAQ and About.
// The shared fixture stores the tour key before every load, so the tour is closed unless a test sets `tourSeen: false`.
const WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"];
const dialogOf = (page: Page) => page.getByRole("dialog", { name: /Guided tour/ });
const footer = (page: Page) => page.locator("footer");
const tourKeys = (page: Page) => page.evaluate(() => Object.keys(window.localStorage).filter((k) => /tour/i.test(k)));

test.describe("guided tour, first visit", () => {
  test.use({ tourSeen: false });

  test("opens on the first visit, is completed by keyboard only, stores one key, stays closed and can be replayed", async ({ page }) => {
    await page.goto("/#/overview");
    const dialog = dialogOf(page);
    await expect(dialog).toBeVisible();
    await expect(dialog).toHaveAttribute("aria-modal", "true");
    await expect(dialog).toHaveAttribute("aria-describedby", /.+/);
    // Focus is inside the dialog, on the primary button.
    await expect(dialog.getByRole("button", { name: "Next" })).toBeFocused();
    expect(await tourKeys(page)).toEqual([]);

    // Tab and Shift+Tab never leave the dialog.
    for (let i = 0; i < 5; i++) {
      await page.keyboard.press("Tab");
      expect(await dialog.evaluate((d) => d.contains(document.activeElement))).toBe(true);
    }
    await page.keyboard.press("Shift+Tab");
    expect(await dialog.evaluate((d) => d.contains(document.activeElement))).toBe(true);
    await dialog.getByRole("button", { name: "Next" }).focus();

    // Step 1 (the map): the tour opens the map page and rings the target.
    await expect(dialog).toContainText("Step 1 of 4");
    await expect(page).toHaveURL(/#\/map$/);
    await expect(page.locator(".tour-spot")).toHaveCount(1);
    await page.keyboard.press("Enter");
    await expect(dialog).toContainText("Step 2 of 4");
    await expect(dialog.getByRole("button", { name: "Back" })).toBeVisible();
    await page.keyboard.press("Enter");
    await expect(dialog).toContainText("Step 3 of 4");
    await page.keyboard.press("Enter");
    await expect(dialog).toContainText("Step 4 of 4");
    await expect(dialog.getByRole("button", { name: "Done" })).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(dialog).toHaveCount(0);

    // One key, set to "done"; the tour returned the visitor to the page they began on.
    expect(await tourKeys(page)).toEqual([TOUR_KEY]);
    expect(await page.evaluate((k) => window.localStorage.getItem(k), TOUR_KEY)).toBe("done");
    await expect(page).toHaveURL(/#\/overview$/);

    // It does not come back after a reload.
    await page.reload();
    await ready(page);
    await expect(dialogOf(page)).toHaveCount(0);

    // Replay from the footer; Escape closes it and focus returns to the button.
    const replay = footer(page).getByRole("button", { name: "Take the tour" });
    await replay.focus();
    await page.keyboard.press("Enter");
    await expect(dialogOf(page)).toBeVisible();
    await expect(dialogOf(page)).toContainText("Step 1 of 4");
    await page.keyboard.press("Escape");
    await expect(dialogOf(page)).toHaveCount(0);
    await expect(replay).toBeFocused();
    expect(await tourKeys(page)).toEqual([TOUR_KEY]);
  });

  test("Skip closes the tour and Back returns to the previous step", async ({ page }) => {
    await page.goto("/#/overview");
    const dialog = dialogOf(page);
    await expect(dialog).toBeVisible();
    await dialog.getByRole("button", { name: "Next" }).click();
    await expect(dialog).toContainText("Step 2 of 4");
    await dialog.getByRole("button", { name: "Back" }).click();
    await expect(dialog).toContainText("Step 1 of 4");
    await dialog.getByRole("button", { name: "Skip tour" }).click();
    await expect(dialog).toHaveCount(0);
    expect(await page.evaluate((k) => window.localStorage.getItem(k), TOUR_KEY)).toBe("done");
  });

  test("the highlight ring does not animate when reduced motion is requested", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/#/overview");
    await expect(page.locator(".tour-spot")).toHaveCount(1);
    const ms = await page.locator(".tour-spot").evaluate((el) => parseFloat(getComputedStyle(el).transitionDuration) * 1000);
    expect(ms).toBeLessThan(1);
  });

  test("axe A and AA: no violation with the tour open, on its first and last step", async ({ page }) => {
    await page.goto("/#/overview");
    await expect(dialogOf(page)).toBeVisible();
    await page.waitForTimeout(450);
    const first = await new AxeBuilder({ page }).withTags(WCAG).analyze();
    expect(first.violations.map((v) => `${v.id}: ${v.nodes[0]?.target.join(" ")}`)).toEqual([]);
    for (let i = 0; i < 3; i++) await dialogOf(page).getByRole("button", { name: "Next" }).click();
    await expect(dialogOf(page)).toContainText("Step 4 of 4");
    await page.waitForTimeout(450);
    const lastStep = await new AxeBuilder({ page }).withTags(WCAG).analyze();
    expect(lastStep.violations.map((v) => `${v.id}: ${v.nodes[0]?.target.join(" ")}`)).toEqual([]);
  });
});

test("the tour is closed in the default run on every page", async ({ page }) => {
  for (const r of ROUTES) {
    await open(page, r.id);
    await expect(dialogOf(page)).toHaveCount(0);
  }
});

// ---------- skeletons ----------
test("a skeleton keeps the place of slow data and is replaced by the content", async ({ page }) => {
  await page.route(/\/data\/climate_gap\/county_gap_.*\.geojson/, async (route) => {
    await new Promise((r) => setTimeout(r, 1500));
    await route.continue();
  });
  await page.goto("/#/map");
  const skeleton = page.locator("#county-map [role='status'].skeleton");
  await expect(skeleton).toBeVisible();
  await expect(skeleton).toHaveAttribute("aria-busy", "true");
  await expect(skeleton).toContainText("Loading scenario slice");
  const box = await skeleton.boundingBox();
  expect(box?.height ?? 0, "the skeleton holds a map-sized place").toBeGreaterThan(300);
  await ready(page);
  await expect(page.locator("#county-map [data-map-canvas]").first()).toBeVisible();
  await expect(page.locator(".skeleton")).toHaveCount(0);
});

test("no bare Loading text remains in the source of the pages and components", () => {
  const root = join(process.cwd(), "src");
  const files: string[] = [];
  const walk = (dir: string) => {
    for (const name of readdirSync(dir)) {
      const p = join(dir, name);
      if (statSync(p).isDirectory()) walk(p);
      else if (p.endsWith(".tsx")) files.push(p);
    }
  };
  walk(root);
  // Skeleton.tsx owns the one hidden "Loading <label>" message; every other file is checked.
  const skip = (p: string) => /Skeleton\.tsx$/.test(p);
  const bare = files
    .filter((p) => !skip(p))
    .filter((p) => />\s*Loading\b/.test(readFileSync(p, "utf8")) || /^\s*Loading [a-z]/m.test(readFileSync(p, "utf8")));
  expect(bare).toEqual([]);
});

// ---------- print ----------
test.describe("print stylesheet", () => {
  test.use({ tourSeen: false });
  for (const r of ROUTES) {
    test(`${r.id}: navigation, tour and buttons are hidden and the content is readable`, async ({ page }) => {
      await page.goto(`/#/${r.id}`);
      await expect(dialogOf(page).getByRole("button", { name: "Next" })).toBeFocused();
      await page.keyboard.press("Escape");
      await expect(dialogOf(page)).toHaveCount(0);
      await ready(page);
      // Open the tour again so the print check also proves the tour is hidden.
      await footer(page).getByRole("button", { name: "Take the tour" }).evaluate((b: HTMLElement) => b.click());
      await expect(dialogOf(page)).toBeVisible();
      await page.emulateMedia({ media: "print" });
      await expect(dialogOf(page)).toBeHidden();
      await expect(page.getByRole("banner")).toBeHidden();
      await expect(page.getByRole("navigation", { name: "Sections", exact: true })).toBeHidden();
      await expect(page.getByRole("navigation", { name: "Footer help" })).toBeHidden();
      await expect(page.getByRole("button", { name: "Take the tour" })).toBeHidden();
      await expect(page.locator("main")).toBeVisible();
      await expect(page.locator("#page-title")).toBeVisible();
      await expect(page.locator("main").getByText(/evidence/i).first()).toBeVisible();
      const colours = await page.evaluate(() => ({
        text: getComputedStyle(document.body).color,
        bg: getComputedStyle(document.querySelector("main")!).backgroundColor,
      }));
      expect(colours.text).toBe("rgb(0, 0, 0)");
      expect(colours.bg).toBe("rgb(255, 255, 255)");
      // External links print their address, local anchors do not.
      const after = await page.evaluate(() => {
        const ext = document.querySelector<HTMLAnchorElement>('footer a[href^="http"]');
        const local = document.querySelector<HTMLAnchorElement>('main a[href^="#"]');
        return {
          ext: ext ? getComputedStyle(ext, "::after").content : "",
          local: local ? getComputedStyle(local, "::after").content : "none",
        };
      });
      expect(after.ext).toContain("http");
      expect(after.local).toMatch(/^(none|normal)$/);
    });
  }

  test("overview: the limitations note stays visible in print", async ({ page }) => {
    await page.goto("/#/overview");
    await expect(dialogOf(page).getByRole("button", { name: "Next" })).toBeFocused();
    await page.keyboard.press("Escape");
    await expect(dialogOf(page)).toHaveCount(0);
    await ready(page);
    await page.emulateMedia({ media: "print" });
    await expect(page.getByRole("note", { name: "Statement of limitations" })).toBeVisible();
  });
});

test("the footer offers Print this page and it calls window.print", async ({ page }) => {
  await open(page, "overview");
  await page.evaluate(() => {
    (window as unknown as { __printed: number }).__printed = 0;
    window.print = () => {
      (window as unknown as { __printed: number }).__printed += 1;
    };
  });
  await footer(page).getByRole("button", { name: "Print this page" }).click();
  expect(await page.evaluate(() => (window as unknown as { __printed: number }).__printed)).toBe(1);
});

// ---------- FAQ and About ----------
test("the footer links FAQ and About scroll to their sections on the overview, from any page", async ({ page }) => {
  await open(page, "map");
  await footer(page).getByRole("link", { name: "FAQ", exact: true }).click();
  await expect(page).toHaveURL(/#\/overview#faq$/);
  await expect(page.getByRole("heading", { name: "Frequently asked questions" })).toBeInViewport();
  await expect(page.locator("#faq")).toHaveAttribute("open", "");
  await footer(page).getByRole("link", { name: "About", exact: true }).click();
  await expect(page).toHaveURL(/#\/overview#about$/);
  await expect(page.getByRole("heading", { name: "About this project" })).toBeInViewport();
  await expect(page.locator("#about")).toHaveAttribute("open", "");
  expect(ROUTES.length, "no fifth route").toBe(4);
});

test("the FAQ has eight answered questions and the About names only the project owner and the fellowship", async ({ page }) => {
  // Closed by default, which keeps the Overview under its height limit; the anchors open them.
  await open(page, "overview");
  await expect(page.locator("#faq")).not.toHaveAttribute("open", "");
  await expect(page.locator("#about")).not.toHaveAttribute("open", "");
  await page.goto("/#/overview#faq");
  await ready(page);
  const faq = page.locator("#faq");
  await expect(faq.locator("dt")).toHaveCount(8);
  for (const q of [/What is TrialShift AI/, /climate gap/, /not in analysis/i, /predictions or forecasts/, /hypothetical costs/, /Where does the data come from/, /real planting or investment/, /validated/]) {
    await expect(faq.locator("dt").filter({ hasText: q })).toHaveCount(1);
  }
  await expect(faq.locator("dd").filter({ hasText: /^No\./ })).toHaveCount(1);
  await page.goto("/#/overview#about");
  const about = page.locator("#about");
  await expect(about).toHaveAttribute("open", "");
  await expect(about).toContainText("Akhilesh Sharma");
  await expect(about).toContainText("Cornell University");
  await expect(about).toContainText("Semlitz Family Sustainability Fellowship");
  const text = (await faq.innerText()) + (await about.innerText());
  expect(text).not.toMatch(/@|\$|\bROI\b|return on investment/i);
});
