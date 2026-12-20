// Overview hero: full-bleed U.S. aerial photograph under a forest scrim, a confident headline, two calls to action
// and a formal limitations notice bar directly under it (visible within 1280 x 720).
import { IconAlert, IconArrow, Term, imageCredit } from "../../ui";
import { Picture } from "../../ui/Picture";

export function OverviewHero() {
  return (
    <>
      <section aria-labelledby="page-title" className="on-dark relative isolate w-full overflow-hidden bg-forest-deep text-white">
        <Picture
          id="aerial-contour-farms"
          priority
          sizes="100vw"
          alt=""
          className="absolute inset-0 -z-20 size-full object-[50%_45%]"
        />
        <div
          aria-hidden="true"
          className="absolute inset-0 -z-10 bg-[linear-gradient(90deg,rgb(7_29_21/0.93)_0%,rgb(10_42_31/0.82)_45%,rgb(10_42_31/0.38)_100%),linear-gradient(0deg,rgb(7_29_21/0.45),rgb(7_29_21/0)_55%)] max-sm:bg-[linear-gradient(0deg,rgb(7_29_21/0.92),rgb(10_42_31/0.82))]"
        />
        <div aria-hidden="true" className="absolute inset-x-0 bottom-0 -z-10 h-1 bg-gold" />
        <div className="shell relative flex min-h-[24rem] flex-col justify-center gap-5 py-12 sm:min-h-[20rem] sm:py-8">
          <p className="m-0">
            <span className="inline-flex items-center rounded-md border border-gold/70 bg-forest-950/50 px-3 py-1 text-xs font-bold uppercase tracking-[0.1em] text-gold">
              Research project | U.S. maize case study
            </span>
          </p>
          <h1
            id="page-title"
            tabIndex={-1}
            className="m-0 max-w-4xl text-[clamp(2.1rem,1.2rem+3.4vw,3.5rem)] font-bold leading-[1.05] tracking-[-0.03em] text-white outline-none [text-wrap:balance]"
          >
            Crop trials are placed for yesterday&apos;s climate.
          </h1>
          <p className="m-0 max-w-2xl text-lg leading-relaxed text-on-dark">
            TrialShift AI compares the weather where U.S. maize is tested today with what climate scenarios project for
            mid-century, finds the counties no trial represents, and ranks where the next trials would close the most
            gaps.
          </p>
          <div className="mt-1 flex flex-wrap items-center gap-3">
            <a href="#/map" className="btn-gold focus-visible:outline-3 focus-visible:outline-offset-2">
              Explore the Climate Gap Map <IconArrow className="size-4" />
            </a>
            <a href="#/planner" className="btn-ghost focus-visible:outline-3 focus-visible:outline-offset-2">
              See the Trial Planner <IconArrow className="size-4" />
            </a>
          </div>
          <p className="m-0 text-[0.7rem] leading-tight text-on-dark sm:self-end">
            <span className="rounded bg-black/40 px-2 py-1">Photo: {imageCredit("aerial-contour-farms")}</span>
          </p>
        </div>
      </section>

      <div className="w-full border-b border-border bg-surface">
        <div className="shell py-3">
          <div
            role="note"
            aria-label="Statement of limitations"
            className="flex items-start gap-3 rounded-lg border border-border border-l-4 border-l-gold-600 bg-ivory px-4 py-3 text-sm leading-relaxed text-ink-900"
          >
            <IconAlert className="mt-0.5 size-5 shrink-0 text-gold-700" />
            <p className="m-0">
              <strong className="font-bold text-forest">Statement of limitations. </strong>
              This is a <Term k="research_project">research project</Term>, not a service. Future climates are{" "}
              <Term k="scenario">scenarios</Term>, not predictions. Highlighted counties are{" "}
              <Term k="candidate_region">climate candidates</Term> only: whether a trial is practical there is not
              assessed. Costs are <Term k="hypothetical_cost">hypothetical</Term>. Anything without a computed result
              says &quot;Not evaluated yet&quot;.
            </p>
          </div>
        </div>
      </div>
    </>
  );
}
