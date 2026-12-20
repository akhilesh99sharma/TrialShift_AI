import { useCallback, useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { parseHash, type RouteId } from "../../route";
import { TOUR_START_EVENT, isTourDone, markTourDone } from "./tourState";

interface Step {
  id: string;
  /** The route the target lives on. The tour opens it when the visitor is elsewhere. */
  route?: RouteId;
  /** Stable selectors: a `data-tour` attribute first, then an existing id or label. The first visible match is used. */
  selector: string;
  title: string;
  text: string;
}

/** Four steps: the map, the scenario switch, the metric switch and the Trial Planner. The text carries no figures. */
export const TOUR_STEPS: Step[] = [
  {
    id: "map",
    route: "map",
    selector: '[data-tour="map"], #county-map',
    title: "The county map",
    text: "Each county is coloured by how far its climate is from the nearest trial location. Click a county to open its profile.",
  },
  {
    id: "scenario",
    route: "map",
    selector: '[data-tour="scenario"], fieldset[aria-label="Scenario"]',
    title: "Scenario switch",
    text: "Switch between the observed climate and the two future pathways, ssp245 and ssp585. Each view is precomputed.",
  },
  {
    id: "metric",
    route: "map",
    selector: '[data-tour="metric"]',
    title: "Metric switch",
    text: "Choose what colours the counties, for example the coverage distance or the production-weighted gap score.",
  },
  {
    id: "planner",
    selector: '[data-tour="planner"], [data-tour="menu"]',
    title: "Trial Planner",
    text: "Open the Trial Planner to see which counties would close the most climate gap for a hypothetical budget.",
  },
];

const reducedMotion = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;

function findTarget(selector: string): HTMLElement | null {
  for (const el of Array.from(document.querySelectorAll<HTMLElement>(selector))) {
    const r = el.getBoundingClientRect();
    if (r.width > 0 && r.height > 0) return el;
  }
  return null;
}

interface Box {
  top: number;
  left: number;
  width: number;
  height: number;
}

/**
 * Usage (AppShell): `<Tour route={route} />`
 * First-visit guided tour. It opens by itself when localStorage has no `trialshift.tour.v1` value, and again when the
 * footer's "Take the tour" button fires `TOUR_START_EVENT`. It is a modal `role="dialog"` with a label, Back, Next
 * and Skip buttons, a gold highlight ring around the target, Escape to close, a Tab trap, focus moved into the dialog
 * on open and returned to the opener on close. The page behind is `inert` while it is open. The ring has no
 * animation under `prefers-reduced-motion`. Closing by any route stores "done" under the one key.
 */
export function Tour({ route }: { route: RouteId }) {
  const [open, setOpen] = useState(false);
  const [index, setIndex] = useState(0);
  const [box, setBox] = useState<Box | null>(null);
  const dialogRef = useRef<HTMLDivElement>(null);
  const primaryRef = useRef<HTMLButtonElement>(null);
  const openerRef = useRef<HTMLElement | null>(null);
  const startHashRef = useRef("");
  const descId = useId();
  const step = TOUR_STEPS[index];
  const last = index === TOUR_STEPS.length - 1;

  const begin = useCallback(() => {
    openerRef.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    startHashRef.current = window.location.hash || "#/overview";
    setIndex(0);
    setBox(null);
    setOpen(true);
  }, []);

  // First visit, and replay.
  useEffect(() => {
    if (!isTourDone()) begin();
    window.addEventListener(TOUR_START_EVENT, begin);
    return () => window.removeEventListener(TOUR_START_EVENT, begin);
  }, [begin]);

  const close = useCallback(() => {
    markTourDone();
    setOpen(false);
    const back = startHashRef.current;
    const moved = back !== "" && parseHash(back).id !== parseHash(window.location.hash).id;
    if (moved) window.location.replace(back);
    const giveFocusBack = () => {
      const opener = openerRef.current;
      const el = opener && opener.isConnected && opener !== document.body ? opener : document.getElementById("page-title");
      el?.focus();
    };
    window.setTimeout(giveFocusBack, 0);
    // A route change moves focus to the page heading; take it back once that has happened.
    if (moved) window.setTimeout(giveFocusBack, 200);
  }, []);

  // While open: the page behind is inert, Escape closes, Tab stays inside the dialog.
  useEffect(() => {
    if (!open) return;
    const root = document.getElementById("root");
    root?.setAttribute("inert", "");
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        close();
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
    return () => {
      document.removeEventListener("keydown", onKey, true);
      root?.removeAttribute("inert");
    };
  }, [open, close]);

  // Each step: open its route, find its target, scroll it into view and keep the ring on it.
  useEffect(() => {
    if (!open) return;
    if (step.route && step.route !== route) window.location.replace(`#/${step.route}`);
    let scrolledTo: HTMLElement | null = null;
    let lastBox = "";
    const tick = () => {
      const el = findTarget(step.selector);
      if (!el) {
        if (lastBox !== "") setBox(null);
        lastBox = "";
        return;
      }
      if (scrolledTo !== el) {
        scrolledTo = el;
        const r = el.getBoundingClientRect();
        const tall = r.height > window.innerHeight * 0.55;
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

  if (!open) return null;
  const pad = 6;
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
        aria-label={`Guided tour, step ${index + 1} of ${TOUR_STEPS.length}: ${step.title}`}
        aria-describedby={descId}
        className="tour-dialog"
      >
        <div aria-live="polite">
          <p className="tour-count">
            Step {index + 1} of {TOUR_STEPS.length}
          </p>
          <p className="tour-title">{step.title}</p>
          <p id={descId} className="tour-text">
            {step.text}
          </p>
        </div>
        <div className="tour-actions">
          <button type="button" className="tour-btn tour-btn-quiet" onClick={close}>
            Skip tour
          </button>
          <span className="tour-spacer" />
          {index > 0 ? (
            <button type="button" className="tour-btn" onClick={() => setIndex((i) => Math.max(0, i - 1))}>
              Back
            </button>
          ) : null}
          <button ref={primaryRef} type="button" className="tour-btn tour-btn-primary" onClick={last ? close : () => setIndex((i) => i + 1)}>
            {last ? "Done" : "Next"}
          </button>
        </div>
      </div>
    </div>,
    document.body,
  );
}
