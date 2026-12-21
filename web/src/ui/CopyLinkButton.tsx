import { useRef, useState } from "react";

/**
 * Copies the current page URL. Shows a status message that screen readers announce (role="status").
 * If the clipboard API is blocked, it tries a hidden-textarea copy, and if that fails it shows the link in a
 * read-only field that is selected so the reader can copy it by hand.
 */
export function CopyLinkButton({ className = "" }: { className?: string }) {
  const [message, setMessage] = useState("");
  const [manual, setManual] = useState<string | null>(null);
  const input = useRef<HTMLInputElement>(null);

  async function copy() {
    const url = window.location.href;
    setManual(null);
    try {
      await navigator.clipboard.writeText(url);
      setMessage("Link copied.");
      return;
    } catch {
      /* blocked or unavailable: fall through */
    }
    try {
      const ta = document.createElement("textarea");
      ta.value = url;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      const ok = document.execCommand("copy");
      document.body.removeChild(ta);
      if (ok) {
        setMessage("Link copied.");
        return;
      }
    } catch {
      /* fall through */
    }
    setManual(url);
    setMessage("Copying is blocked. The link is selected below. Press Ctrl+C or Cmd+C to copy it.");
    requestAnimationFrame(() => input.current?.select());
  }

  return (
    <span className={`inline-flex flex-wrap items-center gap-2 print:hidden ${className}`}>
      <button type="button" className="inline-flex min-h-11 items-center justify-center rounded-md border border-forest bg-transparent px-4 py-2 text-sm font-semibold text-forest hover:bg-forest/10 focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-forest" onClick={copy}>
        Copy link
      </button>
      {manual ? (
        <input ref={input} readOnly value={manual} aria-label="Link to this view" className="min-w-[16rem] rounded border px-2 py-1 text-sm" onFocus={(e) => e.currentTarget.select()} />
      ) : null}
      <span role="status" aria-live="polite" className="text-sm text-[var(--color-charcoal-muted)]">
        {message}
      </span>
    </span>
  );
}