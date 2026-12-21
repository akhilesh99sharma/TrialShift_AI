import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import type { RouteId } from "../../route";
import { placeDialog } from "./placeDialog";
import { TOUR_CLOSED, TOUR_START_EVENT, captureTourStart, markTourDone, resolveTourStart, pickFocus, readTourStorage, tourReducer, type TourEffect, type TourEvent, type TourState, type TourStart } from "./tourState";

export interface Step {
  id: string;
  /** Stable selector: a `data-tour` attribute (or the smaller `data-tour-focus` element). The first visible match is used. */
  selector: string;
  title: string;
  text: string;
}
/**
 * Steps per route. Each step targets only an element on its own route, through a plain `data-tour` or
 * `data-tour-focus` attribute. The text carries no figures.
 */
export const TOURS: Record<RouteId, Step[]> = {
  overview: [
    {
      id: "title",
      selector: '[data-tour="landing-title"]',
      title: "The question",
      text: "This page states the problem: crop trials are placed for yesterday's climate.",
    },
    {
      id: "start",
      selector: '[data-tour="landing-primary"]',
      title: "Start with the map",
      text: "Open the climate map to see which counties sit far from any trial location.",
    },
    {
      id: "sources",
      selector: '[data-tour="landing-sources"]',
      title: "Where the data come from",
      text: "The sources behind the comparisons. Each name links to its entry in Methods.",
    },
  ],
  map: [
    {
      id: "question",
      selector: '[data-tour="question"]',
      title: "The question",
      text: "Each tool page opens with the one question it answers.",
    },
    {
      id: "scenario",
      selector: '[data-tour="scenario"]',
      title: "Scenario control",
      text: "Switch between the observed climate and the future climate pathways. Each view is precomputed.",
    },
    {
      id: "map",
      selector: '[data-tour="map"]',
      title: "The county map",
      text: "Each county is coloured by how far its climate is from the nearest trial location. Click a county to open its profile.",
    },
  ],
  planner: [
    {
      id: "tabs",
      selector: '[data-tour="planner-tabs"]',
      title: "Optional sections",
      text: "Cost assumptions, alternative strategies, marginal gains and past-season checks. Each section opens on demand.",
    },
    {
      id: "plan",
      selector: '[data-tour="plan"]',
      title: "Plan controls",
      text: "Pick the climate pathway and set a hypothetical budget. The plan below updates to match.",
    },
  ],
  prediction: [
    {
      id: "task",
      selector: '[data-tour="task"]',
      title: "Task choice",
      text: "Choose trials across years or 2023 only. The result below follows this choice.",
    },
    {
      id: "leaderboard",
      selector: '[data-tour="leaderboard"]',
      title: "Main result",
      text: "The three main models compared by average error on held-out trials. Lower is better. The warning below says these are retrospective results.",
    },
    {
      id: "explore",
      selector: '[data-tour="explore"]',
      title: "Explore the analysis",
      text: "Open these sections for the full ranking, uncertainty ranges, failure cases and checks.",
    },
  ],
};
const reducedMotion = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;

function findTarget(selector: string): HTMLElement | null {
  for (const el of Array.from(document.querySelectorAll<HTMLElement>(selector))) {
    const r = el.getBoundingClientRect();
    if (r.width > 0 && r.height > 0) return el;
  }
  return null;
}

function perform(fx: TourEffect): void {
  if (fx.type === "markDone") markTourDone();
  else if (fx.type === "navigate") window.location.hash = fx.hash;
  else {
    const s = fx.start;
    // `replace` keeps Back from looping through the tour's own entries.
    if (s.hash !== "" && window.location.hash !== s.hash) window.location.replace(s.hash);
    // Scroll and focus after the route has rendered: once on the next task, once after a slow route settles.
    const restore = () => {
      window.scrollTo({ top: s.scrollY, behavior: "auto" });
      pickFocus(s.opener, (o): o is HTMLElement => o instanceof HTMLElement && o.isConnected && o !== document.body, document.getElementById("page-title"))?.focus({ preventScroll: true });
    };
    // After layout: restore once the closed view has painted.
    window.requestAnimationFrame(() => window.requestAnimationFrame(restore));
    window.setTimeout(restore, 0);
    window.setTimeout(restore, 200);
    // A route that renders late (lazy chunk, data) can clamp the first scroll; try once more while the hash is unchanged.
    window.setTimeout(() => {
      if (window.location.hash === s.hash && Math.abs(window.scrollY - s.scrollY) > 2) restore();
    }, 700);
  }
}
interface Box {
  top: number;
  left: number;
  width: number;
  height: number;
}

