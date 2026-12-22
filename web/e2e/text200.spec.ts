import type { Page } from "@playwright/test";
import { expect, open, ROUTES, test } from "./helpers";
// Task 15.4 (Req 20): with the root font size at 200 percent no text is clipped in headers, nav, controls or cards,
// nothing scrolls sideways, and key elements do not overlap.
const VIEWS = [...ROUTES.map((r) => ({ name: r.id, id: r.id })), { name: "methods", id: "overview#data-and-methods" }];
async function clipped(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const out: string[] = [];
    const sel = "header *, nav *, button, a, label, select, input, h1, h2, h3, [class*=card] *, [class*=Card] *, li, p";
    document.querySelectorAll(sel).forEach((e) => {
      const el = e as HTMLElement;
      const s = getComputedStyle(el);
      if (el.closest(".sr-only") || s.display === "inline" || s.visibility === "hidden" || el.offsetParent === null) return;
      if (!(el.textContent ?? "").trim() || el.closest("[aria-hidden=true], canvas, .maplibregl-map, svg")) return;
      const clips = ["hidden", "clip"].includes(s.overflowX);
      if (clips && el.scrollWidth > el.clientWidth + 1 && s.textOverflow !== "")
        out.push(`${el.tagName.toLowerCase()}.${String(el.className).slice(0, 40)} "${(el.textContent ?? "").trim().slice(0, 20)}" ${el.scrollWidth}>${el.clientWidth}`);
      else if (clips && el.scrollHeight > el.clientHeight + 2 && s.height !== "auto" && el.clientHeight > 0)
        out.push(`${el.tagName.toLowerCase()}.${String(el.className).slice(0, 40)} "${(el.textContent ?? "").trim().slice(0, 20)}" h ${el.scrollHeight}>${el.clientHeight}`);
    });
    return out;
  });
}
async function overlaps(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const els = [...document.querySelectorAll("header a, header button, nav a, main h1, main h2, main button, main a, main select")]
      .map((e) => e as HTMLElement)
      // Content of a closed <details> is not rendered for the visitor, so it cannot overlap anything they see.
      .filter((e) => e.offsetParent !== null && (e.textContent ?? "").trim() && !e.closest("[aria-hidden=true]") && !e.closest("details:not([open]) > :not(summary)"));
    const out: string[] = [];
    const boxes = els.map((e) => e.getBoundingClientRect());
    for (let i = 0; i < els.length; i++)
      for (let j = i + 1; j < els.length; j++) {
        if (els[i].contains(els[j]) || els[j].contains(els[i])) continue;
        const a = boxes[i], b = boxes[j];
        const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        if (w > 2 && h > 2) out.push(`${(els[i].textContent ?? "").trim().slice(0, 18)} x ${(els[j].textContent ?? "").trim().slice(0, 18)}`);
      }
    return out.slice(0, 8);
  });
}
for (const v of VIEWS) {
  test(`${v.name}: no clipped text, sideways scroll or overlap at a 200% root font size`, async ({ page }) => {
    await page.goto(`/#/${v.id}`);
    await expect(page.locator("main h1").first()).toBeVisible();
    await page.waitForLoadState("networkidle");
    // Tailwind breakpoints are media queries in rem, which ignore a font-size override on <html>. From 768 px up a real
    // browser at 200% text size has a 384 px layout, so halve the viewport there; below 768 px set the root font size.
    const w = page.viewportSize()!.width;
    if (w >= 768) await page.setViewportSize({ width: Math.round(w / 2), height: page.viewportSize()!.height });
    else await page.addStyleTag({ content: "html{font-size:200% !important}" });
    await expect.poll(() => page.evaluate(() => { window.scrollTo(0, 0); return window.scrollY; })).toBe(0);
    await page.waitForTimeout(500);
    await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(0);
    const m = await page.evaluate(() => {
      const cw = document.documentElement.clientWidth;
      const wide = [...document.querySelectorAll("body *")]
        .filter((e) => e.getBoundingClientRect().right > cw + 1 && !e.parentElement?.closest(".overflow-x-auto, .maplibregl-map"))
        .map((e) => `${e.tagName.toLowerCase()}#${e.id}.${String(e.className).slice(0, 40)} ${Math.round(e.getBoundingClientRect().right)}`);
      return { sw: document.documentElement.scrollWidth, cw, wide: wide.slice(0, 6) };
    });
    expect(m.sw, `document scrollWidth, wide elements: ${m.wide.join(" | ")}`).toBeLessThanOrEqual(m.cw + 1);
    expect(await clipped(page), "clipped text containers").toEqual([]);
    expect(await overlaps(page), "overlapping key elements").toEqual([]);
  });
}
