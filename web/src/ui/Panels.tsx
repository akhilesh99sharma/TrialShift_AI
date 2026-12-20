import type { ReactNode } from "react";
import { IconAlert, IconInfo } from "./icons";

/**
 * Usage: `<GradientFrame><ChartPanel .../></GradientFrame>`
 * A thin forest frame around a chart or map card. Kept under its old name so existing pages keep working.
 */
export function GradientFrame({
  children,
  inner = false,
  className = "",
}: {
  children: ReactNode;
  /** Adds a white inner card with padding, for content (a map) that has no card of its own. */
  inner?: boolean;
  className?: string;
}) {
  return (
    <div className={`min-w-0 rounded-xl border border-border bg-surface p-1 shadow-card sm:p-1.5 ${className}`}>
      {inner ? <div className="min-w-0 rounded-lg bg-surface p-3 sm:p-4">{children}</div> : children}
    </div>
  );
}

/**
 * Usage: `<ControlPanel title="Choose a setting">{controls}</ControlPanel>`
 * An off-white panel that groups a page's controls under a small eyebrow label, with a gold left rule.
 */
export function ControlPanel({
  title,
  children,
  className = "",
}: {
  title: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={`min-w-0 rounded-[10px] border border-border border-l-4 border-l-gold bg-surface p-5 shadow-card sm:p-6 ${className}`}>
      <p className="eyebrow mb-4">{title}</p>
      {children}
    </div>
  );
}

/**
 * Usage: `<DarkBand label="At this setting">{StatCards}</DarkBand>`
 * A dark-forest section that holds StatCards (white cards on forest).
 */
export function DarkBand({
  label,
  children,
  columns = 4,
  className = "",
}: {
  label: string;
  children: ReactNode;
  columns?: 2 | 3 | 4;
  className?: string;
}) {
  const cols = columns === 2 ? "sm:grid-cols-2" : columns === 3 ? "sm:grid-cols-3" : "sm:grid-cols-2 xl:grid-cols-4";
  return (
    <section
      aria-label={label}
      className={`on-dark hero-gradient relative overflow-hidden rounded-xl p-4 text-white shadow-pop sm:p-7 ${className}`}
    >
      <p className="eyebrow eyebrow-light relative mb-4">{label}</p>
      <div className={`relative grid grid-cols-1 gap-4 ${cols}`}>{children}</div>
    </section>
  );
}

/**
 * Usage: `<LimitationsPanel id="x-limits" title="What this does not show">{list}</LimitationsPanel>`
 * The Limitations block: a warm off-white panel with an amber rule and an alert icon (no illustration).
 */
export function LimitationsPanel({
  id,
  title,
  children,
}: {
  id: string;
  title: string;
  children: ReactNode;
}) {
  return (
    <section
      id={id}
      aria-labelledby={`${id}-title`}
      className="relative min-w-0 scroll-mt-24 overflow-hidden rounded-[10px] border border-border border-l-4 border-l-risk-3 bg-[#fbf7ec] p-4 shadow-card sm:p-5"
    >
      <h2 id={`${id}-title`} className="m-0 flex items-center gap-2 text-lg font-bold tracking-[-0.015em] text-forest sm:text-xl">
        <span aria-hidden="true" className="icon-chip icon-chip-sm">
          <IconAlert />
        </span>
        {title}
      </h2>
      <div className="mt-3 text-sm leading-relaxed text-ink-900">{children}</div>
    </section>
  );
}

/** Dashed box with an icon and a text message for a result that cannot be shown, such as "not identifiable". */
export function IllustratedEmpty({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div
      role="status"
      className="flex items-start gap-4 rounded-[10px] border border-dashed border-border bg-surface p-5 text-sm leading-relaxed"
    >
      <span aria-hidden="true" className="icon-chip">
        <IconInfo />
      </span>
      <div className="min-w-0">
        <strong className="text-base text-forest">{title}</strong>
        <div className="mt-1">{children}</div>
      </div>
    </div>
  );
}
