// Landing introduction (Requirement 14). No map, chart, KPI strip, tour or /data/ fetch.
import landingSummary from "virtual:landing-summary";
import { Picture, imageCredit } from "../../ui/Picture";
import { LandingSources } from "./LandingSources";

const FOCUS = "focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-forest";

export function Landing() {
  const { nCounties } = landingSummary;
  return (
    <div className="shell flex flex-col gap-8 pb-8 pt-6 sm:gap-10 sm:pb-10 sm:pt-10">
      <section aria-labelledby="page-title" className="grid items-center gap-6 md:grid-cols-[1.12fr_1fr] md:gap-[6%]">
        <div>
          <p className="m-0 text-xs font-bold uppercase tracking-[0.13em] text-forest-700">
            U.S. agriculture / Research project
          </p>
          <h1
            id="page-title"
            data-tour="landing-title"
            tabIndex={-1}
            className="m-0 mb-4 mt-3 text-[clamp(2.1rem,1.1rem+4vw,3.9rem)] font-normal leading-[1.06] tracking-[-0.04em] text-forest outline-none [font-family:Georgia,serif] [text-wrap:balance]"
          >
            Will today&rsquo;s corn trials reflect <span className="text-[#42785b]">tomorrow&rsquo;s climate?</span>
          </h1>
          <p className="m-0 max-w-[54ch] text-base leading-relaxed text-ink-900 sm:text-lg">
            Researchers grow corn varieties in different places to see how they perform. As the climate changes, farmers
            may face heat and rainfall patterns these field trials rarely capture.
          </p>
          <p className="m-0 mt-3 max-w-[54ch] text-base leading-relaxed text-ink-900 sm:text-lg">
            TrialShift compares past trial conditions with projected climates in {nCounties.toLocaleString("en-US")}{" "}
            U.S. counties. We study where new trials could fill gaps and check how accurately models estimate past
            harvests.
          </p>
          <a
            href="#/map"
            data-tour="landing-primary"
            className={`mt-5 inline-flex min-h-11 items-center rounded-lg bg-forest px-5 py-3 font-semibold text-white no-underline hover:bg-forest-600 ${FOCUS}`}
          >
            Explore the climate map&nbsp;&rarr;
          </a>
          <p className="m-0 mt-4 text-sm leading-relaxed text-ink-900">
            Research project, U.S. maize case study (maize is the same crop as corn).{" "}
            <a href="#/overview#data-and-methods" className={`font-semibold underline underline-offset-4 ${FOCUS}`}>
              Read the limitations
            </a>
            .
          </p>
        </div>
        <figure className="m-0">
          <Picture
            id="field-plots"
            priority
            sizes="(min-width: 768px) 45vw, 100vw"
            className="aspect-[2.2] w-full rounded-xl md:aspect-[1.28] md:rounded-[20px]"
          />
          <figcaption className="mt-2 text-xs leading-snug text-ink-900">Photo: {imageCredit("field-plots")}</figcaption>
        </figure>
      </section>
      <LandingSources />
    </div>
  );
}
