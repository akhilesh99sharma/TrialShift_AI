import { test as base, expect, type Locator, type Page } from "@playwright/test";
// Oracle helpers reuse the app's pure CSV parser and display formatter so the expected text is
// built the same way the page formats it. Values themselves always come from the served exports.
import { CARTO_HOSTS, stubCarto, type StubHits } from "./helpers/cartoStub";
import { parseCsv, num, fmt, distinct, type Table } from "../src/data/csv";
export { expect, num, fmt, distinct };
// Four pages (Req 25.3). `label` is the text of the header link.
export const ROUTES = [
  { id: "overview", label: "Overview" },
  { id: "map", label: "Climate Gap Map" },
  { id: "prediction", label: "Variety Prediction" },
  { id: "planner", label: "Trial Planner" },
] as const;

/** Old five-page hashes and the hash each one must become (Req 25.3). */
export const REDIRECTS = [
  { from: "where", to: /#\/map$/ },
  { from: "select", to: /#\/prediction$/ },
  { from: "next", to: /#\/planner$/ },
  { from: "methods", to: /#\/overview#data-and-methods$/ },
] as const;
/** The only external hosts the Showcase may contact (CARTO Positron style and tiles, Req 23.13). */
export const ALLOWED_HOSTS: string[] = [...CARTO_HOSTS];
export interface Problems {
  console: string[];
  page: string[];
  http: string[];
  /** Requests to a host outside the allow-list. These are aborted and fail the test. */
  external: string[];
  /** Requests to an approved CARTO host, all answered by the local stub (kept for the report). */
  allowed: string[];
  /** How many style and tile requests the stub answered, so a test can assert that the map asked for the basemap. */
  stub: StubHits;
}
/**
 * Every test records console errors, uncaught page errors, HTTP errors and every request that
 * leaves the local origin. The two CARTO hosts are answered by the local stub (`stubCarto`), so the default run is
 * offline (Req 26.8). Any other external request is aborted, and the test fails if one is seen.
 * A test that needs the basemap to fail adds `page.route(CARTO, (r) => r.abort())`, which wins over the stub.
 */
export const TOUR_KEY = "trialshift.tour.v1";
export const test = base.extend<{ problems: Problems; tourSeen: boolean }>({
  /**
   * The guided tour (task 26.4) opens on a first visit. The auto-use fixture below stores "done" under the tour key
   * before every page load, so existing checks and visual baselines never see it. A test that needs a first visit uses
   * `test.use({ tourSeen: false })`.
   */
  tourSeen: [true, { option: true }],
  problems: [
    async ({ page, context, baseURL, tourSeen }, use) => {
      if (tourSeen) {
        await context.addInitScript((key) => {
          try {
            window.localStorage.setItem(key, "done");
          } catch {
            /* storage unavailable */
          }
        }, TOUR_KEY);
      }
      const p: Problems = { console: [], page: [], http: [], external: [], allowed: [], stub: { style: 0, tiles: 0 } };
      const origin = new URL(baseURL as string).origin;
      // Registered first, so it is consulted last: whatever the stub does not answer and is not local is a violation.
      await context.route(
        (url) => url.origin !== origin && url.protocol !== "data:" && url.protocol !== "blob:",
        (route) => {
          p.external.push(route.request().url());
          return route.abort();
        },
      );
      await stubCarto(context, p.stub, (host) => p.allowed.push(host));
      page.on("console", (m) => {
        if (m.type() === "error") p.console.push(m.text());
      });
      page.on("pageerror", (e) => p.page.push(String(e)));
      page.on("response", (r) => {
        if (r.status() >= 400) p.http.push(`${r.status()} ${r.url()}`);
      });
      await use(p);
      expect(p.external, "requests to hosts outside the allow-list").toEqual([]);
    },
    { auto: true },
  ],
});
export async function ready(page: Page): Promise<void> {
  await expect(page.locator("#page-title")).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: /^Loading/ })).toHaveCount(0);
  await page.waitForLoadState("networkidle");
}
export async function open(page: Page, id: string): Promise<void> {
  await page.goto(`/#/${id}`);
  await ready(page);
}
const isMobile = (page: Page) => (page.viewportSize()?.width ?? 1280) < 768;
/** Switch route through the persistent nav, as a user would. The mobile nav sits behind "Open menu". */
export async function navTo(page: Page, label: string): Promise<void> {
  if (isMobile(page)) {
    await page.getByRole("button", { name: "Open menu" }).click();
    await page.getByRole("navigation", { name: "Sections (mobile)" }).getByRole("link", { name: label }).click();
  } else {
    await page.getByRole("navigation", { name: "Sections", exact: true }).getByRole("link", { name: label }).click();
  }
  await ready(page);
}
export async function getText(page: Page, path: string): Promise<string> {
  const res = await page.request.get(`/data/${path}`);
  expect(res.ok(), `fetch ${path}`).toBeTruthy();
  return res.text();
}
export async function getJson<T = unknown>(page: Page, path: string): Promise<T> {
  return JSON.parse(await getText(page, path)) as T;
}
export async function getCsv(page: Page, path: string): Promise<Table> {
  return parseCsv(await getText(page, path));
}
export function range(values: (number | null)[]): { min: number; max: number; n: number } | null {
  const v = values.filter((x): x is number => x !== null && Number.isFinite(x));
  if (v.length === 0) return null;
  return { min: Math.min(...v), max: Math.max(...v), n: v.length };
}
/** First number in a text such as "28.9%", "2.39 Mg/ha" or "35,808 records". */
export function leadingNumber(text: string): number {
  const m = /-?\d[\d,]*\.?\d*(?:e-?\d+)?/i.exec(text);
  if (!m) throw new Error(`no number in "${text}"`);
  return Number(m[0].replace(/,/g, ""));
}
/** Digits after the decimal point in a displayed number, for rounding the expected value the same way. */
export function decimalsOf(text: string): number {
  const m = /\.(\d+)/.exec(text.split(/[^\d.,]/).filter(Boolean)[0] ?? "");
  return m ? m[1].length : 0;
}
/**
 * Compare the map legend (MapPanel exposes data-legend-min and data-legend-max) with the
 * minimum and maximum of the data the map plots. The legend prints three significant figures, so
 * the comparison allows the matching relative rounding.
 */
export async function expectLegendMatches(
  page: Page,
  expected: { min: number; max: number } | null,
  context: string,
  scope: Page | ReturnType<Page["locator"]> = page,
): Promise<void> {
  const min = scope.locator("[data-legend-min]").first();
  const max = scope.locator("[data-legend-max]").first();
  if (expected === null) {
    await expect(scope.getByText("No values to plot").first(), context).toBeVisible();
    return;
  }
  await expect(min, context).toBeVisible();
  const close = (shown: string, want: number, what: string) => {
    const got = Number(shown.replace(/,/g, ""));
    const tol = Math.max(Math.abs(want) * 0.006, 1e-12);
    expect(Math.abs(got - want), `${context}: legend ${what} shows ${shown}, data ${want}`).toBeLessThanOrEqual(tol);
  };
  close((await min.innerText()).trim(), expected.min, "minimum");
  close((await max.innerText()).trim(), expected.max, "maximum");
}
export function onlyIgnorableConsole(p: Problems): string[] {
  // The browser logs every deliberate 404 in the missing-data tests as a console error.
  return p.console.filter((t) => !/Failed to load resource/.test(t));
}

/** A KpiCard (an `article`) by the start of its heading. */
export function kpi(scope: Page | Locator, label: RegExp | string): Locator {
  const h = typeof label === "string" ? new RegExp(`^${label.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}`) : label;
  return scope.locator("article").filter({ has: scope.getByRole("heading", { level: 3, name: h }) }).first();
}

/** The big figure of a KpiCard, trimmed. */
export async function kpiValue(scope: Page | Locator, label: RegExp | string): Promise<string> {
  const c = kpi(scope, label);
  await expect(c, `KPI card ${label}`).toBeVisible();
  return (await c.locator("span.tabular-nums").first().innerText()).trim();
}

/** Choose a radio option inside a labelled group (the visible label text is clicked, as a user would). */
export async function pick(page: Page | Locator, group: string | RegExp, option: string | RegExp): Promise<void> {
  const g = page.getByRole("group", typeof group === "string" ? { name: group, exact: true } : { name: group });
  await g.getByText(option, { exact: typeof option === "string" }).first().click();
}

/** Switch the viewport for one test (the 1440 checks run inside the 1280 project). */
export async function wide(page: Page, width = 1440, height = 900): Promise<void> {
  await page.setViewportSize({ width, height });
}

/** Trial Planner section tabs (tasks 22.1 and 22.3): the tab labels, in order. */
export const PLANNER_TABS = ["Ranked locations", "Coverage gain", "Cost what-if", "Past seasons", "Table and download"] as const;
/** Select a Planner tab by clicking it, as a user would, and wait for its panel. */
export async function plannerTab(page: Page, name: (typeof PLANNER_TABS)[number]): Promise<void> {
  await page.getByRole("tab", { name, exact: true }).click();
  await expect(page.getByRole("tabpanel", { name })).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: /^Loading/ })).toHaveCount(0);
}
/** The Planner tab ids used in `?tab=`. */
export const PLANNER_TAB_IDS = ["ranked", "coverage", "costs", "past", "table"] as const;
/** The views of a route that a per-page check has to cover: one per Planner tab, a single view for the other pages. */
export function views(routeId: string): (string | null)[] {
  return routeId === "planner" ? [...PLANNER_TAB_IDS] : [null];
}
/** Open a route, on a given Planner tab through the deep link `?tab=`. */
export async function openView(page: Page, routeId: string, view: string | null): Promise<void> {
  await page.goto(`/#/${routeId}${view ? `?tab=${view}` : ""}`);
  await ready(page);
}

/**
 * Open the optional "What if costs differ?" view of the Trial Planner (cost multipliers and budget slider, all
 * hypothetical). It is closed by default, so tests of the old controls call this first.
 */
export async function openWhatIf(page: Page): Promise<void> {
  const toggle = page.getByRole("button", { name: /^What if costs differ\?/ });
  if ((await toggle.getAttribute("aria-expanded")) !== "true") await toggle.click();
  await expect(toggle).toHaveAttribute("aria-expanded", "true");
  await expect(page.getByRole("slider", { name: /Budget/ })).toBeVisible();
}
