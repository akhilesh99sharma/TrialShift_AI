import type { ElementType, ReactNode } from "react";

/**
 * Usage: `<Container className="py-8">...</Container>`
 * The contained inner grid: `max-width: 90rem` with a responsive gutter of 1 to 2.5rem, so the content is about
 * 1280 px wide at 1440 px and keeps side gutters at 80 px or less (Req 25.2). Everything inside a page that is
 * not full-bleed sits in a Container, normally through a `Band`.
 */
export function Container({
  children,
  className = "",
  as: Tag = "div",
}: {
  children: ReactNode;
  className?: string;
  as?: ElementType;
}) {
  return <Tag className={`shell min-w-0 ${className}`}>{children}</Tag>;
}

export type BandTone = "surface" | "alt" | "forest";

/**
 * Usage: `<Band tone="alt" label="Key figures">...</Band>`
 * A full-bleed section band (100% of the viewport) with a contained inner grid. Tones alternate white
 * (`surface`), off-white (`alt`) and `forest`. Give `label` (aria-label) or `labelledBy` so the band is a landmark region.
 */
export function Band({
  tone = "surface",
  label,
  labelledBy,
  id,
  className = "",
  innerClassName = "py-6 sm:py-6",
  children,
}: {
  tone?: BandTone;
  label?: string;
  labelledBy?: string;
  id?: string;
  className?: string;
  innerClassName?: string;
  children: ReactNode;
}) {
  return (
    <section
      id={id}
      aria-label={label}
      aria-labelledby={labelledBy}
      className={`band scroll-mt-20 band-${tone} ${tone === "alt" ? "border-y border-border-soft" : ""} ${className}`}
    >
      <Container className={innerClassName}>{children}</Container>
    </section>
  );
}
