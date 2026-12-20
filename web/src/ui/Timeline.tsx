import type { ReactNode } from "react";

export interface TimelineItem {
  title: string;
  body?: ReactNode;
  /** A date or phase text supplied by the page (for example from the project docs). */
  when?: string;
  status?: "done" | "current" | "upcoming";
}

const STATUS_TEXT = { done: "Done", current: "In progress", upcoming: "Planned" } as const;

/**
 * Usage: `<Timeline items={[{ title: "Data ingest", when: "Phase 1", status: "done", body: "..." }]} />`
 * A vertical roadmap. Status is shown as text as well as colour. Dates come from the caller.
 */
export function Timeline({ items, className = "" }: { items: TimelineItem[]; className?: string }) {
  return (
    <ol className={`relative m-0 list-none p-0 ${className}`}>
      <span aria-hidden="true" className="timeline-rail absolute bottom-2 left-[0.8rem] top-2 w-0.5 rounded" />
      {items.map((it) => {
        const status = it.status ?? "upcoming";
        const dot =
          status === "done"
            ? "bg-forest text-white"
            : status === "current"
              ? "bg-white text-forest ring-4 ring-teal/30 border-2 border-teal"
              : "bg-white text-charcoal-muted border-2 border-border";
        return (
          <li key={it.title} className="reveal relative pb-7 pl-11 last:pb-0">
            <span
              aria-hidden="true"
              className={`absolute left-0 top-0.5 inline-flex size-[1.65rem] items-center justify-center rounded-md text-xs font-bold ${dot}`}
            >
              {status === "done" ? "✓" : ""}
            </span>
            <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <h3 className="m-0 text-lg font-bold tracking-tight text-forest">{it.title}</h3>
              <span
                className={`rounded-md px-2.5 py-0.5 text-xs font-semibold ${
                  status === "done"
                    ? "bg-mint-100 text-forest-deep"
                    : status === "current"
                      ? "bg-teal-50 text-teal-text"
                      : "bg-ivory-deep text-charcoal-muted"
                }`}
              >
                {STATUS_TEXT[status]}
              </span>
              {it.when ? <span className="text-sm text-charcoal-muted">{it.when}</span> : null}
            </div>
            {it.body ? <div className="mt-1 max-w-prose text-[0.95rem] leading-relaxed text-charcoal-muted">{it.body}</div> : null}
          </li>
        );
      })}
    </ol>
  );
}
