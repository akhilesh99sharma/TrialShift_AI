import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { GLOSSARY, GLOSSARY_KEYS } from "../src/ui/glossary";
import { ALLOWED_HOSTS, REDIRECTS, ROUTES, SCENARIO_LABEL, expect, navTo, open, openView, openWhatIf, pick, test, views, wide } from "./helpers";

// Req 25.3, 25.4, 25.5, 25.11, 25.12, 25.14, 23.15, 18.2, 18.3, 18.7, 18.9: the four routes at 1280 and 375 px (the
// two Playwright projects) and at 1440 px (set inside the test) load with no console, page or HTTP error, no
// horizontal overflow and no WCAG 2.1 A/AA axe violation. External requests are allowed only to the CARTO style and
// tile hosts (enforced by the shared fixture).

const WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"];
const ATTRIBUTION = "© OpenStreetMap contributors © CARTO";

async function axeViolations(page: Page): Promise<string[]> {
  await page.waitForTimeout(450); // let colour transitions finish
  const res = await new AxeBuilder({ page }).withTags(WCAG).analyze();
  return res.violations.map(
    (v) => `${v.id} (${v.impact}): ${v.nodes.length} node(s), first ${v.nodes[0]?.target.join(" ")} :: ${v.help}`,
  );
}

/** Elements that stick out of the viewport and are not inside their own scroll box or the map. */
async function overflowing(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const vw = document.documentElement.clientWidth;
    const out: string[] = [];
    if (document.documentElement.scrollWidth > vw) {
      out.push(`page scrollWidth ${document.documentElement.scrollWidth} > ${vw}`);
    }
    const scrollBoxes = ".maplibregl-map, .overflow-x-auto, .overflow-auto, [data-scroll], details:not([open]), [role=tooltip]";
    for (const el of Array.from(document.querySelectorAll("main *, header *, footer *"))) {
      if (el.closest(scrollBoxes)) continue;
      if (el.closest("svg") && el.tagName.toLowerCase() !== "svg") continue;
      if (el.closest(".sr-only") || el.classList.contains("sr-only")) continue;
      const r = el.getBoundingClientRect();
      if (r.width === 0 && r.height === 0) continue;
      if (r.right > vw + 0.5 || r.left < -0.5) {
        const cls = (el as HTMLElement).className;
        out.push(`${el.tagName.toLowerCase()}${cls ? "." + String(cls).split(" ").slice(0, 4).join(".") : ""} [${Math.round(r.left)}, ${Math.round(r.right)}] vs ${vw}`);
      }
    }
    return out.slice(0, 10);
  });
}

const isMobile = (page: Page) => (page.viewportSize()?.width ?? 1280) < 768;

