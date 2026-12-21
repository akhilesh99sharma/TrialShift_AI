import { useCallback, useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from "react";

export interface SectionTab {
  /** Stable id used in the URL (`?tab=<id>`) and in the element ids. */
  id: string;
  label: string;
}

/** The value of one hash-query parameter, for example `tab` in `#/planner?tab=coverage&scenario=ssp245#anchor`. */
export function readHashParam(name: string, hash: string = window.location.hash): string | null {
  const anchorAt = hash.indexOf("#", 1);
  const beforeAnchor = anchorAt >= 0 ? hash.slice(0, anchorAt) : hash;
  const q = beforeAnchor.indexOf("?");
  return q < 0 ? null : new URLSearchParams(beforeAnchor.slice(q + 1)).get(name);
}

/** `hash` with one query parameter set. The route, the other parameters and the in-page anchor are kept. */
export function withHashParam(hash: string, name: string, value: string): string {
  const base = hash.startsWith("#") ? hash : `#${hash}`;
  const hashAt = base.indexOf("#", 1);
  const anchor = hashAt >= 0 ? base.slice(hashAt) : "";
  const head = hashAt >= 0 ? base.slice(0, hashAt) : base;
  const q = head.indexOf("?");
  const route = q >= 0 ? head.slice(0, q) : head;
  const params = new URLSearchParams(q >= 0 ? head.slice(q + 1) : "");
  params.set(name, value);
  return `${route}?${params.toString()}${anchor}`;
}

/**
 * The active tab, kept in the hash query. An unknown or missing value falls back to the first id. Changing the tab
 * rewrites the hash in place (no new history entry), keeps the other query parameters, and a manual hash change
 * (Back, a pasted deep link) is followed.
 */
export function useHashTab(ids: readonly string[], param = "tab"): [string, (id: string) => void] {
  const pick = useCallback(
    (raw: string | null) => (raw !== null && ids.includes(raw) ? raw : ids[0]),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [ids.join("|")],
  );
  const [active, setActive] = useState(() => pick(readHashParam(param)));
  useEffect(() => {
    const onHash = () => setActive(pick(readHashParam(param)));
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, [pick, param]);
  const select = useCallback(
    (id: string) => {
      setActive(id);
      const next = withHashParam(window.location.hash, param, id);
      if (next !== window.location.hash) {
        window.history.replaceState(window.history.state, "", `${window.location.pathname}${window.location.search}${next}`);
      }
    },
    [param],
  );
  return [active, select];
}

/**
 * Usage: `<SectionTabs label="Planner sections" tabs={TABS} active={tab} onSelect={setTab}>{panel for tab}</SectionTabs>`
 * Reusable WAI-ARIA tabs with a sticky sub-navigation. The tab list sticks under the 4 rem `AppHeader`
 * (`top-16`), scrolls sideways inside its own container on narrow screens (44 px targets, no page overflow),
 * uses a roving tabindex (ArrowLeft/ArrowRight, Home, End; focus follows the selection), shows a visible focus
 * ring and marks the active tab in gold. Only the active panel is rendered: pass that panel's content as
 * `children`. Pair it with `useHashTab` to keep the active tab in the URL.
 */
export function SectionTabs({
  label,
  tabs,
  active,
  onSelect,
  idPrefix = "tabs",
  children,
}: {
  label: string;
  tabs: readonly SectionTab[];
  active: string;
  onSelect: (id: string) => void;
  idPrefix?: string;
  children: ReactNode;
}) {
  const root = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const focusAfter = useRef(false);
  const tabId = (id: string) => `${idPrefix}-tab-${id}`;
  const panelId = (id: string) => `${idPrefix}-panel-${id}`;

  // Keep the keyboard focus on the selected tab after an arrow key, and keep it visible in the scrolling list.
  useEffect(() => {
    const el = document.getElementById(tabId(active));
    if (!el) return;
    if (focusAfter.current) {
      el.focus();
      focusAfter.current = false;
    }
    const box = list.current;
    if (box && box.scrollWidth > box.clientWidth) {
      const left = el.offsetLeft - 8;
      const right = el.offsetLeft + el.offsetWidth + 8;
      if (left < box.scrollLeft) box.scrollLeft = left;
      else if (right > box.scrollLeft + box.clientWidth) box.scrollLeft = right - box.clientWidth;
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active]);

  const choose = (id: string, viaKeyboard: boolean) => {
    if (viaKeyboard) focusAfter.current = true;
    if (id === active) {
      if (viaKeyboard) document.getElementById(tabId(id))?.focus();
      return;
    }
    // A shorter panel would leave the visitor far below it: when the page is scrolled past the top of the tabs, go back to them.
    const top = root.current?.getBoundingClientRect().top ?? 0;
    onSelect(id);
    if (top < 0) {
      window.requestAnimationFrame(() => root.current?.scrollIntoView({ block: "start", behavior: "auto" }));
    }
  };

  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    const at = tabs.findIndex((t) => t.id === active);
    let to = -1;
    if (e.key === "ArrowRight") to = (at + 1) % tabs.length;
    else if (e.key === "ArrowLeft") to = (at - 1 + tabs.length) % tabs.length;
    else if (e.key === "Home") to = 0;
    else if (e.key === "End") to = tabs.length - 1;
    if (to < 0) return;
    e.preventDefault();
    choose(tabs[to].id, true);
  };

  const current = tabs.find((t) => t.id === active) ?? tabs[0];

  return (
    <div ref={root} className="min-w-0 scroll-mt-16">
      <div className="sticky top-16 z-20 border-b border-border bg-surface shadow-[0_2px_8px_rgb(7_29_21/0.08)]">
        <div className="shell min-w-0">
          <div
            ref={list}
            data-tour={`${idPrefix}-tabs`}
            role="tablist"
            aria-label={label}
            aria-orientation="horizontal"
            onKeyDown={onKeyDown}
            className="flex min-w-0 gap-1 overflow-x-auto overscroll-x-contain [scrollbar-width:thin]"
          >
            {tabs.map((t) => {
              const on = t.id === current.id;
              return (
                <button
                  key={t.id}
                  id={tabId(t.id)}
                  type="button"
                  role="tab"
                  aria-selected={on}
                  aria-controls={on ? panelId(t.id) : undefined}
                  tabIndex={on ? 0 : -1}
                  onClick={() => choose(t.id, false)}
                  className={`relative inline-flex min-h-11 shrink-0 cursor-pointer items-center whitespace-nowrap border-0 bg-transparent px-4 text-sm font-semibold transition-colors focus-visible:outline-3 focus-visible:-outline-offset-3 focus-visible:outline-gold-600 ${
                    on ? "text-forest" : "text-ink-500 hover:bg-ivory hover:text-forest"
                  }`}
                >
                  {t.label}
                  <span
                    aria-hidden="true"
                    className={`absolute inset-x-3 bottom-0 h-[3px] rounded-t-sm ${on ? "bg-gold" : "bg-transparent"}`}
                  />
                </button>
              );
            })}
          </div>
        </div>
      </div>
      <div
        role="tabpanel"
        id={panelId(current.id)}
        aria-labelledby={tabId(current.id)}
        className="min-w-0 [&_.scroll-mt-20]:scroll-mt-32"
      >
        {children}
      </div>
    </div>
  );
}
