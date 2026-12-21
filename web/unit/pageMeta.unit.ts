import { expect, test } from "@playwright/test";
import { metaFor } from "../src/pageMeta";
import { ROUTES } from "../src/route";

test("each route and the Methods view set a distinct title and description", () => {
  const metas = [...ROUTES.map((r) => metaFor(r.id, "")), metaFor("overview", "data-and-methods")];
  expect(new Set(metas.map((m) => m.title)).size).toBe(metas.length);
  expect(new Set(metas.map((m) => m.description)).size).toBe(metas.length);
  for (const m of metas) expect(m.title.endsWith(" \u00b7 TrialShift AI")).toBe(true);
  expect(metaFor("map", "").title).toBe("Climate map \u00b7 TrialShift AI");
});
