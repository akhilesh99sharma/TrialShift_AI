import { ROUTES } from "../route";
import { IMAGES } from "./images";
import { LogoMark } from "./icons";
import { startTour } from "./tour/tourState";

const OWNER = "Akhilesh Sharma, Cornell University";

/**
 * Usage: `<AboutBlock />` on the Overview page. Names only the Project_Owner as already written in the
 * project documents. No contact detail, no photograph, no other personal data.
 */
export function AboutBlock({ className = "" }: { className?: string }) {
  return (
    <aside aria-label="About this project" className={`card-tint relative overflow-hidden p-6 sm:p-8 ${className}`}>
      <div className="grid items-start gap-6 md:grid-cols-[auto_1fr]">
        <LogoMark className="size-14 shrink-0" />
        <div className="min-w-0">
          <p className="eyebrow mb-2">About</p>
          <h2 className="display-3 m-0">An academic research project</h2>
          <p className="mb-0 mt-3 max-w-prose leading-relaxed text-ink-500">
            TrialShift AI is a research case study on U.S. maize. It asks where trials are missing for future climates
            and which trials to run next. It is led by {OWNER}. It is not a commercial service, and every figure on this
            site is read from precomputed research exports.
          </p>
        </div>
      </div>
    </aside>
  );
}

/** Local documents behind the site. Shown as text paths because they are files in the repository, not web pages. */
const DOCS: { path: string; what: string }[] = [
  { path: "docs/showcase_methods.md", what: "methods, glossary, evidence register, limitations, credits" },
  { path: "docs/methodology.md", what: "full method description" },
  { path: "docs/data_catalog.md", what: "data sources and releases" },
  { path: "docs/limitations.md", what: "project limitations" },
  { path: "docs/decision_log.md", what: "dated log of every consequential choice" },
  { path: "docs/IP_REGISTER.md", what: "licence and redistribution status" },
];

const link = "link-quiet text-on-dark hover:text-white";
const head = "m-0 mb-2 text-xs font-bold uppercase tracking-[0.12em] text-gold";
/** Licence name without its parenthetical, so the credit list stays compact. */
const shortLicence = (s: string) => s.replace(/\s*\(.*$/, "");
/**
 * Usage: rendered by AppShell. Compact dark footer in three columns: project and sections, "Data and methods"
 * (anchor `#data-and-methods`, summary, document list), and the research disclaimer; then a photo-credit block
 * (anchor `#credits`, read from `credits.json`) and the owner line. Light-on-dark colours keep AA contrast (about 12:1).
 */
export function Footer() {
  return (
    <footer className="on-dark relative mt-auto w-full bg-forest-deep text-on-dark">
      <div aria-hidden="true" className="h-1 w-full bg-gold" />
      <div className="shell grid gap-6 py-5 text-sm leading-relaxed sm:grid-cols-2 lg:grid-cols-[0.7fr_2.1fr_1fr] lg:gap-8">
        <section aria-label="Project" className="min-w-0">
          <p className="m-0 flex items-center gap-2.5 text-lg font-bold tracking-tight text-white">
            <LogoMark className="size-8" />
            TrialShift AI
          </p>
          <nav aria-label="Footer sections" className="mt-3 min-w-0">
            <p className={head}>Sections</p>
            <ul className="m-0 flex list-none flex-wrap gap-x-4 gap-y-1 p-0">
              {ROUTES.map((r) => (
                <li key={r.id}>
                  <a href={`#/${r.id}`} className={link}>
                    {r.label}
                  </a>
                </li>
              ))}
            </ul>
          </nav>
          <nav aria-label="Footer help" className="mt-3 min-w-0">
            <p className={head}>Help</p>
            <ul className="m-0 flex list-none flex-wrap gap-x-4 gap-y-1 p-0">
              <li>
                <a href="#/overview#faq" className={link}>
                  FAQ
                </a>
              </li>
              <li>
                <a href="#/overview#about" className={link}>
                  About
                </a>
              </li>
              <li>
                <button type="button" className={`${link} cursor-pointer`} onClick={startTour}>
                  Take the tour
                </button>
              </li>
              <li>
                <button type="button" className={`${link} cursor-pointer`} onClick={() => window.print()}>
                  Print this page
                </button>
              </li>
            </ul>
          </nav>
        </section>
        <section id="data-and-methods" aria-labelledby="data-and-methods-title" className="min-w-0 scroll-mt-20 sm:order-last sm:col-span-2 lg:order-none lg:col-span-1">
          <h2 id="data-and-methods-title" className={`${head} text-xs`}>
            Data and methods
          </h2>
          <p className="m-0">
            Public trial, weather, climate-projection, crop-statistics and county-boundary files go through six
            stages, from climate features to evidence-labelled exports. Every figure on this site is read from a
            precomputed export that carries a manifest, a run ID and one evidence label: observed, projected,
            predicted, simulated or illustrative. If an export is missing, the site says &quot;Not evaluated yet&quot;.
          </p>
          <p className="mb-1.5 mt-2.5 text-xs font-semibold uppercase tracking-wide text-white">Documents in the repository</p>
          <ul className="m-0 flex list-none flex-wrap gap-1.5 p-0" aria-label="Documents in the repository">
            {DOCS.map((d) => (
              <li key={d.path} title={d.what}>
                <code className="rounded bg-white/10 px-1.5 py-0.5 text-[0.8rem] text-white">{d.path}</code>
              </li>
            ))}
          </ul>
          <p className="mb-0 mt-2.5 text-xs">
            Basemap: © OpenStreetMap contributors © CARTO. County boundaries: U.S. Census Bureau, cb_2021_us_county_20m.
          </p>
        </section>
        <section aria-label="Research disclaimer" className="min-w-0">
          <p className={head}>Research disclaimer</p>
          <p className="m-0">
            Research project, not a commercial service. Results are model-based research outputs with stated
            limitations, not recommendations for any farm. No account, server or live model is used: the site reads
            precomputed files only.
          </p>
        </section>
      </div>
      <div className="border-t border-white/15">
        <section id="credits" aria-labelledby="credits-title" className="shell scroll-mt-20 py-3 text-xs leading-snug">
          <div className="mb-2 flex flex-wrap items-baseline gap-x-4 gap-y-1">
            <h2 id="credits-title" className="m-0 text-xs font-bold uppercase tracking-[0.12em] text-gold">
              Photo credits
            </h2>
            <p className="m-0">
              Every photograph is stored locally under a public-domain or free licence. Full table in{" "}
              <code className="rounded bg-white/10 px-1.5 py-0.5 text-white">docs/showcase_methods.md</code>.
            </p>
          </div>
          <ul className="m-0 grid list-none gap-x-6 gap-y-1 p-0 sm:grid-cols-2 lg:grid-cols-4">
            {IMAGES.map((c) => (
              <li key={c.id} className="min-w-0 break-words">
                <a href={c.source_url} target="_blank" rel="noopener noreferrer" className="link-quiet font-semibold text-white">
                  {c.id.replace(/-/g, " ")}
                </a>
                : {c.author}, {shortLicence(c.licence)}
              </li>
            ))}
          </ul>
        </section>
      </div>
      <div className="border-t border-white/15 bg-forest-950">
        <p className="shell m-0 flex flex-wrap items-center justify-between gap-2 py-3 text-xs">
          <span className="font-semibold text-white">{OWNER}</span>
          <span>Local research demo. Nothing is published or deployed.</span>
        </p>
      </div>
    </footer>
  );
}