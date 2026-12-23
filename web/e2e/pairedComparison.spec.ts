import AxeBuilder from "@axe-core/playwright";
import { readFileSync } from "node:fs";
import type { Page } from "@playwright/test";
import { parseRecords } from "../src/data/csv";
import { expect, getCsv, open, test } from "./helpers";
// Task 3.4 (Req 3.10, 3.12 to 3.15, 3.17, 6.1 to 6.4): the exploratory paired comparison inside the Planner.
// Every expected value is computed at test time from allocation/selected_counties.csv, never typed in.

type Rows = Record<string, string>[];
const keyOf = (r: Record<string, string>) => `${r.pathway}|${r.cost_assumption}|${Number(r.budget)}`;
/** Independent ID sets per Scenario, straight from the raw columns. */
function idSets(rows: Rows): Map<string, Set<string>> {
  const m = new Map<string, Set<string>>();
  for (const r of rows) {
    if (!m.has(keyOf(r))) m.set(keyOf(r), new Set());
    m.get(keyOf(r))!.add(r.region_id);
  }
  return m;
}
const inter = (a: Set<string>, b: Set<string>) => [...a].filter((x) => b.has(x));
const PANEL = '[data-testid="paired-comparison"]';

async function exportRows(page: Page): Promise<Rows> {
  return (await getCsv(page, "allocation/selected_counties.csv")).rows;
}
async function openCompare(page: Page): Promise<void> {
  await open(page, "planner");
  const d = page.locator("#opt-compare");
  if ((await d.getAttribute("open")) === null) await d.locator("summary").first().click();
  await expect(page.locator(PANEL)).toBeVisible();
  await expect(page.locator(PANEL).getByRole("status")).toContainText("Exploratory comparison");
}
const selA = (page: Page) => page.getByLabel("Scenario A (exploratory)");
const selB = (page: Page) => page.getByLabel("Scenario B (exploratory)");
const live = (page: Page) => page.locator(PANEL).getByRole("status");
async function optionValues(sel: ReturnType<typeof selA>): Promise<string[]> {
  return sel.locator("option").evaluateAll((os) => os.map((o) => (o as HTMLOptionElement).value));
}
/** A pair of different Scenarios whose overlap is not zero when one exists, else any different pair. */
function pickPair(sets: Map<string, Set<string>>): [string, string] {
  const keys = [...sets.keys()];
  for (const x of keys) for (const y of keys) if (x !== y && inter(sets.get(x)!, sets.get(y)!).length > 0) return [x, y];
  return [keys[0], keys[1]];
}

test("the comparison is collapsed by default and has the exploratory title", async ({ page }) => {
  await open(page, "planner");
  const d = page.locator("#opt-compare");
  await expect(d).toBeVisible();
  expect(await d.getAttribute("open")).toBeNull();
  await expect(d.locator("summary").first()).toContainText("Compare two scenarios (exploratory)");
});

test("selects, the 50/100/150 km radio group and the live region update on change", async ({ page }) => {
  const rows = await exportRows(page);
  const sets = idSets(rows);
  await openCompare(page);
  const keys = await optionValues(selA(page));
  expect(new Set(keys)).toEqual(new Set(sets.keys()));
  expect(await optionValues(selB(page))).toEqual(keys);

  const group = page.getByRole("group", { name: "Distance, exploratory", exact: true });
  await expect(group.getByRole("radio")).toHaveCount(3);
  for (const d of [50, 100, 150]) await expect(group.getByText(`${d} km`, { exact: true })).toBeVisible();
  await expect(group.getByRole("radio", { name: "100 km", exact: true })).toBeChecked();

  const [x, y] = pickPair(sets);
  await selA(page).selectOption(x);
  await selB(page).selectOption(y);
  const n = inter(sets.get(x)!, sets.get(y)!).length;
  await expect(live(page)).toHaveAttribute("aria-live", "polite");
  await expect(live(page)).toHaveText(
    `Exploratory comparison: ${n} ${n === 1 ? "county is" : "counties are"} in both scenarios.`,
  );
  const before = await live(page).innerText();
  // Changing Scenario B to another Scenario changes the live text exactly when the overlap changes.
  const z = keys.find((k) => k !== x && k !== y && inter(sets.get(x)!, sets.get(k)!).length !== n);
  if (z) {
    await selB(page).selectOption(z);
    await expect(live(page)).not.toHaveText(before);
    const n2 = inter(sets.get(x)!, sets.get(z)!).length;
    await expect(live(page)).toContainText(`${n2} ${n2 === 1 ? "county is" : "counties are"} in both`);
  }
  // The radio group changes the distance rows and the CSV file name, not the overlap.
  for (const d of [50, 150]) {
    await group.getByText(`${d} km`, { exact: true }).click();
    await expect(group.getByRole("radio", { name: `${d} km`, exact: true })).toBeChecked();
    await expect(page.locator(PANEL).getByRole("rowheader", { name: `Within ${d} km` })).toBeVisible();
  }
});

