import AxeBuilder from "@axe-core/playwright";
import type { Locator, Page } from "@playwright/test";
import { modelName } from "../src/pages/prediction/data";
import { expect, getCsv, open, test, wide } from "./helpers";
// Task 4.4 (Req 4.7, 4.8, 4.12 to 4.14, 6.1 to 6.3): "How far is each model from the ridge baseline?" inside the Uncertainty disclosure.
// Every expected value is read at test time from paired_uncertainty_site_clustered.csv and filtered to reference ridge,
// plot_weighted, primary. No result number is typed in.

type Row = { model: string; mae: string; ref: string; diff: string; lo: string; hi: string; sites: string; draws: string; verdict: string };

const f3 = (s: string): string => Number(s).toFixed(3);
/** Same rule as the page: three decimals, explicit plus sign, a zero without a sign. */
const signed = (s: string): string => {
  const v = Number(s);
  const t = v.toFixed(3);
  return Number(t) === 0 ? "0.000" : v > 0 ? `+${t}` : t;
};

async function exportRows(page: Page): Promise<Row[]> {
  const t = await getCsv(page, "paired_uncertainty_site_clustered.csv");
  return t.rows
    .filter((r) => r.reference === "ridge" && r.weighting === "plot_weighted" && (r.partition === undefined || r.partition === "primary"))
    .map((r) => ({
      model: r.model,
      mae: r.mae_model,
      ref: r.mae_reference,
      diff: r.mean_difference,
      lo: r.ci_low,
      hi: r.ci_high,
      sites: r.n_sites,
      draws: r.n_valid_draws,
      verdict: r.verdict,
    }));
}

const PANEL = "#ridge-difference";
async function openRidge(page: Page): Promise<Locator> {
  await open(page, "prediction");
  const d = page.locator("#uncertainty");
  if ((await d.getAttribute("open")) === null) await d.locator("summary").first().click();
  const panel = page.locator(PANEL);
  await expect(panel).toBeVisible();
  return panel;
}
/** The visible rows: table rows from 768 px up, stacked cards below. Both are in export order. */
const rowsOf = (panel: Locator): Locator => panel.locator("tbody tr:visible, [data-stacked-card]:visible");
const svgOf = (panel: Locator): Locator => panel.locator('svg[data-testid="ridge-intervals"]');
const flat = (s: string): string => s.replace(/\s+/g, " ").trim();

test("the export has ridge rows to compare", async ({ page }) => {
  const rows = await exportRows(page);
  expect(rows.length).toBeGreaterThan(0);
  expect(new Set(rows.map((r) => r.model)).size).toBe(rows.length);
});

test("the table and the graphic show the same difference and interval for every model, and both match the export", async ({ page }) => {
  const rows = await exportRows(page);
  const panel = await openRidge(page);
  const label = (await svgOf(panel).getAttribute("aria-label")) ?? "";
  const list = rowsOf(panel);
  await expect(list).toHaveCount(rows.length);
  for (const [i, r] of rows.entries()) {
    const text = flat(await list.nth(i).innerText());
    const d = signed(r.diff);
    const interval = `${signed(r.lo)} to ${signed(r.hi)}`;
    expect(text, `${r.model} name`).toContain(modelName(r.model));
    expect(text, `${r.model} difference`).toContain(d);
    expect(text, `${r.model} interval`).toContain(interval);
    expect(text, `${r.model} model MAE`).toContain(f3(r.mae));
    expect(text, `${r.model} ridge MAE`).toContain(f3(r.ref));
    expect(label, `${r.model} graphic`).toContain(`${modelName(r.model)}: difference ${d}, interval ${interval}`);
    // The per-model tooltip text of the graphic carries the same values.
    await expect(svgOf(panel).locator("title", { hasText: `${modelName(r.model)}: difference ${d}, interval ${interval}` })).toHaveCount(1);
  }
});

test("the verdict text of every row matches the export", async ({ page }) => {
  const rows = await exportRows(page);
  const panel = await openRidge(page);
  const list = rowsOf(panel);
  for (const [i, r] of rows.entries()) expect(flat(await list.nth(i).innerText()), r.model).toContain(r.verdict);
});

