import type { ReactNode } from "react";


/**
 * The image shape this component needs. It matches an entry of `web/public/img/credits.json` once the
 * image pipeline (task 18.1) lands; pages pass `{src, srcSet, alt, credit}` directly.
 * Use `alt=""` for a purely decorative photograph.
 */
export interface ImageSpec {
  src: string;
  srcSet?: string;
  sizes?: string;
  alt: string;
  /** Short credit line, for example "Author, licence". Shown as a small caption chip. */
  credit?: string;
  width?: number;
  height?: number;
}

/**
 * Usage:
 * `<PhotoBanner image={img} eyebrow="Research project | U.S. maize case study" title="..." priority>{ctas}</PhotoBanner>`
 * A photograph with a dark-green gradient scrim, so white text keeps AA contrast on any image. With
 * `variant="hero"` it is tall and the title is a display heading; `variant="slim"` is a short banner.
 * Set `priority` only for the hero (eager load, high fetch priority); everything else lazy-loads.
 * `pageTitle` makes the title the page's focus target. If `image` is missing the banner renders a
 * green gradient with a contour pattern, so text stays legible.
 */
export function PhotoBanner({
  image,
  eyebrow,
  title,
  lede,
  children,
  variant = "slim",
  priority = false,
  pageTitle = false,
  level = 2,
  className = "",
}: {
  image?: ImageSpec | null;
  eyebrow?: string;
  title: string;
  lede?: ReactNode;
  children?: ReactNode;
  variant?: "hero" | "slim";
  priority?: boolean;
  pageTitle?: boolean;
  level?: 1 | 2 | 3;
  className?: string;
}) {
  const H = `h${level}` as "h1" | "h2" | "h3";
  const hero = variant === "hero";
  return (
    <section
      aria-labelledby={pageTitle ? "page-title" : undefined}
      className={`relative isolate overflow-hidden rounded-[10px] bg-forest-deep text-white shadow-pop [--tip-fg:#ffffff] ${className}`}
    >
      {image ? (
        <img
          src={image.src}
          srcSet={image.srcSet}
          sizes={image.sizes ?? "(min-width: 1152px) 1152px, 100vw"}
          alt={image.alt}
          aria-hidden={image.alt === "" ? true : undefined}
          width={image.width}
          height={image.height}
          loading={priority ? "eager" : "lazy"}
          decoding="async"
          fetchPriority={priority ? "high" : undefined}
          className="absolute inset-0 -z-20 size-full object-cover"
        />
      ) : (
        <>
          <div aria-hidden="true" className="hero-gradient absolute inset-0 -z-20" />
          <div aria-hidden="true" className="surface-pattern absolute inset-0 -z-10 opacity-20 [filter:invert(1)]" />
        </>
      )}
      <div aria-hidden="true" className="scrim absolute inset-0 -z-10" />

      <div
        className={`relative flex flex-col justify-end gap-4 px-6 sm:px-10 ${
          hero ? "min-h-[26rem] py-10 sm:min-h-[30rem] sm:py-14" : "min-h-[11rem] py-7 sm:min-h-[13rem] sm:py-9"
        }`}
      >
        {eyebrow ? (
          <p className="m-0">
            <span className="glass inline-flex items-center rounded-md px-3.5 py-1.5 text-xs font-semibold uppercase tracking-wider">
              {eyebrow}
            </span>
          </p>
        ) : null}
        <H
          id={pageTitle ? "page-title" : undefined}
          tabIndex={pageTitle ? -1 : undefined}
          className={`m-0 max-w-3xl font-extrabold text-white outline-none [text-wrap:balance] ${
            hero ? "display-1 !text-white" : "display-2 !text-white"
          }`}
        >
          {title}
        </H>
        {lede ? (
          <p className={`m-0 max-w-2xl leading-relaxed text-[#eaf5ee] ${hero ? "text-lg" : "text-base"}`}>{lede}</p>
        ) : null}
        {children ? <div className="mt-2 flex flex-wrap items-center gap-3">{children}</div> : null}
        {image?.credit ? (
          <p className="m-0 self-end text-[0.7rem] leading-tight text-[#d6efe0] sm:absolute sm:bottom-3 sm:right-4">
            <span className="rounded-md bg-black/40 px-2 py-1">Photo: {image.credit}</span>
          </p>
        ) : null}
      </div>
    </section>
  );
}

/** Alias: the design brief calls this component both ImageHero and PhotoBanner. */
export const ImageHero = PhotoBanner;
