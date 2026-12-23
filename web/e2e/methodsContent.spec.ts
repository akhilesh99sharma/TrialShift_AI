import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "./helpers";
import { SOURCES } from "../src/pages/methods/sources";
import { VERIFIED_LINKS } from "../src/pages/methods/verifiedLinks";
// Task 5.3 (Req 5.13, 5.14): the regrouped Methods page keeps every heading, link destination and source link.
// Expected values come from the saved before snapshot and the data modules. Extra items (the section headings and the
// "On this page" links) are allowed, and heading levels may change.
interface Before {
  headings: { level: number; id: string | null; text: string }[];
  links: { href: string; text: string }[];
}
const before = JSON.parse(readFileSync(join(process.cwd(), "unit", "fixtures", "methods-before.json"), "utf8")) as Before;

test("Methods page keeps every before heading and link and lists every source link", async ({ page }) => {
  await page.goto("/#/overview#data-and-methods");
  await expect(page.locator("#methods-title")).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: /^Loading/ })).toHaveCount(0);
  const shell = page.locator(".shell", { has: page.locator("#methods-title") }).last();
  const after = await shell.evaluate((el) => ({
    headings: [...el.querySelectorAll("h1,h2,h3,h4,h5,h6")].map((h) => ({
      id: h.id || null,
      text: (h.textContent ?? "").replace(/\s+/g, " ").trim(),
    })),
    hrefs: [...el.querySelectorAll("a[href]")].map((a) => a.getAttribute("href") ?? ""),
  }));
  const afterTexts = new Set(after.headings.map((h) => h.text));
  const afterIds = new Set(after.headings.flatMap((h) => (h.id ? [h.id] : [])));
  const afterHrefs = new Set(after.hrefs);
  for (const h of before.headings) {
    expect(afterTexts.has(h.text.replace(/\s+/g, " ").trim()), `heading text "${h.text}"`).toBe(true);
    if (h.id) expect(afterIds.has(h.id), `heading id ${h.id}`).toBe(true);
  }
  for (const l of before.links) expect(afterHrefs.has(l.href), `link ${l.href}`).toBe(true);
  for (const s of SOURCES) if (s.link) expect(afterHrefs.has(s.link.url), `source ${s.id}`).toBe(true);
  for (const v of VERIFIED_LINKS) expect(afterHrefs.has(v.url), `verified ${v.url}`).toBe(true);
});
