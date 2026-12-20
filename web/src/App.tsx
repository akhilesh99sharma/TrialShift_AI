import type { ReactNode } from "react";
import { useRoute, type RouteId } from "./route";
import { Overview } from "./pages/Overview";
import { WhereToTest } from "./pages/WhereToTest";
import { VarietyPrediction } from "./pages/VarietyPrediction";
import { WhatToTestNext } from "./pages/WhatToTestNext";
import { AppShell } from "./ui";

const PAGES: Record<RouteId, () => ReactNode> = {
  overview: () => <Overview />,
  // Rebuilt in task 20.4: full-bleed bands, so no Legacy wrapper.
  map: () => <WhereToTest />,
  prediction: () => <VarietyPrediction />,
  planner: () => <WhatToTestNext />,
};

export function App() {
  const route = useRoute();
  return <AppShell route={route}>{PAGES[route]()}</AppShell>;
}
