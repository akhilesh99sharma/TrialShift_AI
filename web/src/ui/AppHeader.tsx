import { useEffect, useRef, useState, type FocusEvent } from "react";
import { NAV, isMethodsAnchor, useAnchor, type RouteId } from "../route";
import { IconClose, IconMenu } from "./icons";
import { startTour } from "./tour/tourState";

function Wordmark() {
  return (
    <span className="flex items-center gap-2.5">
      <svg width="40" height="40" aria-hidden="true" viewBox="0 0 44 44" xmlns="http://www.w3.org/2000/svg"><defs><clipPath id="ts-mark"><circle cx="22" cy="22" r="21"/></clipPath></defs><g clipPath="url(#ts-mark)" fill="none" stroke="#ffda70" strokeWidth="3.2"><path d="M-2 21Q18 20 33 47M-2 28Q16 27 24 46M-2 35Q12 34 15 46M15 25Q26 11 47 11M21 30Q32 17 47 18M26 36Q36 25 47 25M31 42Q39 33 48 32"/><circle fill="#ffda70" stroke="none" cx="14" cy="10" r="7"/></g></svg>
      <span className="ts-wordmark">
        TrialShift <span className="font-normal text-forest-600">AI</span>
      </span>
    </span>
  );
}

/** Whether a NAV item is the current one. Methods is an anchor on Overview, so Overview is active only without it. */
export function isNavActive(id: string, route: RouteId, anchor: string): boolean {
  const methods = route === "overview" && isMethodsAnchor(anchor);
  if (id === "methods") return methods;
  if (id === "overview") return route === "overview" && !methods;
  return id === route;
}

/**
 * Usage (AppShell): `<AppHeader route={route} />`
 * Site navigation with the logo mark and wordmark and the five text items (Overview, Climate map, Trial planner,
 * Yield benchmark, Methods). The active item is underlined and carries aria-current="page". Below 768 px a menu
 * button (aria-expanded, aria-controls) opens the list. From 640 px a charcoal "Open planner" link sits at the right: focus moves to the first item, Escape closes it and
 * returns focus to the button, and leaving the header closes it. "Take a tour" sits in the phone menu.
 */
export function AppHeader({ route }: { route: RouteId }) {
  const anchor = useAnchor();
  const [menuOpen, setMenuOpen] = useState(false);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLElement>(null);

  useEffect(() => {
    setMenuOpen(false);
  }, [route, anchor]);

  useEffect(() => {
    if (!menuOpen) return;
    menuRef.current?.querySelector<HTMLElement>("a, button")?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setMenuOpen(false);
        buttonRef.current?.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [menuOpen]);

  // Keyboard focus that leaves the header (Tab past the last item) closes the menu without moving focus.
  const onBlur = (e: FocusEvent<HTMLElement>) => {
    const next = e.relatedTarget as Node | null;
    if (menuOpen && next && !e.currentTarget.contains(next)) setMenuOpen(false);
  };

  const link =
    "relative inline-flex min-h-11 items-center border-b-2 px-0.5 text-[14.5px] font-medium no-underline transition-colors focus-visible:outline-3 focus-visible:outline-gold-600";
  return (
    <header
      data-ts-page={route === "overview" && isMethodsAnchor(anchor) ? "methods" : route}
      className="sticky top-0 z-30 w-full border-b border-border-soft bg-white text-forest"
      onBlur={onBlur}
    >
      <div className="shell flex min-h-16 items-center justify-between gap-4">
        <a
          href="#/overview"
          className="inline-flex min-h-11 items-center rounded-md no-underline focus-visible:outline-3 focus-visible:outline-gold-600"
          aria-label="TrialShift AI, home"
        >
          <Wordmark />
        </a>
        <nav aria-label="Sections" className="hidden flex-1 items-center justify-center gap-6 md:flex lg:gap-8">
          {NAV.map((r) => {
            const active = isNavActive(r.id, route, anchor);
            return (
              <a
                key={r.id}
                href={r.href}
                aria-current={active ? "page" : undefined}
                data-tour={r.id === "planner" ? "planner" : undefined}
                className={`${link} ${
                  active ? "border-forest text-forest" : "border-transparent text-charcoal hover:text-teal-text"
                }`}
              >
                {r.label}
              </a>
            );
          })}
        </nav>
        <a
          href="#/planner"
          className="hidden min-h-11 shrink-0 items-center rounded-[3px] bg-charcoal px-4 text-sm font-semibold text-white no-underline hover:bg-forest focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-gold-600 sm:inline-flex"
        >
          Open planner
        </a>
        <button
          ref={buttonRef}
          type="button"
          className="inline-flex size-11 cursor-pointer items-center justify-center rounded-md border border-border bg-surface text-forest hover:bg-ivory-deep focus-visible:outline-3 focus-visible:outline-gold-600 md:hidden"
          data-tour="menu"
          aria-expanded={menuOpen}
          aria-controls="mobile-menu"
          aria-label={menuOpen ? "Close menu" : "Open menu"}
          onClick={() => setMenuOpen((o) => !o)}
        >
          {menuOpen ? <IconClose className="size-5" /> : <IconMenu className="size-5" />}
        </button>
      </div>
      {menuOpen ? (
        <nav
          id="mobile-menu"
          ref={menuRef}
          aria-label="Sections (mobile)"
          className="border-t border-border bg-ivory-deep md:hidden"
        >
          <ul className="shell m-0 flex list-none flex-col py-2">
            {NAV.map((r) => {
              const active = isNavActive(r.id, route, anchor);
              return (
                <li key={r.id}>
                  <a
                    href={r.href}
                    aria-current={active ? "page" : undefined}
                    onClick={() => setMenuOpen(false)}
                    className={`flex min-h-11 items-center border-l-4 px-3 text-base font-semibold no-underline focus-visible:outline-3 focus-visible:outline-gold-600 ${
                      active ? "border-forest text-forest" : "border-transparent text-charcoal hover:text-teal-text"
                    }`}
                  >
                    {r.label}
                  </a>
                </li>
              );
            })}
            <li>
              <button
                type="button"
                data-tour="take-tour"
                onClick={() => {
                  setMenuOpen(false);
                  startTour();
                }}
                className="flex min-h-11 w-full cursor-pointer items-center border-l-4 border-transparent bg-transparent px-3 text-left text-base font-semibold text-charcoal hover:text-teal-text focus-visible:outline-3 focus-visible:outline-gold-600"
              >
                Take a tour
              </button>
            </li>
          </ul>
        </nav>
      ) : null}
    </header>
  );
}
