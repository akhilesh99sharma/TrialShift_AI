import { NotEvaluatedYet } from "../../ui";
import { useSlice } from "../../data/useSlice";
import { keyString } from "../../data/keyed";
import { FIRST_PICK_SLUG, firstPickContract, firstPickView } from "./firstPickView";
import type { PlanResult } from "./plan";
/** One short explanation below the plan: why the first county was picked and which counties it helps. */
export function FirstPick({ plan }: { plan: PlanResult }) {
  const s = useSlice(FIRST_PICK_SLUG, firstPickContract);
  if (s.status === "loading") return null;
  const view = s.status === "ready" ? firstPickView(s.data.rows, s.manifest, plan) : null;
  const first = plan.greedy.steps[0];
  return (
    <section data-testid="first-pick" data-plan-key={keyString(plan.key)} aria-label="Why the first county" className="shell py-3 text-sm text-ink-700">
      {view?.status === "ready" ? (
        <p className="m-0">
          <strong>Why {view.county}, {view.state} comes first (SIMULATED, hypothetical costs).</strong> In the equal-cost run it removes{" "}
          {(view.share * 100).toFixed(1)}% of the starting weighted distance and improves {view.nImproved} target counties. It helps
          most: {view.helped.map((h) => `${h.name}, ${h.state}`).join("; ")}.
        </p>
      ) : (
        <NotEvaluatedYet
          label={`explanation of the first pick${first ? ` (${first.regionName}, ${first.state})` : ""}`}
          reason={view?.status === "not_evaluated" ? view.reason : "The first-pick export is unavailable."}
        />
      )}
    </section>
  );
}