test("the zero line is labelled and the visible text names the comparison, the bootstrap, n_sites and n_valid_draws", async ({ page }) => {
  const rows = await exportRows(page);
  const panel = await openRidge(page);
  await expect(svgOf(panel).locator("text", { hasText: "0 = same error as ridge" })).toHaveCount(1);
  const basis = flat(await panel.getByTestId("ridge-diff-basis").innerText());
  expect(basis).toMatch(/ridge/i);
  expect(basis).toMatch(/plot-weighted/i);
  expect(basis).toMatch(/primary/i);
  expect(basis).toMatch(/site-clustered bootstrap/i);
  const counts = (xs: string[]) => [...new Set(xs.map(Number))].sort((a, b) => a - b).map((n) => n.toLocaleString("en-US")).join(", ");
  expect(basis).toContain(`Sites: ${counts(rows.map((r) => r.sites))}`);
  expect(basis).toContain(`Valid bootstrap draws: ${counts(rows.map((r) => r.draws))}`);
});

test("the 2023 Test_Year_Result claim is still visible on the page", async ({ page }) => {
  await openRidge(page);
  const claim = page.getByTestId("benchmark-claims").getByText("the 2023 holdout");
  await expect(claim.first()).toBeVisible();
});

test("axe reports zero violations with the Uncertainty disclosure open", async ({ page }) => {
  await openRidge(page);
  const res = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  expect(res.violations.map((v) => `${v.id}: ${v.nodes[0]?.target.join(" ")}`)).toEqual([]);
});

for (const width of [390, 1440]) {
  test(`no page-level horizontal overflow at ${width} px with the section open`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    const panel = await openRidge(page);
    const m = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }));
    expect(m.sw).toBeLessThanOrEqual(m.cw);
    const box = (await panel.boundingBox())!;
    expect(box.x + box.width).toBeLessThanOrEqual(width + 1);
    const g = (await svgOf(panel).boundingBox())!;
    expect(g.x + g.width).toBeLessThanOrEqual(width + 1);
  });
}

test("200 percent text: the table region scrolls or stacks, with nothing clipped", async ({ page }) => {
  const panel = await openRidge(page);
  const w = page.viewportSize()!.width;
  // Breakpoints are rem media queries: from 768 px up the viewport is halved, below that the root size is doubled.
  if (w >= 768) await page.setViewportSize({ width: Math.round(w / 2), height: page.viewportSize()!.height });
  else await page.addStyleTag({ content: "html{font-size:200% !important}" });
  await page.waitForTimeout(400);
  await expect(panel).toBeVisible();
  const r = await page.evaluate((sel) => {
    const root = document.querySelector(sel) as HTMLElement;
    const cw = document.documentElement.clientWidth;
    const region = root.querySelector("[role=region]") as HTMLElement | null;
    const regionShown = !!region && region.offsetParent !== null;
    // Anything visible must stay inside the panel box, which clips its overflow. The table region is allowed to scroll inside itself.
    // The provenance popover text is visually hidden by the shared Popover component and is not measured.
    const pr = root.getBoundingClientRect();
    const outside = [...root.querySelectorAll("*")]
      .filter((e) => !e.closest(".sr-only, [role=tooltip], [role=dialog]") && getComputedStyle(e).position !== "absolute")
      .filter((e) => (e as HTMLElement).offsetParent !== null || e.namespaceURI !== "http://www.w3.org/1999/xhtml")
      .filter((e) => e.getBoundingClientRect().width > 0 && e.getBoundingClientRect().right > pr.right + 1)
      .filter((e) => !(regionShown && region!.contains(e)))
      .map((e) => `${e.tagName.toLowerCase()} ${Math.round(e.getBoundingClientRect().right)}>${Math.round(pr.right)}`);
    const clipped = [...root.querySelectorAll("p, dd, dt, h2, h3, li, th, td, caption, span")].filter((e) => {
      const el = e as HTMLElement;
      const s = getComputedStyle(el);
      return el.offsetParent !== null && !el.closest("[role=tooltip]") && ["hidden", "clip"].includes(s.overflowX) && el.scrollWidth > el.clientWidth + 1;
    }).map((e) => `${e.tagName.toLowerCase()} ${(e.textContent ?? "").slice(0, 20)}`);
    const regionOverflow = regionShown ? { scrolls: region!.scrollWidth > region!.clientWidth, overflowX: getComputedStyle(region!).overflowX } : null;
    return { sw: document.documentElement.scrollWidth, cw, outside: outside.slice(0, 6), clipped, regionShown, regionOverflow };
  }, PANEL);
  expect(r.outside).toEqual([]);
  expect(r.clipped).toEqual([]);
  // A table that is still shown must be able to scroll sideways when it does not fit.
  if (r.regionShown) expect(r.regionOverflow!.overflowX).toBe("auto");
  else await expect(rowsOf(panel).first()).toBeVisible();
  // The graphic stays inside the panel. (At 200 percent on a phone the page itself is wider than the window because of the model-comparison table above; that overflow is not in this panel.)
  const g = (await svgOf(panel).boundingBox())!;
  const p = (await panel.boundingBox())!;
  expect(g.x + g.width).toBeLessThanOrEqual(p.x + p.width + 1);
});

