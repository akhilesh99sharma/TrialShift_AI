import type { Page } from "@playwright/test";
import { ROUTES, TOUR_KEY, expect, ready, test } from "./helpers";

// Task 2.5 (Req 1.4, 1.5, 1.7, 1.8): the Tour never opens by itself and is started only by "Take a tour".
// The default run stores nothing under the tour key (no preseed in helpers.ts).
const dialogOf = (page: Page) => page.getByRole("dialog", { name: /Guided tour/ });
const takeTour = (page: Page) => page.locator("footer").getByRole("button", { name: "Take a tour" });
const stored = (page: Page) => page.evaluate((k) => window.localStorage.getItem(k), TOUR_KEY);
const hashOf = (page: Page) => page.evaluate(() => window.location.hash);
const focusInfo = (page: Page) =>
  page.evaluate(() => {
    const a = document.activeElement;
    return { inTour: !!a?.closest("[data-tour-root]"), tag: a?.tagName ?? "", id: a?.id ?? "" };
  });

test.describe("storage states never open the tour", () => {
  test("empty storage: closed, no key written", async ({ page }) => {
    await page.goto("/#/overview");
    await ready(page);
    await page.waitForTimeout(600);
    await expect(dialogOf(page)).toHaveCount(0);
    expect(await stored(page)).toBeNull();
  });

  test("repeat storage (done, and an unknown value): closed", async ({ page, context }) => {
    await context.addInitScript((key) => window.localStorage.setItem(key, "done"), TOUR_KEY);
    await page.goto("/#/overview");
    await ready(page);
    await page.waitForTimeout(600);
    await expect(dialogOf(page)).toHaveCount(0);
    await page.evaluate((k) => window.localStorage.setItem(k, "something-else"), TOUR_KEY);
    await page.reload();
    await ready(page);
    await page.waitForTimeout(600);
    await expect(dialogOf(page)).toHaveCount(0);
  });

  test("blocked storage: closed, still opens on request and closes without an error", async ({ page, context }) => {
    await context.addInitScript(() => {
      Object.defineProperty(window, "localStorage", {
        configurable: true,
        get() {
          throw new DOMException("denied", "SecurityError");
        },
      });
    });
    await page.goto("/#/overview");
    await ready(page);
    await page.waitForTimeout(600);
    await expect(dialogOf(page)).toHaveCount(0);
    await takeTour(page).evaluate((b: HTMLElement) => b.click());
    await expect(dialogOf(page)).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(dialogOf(page)).toHaveCount(0);
  });
});

test.describe("the four direct entries keep route, query and focus", () => {
  for (const entry of ["/", "/#/overview", "/#/planner?tab=past", "/#/prediction", "/#/map?scenario=ssp245&county=19169"]) {
    test(`${entry}: no dialog, same hash, focus untouched`, async ({ page }) => {
      await page.goto(entry);
      await ready(page);
      const before = await hashOf(page);
      const focusBefore = await focusInfo(page);
      await page.waitForTimeout(800);
      await expect(dialogOf(page)).toHaveCount(0);
      await expect(page.locator("[data-tour-root]")).toHaveCount(0);
      expect(await hashOf(page)).toBe(before);
      if (entry.includes("?")) expect(before).toContain(entry.slice(entry.indexOf("?")));
      const focusAfter = await focusInfo(page);
      expect(focusAfter.inTour).toBe(false);
      expect(focusAfter).toEqual(focusBefore);
      expect(await stored(page)).toBeNull();
    });
  }
});

test("Take a tour opens the first step on the current route without navigating", async ({ page }) => {
  await page.goto("/#/planner?tab=past");
  await ready(page);
  await takeTour(page).evaluate((b: HTMLElement) => b.click());
  const dialog = dialogOf(page);
  await expect(dialog).toBeVisible();
  await expect(dialog).toContainText("Step 1 of");
  await expect(dialog.getByRole("button", { name: "Next" })).toBeFocused();
  expect(await hashOf(page)).toBe("#/planner?tab=past");
});