for (const route of ROUTES) {
  test.describe(route.id, () => {
    for (const view of views(route.id)) {
      const sfx = view ? ` [${view} tab]` : "";
    test(`loads with no console, page or HTTP error and shows no unevaluated slice${sfx}`, async ({ page, problems }) => {
      await openView(page, route.id, view);
      await expect(page.locator("#page-title")).toBeVisible();
      await expect(page.locator("main")).not.toBeEmpty();
      // Two deliberate "Not evaluated yet" marks are allowed: the unseen-hybrid task on the benchmark (it is not scored), and
      // a Planner comparison baseline with no exported row at the chosen setting (task 26.2).
      const stray = await page.locator(".not-evaluated").evaluateAll(
        (els) =>
          els.filter((e) => {
            if (e.closest('[data-testid="unseen-hybrid-task"]')) return false;
            const row = e.closest("[data-compare]")?.getAttribute("data-compare") ?? "";
            const h = e.closest("article")?.querySelector("h3")?.textContent ?? "";
            return !(location.hash.startsWith("#/planner") && /^(Random mean|Equal spread|Coverage only)/.test(row || h));
          }).length,
      );
      expect(stray, "unevaluated slices outside the deliberate count gaps").toBe(0);
      expect(problems.console).toEqual([]);
      expect(problems.page).toEqual([]);
      expect(problems.http).toEqual([]);
      for (const h of problems.allowed) expect(ALLOWED_HOSTS).toContain(h);
    });

    test(`has no WCAG 2.1 A or AA axe violation${sfx}`, async ({ page }) => {
      await openView(page, route.id, view);
      expect(await axeViolations(page)).toEqual([]);
    });

    test(`has no WCAG 2.1 A or AA axe violation, no overflow and a full-width grid at 1440 px${sfx}`, async ({ page }, info) => {
      test.skip(info.project.name !== "desktop-1280", "the 1440 check runs once, inside the desktop project");
      await wide(page, 1440, 900);
      await openView(page, route.id, view);
      expect(await axeViolations(page)).toEqual([]);
      expect(await overflowing(page)).toEqual([]);
    });

    test(`has no horizontal page scroll and no clipped content${sfx}`, async ({ page }) => {
      await openView(page, route.id, view);
      expect(await overflowing(page)).toEqual([]);
    });

    test(`every basemap map shows the attribution and the boundary source${sfx}`, async ({ page }) => {
      await openView(page, route.id, view);
      const maps = await page.locator("[data-map-canvas]").count();
      const attribution = page.locator("[data-basemap-attribution]");
      expect(await attribution.count(), "one attribution per map").toBe(maps);
      for (const t of await attribution.allInnerTexts()) expect(t).toContain(ATTRIBUTION);
      if (maps > 0) {
        await expect(page.getByText("cb_2021_us_county_20m").first()).toBeVisible();
        // MapLibre's own attribution control stays visible on the map.
        await expect(page.locator(".maplibregl-ctrl-attrib").first()).toBeVisible();
      } else {
        // No map on the page (the landing and the benchmark), so no basemap and no basemap attribution is shown.
        await expect(attribution).toHaveCount(0);
      }
    });

    test(`shows no ROI or dollar text and labels costs hypothetical${sfx}`, async ({ page }) => {
      await openView(page, route.id, view);
      const text = await page.locator("body").evaluate((b) => (b as HTMLElement).textContent ?? "");
      expect(text).not.toMatch(/\bROI\b|return on investment|\$\s?\d|\bUSD\b|\bdollars?\b|payback/i);
      if (route.id === "planner") {
        expect(text.toLowerCase()).toContain("hypothetical");
        await expect(page.getByText("Hypothetical", { exact: false }).first()).toBeVisible();
      }
    });

    test(`opens with one heading and, on the tools, a question, with the evidence label and provenance kept${sfx}`, async ({ page }) => {
      await openView(page, route.id, view);
      const main = page.locator("main");
      await expect(page.locator("h1")).toHaveCount(1);
      await expect(page.locator("h1#page-title")).toBeVisible();
      // Phase 2 removed the three-block intro and the How we know strip (Requirements 14 and 22): the tools open with a question,
      // and the old block headings are gone.
      for (const old of ["The problem", "What this page answers", "How to use it", "How we know"]) {
        await expect(main.getByRole("heading", { level: 2, name: old, exact: true }), `${route.id}: ${old} is gone`).toHaveCount(0);
      }
      if (route.id === "overview") return;
      expect(await page.locator("h1#page-title").innerText(), `${route.id}: the heading is a question`).toMatch(/\?$/);
      // Every tool keeps an evidence label and a provenance popover for its figures.
      await expect(page.locator(".evidence-badge, [data-evidence-label]").first(), `${route.id}: evidence label`).toBeAttached();
      expect(await page.locator('button[aria-label^="Provenance"], [data-provenance]').count(), `${route.id}: provenance popovers`).toBeGreaterThan(0);
    });
    test(`every evidence badge appears once next to its figure${sfx}`, async ({ page }) => {
      await openView(page, route.id, view);
      const dup = await page.evaluate(() => {
        const out: string[] = [];
        const cards = Array.from(document.querySelectorAll("main article, main li, main figure"));
        for (const c of cards) {
          const own = Array.from(c.querySelectorAll(".evidence-badge")).filter((b) => b.closest("article, li, figure") === c);
          if (own.length > 1) out.push(`${c.tagName.toLowerCase()} "${(c.textContent ?? "").trim().slice(0, 40)}" has ${own.length} badges`);
        }
        return out;
      });
      expect(dup).toEqual([]);
    });
    }
  });
}

// ---------- redirects (Req 25.3) ----------

