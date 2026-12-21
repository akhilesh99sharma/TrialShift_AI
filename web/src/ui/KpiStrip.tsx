import type { ReactNode } from "react";
import type { Manifest } from "../data/loadExport";
import { EvidenceBadge } from "../components/EvidenceBadge";
import { NotEvaluatedYet } from "../components/NotEvaluatedYet";
import { Band, type BandTone } from "./Layout";
import type { GlossaryKey } from "./glossary";
import { InfoTip } from "./InfoTip";
import { ProvenanceBadgeContext } from "./ProvenancePopover";

export interface KpiItem {
  label: string;
  /** Read from an export or manifest, never typed into source. `null` or `undefined` shows "Not evaluated yet". */
  value: string | number | null | undefined;
  unit?: string;
  /** One-line source, for example "county_gap_ssp245.geojson, run e0b397f5". */
  source?: string;
  term?: GlossaryKey;
  /** Adds the evidence badge. */
  manifest?: Pick<Manifest, "evidence_type"> | null;
  icon?: ReactNode;
  /** Optional short note under the figure, for example a comparison value read from an export. */
  note?: string;
  /** Optional provenance control, usually a <ProvenancePopover />, shown beside the source line. */
  provenance?: ReactNode;
  /** keyString of the PlanResult this card shows, written as data-plan-key. */
  planKey?: string;
}

/**
 * Usage: `<KpiCard label="Analysis counties" value={n} unit="counties" source="us_counties.json" manifest={m} />`
 * A formal KPI card: small uppercase label, a large tabular figure in forest with a gold top rule, the unit and a
 * one-line source. `value` comes from props only; a missing value shows "Not evaluated yet" with no number.
 */
export function KpiCard({ label, value, unit, source, term, manifest, icon, note, provenance, planKey }: KpiItem) {
  const missing = value === null || value === undefined;
  const shown = typeof value === "number" ? value.toLocaleString("en-US", { maximumFractionDigits: 3 }) : value;
  return (
    <article data-plan-key={planKey} className="relative flex min-w-0 flex-col gap-2 rounded-[10px] border border-border border-t-[3px] border-t-gold bg-surface p-4 shadow-card sm:p-5 xl:p-4">
      <header className="flex flex-wrap items-start justify-between gap-x-2 gap-y-1">
        <h3 className="m-0 flex min-w-0 items-center gap-1 text-xs font-bold uppercase tracking-[0.04em] text-ink-500">
          {icon ? <span className="mr-1 text-base text-forest-700">{icon}</span> : null}
          <span>{label}</span>
          {term ? <InfoTip term={term} /> : null}
        </h3>
        {!missing && manifest ? <EvidenceBadge manifest={manifest} /> : null}
      </header>
      {missing ? (
        <NotEvaluatedYet />
      ) : (
        <p className="m-0 flex flex-wrap items-baseline gap-x-2 font-bold leading-none tracking-[-0.02em] text-forest">
          <span className="text-[clamp(1.75rem,1.4rem+1.2vw,2.25rem)] tabular-nums">{shown}</span>
          {unit ? <span className="text-sm font-medium tracking-normal text-ink-500">{unit}</span> : null}
        </p>
      )}
      {note ? <p className="m-0 text-sm leading-snug text-ink-700">{note}</p> : null}
      {source || provenance ? (
        <div className="mt-auto flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-ink-500">
          {source ? <p className="m-0 break-words">Source: {source}</p> : null}
          <ProvenanceBadgeContext.Provider value={missing || !manifest}>{provenance}</ProvenanceBadgeContext.Provider>
        </div>
      ) : null}
    </article>
  );
}

const COLS: Record<number, string> = {
  1: "grid-cols-1",
  2: "sm:grid-cols-2",
  3: "sm:grid-cols-2 lg:grid-cols-3",
  4: "sm:grid-cols-2 lg:grid-cols-4",
  5: "sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5",
  6: "sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6",
};

/**
 * Usage: `<KpiStrip label="Key figures" items={[{ label: "Analysis counties", value: n, unit: "counties", manifest }]} />`
 * A full-bleed band with a row of 1 to 6 `KpiCard`s (single column at 375 px, two columns from 640 px).
 * Every `value` must come from an export or manifest through the existing value helpers.
 */
export function KpiStrip({
  items,
  label = "Key figures",
  tone = "alt",
  className = "",
}: {
  items: KpiItem[];
  label?: string;
  tone?: BandTone;
  className?: string;
}) {
  return (
    <Band tone={tone} label={label} className={className} innerClassName="py-5 sm:py-5">
      <ul className={`m-0 grid list-none gap-4 p-0 ${COLS[Math.min(Math.max(items.length, 1), 6)]}`}>
        {items.map((it) => (
          <li key={it.label} className="flex min-w-0 [&>article]:w-full">
            <KpiCard {...it} />
          </li>
        ))}
      </ul>
    </Band>
  );
}
