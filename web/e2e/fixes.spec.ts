import { expect, open, openView, plannerTab, test, views } from "./helpers";

// Visual-readability fixes from the M5 "Still weak" list: quantile legend, publication figure, card titles.

test("map: quantile legend lists bin edges that run from the true minimum to the true maximum", async ({ page }) => {
  await open(page, "map");
  // At 640 px and below the bin list sits behind the collapsed legend button.
  const toggle = page.locator("[data-legend-toggle]").first();
  if (await toggle.isVisible()) await toggle.click();
  const min = (await page.locator("[data-legend-min]").first().innerText()).trim();
  const max = (await page.locator("[data-legend-max]").first().innerText()).trim();
  const bins = await page.locator("[data-legend-bin]").allInnerTexts();
  expect(bins.length).toBeGreaterThanOrEqual(2);
  expect(bins[0].split(" to ")[0].trim()).toBe(min);
  expect(bins[bins.length - 1].split(" to ").pop()!.trim()).toBe(max);
  const parts = bins.map((b) => b.split(" to ").map((x) => Number(x.trim().replace(/,/g, ""))));
  for (let i = 1; i < parts.length; i++) expect(parts[i][0]).toBeGreaterThanOrEqual(parts[i - 1][parts[i - 1].length - 1]);
});

test("planner: the publication figure sits in a collapsed section, is full width and links to full size", async ({ page }) => {
  await open(page, "planner");
  await plannerTab(page, "past");
  const section = page.locator("#opt-past details", { hasText: "Show the figure" });
  await expect(section).toHaveCount(1);
  expect(await section.evaluate((d) => (d as HTMLDetailsElement).open)).toBe(false);
  await section.locator("summary").click();
  const img = section.locator("img").first();
  await expect(img).toBeVisible();
  await expect.poll(async () => img.evaluate((i) => (i as HTMLImageElement).naturalWidth)).toBeGreaterThan(0);
  const [imgW, boxW] = await img.evaluate((i) => [i.getBoundingClientRect().width, (i.closest("figure") as HTMLElement).getBoundingClientRect().width]);
  expect(imgW).toBeGreaterThan(boxW * 0.9);
  await expect(section.locator("a[target=_blank]").first()).toHaveAttribute("rel", /noopener/);
});

// Phase 2 removed the KPI grids from the landing, map, benchmark and the planner's primary view. KPI cards remain only inside
// the planner's optional sections (all candidate counties, past-season validation), so the two-line label check applies
// wherever a card is shown and requires cards in those two sections.
test("KPI card labels fit in two lines wherever a KPI card is shown", async ({ page }) => {
  for (const [id, view] of ["overview", "map", "prediction", "planner"].flatMap((r) => views(r).map((v) => [r, v] as const))) {
    await openView(page, id, view);
    const lines = await page.locator("article h3").evaluateAll((hs) =>
      hs
        .filter((h) => h.closest("li") && h.querySelector("span"))
        .map((h) => {
          const el = h as HTMLElement;
          return { text: (h.querySelector("span")?.textContent ?? "").slice(0, 40), n: Math.round(el.getBoundingClientRect().height / parseFloat(getComputedStyle(el).lineHeight)) };
        }),
    );
    if (id === "planner" && (view === "table" || view === "past")) expect(lines.length, `${id} ${view} has KPI cards`).toBeGreaterThan(0);
    for (const l of lines) expect(l.n, `${id} ${view ?? ""}: "${l.text}" wraps to ${l.n} lines`).toBeLessThanOrEqual(2);
  }
});
test("the evidence badge appears once on each KPI card and each How we know point", async ({ page }) => {
  for (const [id, view] of ["overview", "map", "prediction", "planner"].flatMap((r) => views(r).map((v) => [r, v] as const))) {
    await openView(page, id, view);
    const counts = await page.evaluate(() => {
      const bad: string[] = [];
      for (const li of Array.from(document.querySelectorAll("main li"))) {
        const n = Array.from(li.querySelectorAll(".evidence-badge, .not-evaluated-badge")).filter((b) => b.closest("li") === li).length;
        if (n > 1) bad.push(`${(li.textContent ?? "").trim().slice(0, 50)} has ${n}`);
      }
      return bad;
    });
    expect(counts, id).toEqual([]);
  }
});
