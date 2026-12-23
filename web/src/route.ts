import { useEffect, useState } from "react";
import { METHODS_SECTIONS } from "./pages/methods/sections";

// Exactly four pages (Req 25.3). Hash routes need no server rewrite rules.
export const ROUTES = [
  { id: "overview", label: "Overview" },
  { id: "map", label: "Climate Gap Map" },
  { id: "prediction", label: "Yield benchmark" },
  { id: "planner", label: "Trial Planner" },
] as const;

export type RouteId = (typeof ROUTES)[number]["id"];

/** Old five-page hashes and where they go. Replaced in place, so Back does not loop. */
export const REDIRECTS: Record<string, string> = {
  where: "map",
  select: "prediction",
  next: "planner",
  methods: "overview",
};

/** Five header/footer items. Methods is an anchor on Overview, not a route. */
export const NAV = [
  { id: "overview", label: "Overview", href: "#/overview" },
  { id: "map", label: "Climate map", href: "#/map" },
  { id: "planner", label: "Trial planner", href: "#/planner" },
  { id: "prediction", label: "Yield benchmark", href: "#/prediction" },
  { id: "methods", label: "Methods", href: "#/overview#data-and-methods" },
] as const;
/** Fixed Methods anchors; `source-{id}` anchors are open-ended, see isMethodsAnchor. */
const BLOCK_ANCHORS = ["data-and-methods", "faq", "about", "credits", "glossary", "sources"] as const;
/** Block anchors above plus the eight section ids of `METHODS_SECTIONS` (task 5.2). */
export const METHODS_ANCHORS: readonly string[] = [...BLOCK_ANCHORS, ...METHODS_SECTIONS.map((s) => s.id)];
export function isMethodsAnchor(a: string): boolean {
  return METHODS_ANCHORS.includes(a) || /^source-.+/.test(a);
}
/** Footer anchor that the old Methods route now points to. */
export const METHODS_ANCHOR = "data-and-methods";

/**
 * Splits a hash such as `#/map?scenario=a&county=19001#details` into the route id, the query part
 * (`?scenario=a&county=19001`, kept across redirects so deep links survive) and an optional in-page anchor.
 */
export function parseHash(hash: string): { id: string; query: string; anchor: string } {
  const body = hash.replace(/^#\/?/, "");
  const hashAt = body.indexOf("#");
  const anchor = hashAt >= 0 ? body.slice(hashAt + 1) : "";
  const beforeAnchor = hashAt >= 0 ? body.slice(0, hashAt) : body;
  const qAt = beforeAnchor.indexOf("?");
  const id = qAt >= 0 ? beforeAnchor.slice(0, qAt) : beforeAnchor;
  const query = qAt >= 0 ? beforeAnchor.slice(qAt) : "";
  return { id, query, anchor };
}

/** The hash an old or unknown hash should become, or null when it is already a valid four-page hash. */
export function redirectTarget(hash: string): string | null {
  if (hash === "" || hash === "#" || hash === "#/") return null;
  const { id, query, anchor } = parseHash(hash);
  if (ROUTES.some((r) => r.id === id)) return null;
  // Own-property lookup: ids such as "valueOf" or "__proto__" must not resolve through Object.prototype.
  const to = Object.hasOwn(REDIRECTS, id) ? REDIRECTS[id] : "overview";
  const finalAnchor = id === "methods" ? anchor || METHODS_ANCHOR : "";
  return `#/${to}${query}${finalAnchor ? `#${finalAnchor}` : ""}`;
}

function current(): RouteId {
  const target = redirectTarget(window.location.hash);
  if (target) window.history.replaceState(null, "", `${window.location.pathname}${window.location.search}${target}`);
  const { id } = parseHash(window.location.hash);
  const hit = ROUTES.find((r) => r.id === id);
  return hit ? hit.id : "overview";
}

export function useRoute(): RouteId {
  const [route, setRoute] = useState<RouteId>(current);
  useEffect(() => {
    const onHash = () => setRoute(current());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);
  return route;
}

/** The in-page anchor of the current hash (for example `data-and-methods`), or "" when there is none. */
export function currentAnchor(): string {
  return parseHash(window.location.hash).anchor;
}
export function useAnchor(): string {
  const [anchor, setAnchor] = useState<string>(currentAnchor);
  useEffect(() => {
    const onHash = () => setAnchor(currentAnchor());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);
  return anchor;
}
