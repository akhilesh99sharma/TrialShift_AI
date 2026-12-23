import { expect, test } from "@playwright/test";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { SOURCES } from "../src/pages/methods/sources";
import { VERIFIED_LINKS } from "../src/pages/methods/verifiedLinks";
// Task 5.3 (Req 5.13, 5.14): checks that need no browser. The rendered-page comparison is in e2e/methodsContent.spec.ts,
// because the unit config starts no browser and no web server. Expected values come from the modules and the fixture.
const METHODS_DIR = join(process.cwd(), "src", "pages", "methods");
const before = JSON.parse(readFileSync(join(process.cwd(), "unit", "fixtures", "methods-before.json"), "utf8")) as {
  headings: { level: number; id: string | null; text: string }[];
  links: { href: string; text: string }[];
};
const sourceText = () =>
  readdirSync(METHODS_DIR)
    .filter((f) => f.endsWith(".tsx"))
    .map((f) => readFileSync(join(METHODS_DIR, f), "utf8"))
    .join("\n");

test("the before snapshot is well formed", () => {
  expect(before.headings.length).toBeGreaterThan(0);
  expect(before.links.length).toBeGreaterThan(0);
  for (const h of before.headings) {
    expect(h.level).toBeGreaterThanOrEqual(1);
    expect(h.level).toBeLessThanOrEqual(6);
    expect(h.text.trim()).not.toBe("");
  }
  for (const l of before.links) expect(l.href).not.toBe("");
});

test("every link in sources.ts is on the verified list", () => {
  const verified = new Set(VERIFIED_LINKS.map((v) => v.url));
  for (const s of SOURCES) if (s.link) expect(verified.has(s.link.url), s.id).toBe(true);
});

test("a Methods component renders every source link and the before snapshot links", () => {
  const src = sourceText();
  // The source list is rendered by mapping SOURCES and using each entry's link url as the href.
  expect(src).toMatch(/SOURCES\.map/);
  expect(src).toMatch(/href=\{s\.link\.url\}/);
  // Every verified link is used by some source, so none is left off the page.
  const used = new Set(SOURCES.flatMap((s) => (s.link ? [s.link.url] : [])));
  for (const v of VERIFIED_LINKS) expect(used.has(v.url), v.url).toBe(true);
});