test.describe("old routes redirect", () => {
  for (const r of REDIRECTS) {
    test(`#/${r.from} redirects and Back does not loop`, async ({ page }) => {
      await page.goto("/#/overview");
      await page.goto(`/#/${r.from}`);
      await expect(page).toHaveURL(r.to);
      // #/methods opens the Methods view, whose heading is #methods-title; the other aliases open a route with #page-title.
      await expect(page.locator(r.from === "methods" ? "#methods-title" : "#page-title")).toBeVisible();
      await page.goBack();
      await expect(page).toHaveURL(/#\/overview$/);
    });
  }

  test("the query part (scenario, county) survives a redirect", async ({ page }) => {
    await page.goto("/#/where?scenario=ssp245&county=19169");
    await expect(page).toHaveURL(/#\/map\?scenario=ssp245&county=19169$/);
    await expect(page.getByRole("group", { name: "Scenario", exact: true }).getByRole("radio", { name: SCENARIO_LABEL.ssp245 })).toBeChecked();
    await expect(page.locator("[data-county-profile] h3")).toContainText("Story");
  });

  test("an unknown hash goes to the overview and #/methods lands on the Data and methods section of the Methods view", async ({ page }) => {
    await page.goto("/#/nowhere");
    await expect(page).toHaveURL(/#\/overview$/);
    await page.goto("/#/methods");
    const section = page.locator("#data-and-methods");
    await expect(section).toBeVisible();
    await expect(section.getByRole("heading", { name: "Data and methods" })).toBeInViewport();
  });
});

// ---------- shell and layout (Req 25.2, 25.6, 25.11) ----------

test("landing question, call to action and limitations link are visible without scrolling at 1280 x 720", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop-1280", "desktop viewport only");
  await open(page, "overview");
  await expect(page.getByText("TrialShift AI \u00b7 U.S. maize research prototype")).toBeInViewport({ ratio: 1 });
  await expect(page.getByRole("heading", { level: 1 })).toBeInViewport({ ratio: 1 });
  await expect(page.getByRole("link", { name: /^Explore the climate map/ })).toBeInViewport({ ratio: 1 });
  const limits = page.getByRole("link", { name: "Read the limitations" });
  await expect(limits).toBeInViewport({ ratio: 1 });
  await expect(limits).toHaveAttribute("href", "#/overview#data-and-methods");
});
test("landing states the question, names the five sources, and offers keyboard-operable calls to action", async ({ page }) => {
  await open(page, "overview");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Field trials for a changing climate.");
  const sources = page.getByRole("heading", { level: 2, name: "Where the data come from" });
  await expect(sources).toBeVisible();
  for (const name of ["Genomes to Fields", "Daymet", "LOCA2", "USDA NASS", "U.S. Census Bureau"]) {
    await expect(page.locator("main").getByRole("heading", { level: 3, name }), name).toBeVisible();
  }
  const cta = page.locator("main").getByRole("link", { name: /^Explore the climate map/ }).first();
  await cta.focus();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/#\/map$/);
  await expect(page.locator("#page-title")).toHaveText("Which counties have gaps in testing?");
  await page.goBack();
  const limits = page.locator("main").getByRole("link", { name: "Read the limitations" });
  await limits.focus();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/#\/overview#data-and-methods$/);
  await expect(page.locator("#methods-title")).toBeVisible();
  await page.goto("/#/overview");
  const planner = page.locator("main").getByRole("link", { name: "Open trial planner" });
  await expect(planner).toHaveAttribute("href", "#/planner");
  await planner.focus();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/#\/planner$/);
});
test("landing hero video: loads after the page on wide screens, can be paused and played, and is absent with reduced motion", async ({ page, browser, baseURL }, info) => {
  test.skip(info.project.name !== "desktop-1280", "wide screens only");
  await open(page, "overview");
  const video = page.locator("main section[aria-labelledby=page-title] video");
  await expect(video).toHaveAttribute("aria-hidden", "true");
  const pause = page.getByRole("button", { name: "Pause video" });
  await expect(pause).toBeVisible({ timeout: 15000 });
  await pause.click();
  await expect(page.getByRole("button", { name: "Play video" })).toBeVisible();
  expect(await video.evaluate((v) => (v as HTMLVideoElement).paused)).toBe(true);
  await page.getByRole("button", { name: "Play video" }).click();
  await expect(page.getByRole("button", { name: "Pause video" })).toBeVisible();
  const calm = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: "reduce" });
  const p2 = await calm.newPage();
  await p2.goto(`${baseURL}/#/overview`);
  await p2.waitForLoadState("load");
  await p2.waitForTimeout(1500);
  await expect(p2.locator("main video")).toHaveCount(0);
  await expect(p2.locator("main section[aria-labelledby=page-title] img").first()).toBeVisible();
  await calm.close();
});
test("at 1440 px the header spans the viewport and the content is centred in a wide grid", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop-1280", "the 1440 check runs once, inside the desktop project");
  await wide(page, 1440, 900);
  for (const r of ROUTES) {
    await open(page, r.id);
    const m = await page.evaluate(() => {
      const vw = document.documentElement.clientWidth;
      const header = document.querySelector("header")?.getBoundingClientRect();
      // The content grid: the widest block inside main that is not a full-bleed band.
      const blocks = Array.from(document.querySelectorAll("main *"))
        .map((e) => e.getBoundingClientRect())
        .filter((b) => b.width > 0 && b.width < vw - 1);
      const widest = blocks.reduce((a, b) => (b.width > a.width ? b : a), blocks[0]);
      return { vw, header: header?.width ?? 0, widest: { left: widest.left, width: widest.width } };
    });
    expect(m.header, `${r.id}: header spans the viewport`).toBeCloseTo(m.vw, 0);
    // Tool pages use a 72rem grid (ToolHeader and the maps), the landing a 90rem one: both fill at least 70% of 1440 px.
    expect(m.widest.width, `${r.id}: content width ${Math.round(m.widest.width)} px`).toBeGreaterThanOrEqual(0.7 * m.vw);
    const left = m.widest.left;
    const right = m.vw - (m.widest.left + m.widest.width);
    expect(Math.abs(left - right), `${r.id}: the grid is centred (${Math.round(left)} px left, ${Math.round(right)} px right)`).toBeLessThanOrEqual(24);
  }
});
test("footer is short: no #data-and-methods or #credits inside it, it links Methods, Credits, code and the tour, and has no Print, FAQ or About button", async ({ page }) => {
  for (const r of ROUTES) {
    await open(page, r.id);
    // The page footer (class on-dark); chart and table cards also render a <footer> of their own.
    const foot = page.locator("footer.on-dark");
    await expect(foot).toHaveCount(1);
    await expect(foot.locator("#data-and-methods")).toHaveCount(0);
    await expect(foot.locator("#credits")).toHaveCount(0);
    await expect(foot).toContainText("Akhilesh Sharma \u00b7 Cornell University \u00b7 Semlitz Family Sustainability Fellowship");
    await expect(foot).toContainText("Public research prototype \u00b7 Precomputed results \u00b7 U.S. maize case study.");
    await expect(foot.getByRole("link", { name: "Methods" })).toHaveAttribute("href", "#/overview#data-and-methods");
    await expect(foot.getByRole("link", { name: "Credits" })).toHaveAttribute("href", "#/overview#credits");
    await expect(foot.getByRole("link", { name: "Project code" })).toHaveAttribute("href", "https://github.com/akhilesh99sharma/TrialShift_AI");
    await expect(foot.getByRole("button", { name: "Take a tour" })).toBeVisible();
    // The Print, FAQ and About buttons left the footer in Phase 2 (Requirement 21.5); FAQ and About live in the Methods view.
    for (const gone of ["Print", "FAQ", "About"]) {
      await expect(foot.getByRole("button", { name: new RegExp(gone, "i") }), `${r.id}: no ${gone} button`).toHaveCount(0);
      await expect(foot.getByRole("link", { name: new RegExp(`^${gone}`, "i") }), `${r.id}: no ${gone} link`).toHaveCount(0);
    }
    // Short: the footer holds one block of lines, not a site directory.
    expect(await foot.getByRole("link").count(), `${r.id}: footer links`).toBeLessThanOrEqual(4);
    expect((await foot.boundingBox())!.height, `${r.id}: footer height`).toBeLessThanOrEqual(page.viewportSize()!.width < 768 ? 240 : 150);
  }
});
// Task 11.1 mounts DataAndMethods and Credits in the Methods view; the photo-credit listing check lives in images.spec.ts.
test("docs/showcase_methods.md exists, is not empty and lists every credits.json image", async () => {
  const root = join(process.cwd(), "..");
  const file = join(root, "docs", "showcase_methods.md");
  expect(existsSync(file), "docs/showcase_methods.md exists").toBe(true);
  const md = readFileSync(file, "utf8");
  expect(md.length, "docs/showcase_methods.md is not empty").toBeGreaterThan(2000);
  for (const heading of ["## Pipeline", "## Glossary", "## Evidence register", "## Photo credits"]) {
    expect(md, `section ${heading}`).toContain(heading);
  }
  const credits = JSON.parse(readFileSync(join(process.cwd(), "public", "img", "credits.json"), "utf8")) as {
    images: { id: string; author: string; licence_url: string; source_url: string }[];
  };
  const section = md.slice(md.lastIndexOf("## Photo credits"));
  for (const c of credits.images) {
    const row = section.split("\n").find((l) => l.startsWith(`| ${c.id} |`));
    expect(row, `credits row for ${c.id}`).toBeDefined();
    expect(row).toContain(c.source_url);
    expect(row).toContain(c.licence_url);
  }
  // The methods doc has the glossary entries the site's (i) popovers use.
  for (const k of GLOSSARY_KEYS) expect(md, `glossary term ${GLOSSARY[k].term}`).toContain(GLOSSARY[k].term);
});