/**
 * Usage (AppShell): `<Tour route={route} />`
 * Guided tour. It never opens by itself and never changes the location while open: it opens only when the
 * footer's or phone menu's "Take a tour" button fires `TOUR_START_EVENT`. It is a modal `role="dialog"` with a label, Back, Next
 * and Skip buttons, a gold highlight ring around the target, Escape to close, a Tab trap, focus moved into the dialog
 * on open and returned to the opener on close. The ring has no
 * animation under `prefers-reduced-motion`. Closing by any route stores "done" under the one key.
 */
export function Tour({ route, autoStart = false, initialStart }: { route: RouteId; autoStart?: boolean; initialStart?: TourStart | null }) {
  // The reducer stays pure. Effects run once per event, here, never inside a reducer (StrictMode calls reducers twice).
  const [tour, setTour] = useState<TourState>(TOUR_CLOSED);
  const tourRef = useRef<TourState>(TOUR_CLOSED);
  const dispatch = useCallback((e: TourEvent) => {
    const r = tourReducer(tourRef.current, e);
    if (r.state === tourRef.current && r.effects.length === 0) return;
    tourRef.current = r.state;
    setTour(r.state);
    r.effects.forEach(perform);
  }, []);
  const { open, index } = tour;
  const [box, setBox] = useState<Box | null>(null);
  const [size, setSize] = useState({ width: 0, height: 0 });
  const [vp, setVp] = useState({ width: window.innerWidth, height: window.innerHeight });
  const dialogRef = useRef<HTMLDivElement>(null);
  const primaryRef = useRef<HTMLButtonElement>(null);
  const descId = useId();
  const steps = TOURS[route];
  const at = Math.min(index, steps.length - 1);
  const step = steps[at];
  const last = at === steps.length - 1;
  // Replay only. The Tour never opens by itself: LOAD leaves it closed whatever storage holds.
  useEffect(() => {
    dispatch({ type: "LOAD", stored: readTourStorage() });
    const begin = (e?: Event) => dispatch({ type: "START", start: resolveTourStart((e as CustomEvent | undefined)?.detail, captureTourStart) });
    window.addEventListener(TOUR_START_EVENT, begin);
    // Loaded lazily by the press that asked for it: that event already fired, so open with the start it captured.
    if (autoStart) dispatch({ type: "START", start: initialStart ?? captureTourStart() });
    return () => window.removeEventListener(TOUR_START_EVENT, begin);
  }, []);
  // While open: Escape closes and Tab stays inside the dialog. The page behind is not made inert.
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        dispatch({ type: "ESC" });
        return;
      }
      if (e.key !== "Tab" || !dialogRef.current) return;
      const items = Array.from(dialogRef.current.querySelectorAll<HTMLElement>("button:not([disabled])"));
      if (items.length === 0) return;
      const first = items[0];
      const lastItem = items[items.length - 1];
      const active = document.activeElement;
      if (!dialogRef.current.contains(active)) {
        e.preventDefault();
        first.focus();
      } else if (e.shiftKey && active === first) {
        e.preventDefault();
        lastItem.focus();
      } else if (!e.shiftKey && active === lastItem) {
        e.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKey, true);
    return () => document.removeEventListener("keydown", onKey, true);
  }, [open]);  // Each step: open its route, find its target, scroll it into view and keep the ring on it.
  useEffect(() => {
    if (!open) return;
    let scrolledTo: HTMLElement | null = null;
    let lastBox = "";
    const tick = () => {
      const whole = findTarget(step.selector);
      // A target taller than the free space names its smaller `data-tour-focus` element instead, else its first heading,
      // so the dialog can sit beside it without covering it on a phone (Req 1.4).
      const inner = whole && whole.getBoundingClientRect().height > window.innerHeight * 0.55 ? (whole.querySelector<HTMLElement>("[data-tour-focus]") ?? whole.querySelector<HTMLElement>("h2, h3, h4")) : null;
      const el = inner && inner.getBoundingClientRect().height > 0 ? inner : whole;
      if (!el) {
        dispatch({ type: "TARGET_MISSING" });
        if (lastBox !== "") setBox(null);
        lastBox = "";
        return;
      }
      if (scrolledTo !== el) {
        scrolledTo = el;
        const r = el.getBoundingClientRect();
        // Centring leaves the dialog no room above or below the ring: align the target near the top instead (Req 1.4).
        const need = (dialogRef.current?.offsetHeight ?? 220) + 32;
        const tall = r.height > window.innerHeight * 0.55 || (window.innerHeight - r.height) / 2 < need;
        const top = tall ? r.top + window.scrollY - 80 : r.top + window.scrollY - (window.innerHeight - r.height) / 2;
        window.scrollTo({ top: Math.max(0, top), behavior: reducedMotion() ? "auto" : "smooth" });
      }
      const r = el.getBoundingClientRect();
      const next: Box = { top: r.top, left: r.left, width: r.width, height: r.height };
      const key = `${Math.round(next.top)}|${Math.round(next.left)}|${Math.round(next.width)}|${Math.round(next.height)}`;
      if (key !== lastBox) {
        lastBox = key;
        setBox(next);
      }
    };
    setBox(null);
    tick();
    const timer = window.setInterval(tick, 150);
    return () => window.clearInterval(timer);
  }, [open, index, route, step]);

  // Focus moves into the dialog on open and on each step.
  useEffect(() => {
    if (!open) return;
    const id = window.requestAnimationFrame(() => primaryRef.current?.focus());
    return () => window.cancelAnimationFrame(id);
  }, [open, index]);

  // Measure the dialog and the viewport; the position follows from `placeDialog`.
  useLayoutEffect(() => {
    if (!open) return;
    const measure = () => {
      const d = dialogRef.current;
      if (d) setSize((s) => (Math.abs(s.width - d.offsetWidth) > 1 || Math.abs(s.height - d.offsetHeight) > 1 ? { width: d.offsetWidth, height: d.offsetHeight } : s));
      setVp((v) => (v.width === window.innerWidth && v.height === window.innerHeight ? v : { width: window.innerWidth, height: window.innerHeight }));
    };
    measure();
    window.addEventListener("resize", measure);
    return () => window.removeEventListener("resize", measure);
  });
  if (!open) return null;
  const pad = 6;
  const placed = box && size.width > 0 ? placeDialog({ top: box.top - pad, left: box.left - pad, width: box.width + pad * 2, height: box.height + pad * 2 }, size, vp) : null;
  const dialogStyle =
    placed && placed.placement !== "fallback"
      ? { top: placed.top, left: placed.left, right: "auto", bottom: "auto", width: placed.width }
      : undefined;
  return createPortal(
    <div data-tour-root>
      {box ? (
        <div
          aria-hidden="true"
          className="tour-spot"
          style={{ top: box.top - pad, left: box.left - pad, width: box.width + pad * 2, height: box.height + pad * 2 }}
        />
      ) : (
        <div aria-hidden="true" className="tour-veil" />
      )}
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-label={`Guided tour, step ${at + 1} of ${steps.length}: ${step.title}`}
        aria-describedby={descId}
        className="tour-dialog"
        data-placement={placed?.placement}
        style={dialogStyle}
      >
        <div aria-live="polite">
          <p className="tour-count">
            Step {at + 1} of {steps.length}
          </p>
          <p className="tour-title">{step.title}</p>
          <p id={descId} className="tour-text">
            {step.text}
          </p>
        </div>
        <div className="tour-actions">
          <button type="button" className="tour-btn tour-btn-quiet" onClick={() => dispatch({ type: "SKIP" })}>
            Skip tour
          </button>
          <span className="tour-spacer" />
          {index > 0 ? (
            <button type="button" className="tour-btn" onClick={() => dispatch({ type: "BACK" })}>
              Back
            </button>
          ) : null}
          <button ref={primaryRef} type="button" className="tour-btn tour-btn-primary" onClick={() => dispatch(last ? { type: "DONE" } : { type: "NEXT", steps: steps.length })}>
            {last ? "Done" : "Next"}
          </button>
        </div>
      </div>
    </div>,
    document.body,
  );
}
