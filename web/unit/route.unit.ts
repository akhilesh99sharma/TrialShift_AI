import { expect, test } from "@playwright/test";
import * as fc from "fast-check";
import { METHODS_ANCHOR, NAV, REDIRECTS, ROUTES, parseHash, redirectTarget } from "../src/route";

// Query strings never contain "#" (it starts the anchor), so exclude it.
const queryBody = fc.string({ unit: fc.constantFrom(..."abcxyz019=&%-_.,/:"), maxLength: 24 });
const query = queryBody.map((s) => (s ? `?${s}` : ""));
const anchor = fc.string({ unit: fc.constantFrom(..."abcxyz019-_"), minLength: 1, maxLength: 12 });
const alias = fc.constantFrom(...Object.keys(REDIRECTS));

test("Property 18: every alias maps to its target and keeps the query", () => {
  fc.assert(
    fc.property(alias, query, (id, q) => {
      const out = redirectTarget(`#/${id}${q}`);
      expect(out).not.toBeNull();
      const p = parseHash(out as string);
      expect(p.id).toBe(REDIRECTS[id]);
      expect(p.query).toBe(q);
    }),
  );
});

test("Property 18: redirectTarget is idempotent", () => {
  fc.assert(
    fc.property(fc.oneof(alias, fc.string({ maxLength: 8 }).filter((s) => !/[?#]/.test(s))), query, fc.option(anchor), (id, q, a) => {
      const h = `#/${id}${q}${a ? `#${a}` : ""}`;
      const once = redirectTarget(h);
      if (once !== null) expect(redirectTarget(once)).toBeNull();
    }),
  );
});

test("Property 18: unknown ids go to #/overview and keep the query", () => {
  fc.assert(
    fc.property(
      fc.string({ unit: fc.constantFrom(..."abcxyz019-_"), minLength: 1, maxLength: 10 }).filter(
        (s) => !ROUTES.some((r) => r.id === s) && !Object.hasOwn(REDIRECTS, s),
      ),
      query,
      (id, q) => {
        expect(redirectTarget(`#/${id}${q}`)).toBe(`#/overview${q}`);
      },
    ),
  );
});

test("Property 18: #/methods keeps its anchor and defaults to data-and-methods", () => {
  fc.assert(
    fc.property(query, anchor, (q, a) => {
      expect(redirectTarget(`#/methods${q}#${a}`)).toBe(`#/overview${q}#${a}`);
      expect(redirectTarget(`#/methods${q}`)).toBe(`#/overview${q}#${METHODS_ANCHOR}`);
    }),
  );
});

test("valid routes are not redirected", () => {
  for (const r of ROUTES) expect(redirectTarget(`#/${r.id}`)).toBeNull();
});

test("NAV has five items in order and ROUTES has four", () => {
  expect(NAV.map((n) => n.id)).toEqual(["overview", "map", "planner", "prediction", "methods"]);
  expect(ROUTES).toHaveLength(4);
});

test("Object.prototype names are unknown ids, not aliases or routes", () => {
  for (const id of ["valueOf", "toString", "__proto__", "constructor"]) {
    expect(redirectTarget(`#/${id}`)).toBe("#/overview");
    expect(redirectTarget(`#/${id}?a=1`)).toBe("#/overview?a=1");
  }
});
