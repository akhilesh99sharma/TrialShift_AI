import { fmt } from "../../data/csv";
import { SLUG } from "../../data/exports";
import { useSlice } from "../../data/useSlice";
import { countyContract } from "../select/parts";
import type { Shapes } from "../../ui/MapPanel";
import type { PlanResult } from "./plan";

/** Reads `?county=` from the hash query and returns it when it is a five-digit FIPS code. */
export function countyFromHash(hash: string): string | null {
  const q = new URLSearchParams(hash.split("?")[1]?.split("#")[0] ?? "");
  const c = q.get("county");
  return c && /^\d{5}$/.test(c) ? c : null;
}

const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);

/**
 * One short note for the county carried from the map (`?county=`): is it in the displayed plan, and if not, its own
 * gap status and what the exports say. Every figure is read from the loaded exports; nothing is inferred.
 */
export function CountyInPlan({ fips, plan, selection }: { fips: string; plan: PlanResult; selection: Shapes | null }) {
  const gap = useSlice(plan.key.pathway === "ssp585" ? SLUG.countySsp585 : SLUG.countySsp245, countyContract);
  const step = plan.greedy.steps.find((s) => s.regionId === fips);
  const sel = selection?.features.find((f) => f.properties?.region_id === fips)?.properties ?? null;
  const gapProps = gap.status === "ready" ? (gap.data.features.find((f) => f.properties?.region_id === fips)?.properties ?? null) : null;
  const name = step ? `${step.regionName}, ${step.state}` : String(sel?.region_name ?? gapProps?.region_name ?? `County ${fips}`);
  const nAbove = num(gapProps?.n_models_above);
  const nModels = num(gapProps?.n_models);
  const gapText =
    nAbove !== null && nModels !== null
      ? `Gap status: ${nAbove} of ${nModels} climate models place it above the coverage threshold.`
      : gap.status === "loading"
        ? ""
        : "Gap status is not published for this county.";
  if (step) {
    return (
      <p data-testid="county-in-plan" data-county={fips} data-in-plan="true" className="shell m-0 py-2 text-sm text-ink-700">
        <strong>{name} is step {step.step} of this plan</strong>
        {step.marginalGain !== null ? <> with a marginal gain of {fmt(step.marginalGain)}</> : null} (SIMULATED, hypothetical costs). {gapText}
      </p>
    );
  }
  const rank = num(sel?.rank_weighted);
  const total = selection ? selection.features.filter((f) => num(f.properties?.rank_weighted) !== null).length : 0;
  const reason = rank !== null && total > 0 ? ` Its standalone gain ranks ${rank} of ${total} candidate counties.` : "";
  return (
    <p data-testid="county-in-plan" data-county={fips} data-in-plan="false" className="shell m-0 py-2 text-sm text-ink-700">
      <strong>{name} is not in this plan.</strong> {gapText}
      {reason}
    </p>
  );
}