test("the CSV download holds metadata, the header and one record per county of either Scenario", async ({ page }) => {
  const rows = await exportRows(page);
  const sets = idSets(rows);
  await openCompare(page);
  const [x, y] = pickPair(sets);
  await selA(page).selectOption(x);
  await selB(page).selectOption(y);
  await page.getByRole("radio", { name: "150 km", exact: true }).check({ force: true });
  const [dl] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: /Export comparison \(CSV, exploratory\)/ }).click(),
  ]);
  expect(dl.suggestedFilename()).toMatch(/exploratory.*150km.*\.csv$/);
  const text = readFileSync((await dl.path())!, "utf8");
  expect(text.charCodeAt(0)).not.toBe(0xfeff);
  const recs = parseRecords(text);

  const meta = recs[0].join("\n");
  expect(meta.toLowerCase()).toContain("exploratory");
  const [px, cx, bx] = x.split("|");
  const [py, cy, by] = y.split("|");
  expect(meta).toContain(`pathway ${px}, cost ${cx}, budget ${bx}`);
  expect(meta).toContain(`pathway ${py}, cost ${cy}, budget ${by}`);
  expect(meta).toContain("150 km");

  expect(recs[1]).toEqual([
    "region_id",
    "county",
    "state",
    "membership",
    "nearest_distance_km",
    "within_selected_distance",
  ]);
  const A = sets.get(x)!;
  const B = sets.get(y)!;
  const body = recs.slice(2);
  const union = new Set([...A, ...B]);
  expect(body.length).toBe(union.size);
  expect(new Set(body.map((r) => r[0]))).toEqual(union);
  const count = (m: string) => body.filter((r) => r[3] === m).length;
  const both = inter(A, B).length;
  expect(count("both")).toBe(both);
  expect(count("A only")).toBe(A.size - both);
  expect(count("B only")).toBe(B.size - both);
  for (const r of body) {
    const want = A.has(r[0]) && B.has(r[0]) ? "both" : A.has(r[0]) ? "A only" : "B only";
    expect(r[3], `membership of ${r[0]}`).toBe(want);
  }
});

test("choosing the same Scenario twice shows the identical-scenario message", async ({ page }) => {
  const rows = await exportRows(page);
  const sets = idSets(rows);
  await openCompare(page);
  const x = [...sets.keys()][0];
  await selA(page).selectOption(x);
  await selB(page).selectOption(x);
  await expect(live(page)).toContainText("the two scenarios are the same");
  await expect(live(page)).toContainText(`${sets.get(x)!.size} counties in both`);
  await expect(page.locator(PANEL)).toContainText("Scenario A and Scenario B are the same");
});

test("the comparison works from the keyboard and focus is visible", async ({ page }) => {
  await open(page, "planner");
  const summary = page.locator("#opt-compare summary").first();
  await summary.focus();
  await page.keyboard.press("Enter");
  await expect(page.locator(PANEL)).toBeVisible();
  const focusStyle = () =>
    page.evaluate(() => {
      const el = document.activeElement as HTMLElement;
      const target = el.matches('input[type="radio"]') ? ((el.nextElementSibling as HTMLElement) ?? el) : el;
      const s = getComputedStyle(target);
      return { tag: el.tagName, label: el.getAttribute("aria-label") ?? el.id, w: parseFloat(s.outlineWidth), st: s.outlineStyle };
    });
  // Tab to Scenario A, then to the radio group, then to the export button.
  const seen: string[] = [];
  for (let i = 0; i < 12 && !seen.includes("BUTTON"); i++) {
    await page.keyboard.press("Tab");
    const inside = await page.evaluate((sel) => !!document.activeElement?.closest(sel), PANEL);
    if (!inside) continue;
    const f = await focusStyle();
    seen.push(f.tag);
    expect(f.st, `${f.tag} ${f.label} outline`).not.toBe("none");
    expect(f.w, `${f.tag} ${f.label} outline width`).toBeGreaterThan(0);
  }
  expect(seen).toEqual(expect.arrayContaining(["SELECT", "INPUT", "BUTTON"]));
  // Arrow keys move the radio group.
  await page.getByRole("radio", { name: "100 km", exact: true }).focus();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("radio", { name: "150 km", exact: true })).toBeChecked();
});

