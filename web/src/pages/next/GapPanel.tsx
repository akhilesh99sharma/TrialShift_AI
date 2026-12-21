import { csvContract, useSlice } from "../../data/useSlice";
import { GAP_COUNTS_COLUMNS, GAP_COUNTS_SLUG, gapCountsOf } from "./gapCounts";
import { ProvenancePopover } from "../../ui";
/** Own_Gap and Marginal_Contribution, kept apart. The counts are computed from the projected-coverage export. */
export function GapPanel() {
  const s = useSlice(GAP_COUNTS_SLUG, csvContract(GAP_COUNTS_COLUMNS));
  const c = s.status === "ready" ? gapCountsOf(s.data) : null;
  const n = (v: number | undefined) => (v === undefined ? "not available" : v.toLocaleString("en-US"));
  return (
    <section data-testid="gap-panel" aria-labelledby="gap-panel-title" className="grid gap-3 rounded-md border border-border bg-ivory p-4 text-sm text-ink-700">
      <h3 id="gap-panel-title" className="m-0 text-base font-bold text-forest">Own gap and marginal contribution</h3>
      <dl className="m-0 grid gap-3 md:grid-cols-2">
        <div>
          <dt className="font-bold">Own_Gap</dt>
          <dd className="m-0">A county&apos;s own distance to the nearest trial climate, when it is above the cutoff.</dd>
        </div>
        <div>
          <dt className="font-bold">Marginal_Contribution</dt>
          <dd className="m-0">The extra coverage a selected county gives to other counties.</dd>
        </div>
      </dl>
      <p className="m-0" data-testid="gap-counts">
        <strong data-count="eligible">{n(c?.eligible)}</strong> eligible counties.{" "}
        <strong data-count="any">{n(c?.flaggedAny)}</strong> are flagged in at least one projection.{" "}
        <strong data-count="all">{n(c?.flaggedAll)}</strong> are flagged in all {c?.combinations ?? 4} model and pathway combinations.
      </p>
      {s.status === "ready" ? <span><ProvenancePopover manifest={s.manifest} exportId={GAP_COUNTS_SLUG} /></span> : null}
    </section>
  );
}