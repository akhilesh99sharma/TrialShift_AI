import type { ReactNode } from "react";

/** A rounded gradient tile that holds one icon. `tone="dark"` gives the filled variant. */
export function IconChip({
  children,
  tone = "light",
  size = "md",
  className = "",
}: {
  children: ReactNode;
  tone?: "light" | "dark";
  size?: "sm" | "md";
  className?: string;
}) {
  return (
    <span
      aria-hidden="true"
      className={`icon-chip ${size === "sm" ? "icon-chip-sm" : ""} ${tone === "dark" ? "icon-chip-dark" : ""} ${className}`}
    >
      {children}
    </span>
  );
}

export interface FeatureItem {
  title: string;
  body: ReactNode;
  icon?: ReactNode;
  /** An illustration shown above the title (for example one of the How it works set). */
  media?: ReactNode;
  /** Optional step number text (for example "1"); shown as a badge. */
  step?: string;
  href?: string;
}

/**
 * Usage: `<FeatureGrid columns={3} items={[{ title, body, icon: <IconMap /> }]} />`
 * A responsive grid of lifted cards: one column at 375 px, two from 640 px, `columns` from 1024 px.
 * Items with `href` are fully clickable via a real anchor on the title.
 */
export function FeatureGrid({
  items,
  columns = 3,
  className = "",
}: {
  items: FeatureItem[];
  columns?: 2 | 3 | 4;
  className?: string;
}) {
  const cols = columns === 2 ? "lg:grid-cols-2" : columns === 4 ? "lg:grid-cols-4" : "lg:grid-cols-3";
  return (
    <ul className={`m-0 grid list-none gap-5 p-0 sm:grid-cols-2 ${cols} ${className}`}>
      {items.map((it, i) => (
        <li
          key={it.title}
          className={`card-rich card-lift reveal flex min-w-0 flex-col gap-3 overflow-hidden p-5 ${i % 3 === 1 ? "reveal-d1" : i % 3 === 2 ? "reveal-d2" : ""}`}
        >
          {it.media ? <div className="-mx-5 -mt-5 mb-1 overflow-hidden border-b border-border-soft [&>svg]:block [&>svg]:h-auto [&>svg]:w-full">{it.media}</div> : null}
          <div className="flex items-start gap-3">
            {it.icon ? <IconChip>{it.icon}</IconChip> : null}
            <h3 className="m-0 min-w-0 flex-1 text-lg font-bold leading-snug tracking-tight text-forest [text-wrap:balance]">
              {it.step ? (
                <span className="mr-2 inline-flex size-6 items-center justify-center rounded-md bg-forest align-middle text-xs font-bold text-white">
                  {it.step}
                </span>
              ) : null}
              {it.href ? (
                <a href={it.href} className="link-quiet text-forest">
                  {it.title}
                </a>
              ) : (
                it.title
              )}
            </h3>
          </div>
          <div className="min-w-0 text-[0.95rem] leading-relaxed text-charcoal-muted">{it.body}</div>
        </li>
      ))}
    </ul>
  );
}
