import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";
import { expect, test } from "./helpers";
import { METHODS_SECTIONS } from "../src/pages/methods/sections";

// Task 5.4 (Req 5.4, 5.7, 5.10, 5.11, 5.15, 6.1, 6.2, 6.3): structure, navigation, focus, motion, axe, contrast and
// text size of the eight-section Methods page. Titles and ids come from METHODS_SECTIONS.
const IDS = METHODS_SECTIONS.map((s) => s.id);
const open = async (page: Page, hash = "#/overview#data-and-sources") => {
  await page.goto(`/${hash}`);
  await expect(page.locator("#methods-title")).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: /^Loading/ })).toHaveCount(0);
};
const focusedId = (page: Page) => page.evaluate(() => document.activeElement?.id ?? "");
const nav = (page: Page) => page.getByRole("navigation", { name: "On this page" });

test("sections appear in METHODS_SECTIONS order, each with exactly one H2", async ({ page }) => {
  await open(page);
  const found = await page.evaluate(() =>
    [...document.querySelectorAll("main section[aria-labelledby$='-title'][id]")]
      .filter((s) => s.querySelector(":scope > h2"))
      .map((s) => ({ id: s.id, h2: s.querySelectorAll(":scope > h2").length, text: s.querySelector(":scope > h2")?.textContent?.trim() })),
  );
  expect(found.map((f) => f.id)).toEqual(IDS);
  expect(found.map((f) => f.text)).toEqual(METHODS_SECTIONS.map((s) => s.title));
  for (const f of found) expect(f.h2, `H2 count in ${f.id}`).toBe(1);
  for (const s of METHODS_SECTIONS) await expect(page.locator(`#${s.id} h2`)).toHaveCount(1);
  await expect(page.locator("main h2")).toHaveCount(METHODS_SECTIONS.length);
  await expect(page.locator("main h1")).toHaveCount(1);
});

test("heading levels never skip a level", async ({ page }) => {
  await open(page);
  const levels = await page.evaluate(() => [...document.querySelectorAll("main h1, main h2, main h3, main h4, main h5, main h6")].map((h) => Number(h.tagName[1])));
  expect(levels[0]).toBe(1);
  for (let i = 1; i < levels.length; i++) expect(levels[i], `heading ${i} after level ${levels[i - 1]}`).toBeLessThanOrEqual(levels[i - 1] + 1);
});

test("On this page has 8 links in order and each href resolves to a section", async ({ page }) => {
  await open(page);
  const links = nav(page).getByRole("link");
  await expect(links).toHaveCount(8);
  expect(await links.evaluateAll((as) => as.map((a) => a.getAttribute("href")))).toEqual(IDS.map((id) => `#/overview#${id}`));
  expect(await links.allTextContents()).toEqual(METHODS_SECTIONS.map((s) => s.title));
  for (const id of IDS) await expect(page.locator(`section#${id}`)).toHaveCount(1);
});

test("clicking a nav link focuses that section's H2, also when the anchor is already current", async ({ page }) => {
  await open(page);
  for (const s of METHODS_SECTIONS) {
    const link = nav(page).getByRole("link", { name: s.title, exact: true });
    await link.click();
    await expect.poll(() => focusedId(page), `${s.id} first click`).toBe(`${s.id}-title`);
    await expect(page.locator(`#${s.id}-title`)).toBeInViewport();
  }
  // Same anchor again: the hash does not change, focus must still move.
  const last = METHODS_SECTIONS[2];
  await nav(page).getByRole("link", { name: last.title, exact: true }).click();
  await expect.poll(() => focusedId(page)).toBe(`${last.id}-title`);
  await page.locator("#methods-title").focus();
  expect(await focusedId(page)).toBe("methods-title");
  await nav(page).getByRole("link", { name: last.title, exact: true }).click();
  await expect.poll(() => focusedId(page)).toBe(`${last.id}-title`);
  await expect(page.locator(`#${last.id}-title`)).toBeInViewport();
});

test("loading #/overview#<section-id> scrolls to and focuses the section heading", async ({ page }) => {
  for (const s of METHODS_SECTIONS) {
    await open(page, `#/overview#${s.id}`);
    await expect.poll(() => focusedId(page), s.id).toBe(`${s.id}-title`);
    await expect(page.locator(`#${s.id}-title`)).toBeInViewport();
  }
});

for (const reduced of [true, false]) {
  test(`scrollIntoView is ${reduced ? "not smooth under reduced motion" : "smooth by default"}`, async ({ page }) => {
    await page.addInitScript(() => {
      const calls: string[] = [];
      (window as unknown as { __scroll: string[] }).__scroll = calls;
      const orig = Element.prototype.scrollIntoView;
      Element.prototype.scrollIntoView = function (arg?: boolean | ScrollIntoViewOptions) {
        calls.push(typeof arg === "object" && arg ? String(arg.behavior) : "undefined");
        return orig.call(this, arg as ScrollIntoViewOptions);
      };
    });
    await page.emulateMedia({ reducedMotion: reduced ? "reduce" : "no-preference" });
    await open(page, "#/overview#faq-section");
    await nav(page).getByRole("link", { name: "Glossary", exact: true }).click();
    await expect.poll(() => focusedId(page)).toBe("glossary-section-title");
    const calls = await page.evaluate(() => (window as unknown as { __scroll: string[] }).__scroll);
    expect(calls.length).toBeGreaterThan(0);
    if (reduced) for (const c of calls) expect(c).not.toBe("smooth");
    else expect(calls).toContain("smooth");
  });
}

