import { useId, type ReactNode } from "react";
import { InfoTip, type GlossaryKey, type Shapes } from "../../ui";

export interface Option {
  value: string;
  label: string;
}

/** Pill-style radio group (keyboard operable: arrow keys move between choices). */
export function Segmented({
  legend,
  term,
  options,
  value,
  onChange,
  hint,
}: {
  legend: ReactNode;
  term?: GlossaryKey;
  options: Option[];
  value: string;
  onChange: (v: string) => void;
  hint?: ReactNode;
}) {
  const name = useId();
  return (
    <fieldset className="m-0 min-w-0 border-0 p-0">
      <legend className="mb-1.5 flex items-center p-0 text-sm font-semibold text-charcoal-muted">
        {legend}
        {term ? <InfoTip term={term} /> : null}
      </legend>
      <div className="inline-flex max-w-full flex-wrap rounded-3xl border border-border bg-surface p-1">
        {options.map((o) => (
          <label key={o.value} className="cursor-pointer">
            <input
              type="radio"
              name={name}
              value={o.value}
              checked={value === o.value}
              onChange={() => onChange(o.value)}
              className="peer sr-only"
            />
            <span className="block rounded-md px-3.5 py-1.5 text-sm font-semibold text-charcoal-muted transition-colors peer-not-checked:hover:bg-mint-50 peer-checked:bg-forest peer-checked:text-white peer-focus-visible:outline-3 peer-focus-visible:outline-teal">
              {o.label}
            </span>
          </label>
        ))}
      </div>
      {hint ? <p className="mb-0 mt-1.5 text-xs text-charcoal-muted">{hint}</p> : null}
    </fieldset>
  );
}

export function FieldSelect({
  label,
  term,
  value,
  options,
  onChange,
}: {
  label: string;
  term?: GlossaryKey;
  value: string;
  options: Option[];
  onChange: (v: string) => void;
}) {
  const id = useId();
  return (
    <div className="min-w-0">
      <div className="mb-1.5 flex items-center text-sm font-semibold text-charcoal-muted">
        <label htmlFor={id}>{label}</label>
        {term ? <InfoTip term={term} /> : null}
      </div>
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="min-h-10 max-w-full rounded-md border border-border bg-surface px-4 py-1.5 text-sm font-semibold text-charcoal focus-visible:outline-3 focus-visible:outline-teal"
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  );
}

/** Amber pill used wherever a cost or budget is shown (Requirement 23.14). */
export function HypotheticalBadge({ children = "Hypothetical" }: { children?: ReactNode }) {
  return (
    <span className="mx-1 inline-flex items-center gap-1 rounded-md border border-risk-3/60 bg-[#fdf7ec] [--tip-fg:var(--color-teal-text)] px-2.5 py-0.5 text-[0.7rem] font-semibold uppercase tracking-wider text-charcoal">
      {children}
      <InfoTip term="hypothetical_cost" />
    </span>
  );
}

export function esc(s: unknown): string {
  return String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

/** New FeatureCollection whose features carry `plot_value`; the exported data is never mutated. */
export function withPlotValue(shapes: Shapes, valueOf: (props: Record<string, unknown>) => number | null): Shapes {
  return {
    type: "FeatureCollection",
    features: shapes.features.map((f) => ({
      ...f,
      properties: { ...(f.properties ?? {}), plot_value: valueOf(f.properties ?? {}) },
    })),
  };
}

export function countyContract(raw: unknown): Shapes {
  const fc = raw as Shapes | null;
  if (!fc || fc.type !== "FeatureCollection" || !Array.isArray(fc.features) || fc.features.length === 0) {
    throw new Error("expected a non-empty FeatureCollection");
  }
  for (const f of fc.features) {
    if (!f.properties || typeof f.properties.region_id !== "string") throw new Error("county without region_id");
  }
  return fc;
}

export function DetailRow({ label, term, value }: { label: string; term?: GlossaryKey; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-3">
      <dt className="flex items-center text-charcoal-muted">
        {label}
        {term ? <InfoTip term={term} /> : null}
      </dt>
      <dd className="m-0 text-right font-semibold tabular-nums text-forest-deep">{value}</dd>
    </div>
  );
}

export function scrollIntoViewSoft(el: HTMLElement | null) {
  if (!el) return;
  const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  el.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
}