test("text and graphic marks of the open section reach AA contrast", async ({ page }) => {
  const panel = await openRidge(page);
  await expect(svgOf(panel)).toBeVisible();
  const found = await page.evaluate((sel) => {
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
    const ratio = (fg: number[], bg: number[]) => {
      const a = fg.length > 3 ? fg[3] : 1;
      const mix = [0, 1, 2].map((k) => fg[k] * a + bg[k] * (1 - a));
      const y1 = Y(mix), y2 = Y(bg);
      return (Math.max(y1, y2) + 0.05) / (Math.min(y1, y2) + 0.05);
    };
    const out: string[] = [];
    let text = 0, marks = 0;
    const root = document.querySelector(sel)!;
    root.querySelectorAll("*").forEach((e) => {
      const el = e as HTMLElement;
      if (e.closest("svg")) return;
      if (![...e.childNodes].some((x) => x.nodeType === 3 && (x.textContent ?? "").trim())) return;
      if (el.offsetParent === null || e.closest(".sr-only")) return;
      text++;
      const s = getComputedStyle(el);
      const px = parseFloat(s.fontSize), w = Number(s.fontWeight);
      const need = px >= 24 || (px >= 18.66 && w >= 700) ? 3 : 4.5;
      const r = ratio(parse(s.color), bgOf(el));
      if (r < need) out.push(`${e.tagName.toLowerCase()} "${(e.textContent ?? "").trim().slice(0, 24)}" ${r.toFixed(2)} < ${need}`);
    });
    // SVG: the graphic sits on a white rect. Text is held to 4.5:1, strokes and fills of marks to 3:1.
    const svg = root.querySelector('svg[data-testid="ridge-intervals"]')!;
    const white = [255, 255, 255];
    svg.querySelectorAll("text").forEach((t) => {
      text++;
      const s = getComputedStyle(t);
      const r = ratio(parse(s.fill), white);
      if (r < 4.5) out.push(`svg text "${(t.textContent ?? "").slice(0, 24)}" ${r.toFixed(2)} < 4.5`);
    });
    svg.querySelectorAll("line, circle").forEach((m) => {
      marks++;
      const s = getComputedStyle(m);
      const paint = m.tagName === "circle" ? s.fill : s.stroke;
      const r = ratio(parse(paint), white);
      if (r < 3) out.push(`svg ${m.tagName} ${paint} ${r.toFixed(2)} < 3`);
    });
    return { out, text, marks };
  }, PANEL);
  expect(found.text).toBeGreaterThan(8);
  expect(found.marks).toBeGreaterThan(4);
  expect(found.out).toEqual([]);
});

test("keyboard: the scroll region is focusable and shows a visible focus indicator", async ({ page }) => {
  await wide(page, 1280, 900);
  const panel = await openRidge(page);
  const region = panel.getByRole("region", { name: /scrollable table/ });
  await expect(region).toBeVisible();
  await expect(region).toHaveAttribute("tabindex", "0");
  // Reach it with Tab, as a keyboard user would, starting from the last focusable control before the table.
  await panel.getByTestId("ridge-diff-basis").evaluate((el) => {
    el.setAttribute("tabindex", "-1");
    (el as HTMLElement).focus();
  });
  for (let i = 0; i < 6; i++) {
    await page.keyboard.press("Tab");
    if (await region.evaluate((el) => el === document.activeElement)) break;
  }
  await expect(region).toBeFocused();
  const s = await region.evaluate((el) => {
    const c = getComputedStyle(el);
    return { st: c.outlineStyle, w: parseFloat(c.outlineWidth), shadow: c.boxShadow };
  });
  const visible = (s.st !== "none" && s.w > 0) || (s.shadow !== "none" && s.shadow !== "");
  expect(visible, JSON.stringify(s)).toBe(true);
});
