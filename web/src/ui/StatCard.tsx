import type { ReactNode } from "react";
import type { Manifest } from "../data/loadExport";
import { EvidenceBadge } from "../components/EvidenceBadge";
import { NotEvaluatedYet } from "../components/NotEvaluatedYet";
import type { GlossaryKey } from "./glossary";
import { InfoTip } from "./InfoTip";

/**
 * Usage: `<StatCard label="Counties above threshold" term="coverage_threshold" value={n} unit="counties" manifest={m} icon={<IconMap />} />`
 * `value` must be read from an export (never typed into source). Pass `null` or `undefined`, or omit
 * `manifest`, and the card shows "Not evaluated yet" with no number. `unit` is always shown with a value.
 * `term` adds the (i) InfoTip from the glossary; `manifest` adds the evidence badge.
 */
export function StatCard({
  label,
  term,
  value,
  unit,
  manifest,
  icon,
  note,
}: {
  label: string;
  term?: GlossaryKey;
  value: string | number | null | undefined;
  unit?: string;
  manifest?: Pick<Manifest, "evidence_type"> | null;
  icon?: ReactNode;
  note?: string;
}) {
  const missing = value === null || value === undefined || !manifest;
  const shown = typeof value === "number" ? value.toLocaleString("en-US", { maximumFractionDigits: 3 }) : value;
  return (
    <article className="flex min-w-0 flex-col gap-2 rounded-[10px] border border-border border-t-[3px] border-t-gold bg-surface p-4 shadow-card sm:p-5">
      <header className="flex flex-wrap items-start justify-between gap-x-2 gap-y-1">
        <h3 className="m-0 flex min-w-0 flex-[1_1_13rem] items-center gap-1 text-xs font-bold uppercase tracking-[0.08em] text-ink-500">
          {icon ? <span className="mr-1 text-base text-forest-700">{icon}</span> : null}
          {label}
          {term ? <InfoTip term={term} /> : null}
        </h3>
        {!missing && manifest ? <EvidenceBadge manifest={manifest} /> : null}
      </header>
      {missing ? (
        <NotEvaluatedYet />
      ) : (
        <p className="m-0 flex flex-wrap items-baseline gap-x-2 font-bold leading-none tracking-[-0.02em] text-forest text-[clamp(1.75rem,1.4rem+1.2vw,2.25rem)]">
          <span className="tabular-nums">{shown}</span>
          {unit ? <span className="text-sm font-medium text-charcoal-muted">{unit}</span> : null}
        </p>
      )}
      {note ? <p className="m-0 text-sm text-charcoal-muted">{note}</p> : null}
    </article>
  );
}
