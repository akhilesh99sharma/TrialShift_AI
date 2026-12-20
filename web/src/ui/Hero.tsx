import type { ReactNode } from "react";
import { IconArrow } from "./icons";

export interface HeroCta {
  href: string;
  label: string;
  /** "primary" is a filled button, "secondary" an outlined one. */
  variant?: "primary" | "secondary";
}

/**
 * Usage:
 * `<Hero tag="Research project | U.S. maize case study" title="..." promise="..." ctas={[{href:"#/where",label:"Where to test"}]}>{visual}</Hero>`
 * The title is the page's `<h2 id="page-title">` so AppShell can focus it. `children` is an optional
 * visual slot (for example a preview map) shown beside the text from 1024 px up.
 * Call-to-action links are real anchors, so they are keyboard operable.
 */
export function Hero({
  tag,
  title,
  promise,
  ctas = [],
  children,
}: {
  tag: string;
  title: string;
  promise: ReactNode;
  ctas?: HeroCta[];
  children?: ReactNode;
}) {
  return (
    <section
      aria-labelledby="page-title"
      className="relative overflow-hidden rounded-3xl border border-border-soft bg-gradient-to-br from-mint-100 via-surface to-teal-50 p-6 shadow-pop sm:p-12"
    >
      <svg
        aria-hidden="true"
        focusable="false"
        className="pointer-events-none absolute inset-0 size-full text-forest/10"
        preserveAspectRatio="xMaxYMid slice"
        viewBox="0 0 600 300"
      >
        <defs>
          <pattern id="hero-dots" width="22" height="22" patternUnits="userSpaceOnUse">
            <circle cx="2" cy="2" r="1.4" fill="currentColor" />
          </pattern>
        </defs>
        <rect width="600" height="300" fill="url(#hero-dots)" />
        <g fill="none" stroke="currentColor" strokeWidth="1.2">
          <path d="M330 300C380 220 430 250 480 170S560 90 640 120" />
          <path d="M300 300C360 200 420 230 470 140S560 50 640 70" />
          <path d="M360 300C400 240 450 270 500 200S580 130 640 170" />
        </g>
      </svg>

      <div className="relative grid items-center gap-8 lg:grid-cols-[1.15fr_1fr]">
        <div className="reveal min-w-0">
          <p className="reveal m-0 inline-flex items-center rounded-md border border-forest/20 bg-surface/80 px-3.5 py-1.5 text-xs font-semibold uppercase tracking-wider text-forest">
            {tag}
          </p>
          <h2
            id="page-title"
            tabIndex={-1}
            className="display-1 mb-0 mt-5 outline-none"
          >
            {title}
          </h2>
          <p className="lede-lg mt-5">{promise}</p>
          {ctas.length > 0 ? (
            <div className="mt-6 flex flex-wrap gap-3">
              {ctas.map((c) => (
                <a
                  key={c.href}
                  href={c.href}
                  className={`inline-flex min-h-11 items-center gap-2 rounded-md px-5 py-2.5 text-sm font-semibold no-underline transition-colors focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-teal ${
                    c.variant === "secondary"
                      ? "border border-forest/40 bg-surface text-forest hover:bg-mint-50"
                      : "bg-gradient-to-b from-forest to-forest-deep text-white shadow-card hover:from-forest-deep hover:to-forest-deep"
                  }`}
                >
                  {c.label}
                  <IconArrow className="size-4" />
                </a>
              ))}
            </div>
          ) : null}
        </div>
        {children ? <div className="reveal reveal-d2 min-w-0">{children}</div> : null}
      </div>
    </section>
  );
}
