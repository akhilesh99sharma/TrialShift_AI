import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { GLOSSARY, GLOSSARY_KEYS } from "../src/ui/glossary";
import { ALLOWED_HOSTS, REDIRECTS, ROUTES, expect, navTo, open, openView, openWhatIf, pick, test, views, wide } from "./helpers";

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
      // The Planner count view says "Not evaluated yet" on purpose for a baseline with no exported row at the chosen
      // number of sites (task 26.2). Those KPI cards are the only allowed exception.
      const stray = await page.locator(".not-evaluated").evaluateAll(
        (els) =>
          els.filter((e) => {
            const h = e.closest("article")?.querySelector("h3")?.textContent ?? "";
            return !(location.hash.startsWith("#/planner") && /^(Random mean|Equal spread|Coverage only)/.test(h));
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
        await expect(page.getByText(ATTRIBUTION).first()).toBeAttached();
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

    test(`opens with the three labelled blocks and closes with a How we know strip${sfx}`, async ({ page }) => {
      await openView(page, route.id, view);
      const main = page.locator("main");
      for (const title of ["The problem", "What this page answers", "How to use it"]) {
        await expect(main.getByRole("heading", { level: 2, name: title, exact: true }), `${route.id}: ${title}`).toHaveCount(1);
        await expect(main.getByRole("heading", { level: 2, name: title, exact: true })).toBeVisible();
      }
      const how = main.getByRole("heading", { level: 2, name: "How we know", exact: true });
      await expect(how).toHaveCount(1);
      const points = main.getByRole("region", { name: "How we know" }).locator("li");
      expect(await points.count(), `${route.id}: How we know points`).toBeGreaterThanOrEqual(3);
      // Each point carries one evidence label and one provenance (i), and the label is not repeated.
      for (let i = 0; i < (await points.count()); i++) {
        await expect(points.nth(i).locator(".evidence-badge, .not-evaluated-badge"), `${route.id}: point ${i} has exactly one badge`).toHaveCount(1);
      }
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
      await expect(page.locator("#page-title")).toBeVisible();
      await page.goBack();
      await expect(page).toHaveURL(/#\/overview$/);
    });
  }

  test("the query part (scenario, county) survives a redirect", async ({ page }) => {
    await page.goto("/#/where?scenario=ssp245&county=19169");
    await expect(page).toHaveURL(/#\/map\?scenario=ssp245&county=19169$/);
    await expect(page.getByRole("group", { name: "Scenario", exact: true }).getByRole("radio", { name: "SSP245" })).toBeChecked();
    await expect(page.locator("[data-county-profile] h3")).toContainText("Story");
  });

  test("an unknown hash goes to the overview and #/methods lands on the footer Data and methods section", async ({ page }) => {
    await page.goto("/#/nowhere");
    await expect(page).toHaveURL(/#\/overview$/);
    await page.goto("/#/methods");
    const section = page.locator("#data-and-methods");
    await expect(section).toBeVisible();
    await expect(section.getByRole("heading", { name: "Data and methods" })).toBeInViewport();
  });
});

// ---------- shell and layout (Req 25.2, 25.6, 25.11) ----------

test("landing text and limitations are visible without scrolling at 1280 x 720", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop-1280", "desktop viewport only");
  await open(page, "overview");
  const kicker = page.getByText("Research project | U.S. maize case study");
  await expect(kicker).toBeVisible();
  await expect(kicker).toBeInViewport({ ratio: 1 });
  await expect(page.getByRole("note", { name: "Statement of limitations" })).toBeInViewport({ ratio: 1 });
});

test("landing tells the story and offers keyboard-operable calls to action", async ({ page }) => {
  await open(page, "overview");
  await expect(page.getByRole("heading", { name: "The problem", exact: true })).toBeVisible();
  for (const step of ["Climate Gap Map", "Variety Prediction", "Trial Planner"]) {
    await expect(page.locator("main").getByRole("heading", { level: 3, name: step })).toBeVisible();
  }
  const cta = page.locator("main").getByRole("link", { name: /^Explore the Climate Gap Map/ }).first();
  await cta.focus();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/#\/map$/);
  await expect(page.locator("#page-title")).toHaveText("Climate Gap Map");
  await page.goBack();
  const planner = page.locator("main").getByRole("link", { name: /^See the Trial Planner/ }).first();
  await planner.focus();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/#\/planner$/);
});

test("full-bleed header and hero, and a content grid of at least 80rem or 85% of the viewport at 1440 px", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop-1280", "the 1440 check runs once, inside the desktop project");
  await wide(page, 1440, 900);
  for (const r of ROUTES) {
    await open(page, r.id);
    const m = await page.evaluate(() => {
      const vw = document.documentElement.clientWidth;
      const box = (el: Element | null) => {
        const b = el?.getBoundingClientRect();
        return b ? { left: b.left, width: b.width } : null;
      };
      const header = document.querySelector("header");
      const hero = document.querySelector("main section[aria-labelledby='page-title']");
      const containers = Array.from(document.querySelectorAll("main .shell")).map((e) => e.getBoundingClientRect());
      const widest = containers.reduce((a, b) => (b.width > a.width ? b : a), containers[0]);
      const fontPx = parseFloat(getComputedStyle(document.documentElement).fontSize);
      // The content inside each container, without its padding, is what the reader sees.
      const inner = Array.from(document.querySelectorAll("main .shell")).map((e) => {
        const cs = getComputedStyle(e);
        return e.getBoundingClientRect().width - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
      });
      return { vw, fontPx, header: box(header), hero: box(hero), widest, innerMax: Math.max(...inner) };
    });
    expect(m.header?.width, `${r.id}: header spans the viewport`).toBeCloseTo(m.vw, 0);
    expect(m.hero?.width, `${r.id}: hero spans the viewport`).toBeCloseTo(m.vw, 0);
    const need = Math.min(80 * m.fontPx, 0.85 * m.vw);
    expect(m.innerMax, `${r.id}: content width ${Math.round(m.innerMax)} px vs ${Math.round(need)} px`).toBeGreaterThanOrEqual(need);
    // No large empty side gutters: the container's side margin plus padding stays at 80 px or less.
    const gutter = (m.vw - m.innerMax) / 2;
    expect(gutter, `${r.id}: side gutter ${Math.round(gutter)} px`).toBeLessThanOrEqual(80);
  }
});

test("footer has the Data and methods section and a credits block that lists every photograph", async ({ page }) => {
  const credits = JSON.parse(readFileSync(join(process.cwd(), "public", "img", "credits.json"), "utf8")) as {
    images: { id: string; author: string; licence: string; source_url: string }[];
  };
  for (const r of ROUTES) {
    await open(page, r.id);
    const foot = page.locator("footer");
    await expect(foot.locator("#data-and-methods")).toHaveCount(1);
    await expect(foot.locator("#data-and-methods").getByRole("heading", { name: "Data and methods" })).toBeAttached();
    await expect(foot.locator("#data-and-methods")).toContainText("docs/showcase_methods.md");
    await expect(foot.locator("#credits")).toHaveCount(1);
    await expect(foot.locator("#credits li")).toHaveCount(credits.images.length);
    // The footer is the same on every page, so one full listing check is enough.
    if (r.id !== "overview") continue;
    for (const c of credits.images) {
      const li = foot.locator("#credits li").filter({ has: page.locator(`a[href="${c.source_url}"]`) });
      await expect(li, `credit for ${c.id}`).toHaveCount(1);
      await expect(li).toContainText(c.author);
      await expect(li).toContainText(c.licence.replace(/\s*\(.*$/, ""));
      await expect(li.locator("a")).toHaveAttribute("rel", /noopener/);
    }
  }
});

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
    await expect(nav.getByRole("link")).toHaveCount(ROUTES.length);
    expect(await axeViolations(page)).toEqual([]);
    await page.keyboard.press("Escape");
    await expect(nav).toHaveCount(0);
  } else {
    await expect(page.getByRole("navigation", { name: "Sections", exact: true }).getByRole("link")).toHaveCount(ROUTES.length);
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
  await pick(page, "Scenario", "SSP585");
  await page.getByLabel("G2F trial locations").check();
  await expect(page.getByRole("status").filter({ hasText: /^Loading/ })).toHaveCount(0);
  expect(await axeViolations(page)).toEqual([]);
  expect(await overflowing(page)).toEqual([]);
  expect(problems.console).toEqual([]);
});

test("the planner stays clean on a non-default budget", async ({ page, problems }) => {
  await open(page, "planner");
  const sites = page.getByRole("slider", { name: /new trial sites/ });
  await sites.focus();
  await page.keyboard.press("End");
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
      expect(labels.length, `${r.id} ${view ?? ""} has InfoTips`).toBeGreaterThan(0);
      for (const l of labels) {
        const term = l.replace(/^About /, "");
        expect(TERMS.has(term), `${r.id} ${view ?? ""}: InfoTip "${term}" is in the glossary`).toBe(true);
      }
    }
  }
});

test("InfoTip opens on click and on keyboard focus, and closes on Escape and on an outside click", async ({ page }) => {
  await open(page, "overview");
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