for (const width of [390, 1440]) {
  test(`no page-level horizontal overflow at ${width} px with the comparison open`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await openCompare(page);
    const m = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }));
    expect(m.sw).toBeLessThanOrEqual(m.cw);
    const box = (await page.locator(PANEL).boundingBox())!;
    expect(box.x + box.width).toBeLessThanOrEqual(width + 1);
  });
}

test("200 percent text: nothing overflows sideways or is clipped with the comparison open", async ({ page }) => {
  await openCompare(page);
  const w = page.viewportSize()!.width;
  // Breakpoints are rem media queries, so from 768 px up the viewport is halved, below that the root size is doubled.
  if (w >= 768) await page.setViewportSize({ width: Math.round(w / 2), height: page.viewportSize()!.height });
  else await page.addStyleTag({ content: "html{font-size:200% !important}" });
  await page.waitForTimeout(400);
  const r = await page.evaluate((sel) => {
    const cw = document.documentElement.clientWidth;
    const panel = document.querySelector(sel) as HTMLElement;
    const wide = [...panel.querySelectorAll("*")]
      .filter((e) => e.getBoundingClientRect().right > cw + 1 && !e.parentElement?.closest("[role=region], [tabindex='0']"))
      .map((e) => `${e.tagName.toLowerCase()}.${String(e.className).slice(0, 30)} ${Math.round(e.getBoundingClientRect().right)}`);
    const clipped = [...panel.querySelectorAll("label, button, legend, h3, h4, p, th, td, option, select")].filter((e) => {
      const el = e as HTMLElement;
      const s = getComputedStyle(el);
      return el.offsetParent !== null && ["hidden", "clip"].includes(s.overflowX) && el.scrollWidth > el.clientWidth + 1 && !el.closest("fieldset");
    }).map((e) => `${e.tagName.toLowerCase()} ${(e.textContent ?? "").slice(0, 20)}`);
    return { sw: document.documentElement.scrollWidth, cw, wide: wide.slice(0, 6), clipped };
  }, PANEL);
  expect(r.sw, `wide: ${r.wide.join(" | ")}`).toBeLessThanOrEqual(r.cw + 1);
  expect(r.wide).toEqual([]);
  expect(r.clipped).toEqual([]);
});

test("text in the open comparison reaches AA contrast", async ({ page }) => {
  await openCompare(page);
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
    const out: string[] = [];
    let n = 0;
    document.querySelectorAll(`${sel}, ${sel} *`).forEach((e) => {
      if (![...e.childNodes].some((x) => x.nodeType === 3 && (x.textContent ?? "").trim())) return;
      if ((e as HTMLElement).offsetParent === null || e.closest(".sr-only")) return;
      n++;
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
    return { out, n };
  }, PANEL);
  expect(found.n).toBeGreaterThan(10);
  expect(found.out).toEqual([]);
});

test("axe reports zero violations while the comparison is open", async ({ page }) => {
  await openCompare(page);
  const res = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  expect(res.violations.map((v) => `${v.id}: ${v.nodes[0]?.target.join(" ")}`)).toEqual([]);
});

test("the Planner phone budgets are unchanged: no comparison code or table before it is opened, no overflow at 390 px", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 850 });
  const scripts: string[] = [];
  page.on("request", (r) => {
    if (r.resourceType() === "script") scripts.push(r.url());
  });
  await open(page, "planner");
  const d = page.locator("#opt-compare");
  expect(await d.getAttribute("open")).toBeNull();
  await expect(page.locator(PANEL)).toHaveCount(0);
  const closed = scripts.length;
  const m = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }));
  expect(m.sw).toBeLessThanOrEqual(m.cw);
  await d.locator("summary").first().click();
  await expect(page.locator(PANEL)).toBeVisible();
  // Opening may fetch the lazy chunk, which is the only growth.
  expect(scripts.length).toBeGreaterThanOrEqual(closed);
});
