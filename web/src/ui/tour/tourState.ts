/** The one localStorage key of the guided tour. Its value is "done" once the visitor finished or dismissed it. */
export const TOUR_KEY = "trialshift.tour.v1";
/** Window event that starts the tour again ("Take the tour" in the footer). */
export const TOUR_START_EVENT = "trialshift:tour-start";

/** Where the visitor was when the Tour opened. Restored on DONE, SKIP and ESC. The opener is an opaque handle (an element in the view). */
export interface TourStart {
  /** The full hash including the query string. */
  hash: string;
  scrollY: number;
  opener: unknown;
}
export interface TourState {
  open: boolean;
  index: number;
  /** The current step's target was not found: the view shows a veil and the text only. */
  targetMissing: boolean;
  start: TourStart | null;
}
export type TourEvent =
  | { type: "START"; start: TourStart }
  | { type: "NEXT"; steps: number }
  | { type: "BACK" }
  | { type: "DONE" }
  | { type: "SKIP" }
  | { type: "ESC" }
  /** The visitor chose a step action that names another route. The only event that navigates. */
  | { type: "GO"; hash: string }
  | { type: "TARGET_MISSING" }
  /** Storage was read on load. Whatever it holds (empty, blocked, "done"), the Tour stays closed. */
  | { type: "LOAD"; stored: string | null };
export type TourEffect =
  | { type: "restore"; start: TourStart }
  | { type: "navigate"; hash: string }
  | { type: "markDone" };
export interface TourResult {
  state: TourState;
  effects: TourEffect[];
}
export const TOUR_CLOSED: TourState = { open: false, index: 0, targetMissing: false, start: null };
const none = (state: TourState): TourResult => ({ state, effects: [] });
/**
 * Pure reducer of the Tour. It never reads storage and never touches the location: it returns the next state and a
 * list of effects the view performs. Only START opens the Tour; LOAD, NEXT, BACK and TARGET_MISSING cannot, and only GO emits a navigation.
 */
export function tourReducer(state: TourState, event: TourEvent): TourResult {
  switch (event.type) {
    case "START":
      return none({ open: true, index: 0, targetMissing: false, start: event.start });
    case "NEXT":
      if (!state.open) return none(state);
      return none({ ...state, index: Math.min(state.index + 1, Math.max(0, event.steps - 1)), targetMissing: false });
    case "BACK":
      if (!state.open) return none(state);
      return none({ ...state, index: Math.max(0, state.index - 1), targetMissing: false });
    case "DONE":
    case "SKIP":
    case "ESC": {
      if (!state.open) return none(state);
      const effects: TourEffect[] = [{ type: "markDone" }];
      if (state.start) effects.push({ type: "restore", start: state.start });
      return { state: TOUR_CLOSED, effects };
    }
    case "GO":
      if (!state.open) return none(state);
      return { state: TOUR_CLOSED, effects: [{ type: "markDone" }, { type: "navigate", hash: event.hash }] };
    case "TARGET_MISSING":
      return state.open && !state.targetMissing ? none({ ...state, targetMissing: true }) : none(state);
    case "LOAD":
      return none(state.open ? state : TOUR_CLOSED);
  }
}
/** What storage holds, for the LOAD event. A blocked or failing storage reads as null. It is never used to open the Tour. */
export function readTourStorage(): string | null {
  try {
    return window.localStorage.getItem(TOUR_KEY);
  } catch {
    return null;
  }
}
/** Remember that the Tour was seen. Never opens the Tour and never throws. */
export function markTourDone(): void {
  try {
    window.localStorage.setItem(TOUR_KEY, "done");
  } catch {
    /* storage blocked: nothing to remember, the Tour still opens on request from memory */
  }
}
/** What `startTour` hands to the Tour in the event detail, so a lazily loaded Tour still restores the press-time view. */
export interface TourStartDetail {
  start?: TourStart;
}

/**
 * Pure: the start to restore. A start captured at the press wins; the fallback (read when the Tour mounted) is used
 * only when the event carried none, for example a bare `Event` fired by another caller.
 */
export function resolveTourStart(detail: unknown, fallback: () => TourStart): TourStart {
  const s = (detail as TourStartDetail | null | undefined)?.start;
  return s && typeof s.hash === "string" && typeof s.scrollY === "number" ? s : fallback();
}

/** Read where the visitor is now: hash, scroll and the focused element. */
export function captureTourStart(): TourStart {
  return {
    hash: window.location.hash || "#/overview",
    scrollY: window.scrollY,
    opener: document.activeElement instanceof HTMLElement ? document.activeElement : null,
  };
}

/** Open the tour on its first step. The start is captured here, at the press, before the Tour chunk loads. */
export function startTour(): void {
  try {
    const detail: TourStartDetail = { start: captureTourStart() };
    window.dispatchEvent(new CustomEvent(TOUR_START_EVENT, { detail }));
  } catch {
    /* no window: nothing to open */
  }
}

/** The element to focus when the Tour closes: the opener while it is usable, else the fallback. */
export function pickFocus<T>(opener: unknown, usable: (o: unknown) => o is T, fallback: T | null): T | null {
  return usable(opener) ? opener : fallback;
}