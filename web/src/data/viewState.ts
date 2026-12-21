// View state in the URL (design C28, Requirement 23.4 and 23.5). Pure functions, no DOM access.
// Grammar: `#/{route}?{k=v&...}` with a fixed key order per route. Unknown keys are dropped and invalid
// values are dropped, so parse(format(x)) equals x for valid x and format(parse(h)) is a fixed point.
import { parseHash, redirectTarget, ROUTES, type RouteId } from "../route";

export type Mode = string;
export interface ViewState {
  scenario?: string;
  county?: string;
  metric?: string;
  /** Map compare partner, URL key `compare`. */
  compare?: string;
  mode?: Mode;
  budget?: number;
  k?: number;
  cost?: string;
  tab?: string;
  task?: string;
}
export type ViewKey = keyof ViewState;
export interface ParsedView {
  route: RouteId;
  state: ViewState;
}

/** Keys each route keeps, in the order they are written. */
export const ROUTE_KEYS: Record<RouteId, readonly ViewKey[]> = {
  overview: [],
  map: ["scenario", "county", "metric", "compare"],
  planner: ["scenario", "cost", "budget", "mode", "k", "tab", "county"],
  prediction: ["task"],
};

const TOKEN = /^[A-Za-z0-9_.-]{1,64}$/;
const COUNTY = /^\d{5}$/;
const NUMBER = /^\d{1,7}(\.\d{1,4})?$/;
const INT = /^\d{1,4}$/;

function validate(key: ViewKey, raw: string): string | number | undefined {
  switch (key) {
    case "county":
      return COUNTY.test(raw) ? raw : undefined;
    case "budget": {
      if (!NUMBER.test(raw)) return undefined;
      const n = Number(raw);
      return Number.isFinite(n) ? n : undefined;
    }
    case "k":
      return INT.test(raw) ? Number(raw) : undefined;
    default:
      return TOKEN.test(raw) ? raw : undefined;
  }
}

function encode(key: ViewKey, v: unknown): string | undefined {
  if (typeof v === "number") {
    if (!Number.isFinite(v) || v < 0) return undefined;
    const s = String(v);
    return validate(key, s) === v ? s : undefined;
  }
  if (typeof v !== "string") return undefined;
  return validate(key, v) === undefined ? undefined : v;
}

/** Parses a hash such as `#/map?scenario=ssp245&county=19169`. Old hashes follow the redirect table. */
export function parseViewState(hash: string): ParsedView {
  const target = redirectTarget(hash);
  const { id, query } = parseHash(target ?? hash);
  const route = (ROUTES.find((r) => r.id === id)?.id ?? "overview") as RouteId;
  const allowed = ROUTE_KEYS[route];
  const params = new URLSearchParams(query.replace(/^\?/, ""));
  // Legacy alias: the prediction page also read ?partition=.
  if (route === "prediction" && !params.has("task") && params.has("partition")) params.set("task", params.get("partition") ?? "");
  const state: Record<string, string | number> = {};
  for (const key of allowed) {
    const raw = params.get(key);
    if (raw === null) continue;
    const v = validate(key, raw);
    if (v !== undefined) state[key] = v;
  }
  return { route, state: state as ViewState };
}

/** Builds `#/{route}?...` with fixed key order. Keys the route does not use and invalid values are dropped. */
export function formatViewState(route: RouteId, state: ViewState): string {
  const parts: string[] = [];
  for (const key of ROUTE_KEYS[route]) {
    const s = encode(key, state[key]);
    if (s !== undefined) parts.push(`${key}=${s}`);
  }
  return `#/${route}${parts.length ? `?${parts.join("&")}` : ""}`;
}