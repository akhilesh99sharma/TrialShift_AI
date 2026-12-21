import { useId, type ReactNode } from "react";

/**
 * A closed-by-default disclosure: a real button with `aria-expanded` and `aria-controls`. The body is only
 * mounted while open, so charts and tables cost nothing until asked for. Open state is owned by the caller so a
 * deep link (`?metric=`, `?compare=`) can open it.
 */
export function Disclosure({
  open,
  onToggle,
  title,
  hint,
  children,
  id,
}: {
  open: boolean;
  onToggle: (next: boolean) => void;
  title: string;
  hint?: string;
  children: ReactNode;
  id?: string;
}) {
  const bodyId = useId();
  return (
    <section id={id} className="min-w-0" data-disclosure={id}>
      <h3 className="m-0">
        <button
          type="button"
          aria-expanded={open}
          aria-controls={bodyId}
          onClick={() => onToggle(!open)}
          className="flex w-full items-center justify-between gap-3 rounded-md border border-border bg-surface px-4 py-3 text-left text-base font-bold text-forest hover:bg-forest-100 focus-visible:outline-3 focus-visible:outline-gold-600"
        >
          <span>
            {title}
            {hint ? <span className="ml-2 text-sm font-medium text-ink-500">{hint}</span> : null}
          </span>
          <span aria-hidden="true">{open ? "\u2212" : "+"}</span>
        </button>
      </h3>
      {open ? (
        <div id={bodyId} className="mt-3">
          {children}
        </div>
      ) : null}
    </section>
  );
}
