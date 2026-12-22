import sharp from "sharp";
import type { Page } from "@playwright/test";
import { expect, open, test } from "./helpers";
// Task 15.3 (Req 24): AA contrast from computed colours for text over the landing photo and in the dark sources band.
const lin = (c: number) => ((c /= 255) <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const lum = (r: number, g: number, b: number) => 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
const ratio = (a: number, b: number) => (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
const rgb = (css: string) => (css.match(/[\d.]+/g) ?? []).slice(0, 3).map(Number) as [number, number, number];
const needed = (px: number, weight: number) => (px >= 24 || (px >= 18.66 && weight >= 700) ? 3 : 4.5);
test("landing hero text reaches AA against the lightest and darkest pixel of the photo and scrim behind it", async ({ page }) => {
  // The landing photo is full-bleed and fades to white under the text column, so text may overlap the photo box.
  // Each text element is checked against the rendered pixels behind it, with its own text made transparent.
  await open(page, "overview");
  const hero = page.locator("main section[aria-labelledby=page-title]");
  await expect(hero.locator("img").first()).toBeVisible();
  await expect.poll(() => hero.locator("img").first().evaluate((i) => (i as HTMLImageElement).complete && (i as HTMLImageElement).naturalWidth > 0)).toBe(true);
  await expect(hero.locator(".scrim")).toHaveCount(1);
  const meta = await hero.evaluate((root) =>
    [...root.querySelectorAll("h1, p, a, span")]
      .filter((e) => [...e.childNodes].some((n) => n.nodeType === 3 && (n.textContent ?? "").trim()) && !e.closest("[aria-hidden=true]"))
      .map((e, i) => {
        const s = getComputedStyle(e);
        e.setAttribute("data-hc", String(i));
        // An element with its own opaque background (the primary button) is measured inside its padding box, so the
        // anti-aliased rounded corners, which show the page behind, do not count as the text background.
        const bg = (s.backgroundColor.match(/[\d.]+/g) ?? []).map(Number);
        const boxed = (bg.length >= 3 && (bg.length === 3 || bg[3] > 0.01)) || parseFloat(s.borderTopWidth) > 0;
        const h = e.getBoundingClientRect().height;
        // A control with its own fill or border is measured inside the border and the rounded ends (pill buttons).
        const inset = boxed ? { x: Math.max(4, Math.min(parseFloat(s.borderTopLeftRadius) || 0, h / 2)), y: 4 } : { x: 0, y: 0 };
        return { i, inset, fg: s.color, px: parseFloat(s.fontSize), w: Number(s.fontWeight), label: (e.textContent ?? "").trim().slice(0, 30) };
      }),
  );
  expect(meta.length, "hero text elements measured").toBeGreaterThanOrEqual(6);
  await page.addStyleTag({ content: "[data-hc]{color:transparent!important;-webkit-text-fill-color:transparent!important;text-decoration-color:transparent!important;text-shadow:none!important}" });
  const found: string[] = [];
  for (const m of meta) {
    const box = page.locator(`[data-hc="${m.i}"]`).first();
    if (!(await box.isVisible())) continue;
    await box.scrollIntoViewIfNeeded();
    const b = (await box.boundingBox())!;
    const clip = { x: b.x + m.inset.x, y: b.y + m.inset.y, width: b.width - 2 * m.inset.x, height: b.height - 2 * m.inset.y };
    const { data, info } = await sharp(await page.screenshot({ clip })).removeAlpha().raw().toBuffer({ resolveWithObject: true });
    const fg = lum(...rgb(m.fg));
    let worst = Infinity;
    for (let p = 0; p < info.width * info.height; p++) worst = Math.min(worst, ratio(fg, lum(data[p * 3], data[p * 3 + 1], data[p * 3 + 2])));
    if (worst < needed(m.px, m.w)) found.push(`${m.label}: ${worst.toFixed(2)} < ${needed(m.px, m.w)}`);
  }
  expect(found).toEqual([]);
});
test("text over any photo banner reaches AA against the lightest pixel behind it", async ({ page }) => {
  const found: string[] = [];
  for (const id of ["overview", "map", "prediction", "planner"]) {
    await open(page, id);
    const meta = await page.evaluate(() =>
      [...document.querySelectorAll("main .scrim")].flatMap((scrim) =>
        [...(scrim.parentElement?.querySelectorAll("h1, h2, p, a, span") ?? [])]
          .filter((e) => (e.textContent ?? "").trim() && e.children.length === 0 && !e.closest("[aria-hidden=true]"))
          .map((e, i) => {
            const s = getComputedStyle(e);
            e.setAttribute("data-ct", String(i));
            return { i, fg: s.color, px: parseFloat(s.fontSize), w: Number(s.fontWeight), label: (e.textContent ?? "").trim().slice(0, 30) };
          }),
      ),
    );
    if (meta.length === 0) continue;
    await page.addStyleTag({ content: "[data-ct]{color:transparent!important;text-shadow:none!important}" });
    for (const m of meta) {
      const box = page.locator(`[data-ct="${m.i}"]`).first();
      if (!(await box.isVisible())) continue;
      const { data, info } = await sharp(await box.screenshot()).removeAlpha().raw().toBuffer({ resolveWithObject: true });
      const fg = lum(...rgb(m.fg));
      let worst = Infinity;
      for (let p = 0; p < info.width * info.height; p++) worst = Math.min(worst, ratio(fg, lum(data[p * 3], data[p * 3 + 1], data[p * 3 + 2])));
      if (worst < needed(m.px, m.w)) found.push(`${id} ${m.label}: ${worst.toFixed(2)} < ${needed(m.px, m.w)}`);
    }
  }
  expect(found).toEqual([]);
});
async function contrastIn(page: Page, selector: string): Promise<string[]> {
  return page.evaluate((sel) => {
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
    document.querySelectorAll(`${sel} *`).forEach((e) => {
      if (![...e.childNodes].some((n) => n.nodeType === 3 && (n.textContent ?? "").trim())) return;
      const s = getComputedStyle(e);
      const fg = parse(s.color);
      const a = fg.length > 3 ? fg[3] : 1;
      const bg = bgOf(e);
      const mix = [0, 1, 2].map((k) => fg[k] * a + bg[k] * (1 - a));
      const y1 = Y(mix), y2 = Y(bg);
      const r = (Math.max(y1, y2) + 0.05) / (Math.min(y1, y2) + 0.05);
      const px = parseFloat(s.fontSize), w = Number(s.fontWeight);
      const need = px >= 24 || (px >= 18.66 && w >= 700) ? 3 : 4.5;
      if (r < need) out.push(`${e.tagName.toLowerCase()} "${(e.textContent ?? "").trim().slice(0, 24)}" ${r.toFixed(2)} < ${need}`);
    });
    return out;
  }, selector);
}
test("text in the landing sources band reaches AA", async ({ page }) => {
  await open(page, "overview");
  await expect(page.locator("#sources")).toBeVisible();
  expect(await contrastIn(page, "#sources")).toEqual([]);
});
