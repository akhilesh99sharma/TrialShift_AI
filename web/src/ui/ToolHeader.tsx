import type { ReactNode } from "react";
import { Picture } from "./Picture";
import type { ImageId } from "./images";
import { CopyLinkButton } from "./CopyLinkButton";

/**
 * Usage:
 * ```
 * <ToolHeader
 *   question="Which counties have gaps in testing?"
 *   instruction="Pick a scenario, then select a county on the map."
 *   chips={[{ label: "Projected" }, { label: "2041 to 2060", kind: "horizon" }]}>
 *   {controls}
 * </ToolHeader>
 * ```
 * Compact header for the three tool pages: one question as the page's one `<h1 id="page-title" tabIndex={-1}>`
 * (AppShell and the tour focus it), one short instruction, optional evidence and horizon chips, and a slot for
 * the controls. A decorative local image sits behind the title and instruction.
 */
export interface ToolChip {
  label: string;
  /** "evidence" labels what kind of data it is; "horizon" labels the time span. Both render as plain text. */
  kind?: "evidence" | "horizon";
}

export function ToolHeader({
  image,
  question,
  instruction,
  chips = [],
  children,
  className = "",
  copyLink = false,
}: {
  image?: ImageId;
  question: string;
  instruction: ReactNode;
  chips?: ToolChip[];
  /** Controls that answer the question (scenario, search, budget, task choice). */
  children?: ReactNode;
  className?: string;
  /** Opt in to a Copy link button that copies the current URL. */
  copyLink?: boolean;
}) {
  return (
    <header className={`pb-3 ${className}`}>
      <div className="ts-banner">
        {image && <Picture id={image} alt="" priority sizes="100vw" className="absolute" />}
        <div className="shell">
      <h1
        id="page-title"
        data-tour="question"
        tabIndex={-1}
        className="m-0 max-w-4xl font-[Georgia,serif] text-[clamp(1.75rem,1.2rem+2.2vw,2.5rem)] font-normal leading-[1.1] tracking-[-0.03em] text-[var(--color-forest)] outline-none [text-wrap:balance]"
      >
        {question}
      </h1>
      <p className="m-0 mt-2 max-w-[70ch] text-base text-[var(--color-charcoal-muted)]">{instruction}</p>
        </div>
      </div>
      <div className="shell">
      {chips.length > 0 ? (
        <ul aria-label="About this data" className="m-0 mt-3 flex list-none flex-wrap gap-2 p-0">
          {chips.map((c) => (
            <li
              key={`${c.kind ?? "evidence"}:${c.label}`}
              className="evidence-badge"
              data-kind={c.kind ?? "evidence"}
            >
              {c.label}
            </li>
          ))}
        </ul>
      ) : null}
      {copyLink ? <CopyLinkButton className="mt-3" /> : null}
      {children ? <div className="mt-4 flex flex-wrap items-end gap-3 print:hidden">{children}</div> : null}
      </div>
    </header>
  );
}
