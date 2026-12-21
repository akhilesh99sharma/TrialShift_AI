// Overview route: the Landing, or the lazy MethodsView when a Methods anchor is present (Req 19).
import { Suspense, lazy } from "react";
import { useAnchor, isMethodsAnchor } from "../route";
import { Landing } from "./overview/Landing";
import { Skeleton } from "../ui/Skeleton";

const MethodsView = lazy(() => import("./methods/MethodsView").then((m) => ({ default: m.MethodsView })));

/** Route entry: renders only MethodsView for a Methods anchor, otherwise the Landing. */
export function Overview() {
  const anchor = useAnchor();
  return isMethodsAnchor(anchor) ? (
    <Suspense fallback={<div className="shell py-10"><Skeleton label="methods" height="60vh" /></div>}>
      <MethodsView />
    </Suspense>
  ) : (
    <Landing />
  );
}
