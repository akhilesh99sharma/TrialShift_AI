import type { ReactNode } from "react";
import { IconArrow } from "./icons";

export interface Step {
  title: string;
  text: ReactNode;
  /** Optional route link, for example "#/where". The whole card becomes the link. */
  href?: string;
  icon?: ReactNode;
}

/**
 * Usage: `<StepFlow steps={[{ title: "Where to test", text: "...", href: "#/where", icon: <IconMap /> }, ...]} />`
 * A numbered, responsive flow: stacked at 375 px, side by side from 768 px. Used for Where / What / What next
 * on Overview and for the methods pipeline on Methods and evidence (pass `compact` for seven or more steps).
 */
export function StepFlow({ steps, compact = false }: { steps: Step[]; compact?: boolean }) {
  return (
    <ol
      className={`m-0 grid list-none gap-4 p-0 ${
        compact ? "sm:grid-cols-2 lg:grid-cols-4" : steps.length === 3 ? "md:grid-cols-3" : "sm:grid-cols-2 lg:grid-cols-4"
      }`}
    >
      {steps.map((s, i) => {
        const body = (
          <>
            <span className="flex items-center justify-between">
              <span className="inline-flex size-9 items-center justify-center rounded-md bg-forest text-sm font-bold text-white">
                {i + 1}
              </span>
              {s.icon ? <span className="text-2xl text-teal-text">{s.icon}</span> : null}
            </span>
            <span className="mt-3 block text-lg font-bold text-forest">{s.title}</span>
            <span className="mt-1 block text-sm leading-relaxed text-charcoal-muted">{s.text}</span>
            {s.href ? (
              <span className="mt-3 inline-flex items-center gap-1 text-sm font-semibold text-teal-text group-hover:text-forest">
                Open <IconArrow className="size-4" />
              </span>
            ) : null}
          </>
        );
        const cls =
          "group relative flex h-full min-w-0 flex-col rounded-2xl border border-border-soft bg-surface p-5 shadow-card no-underline";
        return (
          <li key={s.title} className="min-w-0">
            {s.href ? (
              <a
                href={s.href}
                className={`${cls} transition-shadow hover:shadow-pop focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-teal`}
              >
                {body}
              </a>
            ) : (
              <div className={cls}>{body}</div>
            )}
          </li>
        );
      })}
    </ol>
  );
}
