import { lazy, Suspense, type ReactNode } from "react";
import { useAnchor, useRoute, type RouteId } from "./route";
import { usePageMeta } from "./pageMeta";
import { AppShell } from "./ui/AppShell";
import { Skeleton } from "./ui/Skeleton";

// Each route page is its own chunk, so the landing route does not download the map or chart code of the others.
const Overview = lazy(() => import("./pages/Overview").then((m) => ({ default: m.Overview })));
const WhereToTest = lazy(() => import("./pages/WhereToTest").then((m) => ({ default: m.WhereToTest })));
const VarietyPrediction = lazy(() => import("./pages/VarietyPrediction").then((m) => ({ default: m.VarietyPrediction })));
const WhatToTestNext = lazy(() => import("./pages/WhatToTestNext").then((m) => ({ default: m.WhatToTestNext })));

const PAGES: Record<RouteId, () => ReactNode> = {
  overview: () => <Overview />,
  // Rebuilt in task 20.4: full-bleed bands, so no Legacy wrapper.
  map: () => <WhereToTest />,
  prediction: () => <VarietyPrediction />,
  planner: () => <WhatToTestNext />,
};

export function App() {
  const route = useRoute();
  usePageMeta(route, useAnchor());
  return (
    <AppShell route={route}>
      <Suspense fallback={<Skeleton label="page" height="60vh" />}>{PAGES[route]()}</Suspense>
    </AppShell>
  );
}
