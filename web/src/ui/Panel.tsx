import type { ReactNode } from "react";
import type { GlossaryKey } from "./glossary";
import { InfoTip } from "./InfoTip";

/**
 * Usage: `<Panel id="map" title="County gap map" icon={<IconMap />} actions={<ProvenancePopover .../>}>{map}</Panel>`
 * A firm card: 1 px line, 10 px radius, one soft shadow, a header bar with the title (an `h2`, or `h3` with
 * `level={3}`), an optional (i) glossary tip, an actions slot at the right and a body. `footer` adds a quiet strip
 * under the body. `flush` removes body padding for a map or table that fills the panel.
 */
export function Panel({
  id,
  tour,
  title,
  term,
  icon,
  actions,
  footer,
  level = 2,
  flush = false,
  className = "",
  bodyClassName = "",
  children,
}: {
  id?: string;
  /** Value of the `data-tour` hook a Tour step can target. */
  tour?: string;
  title: string;
  term?: GlossaryKey;
  icon?: ReactNode;
  actions?: ReactNode;
  footer?: ReactNode;
  level?: 2 | 3;
  flush?: boolean;
  className?: string;
  bodyClassName?: string;
  children: ReactNode;
}) {
  const H = level === 2 ? "h2" : "h3";
  const headingId = id ? `${id}-title` : undefined;
  return (
    <section
      id={id}
      data-tour={tour}
      aria-labelledby={headingId}
      className={`min-w-0 scroll-mt-20 overflow-hidden rounded-[10px] border border-border bg-surface shadow-card ${className}`}
    >
      <header className="flex flex-wrap items-center justify-between gap-x-3 gap-y-2 border-b border-border bg-surface px-4 py-3 sm:px-5">
        <H id={headingId} className="m-0 flex min-w-0 items-center gap-2 text-base font-bold leading-snug tracking-[-0.01em] text-forest">
          {icon ? <span className="text-xl text-forest-700">{icon}</span> : null}
          <span className="min-w-0 [text-wrap:balance]">{title}</span>
          {term ? <InfoTip term={term} /> : null}
        </H>
        {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
      </header>
      <div className={`min-w-0 ${flush ? "" : "p-4"} ${bodyClassName}`}>{children}</div>
      {footer ? <footer className="border-t border-border-soft bg-ivory px-4 py-2.5 text-xs text-ink-500 sm:px-5">{footer}</footer> : null}
    </section>
  );
}
