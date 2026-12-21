import { useEffect } from "react";
import { isMethodsAnchor, type RouteId } from "./route";

const SUFFIX = " \u00b7 TrialShift AI";

/** Distinct title and description per route, and for the Methods view (an anchor on Overview). */
export const PAGE_META: Record<RouteId | "methods", { title: string; description: string }> = {
  overview: {
    title: "Overview",
    description: "Where maize variety trials in the US Corn Belt are missing climate conditions, and which trials to run next.",
  },
  map: {
    title: "Climate map",
    description: "County map of Corn Belt climate conditions that past maize variety trials did and did not cover.",
  },
  prediction: {
    title: "Yield benchmark",
    description: "A held-out benchmark of how well models predict maize yield for new sites and years.",
  },
  planner: {
    title: "Trial planner",
    description: "Ranks counties where a new maize variety trial would add the most missing climate coverage.",
  },
  methods: {
    title: "Methods",
    description: "Data sources, methods, glossary, credits and limits behind TrialShift AI.",
  },
};

export function metaFor(route: RouteId, anchor: string): { title: string; description: string } {
  const m = PAGE_META[route === "overview" && isMethodsAnchor(anchor) ? "methods" : route];
  return { title: m.title + SUFFIX, description: m.description };
}

/** Keeps document.title and the meta description in step with the current route. */
export function usePageMeta(route: RouteId, anchor: string): void {
  useEffect(() => {
    const { title, description } = metaFor(route, anchor);
    document.title = title;
    document.querySelector('meta[name="description"]')?.setAttribute("content", description);
  }, [route, anchor]);
}
