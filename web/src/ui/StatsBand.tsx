import type { ReactNode } from "react";
import { IconInfo } from "./icons";

export interface BandStat {
  label: string;
  /** Read from an export. null or undefined renders "Not evaluated yet" with no number. */
  value: string | number | null | undefined;
  unit?: string;
  note?: string;
  icon?: ReactNode;
}

/**
 * Usage: `<StatsBand stats={[{ label: "Counties", value: n, unit: "counties" }]} />`
 * A dark-green band of headline numbers. Values must come from exports (never typed into source); a
 * missing value shows "Not evaluated yet". Responsive: two columns at 375 px, up to four from 1024 px.
 */
export function StatsBand({ stats, className = "" }: { stats: BandStat[]; className?: string }) {
  return (
    <section
      aria-label="Key figures"
      className={`relative overflow-hidden rounded-3xl bg-gradient-to-br from-forest-deep via-forest to-teal px-6 py-8 text-white shadow-pop sm:px-10 ${className}`}
    >
      <div aria-hidden="true" className="surface-pattern absolute inset-0 opacity-30 [filter:invert(1)]" />
      <dl className="relative m-0 grid grid-cols-2 gap-x-6 gap-y-8 lg:grid-cols-4">
        {stats.map((s) => {
          const missing = s.value === null || s.value === undefined;
          const shown = typeof s.value === "number" ? s.value.toLocaleString("en-US", { maximumFractionDigits: 3 }) : s.value;
          return (
            <div key={s.label} className="min-w-0 border-l-2 border-white/25 pl-4">
              <dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#cfe9d9]">
                {s.icon ?? null}
                {s.label}
              </dt>
              <dd className="m-0 mt-1">
                {missing ? (
                  <span className="text-base font-semibold text-[#eaf5ee]">Not evaluated yet</span>
                ) : (
                  <span className="flex flex-wrap items-baseline gap-x-2">
                    <span className="text-4xl font-extrabold leading-none tracking-tight tabular-nums">{shown}</span>
                    {s.unit ? <span className="text-sm font-medium text-[#cfe9d9]">{s.unit}</span> : null}
                  </span>
                )}
                {s.note ? <span className="mt-1 block text-sm text-[#cfe9d9]">{s.note}</span> : null}
              </dd>
            </div>
          );
        })}
      </dl>
    </section>
  );
}

/**
 * Usage: `<KeyFinding source="Retrospective test">{sentence built from exports}</KeyFinding>`
 * A pull-quote style callout for one finding. Pass children built from export values (for example via
 * `Takeaway` logic); the component never invents text or numbers.
 */
export function KeyFinding({
  title = "Key finding",
  source,
  children,
  className = "",
}: {
  title?: string;
  source?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <figure
      className={`card-rich relative m-0 overflow-hidden rounded-2xl border-l-4 border-l-teal p-6 sm:p-8 ${className}`}
    >
      <span
        aria-hidden="true"
        className="pointer-events-none absolute -right-2 -top-6 select-none font-serif text-[9rem] leading-none text-mint-100"
      >
        &ldquo;
      </span>
      <figcaption className="relative mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-[0.14em] text-teal-text">
        <IconInfo className="size-4" />
        {title}
      </figcaption>
      <blockquote className="relative m-0 text-xl font-semibold leading-snug tracking-tight text-forest-deep [text-wrap:pretty] sm:text-2xl">
        {children}
      </blockquote>
      {source ? <p className="relative m-0 mt-3 text-sm text-charcoal-muted">Source: {source}</p> : null}
    </figure>
  );
}