for (const width of [375, 390]) {
  test.describe(`dialog placement at ${width} px`, () => {
    test.use({ viewport: { width, height: 812 } });
    for (const r of ROUTES) {
      test(`${r.id}: the dialog stays in view and does not cover the step target`, async ({ page }) => {
        await page.goto(`/#/${r.id}`);
        await ready(page);
        await takeTour(page).evaluate((b: HTMLElement) => b.click());
        const dialog = dialogOf(page);
        await expect(dialog).toBeVisible();
        const count = Number(/of (\d+)/.exec((await dialog.textContent()) ?? "")?.[1] ?? 1);
        for (let step = 0; step < count; step++) {
          await expect(dialog).toContainText(`Step ${step + 1} of ${count}`);
          const spot = page.locator(".tour-spot");
          // The ring follows the target; wait until the smooth scroll and the placement have settled.
          if ((await spot.count()) > 0) {
            await page.waitForFunction(() => {
              const w = window as unknown as { __a?: string };
              const s = document.querySelector(".tour-spot")?.getBoundingClientRect();
              const key = s ? `${Math.round(s.top)}|${Math.round(s.left)}|${window.scrollY}` : "";
              const same = w.__a === key;
              w.__a = key;
              return same && key !== "";
            }, null, { polling: 250 });
            await page.waitForTimeout(250);
            await expect(dialog, `step ${step + 1} ring ${JSON.stringify(await spot.boundingBox())}`).not.toHaveAttribute("data-placement", "fallback");
            // Compare boxes until they agree; the ring has a 0.25 s transition, so a single read may be mid-move.
            const check = async () => {
              const d = (await dialog.boundingBox())!;
              const s = (await spot.boundingBox())!;
              const inView = d.x >= -0.5 && d.y >= -0.5 && d.x + d.width <= width + 0.5 && d.y + d.height <= 812 + 0.5;
              const apart = d.x + d.width <= s.x || s.x + s.width <= d.x || d.y + d.height <= s.y || s.y + s.height <= d.y;
              return inView && apart ? "ok" : `step ${step + 1}: dialog ${JSON.stringify(d)} vs target ring ${JSON.stringify(s)}`;
            };
            await expect.poll(check, { timeout: 5_000 }).toBe("ok");
          }
          if (step < count - 1) await dialog.getByRole("button", { name: "Next" }).click();
        }
      });
    }
  });
}

test.describe("close restores hash, scroll and focus", () => {
  for (const how of ["Escape", "Skip tour", "Done"] as const) {
    test(`${how}: returns to the starting hash, scroll position and opener`, async ({ page }) => {
      // A tall route: the landing page is too short to scroll to 400.
      await page.goto("/#/planner");
      await ready(page);
      const startY = await page.evaluate(async () => {
        await new Promise((r) => setTimeout(r, 0));
        window.scrollTo({ top: 400, behavior: "instant" });
        return window.scrollY;
      });
      expect(startY).toBeGreaterThan(100);
      const opener = takeTour(page);
      await opener.focus();
      const y0 = await page.evaluate(() => window.scrollY);
      await page.keyboard.press("Enter");
      const dialog = dialogOf(page);
      await expect(dialog).toBeVisible();
      // The Tour scrolls its target into view; move further away so the restore is visible. A hash change while open is covered below.
      await page.waitForTimeout(500);
      await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
      if (how === "Escape") await page.keyboard.press("Escape");
      else if (how === "Skip tour") await dialog.getByRole("button", { name: "Skip tour" }).click();
      else {
        while ((await dialog.getByRole("button", { name: "Next" }).count()) > 0) await dialog.getByRole("button", { name: "Next" }).click();
        await dialog.getByRole("button", { name: "Done" }).click();
      }
      await expect(dialog).toHaveCount(0);
      await expect.poll(() => hashOf(page)).toBe("#/planner");
      await expect(opener).toBeFocused();
      await expect.poll(() => page.evaluate(() => Math.abs(window.scrollY - 400))).toBeLessThan(40);
      expect(y0).toBeGreaterThan(100);
      expect(await stored(page)).toBe("done");
    });
  }

  test("a query string in the starting hash is restored", async ({ page }) => {
    await page.goto("/#/planner?tab=past");
    await ready(page);
    await takeTour(page).evaluate((b: HTMLElement) => b.click());
    await expect(dialogOf(page)).toBeVisible();
    await page.evaluate(() => {
      window.location.hash = "#/prediction";
    });
    await page.keyboard.press("Escape");
    await expect(dialogOf(page)).toHaveCount(0);
    await expect.poll(() => hashOf(page)).toBe("#/planner?tab=past");
  });
});

// Task 15.5 (Req 1.9): every step targets an element that exists, visible, on its own route after the redesign.
test.describe("tour steps match the redesigned pages", () => {
  for (const route of ["overview", "map", "planner", "prediction"] as const) {
    test(`${route}: each step's target is present and visible`, async ({ page }) => {
      await page.goto(`/#/${route}`);
      await ready(page);
      await takeTour(page).evaluate((b: HTMLElement) => b.click());
      const dialog = dialogOf(page);
      await expect(dialog).toBeVisible();
      const total = Number(/of (\d+)/.exec((await dialog.getAttribute("aria-label")) ?? "")?.[1] ?? 0);
      expect(total).toBeGreaterThan(0);
      for (let i = 1; i <= total; i++) {
        await expect(dialog).toHaveAttribute("aria-label", new RegExp(`step ${i} of ${total}`));
        // The ring is drawn only when the Tour found a visible target; a missing one skips the step.
        await expect(page.locator(".tour-spot")).toBeVisible();
        if (i < total) await dialog.getByRole("button", { name: "Next" }).click();
      }
      await dialog.getByRole("button", { name: "Done" }).click();
    });
  }
});
