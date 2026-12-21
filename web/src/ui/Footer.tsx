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

const link = "link-quiet text-on-dark hover:text-white";
/**
 * Usage: rendered by AppShell. Short dark footer: owner line, one-sentence status, and links to Methods, Credits,
 * the project code and the tour. The data-and-methods text, document list, disclaimer and photo credits live in the
 * Methods view. Light-on-dark colours keep AA contrast (about 12:1).
 */
export function Footer() {
  return (
    <footer className="on-dark relative mt-auto w-full bg-forest-deep text-on-dark">
      <div aria-hidden="true" className="h-1 w-full bg-gold" />
      <div className="shell flex flex-col gap-2 py-4 text-sm leading-relaxed">
        <p className="m-0 font-semibold text-white">Akhilesh Sharma &middot; Cornell University &middot; Semlitz Family Sustainability Fellowship</p>
        <p className="m-0">Public research prototype &middot; Precomputed results &middot; U.S. maize case study.</p>
        <nav aria-label="Footer links">
          <ul className="m-0 flex list-none flex-wrap gap-x-5 gap-y-1 p-0">
            <li>
              <a href="#/overview#data-and-methods" className={link}>
                Methods
              </a>
            </li>
            <li>
              <a href="#/overview#credits" className={link}>
                Credits
              </a>
            </li>
            <li>
              <a href="https://github.com/akhilesh99sharma/TrialShift_AI" target="_blank" rel="noopener noreferrer" className={link}>
                Project code
              </a>
            </li>
            <li>
              <button type="button" className={`${link} cursor-pointer`} onClick={startTour}>
                Take a tour
              </button>
            </li>
          </ul>
        </nav>
      </div>
    </footer>
  );
}