import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { IconInfo } from "./icons";

/**
 * Accessible (i) button with a popover. Internal building block of `InfoTip` and `ProvenancePopover`.
 *
 * Behaviour: opens on hover, keyboard focus or click; closes on Escape, outside click or blur.
 * Click pins it open (second click closes). The popup text is always in the DOM and linked with
 * aria-describedby, so assistive technology can read it even when it is visually closed.
 * Not used directly by pages: use `InfoTip` or `ProvenancePopover`.
 */
export function Popover({
  label,
  children,
  wide = false,
  trigger,
}: {
  /** Accessible name of the button, for example "About Gap score". */
  label: string;
  children: ReactNode;
  wide?: boolean;
  /** Replaces the default (i) glyph. */
  trigger?: ReactNode;
}) {
  const id = useId();
  const root = useRef<HTMLSpanElement>(null);
  const pop = useRef<HTMLSpanElement>(null);
  const [open, setOpen] = useState(false);
  const [pinned, setPinned] = useState(false);
  const [shift, setShift] = useState(0);
  const [above, setAbove] = useState(false);

  const close = useCallback(() => {
    setOpen(false);
    setPinned(false);
  }, []);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") close();
    };
    const onDown = (e: PointerEvent) => {
      if (root.current && !root.current.contains(e.target as Node)) close();
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("pointerdown", onDown);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("pointerdown", onDown);
    };
  }, [open, close]);

  // Keep the popup inside the viewport (375 px wide screens) and flip above near the bottom edge.
  useLayoutEffect(() => {
    if (!open || !pop.current || !root.current) return;
    const margin = 8;
    const el = pop.current.getBoundingClientRect();
    const base = el.left - shift;
    let s = 0;
    if (base < margin) s = margin - base;
    else if (base + el.width > window.innerWidth - margin) s = window.innerWidth - margin - (base + el.width);
    setShift(s);
    const r = root.current.getBoundingClientRect();
    setAbove(r.bottom + el.height + 16 > window.innerHeight && r.top > el.height + 16);
    // shift is intentionally read once per open
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  return (
    <span
      ref={root}
      className="relative inline-flex align-middle"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => {
        if (!pinned) setOpen(false);
      }}
      onBlur={(e) => {
        if (!root.current?.contains(e.relatedTarget as Node | null)) close();
      }}
    >
      <button
        type="button"
        aria-label={label}
        aria-expanded={open}
        aria-describedby={id}
        onFocus={() => setOpen(true)}
        onClick={() => {
          if (pinned) close();
          else {
            setPinned(true);
            setOpen(true);
          }
        }}
        className="relative inline-flex size-6 items-center justify-center rounded-md after:absolute after:-inset-2.5 after:content-['']  text-[color:var(--tip-fg,var(--color-teal-text))] outline-offset-1 transition-colors hover:bg-forest/10 hover:text-forest focus-visible:outline-3 focus-visible:outline-gold-600 aria-expanded:bg-forest/10 aria-expanded:text-forest"
      >
        {trigger ?? <IconInfo className="size-[1.15rem]" />}
      </button>
      <span
        ref={pop}
        id={id}
        role="tooltip"
        style={{ transform: `translateX(${shift}px)` }}
        className={
          open
            ? `absolute left-1/2 z-40 ${above ? "bottom-full mb-2" : "top-full mt-2"} ${
                wide ? "w-[min(26rem,calc(100vw-1rem))]" : "w-[min(19rem,calc(100vw-1rem))]"
              } -translate-x-1/2 rounded-lg border border-border bg-surface p-3 text-left text-sm font-normal normal-case leading-snug tracking-normal text-charcoal shadow-pop`
            : "sr-only"
        }
      >
        {children}
      </span>
    </span>
  );
}
