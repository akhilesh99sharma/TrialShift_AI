// "Where the data come from": five sources, each name linking to its Methods entry (Requirement 15). One line per source.
import { SOURCES } from "../methods/sources";

export function LandingSources() {
  return (
    <section id="sources" data-tour="landing-sources" aria-labelledby="landing-sources-title" className="band bg-white">
      <div className="shell py-7 md:py-14">
        <h2
          id="landing-sources-title"
          className="m-0 text-[clamp(1.6rem,1.2rem+1.2vw,2.1rem)] font-normal leading-tight tracking-[-0.02em] text-charcoal [font-family:'Iowan_Old_Style','Palatino_Linotype',Palatino,Georgia,serif]"
        >
          Where the data come from
        </h2>
        <ul className="m-0 mt-4 list-none border-t border-border p-0">
          {SOURCES.map((s) => (
            <li key={s.id} className="grid gap-x-8 gap-y-0.5 border-b border-border py-2 sm:py-3 sm:grid-cols-[13rem_minmax(0,1fr)] sm:items-baseline">
              <h3 className="m-0 text-base font-semibold leading-snug">
                <a
                  href={`#/overview#source-${s.id}`}
                  className="text-forest-700 underline underline-offset-4 hover:text-forest focus-visible:rounded-sm focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-forest"
                >
                  {s.name}
                </a>
              </h3>
              <p className="m-0 text-[0.95rem] leading-relaxed text-ink-700">{s.whatVisitorsLearn}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
