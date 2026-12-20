import { Component, useEffect, type ReactNode } from "react";
import { ROUTES, currentAnchor, parseHash, redirectTarget, type RouteId } from "../route";
import { AppHeader } from "./AppHeader";
import { Footer } from "./Footer";
import { Tour } from "./tour/Tour";

/** A failure in one route is contained here so other routes keep working (Req 18.8). */
class RouteBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    if (this.state.failed) {
      return (
        <div className="shell py-10">
          <div
            className="rounded-xl border border-dashed border-border bg-surface p-6 text-ink-500 not-evaluated"
            role="status"
          >
            <strong className="text-ink-900">Not evaluated yet</strong>
            <div>The data for this route is unavailable. The other sections still work.</div>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

/** Scrolls to an in-page anchor such as `data-and-methods` (hash routing cannot use plain `#id` links). */
function scrollToAnchor(anchor: string): boolean {
  const el = anchor ? document.getElementById(anchor) : null;
  if (!el) return false;
  const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  el.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
  // Lazy images and charts change the page height while the scroll runs, which leaves the target off screen.
  // For a short time, keep the target at the top whenever the page height changes, unless the visitor takes over.
  if (typeof ResizeObserver !== "undefined") {
    const ro = new ResizeObserver(() => el.scrollIntoView({ behavior: "auto", block: "start" }));
    const stop = () => {
      ro.disconnect();
      window.clearTimeout(timer);
      for (const ev of ["wheel", "touchstart", "keydown", "mousedown"]) window.removeEventListener(ev, stop);
    };
    const timer = window.setTimeout(stop, 2500);
    for (const ev of ["wheel", "touchstart", "keydown", "mousedown"]) window.addEventListener(ev, stop, { passive: true });
    ro.observe(document.body);
  }
  return true;
}

/**
 * Usage (App.tsx): `<AppShell route={route}>{page}</AppShell>`.
 * Full-bleed shell: the sticky dark `AppHeader` (four routes, active page in gold, mobile menu), the skip link,
 * a full-width `<main>` and the dark multi-column `Footer`. `<main>` adds NO width or padding: each page builds
 * its own bands with `PageHero`, `Band` and `Container` (the content grid is `max-width: 90rem`).
 * It also sets the document title, moves focus to the page's `#page-title` heading on navigation (so every page
 * renders one heading with `id="page-title"` and `tabIndex={-1}`), and scrolls to a hash anchor such as
 * `#/overview#data-and-methods` when one is present.
 */
export function AppShell({ route, children }: { route: RouteId; children: ReactNode }) {
  const label = ROUTES.find((r) => r.id === route)?.label ?? "";

  useEffect(() => {
    document.title = `${label} | TrialShift AI`;
    const anchor = currentAnchor();
    if (anchor) {
      // Wait one frame so the page and footer have rendered.
      const id = window.requestAnimationFrame(() => {
        if (!scrollToAnchor(anchor)) document.getElementById("page-title")?.focus({ preventScroll: false });
      });
      return () => window.cancelAnimationFrame(id);
    }
    document.getElementById("page-title")?.focus({ preventScroll: false });
  }, [route, label]);

  // A link to `#/overview#data-and-methods` while already on the overview changes only the anchor.
  useEffect(() => {
    const onHash = () => {
      // This listener runs before the router rewrites an old hash such as #/methods, so read the anchor the
      // rewritten hash will carry.
      const target = redirectTarget(window.location.hash);
      scrollToAnchor(target ? parseHash(target).anchor : currentAnchor());
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  return (
    <div className="flex min-h-screen w-full flex-col bg-ivory text-ink-900">
      <a
        className="absolute left-2 top-0 z-50 -translate-y-full rounded-b-md bg-forest px-4 py-2 text-sm font-semibold text-white no-underline focus:translate-y-0"
        href="#main"
        onClick={(e) => {
          e.preventDefault();
          document.getElementById("main")?.focus();
        }}
      >
        Skip to content
      </a>

      <AppHeader route={route} />

      <main id="main" tabIndex={-1} className="w-full min-w-0 flex-1 outline-none">
        <RouteBoundary key={route}>{children}</RouteBoundary>
      </main>

      <Footer />
      <Tour route={route} />
    </div>
  );
}
