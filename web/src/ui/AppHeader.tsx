import { useEffect, useState } from "react";
import { ROUTES, type RouteId } from "../route";
import { IconClose, IconMenu, LogoMark } from "./icons";

function Wordmark() {
  return (
    <span className="flex items-center gap-2.5">
      <LogoMark className="size-8 shrink-0" />
      <span className="text-lg font-bold tracking-tight text-white">
        TrialShift <span className="text-gold">AI</span>
      </span>
    </span>
  );
}

/**
 * Usage (AppShell): `<AppHeader route={route} />`
 * Full-bleed dark forest bar with the wordmark, a short tagline chip, four nav links (active link in gold with a
 * gold marker) and, below 768 px, an "Open menu" button that opens the "Sections (mobile)" navigation.
 * The desktop navigation is labelled "Sections". Escape closes the mobile menu; touch targets are 44 px.
 */
export function AppHeader({ route }: { route: RouteId }) {
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    setMenuOpen(false);
  }, [route]);

  useEffect(() => {
    if (!menuOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMenuOpen(false);
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [menuOpen]);

  const link =
    "relative inline-flex min-h-11 items-center px-3.5 text-sm font-semibold no-underline transition-colors focus-visible:outline-3 focus-visible:outline-gold";

  return (
    <header className="on-dark sticky top-0 z-30 w-full border-b border-white/10 bg-forest shadow-[0_2px_10px_rgb(7_29_21/0.35)] [--tip-fg:#ffffff]">
      <div className="shell flex h-16 items-center justify-between gap-4">
        <div className="flex min-w-0 items-center gap-4">
          <a href="#/overview" className="inline-flex min-h-11 items-center rounded-md no-underline focus-visible:outline-3 focus-visible:outline-gold" aria-label="TrialShift AI, home">
            <Wordmark />
          </a>
          <span className="hidden items-center rounded-md border border-gold/60 px-2.5 py-1 text-xs font-semibold tracking-wide text-gold lg:inline-flex">
            Climate-gap research for U.S. maize
          </span>
        </div>

        <nav aria-label="Sections" className="hidden h-full items-stretch gap-1 md:flex">
          {ROUTES.map((r) => {
            const active = r.id === route;
            return (
              <a
                key={r.id}
                href={`#/${r.id}`}
                aria-current={active ? "page" : undefined}
                data-tour={r.id === "planner" ? "planner" : undefined}
                className={`${link} ${active ? "text-gold" : "text-on-dark hover:text-white"}`}
              >
                {r.label}
                {active ? <span aria-hidden="true" className="absolute inset-x-3.5 bottom-0 h-[3px] bg-gold" /> : null}
              </a>
            );
          })}
        </nav>

        <button
          type="button"
          className="inline-flex size-11 items-center justify-center rounded-md border border-white/30 text-white hover:bg-white/10 md:hidden"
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
        <nav id="mobile-menu" aria-label="Sections (mobile)" className="border-t border-white/10 bg-forest-deep md:hidden">
          <ul className="shell m-0 flex list-none flex-col py-2">
            {ROUTES.map((r) => {
              const active = r.id === route;
              return (
                <li key={r.id}>
                  <a
                    href={`#/${r.id}`}
                    aria-current={active ? "page" : undefined}
                    onClick={() => setMenuOpen(false)}
                    className={`flex min-h-11 items-center border-l-4 px-3 text-base font-semibold no-underline ${
                      active ? "border-gold text-gold" : "border-transparent text-on-dark hover:text-white"
                    }`}
                  >
                    {r.label}
                  </a>
                </li>
              );
            })}
          </ul>
        </nav>
      ) : null}
    </header>
  );
}
