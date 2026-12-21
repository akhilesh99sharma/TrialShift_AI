import { test as base, expect, type Locator, type Page } from "@playwright/test";
// Oracle helpers reuse the app's pure CSV parser and display formatter so the expected text is
// built the same way the page formats it. Values themselves always come from the served exports.
import { CARTO_HOSTS, stubCarto, type StubHits } from "./helpers/cartoStub";
import { parseCsv, num, fmt, distinct, type Table } from "../src/data/csv";
export { expect, num, fmt, distinct };
// Four pages (Req 25.3). `label` is the text of the header link.
export const ROUTES = [
  { id: "overview", label: "Overview" },
  { id: "map", label: "Climate map" },
  { id: "prediction", label: "Yield benchmark" },
  { id: "planner", label: "Trial planner" },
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
export const test = base.extend<{ problems: Problems }>({
  // The Tour never opens by itself, so the default run stores nothing under the tour key.
  problems: [
    async ({ page, context, baseURL }, use) => {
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

/** Open the "Advanced: compare cost assumptions" disclosure (Requirement 4.8) if it is closed. */
export async function openCostAdvanced(page: Page | Locator): Promise<void> {
  const d = page.locator("details").filter({ hasText: "Advanced: compare cost assumptions" }).first();
  if ((await d.getAttribute("open")) === null) await d.getByText("Advanced: compare cost assumptions").click();
}
/** Scenario labels of the Climate map (Requirement 21): the reader's words, never the raw codes. */
export const SCENARIO_LABEL = {
  observed: "Historical",
  ssp245: "Intermediate emissions (SSP2-4.5)",
  ssp585: "Very high emissions (SSP5-8.5)",
} as const;
/** Open the "Colour by" disclosure of the Climate map (it holds the Metric switch) if it is closed. */
export async function openMetricSwitch(page: Page): Promise<void> {
  const button = page.getByRole("button", { name: /^Colour by:/ });
  if ((await button.getAttribute("aria-expanded")) === "false") await button.click();
  await expect(page.getByRole("group", { name: "Metric" })).toBeVisible();
}
/** Choose a radio option inside a labelled group (the visible label text is clicked, as a user would). */
export async function pick(page: Page | Locator, group: string | RegExp, option: string | RegExp): Promise<void> {
  if (String(group).includes("Cost assumption")) await openCostAdvanced(page);
  if (group === "Metric") await openMetricSwitch(page as Page);
  const g = page.getByRole("group", typeof group === "string" ? { name: group, exact: true } : { name: group });
  await g.getByText(option, { exact: typeof option === "string" }).first().click();
}
/** Switch the viewport for one test (the 1440 checks run inside the 1280 project). */
export async function wide(page: Page, width = 1440, height = 900): Promise<void> {
  await page.setViewportSize({ width, height });
}
/**
 * Trial Planner sections (Requirement 22). "ranked" is the plan itself; the other four are optional `<details>` sections
 * that mount their content when opened, and `?tab=<id>` opens the matching one.
 */
export const PLANNER_SECTIONS = {
  ranked: { details: null, inner: "#selected", title: "Selected counties" },
  coverage: { details: "#opt-coverage", inner: "#coverage", title: "Alternative strategies" },
  costs: { details: "#opt-costs", inner: "#assumptions", title: "Cost assumptions and marginal gains" },
  past: { details: "#opt-past", inner: "#retrospective", title: "Past-season validation" },
  table: { details: "#opt-table", inner: "#candidates", title: "All candidate counties" },
} as const;
export type PlannerSectionId = keyof typeof PLANNER_SECTIONS;
/** The Planner section ids used in `?tab=`. */
export const PLANNER_TAB_IDS = ["ranked", "coverage", "costs", "past", "table"] as const;
/** Open a Planner section by clicking its summary, as a user would, and wait for its content. */
export async function plannerTab(page: Page, id: PlannerSectionId): Promise<void> {
  const s = PLANNER_SECTIONS[id];
  if (s.details) {
    const d = page.locator(s.details);
    if ((await d.getAttribute("open")) === null) await d.locator("summary").first().click();
  }
  await expect(page.locator(s.inner).first()).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: /^Loading/ })).toHaveCount(0);
}
/** The views of a route that a per-page check has to cover: one per Planner section, a single view for the other pages. */
export function views(routeId: string): (string | null)[] {
  return routeId === "planner" ? [...PLANNER_TAB_IDS] : [null];
}
/** Open a route, on a given Planner section through the deep link `?tab=`. */
export async function openView(page: Page, routeId: string, view: string | null): Promise<void> {
  await page.goto(`/#/${routeId}${view ? `?tab=${view}` : ""}`);
  await ready(page);
}
/** The cost and budget controls are always shown (task 5.4), so there is nothing to open. */
export async function openWhatIf(page: Page): Promise<void> {
  await expect(page.getByRole("slider", { name: /Budget/ })).toBeVisible();
}
