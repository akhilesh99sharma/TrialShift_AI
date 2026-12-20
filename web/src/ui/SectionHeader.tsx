import type { ReactNode } from "react";

/**
 * Usage: `<SectionHeader eyebrow="How it works" title="Three questions, one pipeline" lede="..." id="how" />`
 * Eyebrow label, display title and lede. `level` picks the heading tag (default 2); use `align="center"`
 * for centred bands. `actions` sits to the right from 640 px up. Set `pageTitle` to make the heading the
 * page's focus target (`id="page-title"`).
 */
export function SectionHeader({
  eyebrow,
  title,
  lede,
  id,
  level = 2,
  align = "left",
  size = "md",
  actions,
  pageTitle = false,
  className = "",
}: {
  eyebrow?: string;
  title: string;
  lede?: ReactNode;
  id?: string;
  level?: 1 | 2 | 3;
  align?: "left" | "center";
  size?: "md" | "lg";
  actions?: ReactNode;
  pageTitle?: boolean;
  className?: string;
}) {
  const H = `h${level}` as "h1" | "h2" | "h3";
  const center = align === "center";
  return (
    <header
      className={`flex flex-wrap items-end justify-between gap-x-6 gap-y-3 sm:flex-nowrap ${center ? "justify-center text-center" : ""} ${className}`}
    >
      <div className={`min-w-0 max-w-3xl ${center ? "mx-auto flex flex-col items-center" : ""}`}>
        {eyebrow ? <p className="eyebrow mb-3">{eyebrow}</p> : null}
        <H
          id={pageTitle ? "page-title" : id}
          tabIndex={pageTitle ? -1 : undefined}
          className={`${size === "lg" ? "display-1" : "display-2"} outline-none`}
        >
          {title}
        </H>
        {lede ? <p className={`lede-lg mt-3 ${center ? "mx-auto" : ""}`}>{lede}</p> : null}
      </div>
      {actions ? <div className="shrink-0">{actions}</div> : null}
    </header>
  );
}

/** A thin fading rule with a centred diamond, to separate large page sections. Decorative. */
export function SectionDivider({ className = "" }: { className?: string }) {
  return (
    <div className={`section-divider ${className}`} role="presentation" aria-hidden="true">
      <span />
    </div>
  );
}