test("mobile: the nav sits behind Open menu and works; desktop: the nav is persistent", async ({ page }) => {
  await open(page, "overview");
  if (isMobile(page)) {
    await expect(page.getByRole("navigation", { name: "Sections", exact: true })).toBeHidden();
    const button = page.getByRole("button", { name: "Open menu" });
    await button.click();
    const nav = page.getByRole("navigation", { name: "Sections (mobile)" });
    await expect(nav.getByRole("link")).toHaveCount(5);
    expect(await axeViolations(page)).toEqual([]);
    await page.keyboard.press("Escape");
    await expect(nav).toHaveCount(0);
  } else {
    await expect(page.getByRole("navigation", { name: "Sections", exact: true }).getByRole("link")).toHaveCount(5);
    await expect(page.getByRole("button", { name: /menu/i })).toBeHidden();
  }
  let previous = "overview";
  for (const r of ROUTES) {
    await navTo(page, r.label);
    await expect(page).toHaveURL(new RegExp(`#/${r.id}$`));
    // Moving to another page moves focus to its heading, so a keyboard user starts at the top.
    if (r.id !== previous) await expect(page.locator("#page-title")).toBeFocused();
    previous = r.id;
  }
});

test("mobile: touch targets in the header and the map controls are at least 44 px", async ({ page }) => {
  test.skip((page.viewportSize()?.width ?? 1280) >= 768, "mobile viewport only");
  await open(page, "map");
  const small = await page.evaluate(() => {
    const out: string[] = [];
    const sel = "header a, header button, main [role=group] label span, main [role=search] input, main select, main button";
    for (const el of Array.from(document.querySelectorAll(sel))) {
      const r = el.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) continue;
      if (el.closest(".sr-only, .maplibregl-map, .maplibregl-ctrl, [role=tooltip]")) continue;
      const label = el.getAttribute("aria-label") ?? "";
      if (/^(About |Provenance)/.test(label)) {
        // The (i) buttons are 24 px glyphs with an invisible 44 px hit area (::after), as WCAG 2.5.8 allows.
        const after = getComputedStyle(el, "::after");
        if (parseFloat(after.width) < 43.5 || parseFloat(after.height) < 43.5) out.push(`${label} hit area ${after.width} x ${after.height}`);
        continue;
      }
      if (r.height < 43.5) out.push(`${el.tagName.toLowerCase()} "${(el.textContent ?? label).trim().slice(0, 24)}" ${Math.round(r.height)} px`);
    }
    return out.slice(0, 12);
  });
  expect(small).toEqual([]);
});