test("axe A and AA report no violation on the Methods page", async ({ page }) => {
  await open(page);
  const res = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(res.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`)).toEqual([]);
});

test("nav and content text reach AA contrast and nav links show a focus outline", async ({ page }) => {
  await open(page);
  const bad = await page.evaluate(() => {
    const L = (c: number) => ((c /= 255) <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
    const Y = (c: number[]) => 0.2126 * L(c[0]) + 0.7152 * L(c[1]) + 0.0722 * L(c[2]);
    const parse = (s: string) => (s.match(/[\d.]+/g) ?? []).map(Number);
    const bgOf = (e: Element | null): number[] => {
      for (; e; e = e.parentElement) {
        const c = parse(getComputedStyle(e).backgroundColor);
        if (c.length >= 3 && (c.length === 3 || c[3] > 0.99)) return c;
      }
      return [255, 255, 255];
    };
    const out: string[] = [];
    document.querySelectorAll("nav[aria-label='On this page'] *, section[id][aria-labelledby$='-title'] *").forEach((e) => {
      if (e.closest(".sr-only") || ![...e.childNodes].some((n) => n.nodeType === 3 && (n.textContent ?? "").trim())) return;
      const s = getComputedStyle(e);
      const fg = parse(s.color);
      const a = fg.length > 3 ? fg[3] : 1;
      const bg = bgOf(e);
      const y1 = Y([0, 1, 2].map((k) => fg[k] * a + bg[k] * (1 - a)));
      const y2 = Y(bg);
      const r = (Math.max(y1, y2) + 0.05) / (Math.min(y1, y2) + 0.05);
      const px = parseFloat(s.fontSize);
      const need = px >= 24 || (px >= 18.66 && Number(s.fontWeight) >= 700) ? 3 : 4.5;
      if (r < need) out.push(`${e.tagName.toLowerCase()} "${(e.textContent ?? "").trim().slice(0, 24)}" ${r.toFixed(2)} < ${need}`);
    });
    return out;
  });
  expect(bad).toEqual([]);

  await page.keyboard.press("Tab");
  const links = nav(page).getByRole("link");
  for (let i = 0; i < 8; i++) {
    await links.nth(i).focus();
    const o = await links.nth(i).evaluate((a) => {
      const s = getComputedStyle(a);
      return { style: s.outlineStyle, width: parseFloat(s.outlineWidth), color: s.outlineColor, matches: a.matches(":focus-visible") };
    });
    expect(o.matches, `link ${i} :focus-visible`).toBe(true);
    expect(o.style, `link ${i} outline style`).not.toBe("none");
    expect(o.width, `link ${i} outline width`).toBeGreaterThanOrEqual(2);
  }
});

test("at 200 percent text the nav wraps with no clipping and no horizontal scroll", async ({ page }) => {
  await open(page);
  // Same method as text200.spec.ts: media queries ignore a root font-size override, so use a 384 px layout.
  await page.setViewportSize({ width: 384, height: 800 });
  await page.addStyleTag({ content: "html{font-size:200% !important}" });
  await page.waitForTimeout(300);
  const m = await page.evaluate(() => {
    const cw = document.documentElement.clientWidth;
    const links = [...document.querySelectorAll<HTMLElement>("nav[aria-label='On this page'] a")];
    const rects = links.map((a) => a.getBoundingClientRect());
    return {
      sw: document.documentElement.scrollWidth,
      cw,
      rows: new Set(rects.map((r) => Math.round(r.top))).size,
      outside: links.filter((a, i) => rects[i].left < -1 || rects[i].right > cw + 1).map((a) => a.textContent),
      clipped: links.filter((a) => a.scrollWidth > a.clientWidth + 1).map((a) => a.textContent),
      navClipped: ["hidden", "clip"].includes(getComputedStyle(document.querySelector("nav[aria-label='On this page']")!).overflowX),
    };
  });
  expect(m.rows, "nav wraps onto several rows").toBeGreaterThan(1);
  expect(m.outside).toEqual([]);
  expect(m.clipped).toEqual([]);
  expect(m.navClipped).toBe(false);
  expect(m.sw).toBeLessThanOrEqual(m.cw + 1);
});

for (const width of [390, 1440]) {
  test(`no page-level horizontal overflow at ${width} px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await open(page);
    for (const s of METHODS_SECTIONS) {
      await page.locator(`#${s.id}`).scrollIntoViewIfNeeded();
      const m = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }));
      expect(m.sw, `after ${s.id}`).toBeLessThanOrEqual(m.cw + 1);
    }
  });
}
