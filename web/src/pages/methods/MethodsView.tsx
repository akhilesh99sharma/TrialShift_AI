// Methods view (task 11.1, Req 19). Rendered alone by Overview when the anchor is a Methods anchor.
// Every number is read from summary_metrics through shares.ts; prose carries none.
import { Picture } from "../../ui/Picture";
import { useEffect } from "react";
import { useSummary } from "../../data/exports";
import { useAnchor } from "../../route";
import { WEIGHT_NOTE, percentileSentence } from "../map/shares";
import { About } from "./About";
import { Credits } from "./Credits";
import { DataAndMethods } from "./DataAndMethods";
import { Faq } from "./Faq";
import { SOURCES } from "./sources";
import { Glossary } from "./Glossary";
import { HowToCite } from "./HowToCite";
import { ExportMetadata } from "./ExportMetadata";

const LINK = "font-semibold text-forest-700 underline underline-offset-2";
const H2 = "m-0 text-lg font-bold text-forest outline-none";
const FOCUS_TARGET = "scroll-mt-20 outline-none focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-forest";


/** Scrolls to the element for `anchor` and moves focus to its heading (or the element itself). */
function goToAnchor(anchor: string) {
  const el = anchor ? document.getElementById(anchor) : null;
  const target = el?.querySelector<HTMLElement>("h2, h3") ?? el ?? document.getElementById("methods-title");
  if (!target) return;
  if (!target.hasAttribute("tabindex")) target.setAttribute("tabindex", "-1");
  const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  target.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
  target.focus({ preventScroll: true });
}

/** Usage: `<MethodsView />`. One H1, short method answers, Data sources, then Faq, About and Credits. */
export function MethodsView() {
  const anchor = useAnchor();
  const summary = useSummary();
  const sentence = summary.status === "ready" ? percentileSentence(summary.data) : null;

  useEffect(() => {
    goToAnchor(anchor);
  }, [anchor]);

  return (
    <div className="shell flex flex-col gap-8 pb-10 pt-6 sm:pt-10">
      <header className="ts-banner ts-methods">
        <Picture id="hero-maize-sunset" sizes="100vw" alt="" priority className="absolute" />
        <div>
        <h1 id="methods-title" tabIndex={-1} className="m-0 text-3xl font-normal text-forest outline-none [font-family:Georgia,serif]">
          Methods
        </h1>
        <p className="m-0 mt-2 max-w-[62ch] leading-relaxed text-ink-700">
          How the comparisons were made, what the results do and do not show, and where the data come from.{" "}
          <a href="#/overview" className={LINK}>Back to the overview</a>
        </p>
        </div>
      </header>

      <section aria-labelledby="m-compare-title" className="min-w-0">
        <h2 id="m-compare-title" className={H2}>How sites and counties were compared</h2>
        <p className="m-0 mt-2 max-w-[70ch] leading-relaxed text-ink-700">
          Each trial site and each county is described by four growing-season climate numbers on a common scale. For a
          county, we find the trial site with the most similar climate and measure the distance between them. A larger
          distance means no trial has sampled a climate like the county&apos;s.
        </p>
      </section>

      <section aria-labelledby="m-gap-title" className="min-w-0">
        <h2 id="m-gap-title" className={H2}>What counts as a gap</h2>
        <p className="m-0 mt-2 max-w-[70ch] leading-relaxed text-ink-700">
          A county counts as a gap when its distance is above the 95th-percentile cutoff of the observed baseline.{" "}
          {sentence ?? (summary.status === "loading" ? "Loading the county count." : "The county count is not available.")}{" "}
          That unweighted share is fixed by the percentile, so it is a reference and not a finding.
        </p>
      </section>

      <section aria-labelledby="m-weights-title" className="min-w-0">
        <h2 id="m-weights-title" className={H2}>How production weights work</h2>
        <p className="m-0 mt-2 max-w-[70ch] leading-relaxed text-ink-700">
          Counties are weighted by how much maize they grew, so major growing areas count more. {WEIGHT_NOTE}
        </p>
      </section>

      <section aria-labelledby="m-limits-title" className="min-w-0">
        <h2 id="m-limits-title" className={H2}>Which limitations matter</h2>
        <ul className="m-0 mt-2 grid max-w-[70ch] gap-1 pl-5 leading-relaxed text-ink-700">
          <li>Climate projections are scenarios, not forecasts.</li>
          <li>The gap measures climate distance only. It does not say a county is a good trial site.</li>
          <li>Yield models are tested on past seasons they did not train on. They are not advice for planting.</li>
          <li>Budgets and costs are hypothetical and make no claim about financial return.</li>
        </ul>
      </section>

      <DataAndMethods />

      <section id="sources" aria-labelledby="sources-title" className="min-w-0 scroll-mt-20">
        <h2 id="sources-title" className={H2}>Data sources</h2>
        <ul className="m-0 mt-3 grid list-none gap-4 p-0">
          {SOURCES.map((s) => (
            <li key={s.id} id={`source-${s.id}`} className={`min-w-0 ${FOCUS_TARGET}`}>
              <h3 className="m-0 font-bold text-forest">{s.name}</h3>
              <p className="m-0 mt-1 leading-relaxed text-ink-900">{s.whatVisitorsLearn}</p>
              <p className="m-0 mt-1 leading-relaxed text-ink-700">{s.detail}</p>
              <p className="m-0 mt-1">
                {s.link ? (
                  <a href={s.link.url} target="_blank" rel="noopener noreferrer" className={LINK}>
                    Open {s.name} <span className="sr-only">(opens in a new tab)</span>
                  </a>
                ) : (
                  <span className="text-ink-700">Link not yet verified</span>
                )}
              </p>
            </li>
          ))}
        </ul>
      </section>

      <Glossary />
      <ExportMetadata />
      <Faq />
      <About />
      <HowToCite />
      <Credits />
    </div>
  );
}
