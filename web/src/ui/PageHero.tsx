import type { ReactNode } from "react";
import type { ImageSpec } from "./PhotoBanner";

export interface Crumb {
  label: string;
  /** Hash link, for example "#/overview". Leave out for the current page. */
  href?: string;
}

/**
 * Usage:
 * ```
 * <PageHero
 *   breadcrumb={[{ label: "Overview", href: "#/overview" }, { label: "Climate Gap Map" }]}
 *   title="Climate Gap Map"
 *   subtitle="Where are today's trials missing the climates counties will face?"
 *   status="Research project | U.S. maize case study"
 *   image={imageSpecOf("aerial-patchwork-fields")}>{actions}</PageHero>
 * ```
 * Full-bleed forest gradient band (100% of the viewport) with a breadcrumb, a gold eyebrow `status` chip, the page
 * title as the page's one `<h1 id="page-title" tabIndex={-1}>` (AppShell focuses it on navigation), a subtitle and an
 * optional action row. With `image` a local photograph sits under a forest scrim that keeps white text above 4.5:1.
 * Set `priority` only for the first screen of a page.
 */
export function PageHero({
  breadcrumb,
  title,
  subtitle,
  status,
  image,
  priority = false,
  compact = false,
  children,
  className = "",
}: {
  breadcrumb?: Crumb[];
  title: string;
  subtitle?: ReactNode;
  /** Short status chip text, for example the research-project pill. */
  status?: ReactNode;
  image?: ImageSpec | null;
  priority?: boolean;
  /** Slimmer band for long, tool-like pages: a lower minimum height and less padding. */
  compact?: boolean;
  /** Action row (buttons or links) under the subtitle. */
  children?: ReactNode;
  className?: string;
}) {
  return (
    <section
      aria-labelledby="page-title"
      className={`on-dark hero-gradient relative isolate w-full overflow-hidden text-white [--tip-fg:#ffffff] ${className}`}
    >
      {image ? (
        <>
          <img
            src={image.src}
            srcSet={image.srcSet}
            sizes={image.sizes ?? "100vw"}
            alt={image.alt}
            aria-hidden={image.alt === "" ? true : undefined}
            width={image.width}
            height={image.height}
            loading={priority ? "eager" : "lazy"}
            decoding="async"
            fetchPriority={priority ? "high" : undefined}
            className="absolute inset-0 -z-20 size-full object-cover"
          />
          <div aria-hidden="true" className="scrim absolute inset-0 -z-10" />
        </>
      ) : (
        <div aria-hidden="true" className="surface-pattern absolute inset-0 -z-10 opacity-20 [filter:invert(1)]" />
      )}
      <div aria-hidden="true" className="absolute inset-x-0 bottom-0 -z-10 h-1 bg-gold" />

      <div className={`shell relative flex flex-col justify-end ${compact ? "min-h-[11rem] gap-2 py-5 sm:min-h-[11.5rem] sm:py-6" : "min-h-[15rem] gap-3 py-8 sm:min-h-[14.5rem] sm:py-9"}`}>
        <div className={compact ? "flex flex-wrap items-center gap-x-5 gap-y-2" : "contents"}>
        {breadcrumb && breadcrumb.length > 0 ? (
          <nav aria-label="Breadcrumb">
            <ol className="m-0 flex list-none flex-wrap items-center gap-x-2 p-0 text-sm text-on-dark">
              {breadcrumb.map((c, i) => (
                <li key={c.label} className="flex items-center gap-2">
                  {c.href ? (
                    <a href={c.href} className="link-quiet inline-flex min-h-6 items-center text-on-dark hover:text-white">
                      {c.label}
                    </a>
                  ) : (
                    <span aria-current="page" className="font-semibold text-white">
                      {c.label}
                    </span>
                  )}
                  {i < breadcrumb.length - 1 ? <span aria-hidden="true">/</span> : null}
                </li>
              ))}
            </ol>
          </nav>
        ) : null}
        {status ? (
          <p className="m-0">
            <span className="inline-flex items-center rounded-md border border-gold/70 bg-forest-950/50 px-3 py-1 text-xs font-bold uppercase tracking-[0.1em] text-gold">
              {status}
            </span>
          </p>
        ) : null}
        </div>
        <h1 id="page-title" tabIndex={-1} className="m-0 max-w-4xl text-[clamp(2rem,1.3rem+2.6vw,2.75rem)] font-bold leading-[1.08] tracking-[-0.03em] text-white outline-none [text-wrap:balance]">
          {title}
        </h1>
        {subtitle ? <p className={`m-0 text-lg leading-relaxed text-on-dark ${compact ? "max-w-5xl" : "max-w-3xl"}`}>{subtitle}</p> : null}
        {children ? <div className="mt-2 flex flex-wrap items-center gap-3">{children}</div> : null}
        {image?.credit ? (
          <p className={`m-0 text-[0.7rem] leading-tight text-on-dark sm:self-end ${compact ? "lg:absolute lg:bottom-3 lg:right-[clamp(1rem,3vw,2.5rem)] lg:self-auto" : ""}`}>
            <span className="rounded bg-black/40 px-2 py-1">Photo: {image.credit}</span>
          </p>
        ) : null}
      </div>
    </section>
  );
}
