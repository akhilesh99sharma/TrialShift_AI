// "How to cite this project" (task 11.4, Req 19). No DOI exists, so none is given.
/** Usage: `<HowToCite />`. Section id `how-to-cite`. */
export function HowToCite() {
  return (
    <section id="how-to-cite" aria-labelledby="how-to-cite-title" className="min-w-0 scroll-mt-20">
      <h3 id="how-to-cite-title" className="m-0 text-lg font-bold text-forest outline-none">How to cite this project</h3>
      <p className="m-0 mt-2 max-w-[70ch] leading-relaxed text-ink-900">
        Sharma, A. (2026). <em>TrialShift AI</em>. Cornell University, Semlitz Family Sustainability Fellowship.{" "}
        <a
          href="https://akhilesh99sharma.github.io/TrialShift_AI/"
          target="_blank"
          rel="noopener noreferrer"
          className="break-all font-semibold text-forest-700 underline underline-offset-2"
        >
          https://akhilesh99sharma.github.io/TrialShift_AI/ <span className="sr-only">(opens in a new tab)</span>
        </a>
      </p>
      <p className="m-0 mt-1 max-w-[70ch] text-sm leading-relaxed text-ink-700">This project has no DOI.</p>
    </section>
  );
}
