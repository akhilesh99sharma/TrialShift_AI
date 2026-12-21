import { test, expect } from "@playwright/test";
import * as fc from "fast-check";
import { SOURCES, SOURCE_IDS, type SourceEntry } from "../src/pages/methods/sources";
import { VERIFIED_LINKS } from "../src/pages/methods/verifiedLinks";

const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

// Feature: trialshift-revision, Property 28: Source entries never invent a link
function linkProblems(entry: SourceEntry): string[] {
  const problems: string[] = [];
  if (entry.link === null) {
    if (!entry.noLinkReason) problems.push("null link needs noLinkReason");
    return problems;
  }
  const { url, verifiedOn } = entry.link;
  if (!ISO_DATE.test(verifiedOn)) problems.push("verifiedOn is not a date");
  const record = VERIFIED_LINKS.find((r) => r.url === url);
  if (!record) problems.push("url not in allow-list");
  else {
    if (record.verifiedOn !== verifiedOn) problems.push("verifiedOn differs from record");
    if (record.httpStatus < 200 || record.httpStatus >= 300) problems.push("record status not 2xx");
  }
  return problems;
}

test("Property 28: the five sources are present and every link is verified", () => {
  expect(SOURCES.map((s) => s.id)).toEqual([...SOURCE_IDS]);
  for (const s of SOURCES) {
    expect(s.whatVisitorsLearn.length).toBeGreaterThan(0);
    expect(s.detail.length).toBeGreaterThan(0);
    expect(linkProblems(s), s.id).toEqual([]);
  }
});

test("Property 28: every allow-list record is https with a date and a 2xx status", () => {
  for (const r of VERIFIED_LINKS) {
    expect(r.url.startsWith("https://")).toBe(true);
    expect(ISO_DATE.test(r.verifiedOn)).toBe(true);
    expect(r.httpStatus).toBeGreaterThanOrEqual(200);
    expect(r.httpStatus).toBeLessThan(300);
  }
});

test("Property 28: any entry with an unlisted url or missing date is rejected", () => {
  const base = SOURCES[0];
  fc.assert(
    fc.property(fc.webUrl(), fc.option(fc.string(), { nil: null }), (url, date) => {
      fc.pre(!VERIFIED_LINKS.some((r) => r.url === url));
      const bad = { ...base, link: { url, verifiedOn: date ?? "" } } as SourceEntry;
      expect(linkProblems(bad).length).toBeGreaterThan(0);
    }),
    { numRuns: 100 },
  );
});
