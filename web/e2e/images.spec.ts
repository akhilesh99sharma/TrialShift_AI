import { existsSync } from "node:fs";
import { join } from "node:path";
import type { Page } from "@playwright/test";
import sharp from "sharp";
import { ROUTES, expect, getJson, open, test } from "./helpers";

// Req 24.2, 24.4, 24.5, 24.6, 24.10, 24.11, 24.12: image checks for the four routes at 1280 and 375 px.
// Photographs come from web/public/img and are described by web/public/img/credits.json.

interface Credit {
  id: string;
  src: string;
  files: { file: string; width: number; height: number; bytes: number }[];
  alt: string;
  author: string;
  licence: string;
  licence_url: string;
  source_url: string;
}
interface Manifest {
  images: Credit[];
}

const PUBLIC_IMG = join(process.cwd(), "public", "img");
const WEIGHT_BUDGET = 1.5 * 1024 * 1024;

async function manifest(page: Page): Promise<Manifest> {
  return getJson<Manifest>(page, "../img/credits.json");
}

/** Scroll the whole page in steps so every lazy image below the fold is requested. */
async function scrollThrough(page: Page): Promise<void> {
  const h = await page.evaluate(() => document.documentElement.scrollHeight);
  const step = Math.max(300, (page.viewportSize()?.height ?? 720) - 100);
  for (let y = 0; y <= h; y += step) {
    await page.evaluate((top) => window.scrollTo(0, top), y);
    await page.waitForTimeout(60);
  }
  await page.waitForLoadState("networkidle");
  await page.evaluate(() => window.scrollTo(0, 0));
}

// ---------- alt text, credits, srcset and lazy loading ----------

