// First-pick beneficiaries (task 5.8, Requirement 5.6). The export comes from the equal-cost run (unit costs),
// (a different run from the matched-budget plan), so it is attached to the displayed plan only when both runs name the same first county.
import { csvContract } from "../../data/useSlice";
import { num } from "../../data/csv";
import type { Manifest } from "../../data/loadExport";
import type { PlanResult } from "./plan";
export const FIRST_PICK_SLUG = "allocation/first_pick_beneficiaries.csv";
export const firstPickContract = csvContract([
  "run_id", "pathway", "plan_cost", "step", "region_id", "target_name", "target_state", "weighted_reduction", "share_of_pick_gain", "n_targets_improved",
]);
export type FirstPickView =
  | { status: "ready"; county: string; state: string; share: number; nImproved: number; helped: { name: string; state: string }[] }
  | { status: "not_evaluated"; reason: string };
export function firstPickView(rows: Record<string, string>[], manifest: Manifest, plan: PlanResult): FirstPickView {
  const step1 = plan.greedy.steps[0];
  if (!step1) return { status: "not_evaluated", reason: "The displayed plan has no first pick." };
  const mine = rows.filter((r) => r.pathway === plan.key.pathway && r.step === "1" && r.run_id === manifest.run_id);
  if (mine.length === 0) return { status: "not_evaluated", reason: "No equal-cost explanation was exported for this pathway." };
  const ids = Array.from(new Set(mine.map((r) => r.region_id)));
  if (ids.length !== 1 || ids[0] !== String(step1.regionId)) {
    return { status: "not_evaluated", reason: "The equal-cost run picked a different first county than this plan, so its explanation does not apply." };
  }
  // Total gain of the pick, recovered from the export itself: a target's reduction divided by its share of that gain.
  const red = num(mine[0]!.weighted_reduction);
  const sh = num(mine[0]!.share_of_pick_gain);
  const gain = red !== null && sh !== null && sh > 0 ? red / sh : null;
  if (gain === null || !(plan.baselineWeightedDistance > 0)) return { status: "not_evaluated", reason: "The first pick has no exported gain." };
  const n = num(mine[0]!.n_targets_improved);
  if (n === null) return { status: "not_evaluated", reason: "The count of improved counties is missing." };
  const helped = [...mine]
    .sort((a, b) => (num(b.weighted_reduction) ?? 0) - (num(a.weighted_reduction) ?? 0))
    .slice(0, 5)
    .map((r) => ({ name: r.target_name ?? "", state: r.target_state ?? "" }));
  return { status: "ready", county: step1.regionName, state: step1.state, share: gain / plan.baselineWeightedDistance, nImproved: n, helped };
}