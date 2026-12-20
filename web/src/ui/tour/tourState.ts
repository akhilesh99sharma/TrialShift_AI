/** The one localStorage key of the guided tour. Its value is "done" once the visitor finished or dismissed it. */
export const TOUR_KEY = "trialshift.tour.v1";
/** Window event that starts the tour again ("Take the tour" in the footer). */
export const TOUR_START_EVENT = "trialshift:tour-start";

/** True when the tour was already finished or dismissed. A blocked or failing storage counts as "done" so the tour never nags. */
export function isTourDone(): boolean {
  try {
    return window.localStorage.getItem(TOUR_KEY) === "done";
  } catch {
    return true;
  }
}

export function markTourDone(): void {
  try {
    window.localStorage.setItem(TOUR_KEY, "done");
  } catch {
    /* storage blocked: the tour simply shows again next visit */
  }
}

/** Open the tour on its first step. */
export function startTour(): void {
  window.dispatchEvent(new Event(TOUR_START_EVENT));
}