for (const route of ROUTES) {
  test.describe(`${route.id} images`, () => {
    test("every photograph has alt (or is decorative and hidden), a credits.json entry and a file on disk", async ({ page }) => {
      const credits = (await manifest(page)).images;
      await open(page, route.id);
      const imgs = await page.locator("main img, header img, footer img").evaluateAll((els) =>
        els.map((e) => {
          const i = e as HTMLImageElement;
          return {
            src: i.getAttribute("src") ?? "",
            alt: i.getAttribute("alt"),
            hidden: i.closest("[aria-hidden='true']") !== null || i.getAttribute("role") === "presentation",
            photo: /(^|\/)img\/[^/]+\.(webp|avif|jpe?g)$/i.test(i.getAttribute("src") ?? ""),
          };
        }),
      );
      for (const i of imgs) {
        expect(i.alt, `img ${i.src} has an alt attribute`).not.toBeNull();
        if (i.alt === "") expect(i.hidden, `img ${i.src} with alt="" is aria-hidden`).toBe(true);
        if (!i.photo) {
          // Static publication figures (data/**/figures) are not photographs; they still need a meaningful alt.
          expect((i.alt ?? "").length, `figure ${i.src} has alt text`).toBeGreaterThan(10);
          continue;
        }
        const file = i.src.split("/").pop()!;
        const entry = credits.find((c) => c.files.some((f) => f.file === file));
        expect(entry, `${file} has a credits.json entry`).toBeDefined();
        expect(entry!.author.length).toBeGreaterThan(0);
        expect(entry!.licence.length).toBeGreaterThan(0);
        expect(entry!.source_url).toMatch(/^https:\/\//);
        expect(existsSync(join(PUBLIC_IMG, file)), `${file} exists in public/img`).toBe(true);
        if (i.alt !== "") expect(i.alt).toBe(entry!.alt);
      }
    });

    test("photographs use srcset with sizes and dimensions, and lazy-load below the fold", async ({ page }) => {
      await open(page, route.id);
      const imgs = await page.locator("img").evaluateAll((els) =>
        els
          .filter((e) => /(^|\/)img\/[^/]+\.webp$/i.test(e.getAttribute("src") ?? ""))
          .map((e) => {
            const i = e as HTMLImageElement;
            return {
              src: i.getAttribute("src") ?? "",
              srcset: i.getAttribute("srcset") ?? "",
              sizes: i.getAttribute("sizes") ?? "",
              width: i.getAttribute("width"),
              height: i.getAttribute("height"),
              loading: i.getAttribute("loading"),
              top: i.getBoundingClientRect().top + window.scrollY,
              vh: window.innerHeight,
            };
          }),
      );
      for (const i of imgs) {
        const candidates = i.srcset.split(",").map((s) => s.trim()).filter(Boolean);
        expect(candidates.length, `${i.src} srcset candidates`).toBeGreaterThanOrEqual(2);
        for (const c of candidates) expect(c, `${i.src} srcset width descriptor`).toMatch(/ \d+w$/);
        expect(i.sizes.length, `${i.src} sizes`).toBeGreaterThan(0);
        expect(Number(i.width), `${i.src} width`).toBeGreaterThan(0);
        expect(Number(i.height), `${i.src} height`).toBeGreaterThan(0);
        if (i.top >= i.vh) expect(i.loading, `${i.src} sits below the fold`).toBe("lazy");
      }
    });

    test("image requests stay on the local origin and total under 1.5 MB", async ({ page, baseURL }) => {
      const origin = new URL(baseURL as string).origin;
      const seen: { url: string; bytes: number }[] = [];
      page.on("response", async (r) => {
        if (r.request().resourceType() !== "image") return;
        const u = new URL(r.url());
        if (u.protocol === "data:" || u.protocol === "blob:") return;
        try {
          seen.push({ url: r.url(), bytes: (await r.body()).length });
        } catch {
          seen.push({ url: r.url(), bytes: 0 });
        }
      });
      await open(page, route.id);
      await scrollThrough(page);
      const external = seen.filter((s) => new URL(s.url).origin !== origin).map((s) => s.url);
      expect(external, "image requests that leave the local origin").toEqual([]);
      const local = seen.filter((s) => new URL(s.url).origin === origin);
      const total = local.reduce((a, s) => a + s.bytes, 0);
      expect(total, `image bytes on ${route.id}: ${(total / 1024).toFixed(0)} KB over ${local.length} requests`).toBeLessThan(WEIGHT_BUDGET);
    });

    test("img elements point only at the local origin", async ({ page, baseURL }) => {
      await open(page, route.id);
      const origin = new URL(baseURL as string).origin;
      const urls = await page.locator("img").evaluateAll((els) =>
        els.flatMap((e) => {
          const i = e as HTMLImageElement;
          const fromSet = (i.getAttribute("srcset") ?? "").split(",").map((s) => s.trim().split(/\s+/)[0]).filter(Boolean);
          return [i.currentSrc || i.src, ...fromSet.map((s) => new URL(s, document.baseURI).href)];
        }),
      );
      for (const u of urls) expect(new URL(u).origin, u).toBe(origin);
    });
  });
}

// ---------- credits block in the footer (Req 25.6) ----------

test("Credits: the #credits block (Methods view, moved out of the footer in task 9.5) lists every image in credits.json with author, licence and source link", async ({ page }) => {
  const { images } = await manifest(page);
  expect(images.length).toBeGreaterThanOrEqual(9);
  await page.goto("/#/overview#credits");
  const section = page.locator("#credits");
  await expect(section.getByRole("heading", { name: "Photo credits" })).toBeAttached();
  await expect(section.locator("li")).toHaveCount(images.length);
  for (const c of images) {
    const item = section.locator("li").filter({ has: page.locator(`a[href="${c.source_url}"]`) });
    await expect(item, `credit for ${c.id}`).toHaveCount(1);
    await expect(item).toContainText(c.author);
    await expect(item).toContainText(c.licence.replace(/\s*\(.*$/, ""));
    await expect(item.locator(`a[href="${c.source_url}"]`)).toHaveAttribute("rel", /noopener/);
  }
});
test("every credits.json entry has author, licence and an https source URL, and its files exist and stay in budget", async ({ page }) => {
  const { images } = await manifest(page);
  const limits: Record<number, number> = { 640: 80 * 1024, 1024: 160 * 1024, 1280: 200 * 1024, 1600: 300 * 1024 };
  for (const c of images) {
    expect(c.author.length, c.id).toBeGreaterThan(0);
    expect(c.licence.length, c.id).toBeGreaterThan(0);
    expect(c.source_url, c.id).toMatch(/^https:\/\//);
    expect(c.alt.length, c.id).toBeGreaterThan(10);
    expect(c.files.length, c.id).toBeGreaterThanOrEqual(2);
    for (const f of c.files) {
      expect(existsSync(join(PUBLIC_IMG, f.file)), f.file).toBe(true);
      if (limits[f.width]) expect(f.bytes, `${f.file} size`).toBeLessThanOrEqual(limits[f.width]);
    }
  }
});

// ---------- AA contrast of text over photographs ----------

interface Item {
  x: number;
  y: number;
  w: number;
  h: number;
  rgba: [number, number, number, number];
  large: boolean;
  icon: boolean;
  label: string;
}

const lin = (v: number) => {
  const s = v / 255;
  return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
};
const lum = (r: number, g: number, b: number) => 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
const ratio = (a: number, b: number) => (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);

test.describe("text over photographs meets WCAG AA", () => {
  // Reduced motion keeps entrance animations from fading text in while the scrim is sampled.
  test.use({ reducedMotion: "reduce" });
  for (const route of ROUTES) {
    test(`${route.id}: hero and banner text against the lightest and darkest pixel behind it`, async ({ page }) => {
      await open(page, route.id);
      await page.waitForTimeout(300);
      const contexts = page.locator("main :is(section, header):has(img[class*='absolute'])");
      const n = await contexts.count();
      if (n === 0) {
        // Phase 2 removed the photo banners and heroes (Requirements 14 and 22): the landing shows its photograph beside the text
        // and the tools show none. The intent of the check stays: no text may sit on top of a photograph.
        const overlaps = await page.evaluate(() => {
          const photos = Array.from(document.querySelectorAll("main img")).map((i) => i.getBoundingClientRect()).filter((r) => r.width > 40 && r.height > 40);
          const out: string[] = [];
          const walker = document.createTreeWalker(document.querySelector("main")!, NodeFilter.SHOW_TEXT);
          for (let t = walker.nextNode(); t; t = walker.nextNode()) {
            const el = t.parentElement;
            const text = (t.textContent ?? "").trim();
            if (!text || !el || el.closest(".sr-only, [role=tooltip], script, style")) continue;
            const range = document.createRange();
            range.selectNodeContents(t);
            for (const r of Array.from(range.getClientRects())) {
              if (r.width < 1 || r.height < 1) continue;
              for (const p of photos) {
                const w = Math.min(r.right, p.right) - Math.max(r.left, p.left);
                const h = Math.min(r.bottom, p.bottom) - Math.max(r.top, p.top);
                if (w > 1 && h > 1) out.push(text.slice(0, 40));
              }
            }
          }
          return out;
        });
        expect(overlaps, `${route.id}: text that overlaps a photograph`).toEqual([]);
        return;
      }
      const failures: string[] = [];
      let measured = 0;
      for (let k = 0; k < n; k++) {
        const ctx = contexts.nth(k);
        await ctx.scrollIntoViewIfNeeded();
        await expect.poll(() => ctx.locator("img").first().evaluate((i) => (i as HTMLImageElement).complete && (i as HTMLImageElement).naturalWidth > 0)).toBe(true);
        const items: Item[] = await ctx.evaluate((root) => {
          const box = root.getBoundingClientRect();
          const probe = document.createElement("canvas").getContext("2d", { willReadFrequently: true })!;
          const toRgba = (css: string): [number, number, number, number] => {
            probe.clearRect(0, 0, 1, 1);
            probe.fillStyle = "#000";
            probe.fillStyle = css;
            probe.fillRect(0, 0, 1, 1);
            const d = probe.getImageData(0, 0, 1, 1).data;
            return [d[0], d[1], d[2], d[3] / 255];
          };
          const out: Item[] = [];
          const push = (el: Element, rect: DOMRect, icon: boolean, text: string) => {
            if (rect.width < 1 || rect.height < 1) return;
            const cs = getComputedStyle(el);
            if (cs.visibility === "hidden" || cs.display === "none") return;
            const px = parseFloat(cs.fontSize);
            const bold = Number(cs.fontWeight) >= 700;
            const rgba = toRgba(icon ? cs.color : cs.color);
            out.push({
              x: rect.left - box.left,
              y: rect.top - box.top,
              w: rect.width,
              h: rect.height,
              rgba,
              large: px >= 24 || (px >= 18.66 && bold),
              icon,
              label: text.slice(0, 40),
            });
          };
          const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
          for (let t = walker.nextNode(); t; t = walker.nextNode()) {
            const text = (t.textContent ?? "").trim();
            const el = t.parentElement;
            if (!text || !el) continue;
            if (el.closest("[role=tooltip], .sr-only, script, style")) continue;
            const range = document.createRange();
            range.selectNodeContents(t);
            for (const r of Array.from(range.getClientRects())) push(el, r as DOMRect, false, text);
          }
          for (const svg of Array.from(root.querySelectorAll("svg"))) {
            if (svg.closest("[role=tooltip]")) continue;
            // Decorative patterns (aria-hidden, no interactive parent) are not UI components.
            if (!svg.closest("button, a")) continue;
            push(svg, svg.getBoundingClientRect(), true, "icon");
          }
          return out;
        });
        // Hide the foreground (text fill, icons) and capture what the foreground sits on: photo, scrim, glass chips.
        const style = await page.addStyleTag({
          content: `main :is(section, header):has(img[class*='absolute']) * { -webkit-text-fill-color: transparent !important; text-shadow: none !important; }
                    main :is(section, header):has(img[class*='absolute']) svg { visibility: hidden !important; }
                    body header:not(main header) { visibility: hidden !important; }`,
        });
        const buf = await ctx.screenshot({ animations: "disabled" });
        await style.evaluate((el) => el.remove());
        const { data, info } = await sharp(buf).removeAlpha().raw().toBuffer({ resolveWithObject: true });
        const scale = info.width / (await ctx.evaluate((e) => e.getBoundingClientRect().width));
        for (const it of items) {
          const x0 = Math.max(0, Math.floor(it.x * scale));
          const y0 = Math.max(0, Math.floor(it.y * scale));
          const x1 = Math.min(info.width, Math.ceil((it.x + it.w) * scale));
          const y1 = Math.min(info.height, Math.ceil((it.y + it.h) * scale));
          if (x1 <= x0 || y1 <= y0) continue;
          const px: [number, number, number][] = [];
          for (let y = y0; y < y1; y++)
            for (let x = x0; x < x1; x++) {
              const o = (y * info.width + x) * 3;
              px.push([data[o], data[o + 1], data[o + 2]]);
            }
          px.sort((a, b) => lum(...a) - lum(...b));
          const lo = px[Math.floor(px.length * 0.005)];
          const hi = px[Math.min(px.length - 1, Math.floor(px.length * 0.995))];
          const [fr, fg, fb, fa] = it.rgba;
          let worst = Infinity;
          for (const bg of [lo, hi]) {
            const mix = (f: number, b: number) => f * fa + b * (1 - fa);
            worst = Math.min(worst, ratio(lum(mix(fr, bg[0]), mix(fg, bg[1]), mix(fb, bg[2])), lum(...bg)));
          }
          const need = it.icon || it.large ? 3 : 4.5;
          measured++;
          if (worst < need) failures.push(`${route.id} "${it.label}" ${it.icon ? "icon" : "text"} ${worst.toFixed(2)}:1 < ${need}:1`);
        }
      }
      expect(measured, "measured text boxes").toBeGreaterThan(0);
      expect(failures).toEqual([]);
    });
  }
});

// ---------- reduced motion ----------

for (const route of ROUTES) {
  test(`${route.id}: with prefers-reduced-motion there are no running animations or transitions`, async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await open(page, route.id);
    await page.waitForTimeout(300);
    const running = await page.evaluate(() =>
      document
        .getAnimations()
        .filter((a) => a.playState === "running")
        .filter((a) => Number(a.effect?.getComputedTiming().duration ?? 0) > 1)
        .map((a) => (a as CSSAnimation).animationName ?? (a as CSSTransition).transitionProperty ?? "animation"),
    );
    expect(running).toEqual([]);
    const slow = await page.evaluate(() =>
      Array.from(document.querySelectorAll("main *, header *, footer *"))
        .filter((e) => {
          const s = getComputedStyle(e);
          const secs = (v: string) => Math.max(...v.split(",").map((x) => parseFloat(x) * (x.trim().endsWith("ms") ? 0.001 : 1)));
          return secs(s.transitionDuration) > 0.01 || secs(s.animationDuration) > 0.01;
        })
        .slice(0, 5)
        .map((e) => e.tagName.toLowerCase() + "." + String((e as HTMLElement).className).slice(0, 40)),
    );
    expect(slow).toEqual([]);
  });
}