// ---------- interaction states stay clean ----------

test("the map page stays clean in a projected scenario with trial markers", async ({ page, problems }) => {
  await open(page, "map");
  await pick(page, "Scenario", SCENARIO_LABEL.ssp585);
  await page.getByLabel("G2F trial locations").check();
  await expect(page.getByRole("status").filter({ hasText: /^Loading/ })).toHaveCount(0);
  expect(await axeViolations(page)).toEqual([]);
  expect(await overflowing(page)).toEqual([]);
  expect(problems.console).toEqual([]);
});

test("the planner stays clean on a non-default budget", async ({ page, problems }) => {
  await open(page, "planner");
  expect(await axeViolations(page)).toEqual([]);
  await openWhatIf(page);
  const slider = page.getByRole("slider", { name: /Budget/ });
  await slider.focus();
  await page.keyboard.press("End");
  expect(await axeViolations(page)).toEqual([]);
  expect(await overflowing(page)).toEqual([]);
  expect(problems.console).toEqual([]);
});

test("map page: choosing a county from the top-10 table selects it on the map", async ({ page }) => {
  await open(page, "map");
  // The top-ten table sits behind its own disclosure (Requirement 22.4).
  await page.getByRole("button", { name: /^Top 10 counties by/ }).click();
  const first = page.locator("#top-counties :is(table tbody, [data-stacked-card]) button:visible").first();
  const name = (await first.innerText()).trim();
  await first.click();
  const detail = page.getByLabel("Selected county");
  await expect(detail.getByRole("heading", { level: 3 })).toContainText(name.split(",")[0]);
});

