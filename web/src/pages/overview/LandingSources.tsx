// "Where the data come from": five sources, each name linking to its Methods entry (Requirement 15).
import { SOURCES } from "../methods/sources";

export function LandingSources() {
  return (
    <section
      id="sources"
      data-tour="landing-sources"
      aria-labelledby="landing-sources-title"
      className="on-dark rounded-2xl bg-forest-deep px-5 py-6 text-white sm:px-8 sm:py-8"
    >
      <h2
        id="landing-sources-title"
        className="m-0 text-[1.7rem] font-normal text-white leading-tight tracking-[-0.025em] [font-family:Georgia,serif] sm:text-[1.9rem]"
      >
        Where the data come from
      </h2>
      <ul className="m-0 mt-4 grid list-none grid-cols-1 gap-3 p-0 sm:mt-5 sm:grid-cols-3 sm:gap-5 lg:grid-cols-5">
        {SOURCES.map((s) => (
          <li key={s.id} className="border-t border-white/30 pt-3">
            <h3 className="m-0 mb-1 text-base font-semibold leading-snug text-[#d8ebad]">
              <a
                href={`#/overview#source-${s.id}`}
                className="text-[#d8ebad] underline underline-offset-4 hover:text-white focus-visible:rounded-sm focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-[#f3f7ef]"
              >
                {s.name}
              </a>
            </h3>
            <p className="m-0 text-[0.95rem] leading-relaxed text-[#f3f7ef]">{s.whatVisitorsLearn}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}
