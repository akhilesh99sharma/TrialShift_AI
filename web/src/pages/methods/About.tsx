// About section of the Methods view (task 11.3, Req 17, 19). Text moved unchanged from overview/FaqAbout.tsx.
// Anchor: #about.
import { DOCS, DocLink } from "./documents";
const ABOUT: { k: string; v: string }[] = [
  { k: "Project", v: "TrialShift AI, a U.S. maize case study on whether today's crop trials prepare us for tomorrow's climate." },
  { k: "Project owner", v: "Akhilesh Sharma, Cornell University." },
  { k: "Context", v: "Academic research project, Semlitz Family Sustainability Fellowship. Target completion: May 2027." },
  {
    k: "Research status",
    v: "Private, local and in development. The project makes no manuscript claim, and the Cornell IP and data review is pending.",
  },
];


/** Usage: `<About />`. Section with anchor id `about`. */
export function About() {
  return (
    <section id="about" aria-labelledby="about-title" className="min-w-0 scroll-mt-20">
      <h2 id="about-title" className="m-0 text-lg font-bold text-forest">About this project</h2>
      <dl className="m-0 mt-3 grid gap-x-6 gap-y-3 sm:grid-cols-[9rem_1fr]">
        {ABOUT.map((a) => (
          <div key={a.k} className="contents">
            <dt className="m-0 text-xs font-bold uppercase tracking-[0.08em] text-ink-500">{a.k}</dt>
            <dd className="m-0 leading-relaxed text-ink-900">{a.v}</dd>
          </div>
        ))}
      </dl>
      <p className="mb-0 mt-4 text-sm leading-relaxed text-ink-500">
        The long-form methods, glossary, evidence register and limitations are in <DocLink doc={DOCS.showcaseMethods} /> and{" "}
        <DocLink doc={DOCS.limitations} />.
      </p>
    </section>
  );
}