// ---------- InfoTips and Glossary (Req 23.4, 23.5) ----------

const TERMS = new Set(GLOSSARY_KEYS.map((k) => GLOSSARY[k].term));

test("every InfoTip on every route resolves to a Glossary entry", async ({ page }) => {
  for (const r of ROUTES) {
    // The Planner shows its panels one tab at a time, so every tab is checked.
    for (const view of views(r.id)) {
      await openView(page, r.id, view);
      const labels = await page.locator('button[aria-label^="About "]').evaluateAll((bs) => bs.map((b) => b.getAttribute("aria-label") as string));
      // The landing is plain language with no glossary tips (Requirement 14); the tools keep theirs.
      if (r.id !== "overview") expect(labels.length, `${r.id} ${view ?? ""} has InfoTips`).toBeGreaterThan(0);
      for (const l of labels) {
        const term = l.replace(/^About /, "");
        expect(TERMS.has(term), `${r.id} ${view ?? ""}: InfoTip "${term}" is in the glossary`).toBe(true);
      }
    }
  }
});

test("InfoTip opens on click and on keyboard focus, and closes on Escape and on an outside click", async ({ page }) => {
  // The planner carries several tips in view (the landing has none and the map page only one before a county is chosen).
  await open(page, "planner");
  const tip = page.locator('main button[aria-label^="About "]').first();
  await tip.scrollIntoViewIfNeeded();
  const label = (await tip.getAttribute("aria-label")) as string;
  const term = label.replace(/^About /, "");
  const entry = Object.values(GLOSSARY).find((e) => e.term === term);
  expect(entry, "glossary entry for the first InfoTip").toBeDefined();
  // click opens
  await tip.click();
  await expect(tip).toHaveAttribute("aria-expanded", "true");
  const tooltip = page.getByRole("tooltip").filter({ hasText: entry!.definition.slice(0, 40) });
  await expect(tooltip).toBeVisible();
  expect((await tooltip.boundingBox())!.width).toBeGreaterThan(100);
  // Escape closes
  await page.keyboard.press("Escape");
  await expect(tip).toHaveAttribute("aria-expanded", "false");
  // keyboard focus opens, Escape closes
  const second = page.locator("main button[aria-label^='About ']").nth(1);
  await second.focus();
  await expect(second).toHaveAttribute("aria-expanded", "true");
  await page.keyboard.press("Escape");
  await expect(second).toHaveAttribute("aria-expanded", "false");
  // outside click closes a pinned tip
  await tip.click();
  await expect(tip).toHaveAttribute("aria-expanded", "true");
  await page.locator("#page-title").click({ position: { x: 2, y: 2 }, force: true });
  await expect(tip).toHaveAttribute("aria-expanded", "false");
  // announced: the button is described by the tooltip
  const describedBy = await tip.getAttribute("aria-describedby");
  expect(describedBy).toBeTruthy();
  await expect(page.locator(`[id="${describedBy}"]`)).toHaveAttribute("role", "tooltip");
});

test("InfoTip popover stays inside the viewport", async ({ page }) => {
  for (const id of ["map", "planner"]) {
    await open(page, id);
    // The last visible tip: some tips sit in collapsed content (for example the legend body at 375 px).
    const tip = page.locator('main button[aria-label^="About "]').filter({ visible: true }).last();
    await tip.scrollIntoViewIfNeeded();
    await tip.click();
    const box = await page.getByRole("tooltip").filter({ visible: true }).last().boundingBox();
    const vw = page.viewportSize()!.width;
    expect(box!.x, `${id}: left edge`).toBeGreaterThanOrEqual(-0.5);
    expect(box!.x + box!.width, `${id}: right edge`).toBeLessThanOrEqual(vw + 0.5);
  }
});

test("keyboard: the nav and the map take focus with a visible indicator", async ({ page }) => {
  await open(page, "map");
  await page.keyboard.press("Shift+Tab");
  const outline = await page.evaluate(() => {
    const el = document.activeElement as HTMLElement;
    const s = getComputedStyle(el);
    return { tag: el.tagName, width: s.outlineWidth, style: s.outlineStyle };
  });
  expect(outline.style).not.toBe("none");
  expect(parseFloat(outline.width)).toBeGreaterThanOrEqual(2);
  const canvas = page.locator("canvas.maplibregl-canvas").first();
  await canvas.focus();
  await expect(canvas).toBeFocused();
  await page.keyboard.press("+");
  await page.keyboard.press("ArrowLeft");
});
