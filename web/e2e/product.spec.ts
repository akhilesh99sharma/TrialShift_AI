import AxeBuilder from "@axe-core/playwright";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import type { Page } from "@playwright/test";
import { ROUTES, TOUR_KEY, expect, open, ready, test } from "./helpers";

// Task 26.4 and 2.5 (Req 1, 28.8, 28.10, 28.11, 28.12): guided tour, loading skeletons, print stylesheet, FAQ and About.
// The Tour never opens by itself, so every test here starts it explicitly with the footer's "Take a tour" button.
const WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"];
const dialogOf = (page: Page) => page.getByRole("dialog", { name: /Guided tour/ });
// The page footer; chart and table cards render a <footer> of their own, so the dark footer is addressed by its class.
const footer = (page: Page) => page.locator("footer.on-dark");
const tourKeys = (page: Page) => page.evaluate(() => Object.keys(window.localStorage).filter((k) => /tour/i.test(k)));
const takeTour = (page: Page) => footer(page).getByRole("button", { name: "Take a tour" });
const startTour = async (page: Page) => {
  await takeTour(page).evaluate((b: HTMLElement) => b.click());
  await expect(dialogOf(page)).toBeVisible();
};

test.describe("guided tour, explicit start", () => {
  test("is completed by keyboard only after an explicit start, stores one key, stays closed and can be replayed", async ({ page }) => {
    await page.goto("/#/overview");
    await ready(page);
    const dialog = dialogOf(page);
    await expect(dialog).toHaveCount(0);
    expect(await tourKeys(page)).toEqual([]);

    const replay = takeTour(page);
    await replay.focus();
    await page.keyboard.press("Enter");
    await expect(dialog).toBeVisible();
    await expect(dialog).toHaveAttribute("aria-modal", "true");
    await expect(dialog).toHaveAttribute("aria-describedby", /.+/);
    await expect(dialog.getByRole("button", { name: "Next" })).toBeFocused();
    await expect(page.locator(".tour-spot")).toHaveCount(1);
    // The Tour does not navigate while open.
    await expect(page).toHaveURL(/#\/overview$/);

    // Tab and Shift+Tab never leave the dialog.
    for (let i = 0; i < 5; i++) {
      await page.keyboard.press("Tab");
      expect(await dialog.evaluate((d) => d.contains(document.activeElement))).toBe(true);
    }
    await page.keyboard.press("Shift+Tab");
    expect(await dialog.evaluate((d) => d.contains(document.activeElement))).toBe(true);
    await dialog.getByRole("button", { name: "Next" }).focus();

    await expect(dialog).toContainText("Step 1 of 3");
    await page.keyboard.press("Enter");
    await expect(dialog).toContainText("Step 2 of 3");
    await page.keyboard.press("Enter");
    await expect(dialog).toContainText("Step 3 of 3");
    await expect(dialog.getByRole("button", { name: "Back" })).toBeVisible();
    await expect(dialog.getByRole("button", { name: "Done" })).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(dialog).toHaveCount(0);

    expect(await tourKeys(page)).toEqual([TOUR_KEY]);
    expect(await page.evaluate((k) => window.localStorage.getItem(k), TOUR_KEY)).toBe("done");
    await expect(page).toHaveURL(/#\/overview$/);

    await page.reload();
    await ready(page);
    await expect(dialogOf(page)).toHaveCount(0);

    await replay.focus();
    await page.keyboard.press("Enter");
    await expect(dialogOf(page)).toContainText("Step 1 of 3");
    await page.keyboard.press("Escape");
    await expect(dialogOf(page)).toHaveCount(0);
    await expect(replay).toBeFocused();
    expect(await tourKeys(page)).toEqual([TOUR_KEY]);
  });

  test("Skip closes the tour and Back returns to the previous step", async ({ page }) => {
    await page.goto("/#/overview");
    await ready(page);
    await startTour(page);
    const dialog = dialogOf(page);
    await dialog.getByRole("button", { name: "Next" }).click();
    await expect(dialog).toContainText("Step 2 of 3");
    await dialog.getByRole("button", { name: "Back" }).click();
    await expect(dialog).toContainText("Step 1 of 3");
    await dialog.getByRole("button", { name: "Skip tour" }).click();
    await expect(dialog).toHaveCount(0);
    expect(await page.evaluate((k) => window.localStorage.getItem(k), TOUR_KEY)).toBe("done");
  });

  test("the highlight ring does not animate when reduced motion is requested", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/#/overview");
    await ready(page);
    await startTour(page);
    await expect(page.locator(".tour-spot")).toHaveCount(1);
    const ms = await page.locator(".tour-spot").evaluate((el) => parseFloat(getComputedStyle(el).transitionDuration) * 1000);
    expect(ms).toBeLessThan(1);
  });

  test("axe A and AA: no violation with the tour open, on its first and last step", async ({ page }) => {
    await page.goto("/#/overview");
    await ready(page);
    await startTour(page);
    await page.waitForTimeout(450);
    const first = await new AxeBuilder({ page }).withTags(WCAG).analyze();
    expect(first.violations.map((v) => `${v.id}: ${v.nodes[0]?.target.join(" ")}`)).toEqual([]);
    await dialogOf(page).getByRole("button", { name: "Next" }).click();
    await dialogOf(page).getByRole("button", { name: "Next" }).click();
    await expect(dialogOf(page)).toContainText("Step 3 of 3");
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
  for (const r of ROUTES) {
    test(`${r.id}: navigation, tour and buttons are hidden and the content is readable`, async ({ page }) => {
      await page.goto(`/#/${r.id}`);
      await ready(page);
      // Start the tour explicitly so the print check also proves the tour is hidden.
      await startTour(page);
      await page.emulateMedia({ media: "print" });
      await expect(dialogOf(page)).toBeHidden();
      await expect(page.getByRole("banner")).toBeHidden();
      await expect(page.getByRole("navigation", { name: "Sections", exact: true })).toBeHidden();
      await expect(page.getByRole("navigation", { name: "Footer links" })).toBeHidden();
      await expect(page.getByRole("button", { name: "Take a tour" })).toBeHidden();
      await expect(page.locator("main")).toBeVisible();
      await expect(page.locator("#page-title")).toBeVisible();
      // The tools carry evidence labels; the landing is plain text with the limitations sentence instead (Requirement 14).
      if (r.id === "overview") await expect(page.locator("main").getByText("Research prototype, U.S. maize case study")).toBeVisible();
      else await expect(page.locator("main").getByText(/evidence/i).first()).toBeVisible();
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

  test("overview: the limitations sentence and its link stay visible in print", async ({ page }) => {
    await page.goto("/#/overview");
    await ready(page);
    await page.emulateMedia({ media: "print" });
    const sentence = page.locator("main").getByText("Research prototype, U.S. maize case study");
    await expect(sentence).toBeVisible();
    await expect(sentence.getByRole("link", { name: "Read the limitations" })).toBeVisible();
  });
  test("the tools keep their limitations section in print", async ({ page }) => {
    for (const [id, heading] of [["map", "Limitations"], ["planner", "What this simulation does not show"]] as const) {
      await page.goto(`/#/${id}`);
      await ready(page);
      await page.emulateMedia({ media: "print" });
      await expect(page.getByRole("heading", { level: 2, name: heading }), `${id} limitations in print`).toBeVisible();
    }
  });
});

// SKIPPED, kept for the deferred print layout: the Print button left the footer in task 9.5 (Requirement 21.5) and no other control
// replaces it, because the print layout is a cut unit deferred by D-035 (task 18.3, W2.28). The print stylesheet itself stays tested above.
// Restore this test, against the new control, when task 18.3 is built.
test.skip("the footer offers Print this page and it calls window.print (button removed from the short footer in task 9.5; D-035 defers the print layout)", async ({ page }) => {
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
// Restored against the Methods view (the footer FAQ and About links were removed in task 9.5; Requirement 21.5 and 19): the footer's
// Methods link opens the Methods view from any page, which holds the FAQ and About sections; their old anchors still work.
test("the footer's Methods link opens the Methods view from any page, with the FAQ and About sections, and no fifth route", async ({ page }) => {
  await open(page, "map");
  await footer(page).getByRole("link", { name: "Methods" }).click();
  await expect(page).toHaveURL(/#\/overview#data-and-methods$/);
  await expect(page.locator("#methods-title")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Frequently asked questions" })).toBeAttached();
  await expect(page.getByRole("heading", { name: "About this project" })).toBeAttached();
  for (const [anchor, heading] of [["faq", "Frequently asked questions"], ["about", "About this project"]] as const) {
    await page.goto(`/#/overview#${anchor}`);
    await expect(page.getByRole("heading", { name: heading })).toBeInViewport();
  }
  expect(ROUTES.length, "no fifth route").toBe(4);
});
test("the FAQ has eight answered questions and the About names only the project owner and the fellowship", async ({ page }) => {
  // The landing carries neither section; they belong to the Methods view.
  await open(page, "overview");
  await expect(page.locator("#faq")).toHaveCount(0);
  await expect(page.locator("#about")).toHaveCount(0);
  await page.goto("/#/overview#faq");
  await expect(page.locator("#methods-title")).toBeVisible();
  const faq = page.locator("#faq");
  await expect(faq.locator("dt")).toHaveCount(8);
  for (const q of [/What is TrialShift AI/, /climate gap/, /not in analysis/i, /predictions or forecasts/, /hypothetical costs/, /Where does the data come from/, /real planting or investment/, /validated/]) {
    await expect(faq.locator("dt").filter({ hasText: q })).toHaveCount(1);
  }
  await expect(faq.locator("dd").filter({ hasText: /^No\./ })).toHaveCount(1);
  await page.goto("/#/overview#about");
  const about = page.locator("#about");
  await expect(about).toBeVisible();
  await expect(about).toContainText("Akhilesh Sharma");
  await expect(about).toContainText("Cornell University");
  await expect(about).toContainText("Semlitz Family Sustainability Fellowship");
  const text = (await faq.innerText()) + (await about.innerText());
  expect(text).not.toMatch(/@|\$|\bROI\b|return on investment/i);
});
