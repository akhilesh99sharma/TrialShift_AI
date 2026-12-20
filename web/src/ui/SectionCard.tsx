import type { ReactNode } from "react";
import type { GlossaryKey } from "./glossary";
import { InfoTip } from "./InfoTip";

/**
 * Usage: `<SectionCard id="gap-map" title="County gaps" icon={<IconMap />} takeaway={<Takeaway .../>}>...</SectionCard>`
 * A titled, rounded card with an anchor id. `tone="warn"` styles a Limitations card, `tone="soft"` a
 * tinted card. `term` puts an InfoTip beside the title. `actions` sits at the top right (for example a
 * ProvenancePopover). `takeaway` renders in a footer slot. Use `level={3}` inside another section.
 * Pages should use CSS grid (`grid gap-6 md:grid-cols-2`) to lay cards out: one column at 375 px.
 */
export function SectionCard({
  id,
  title,
  term,
  icon,
  actions,
  takeaway,
  tone = "default",
  level = 2,
  className = "",
  children,
}: {
  id?: string;
  title: string;
  term?: GlossaryKey;
  icon?: ReactNode;
  actions?: ReactNode;
  takeaway?: ReactNode;
  tone?: "default" | "soft" | "warn";
  level?: 2 | 3;
  className?: string;
  children: ReactNode;
}) {
  const H = level === 2 ? "h2" : "h3";
  const toneClass =
    tone === "warn"
      ? "border-risk-3/50 bg-gradient-to-br from-[#fdf7ec] to-[#faf1de]"
      : tone === "soft"
        ? "border-mint-100 bg-gradient-to-br from-mint-50 to-teal-50"
        : "card-rich";
  const headingId = id ? `${id}-title` : undefined;
  return (
    <section
      id={id}
      aria-labelledby={headingId}
      className={`min-w-0 scroll-mt-24 rounded-2xl border p-5 shadow-card sm:p-7 ${toneClass} ${className}`}
    >
      <header className="mb-4 flex items-start justify-between gap-3">
        <H id={headingId} className="m-0 flex items-center gap-2 text-xl font-bold leading-snug tracking-tight text-forest [text-wrap:balance] sm:text-2xl">
          {icon ? (
            <span className="icon-chip icon-chip-sm">
              {icon}
            </span>
          ) : null}
          <span>{title}</span>
          {term ? <InfoTip term={term} /> : null}
        </H>
        {actions ? <div className="shrink-0">{actions}</div> : null}
      </header>
      <div className="min-w-0 text-charcoal">{children}</div>
      {takeaway ? <footer className="mt-4">{takeaway}</footer> : null}
    </section>
  );
}
