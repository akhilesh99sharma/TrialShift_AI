// FAQ section of the Methods view (task 11.3, Req 17, 19). Text moved unchanged from overview/FaqAbout.tsx; no figure is typed here.
// Anchor: #faq.
const FAQ: { q: string; a: string }[] = [
  {
    q: "What is TrialShift AI?",
    a: "A research project and U.S. maize case study by Akhilesh Sharma at Cornell University. It asks whether today's crop trials prepare us for tomorrow's climate: where trials are missing, how well yield can be predicted, and which trials would be worth running next. It is not a commercial service.",
  },
  {
    q: "What is a climate gap?",
    a: "A county has a climate gap when its growing-season climate is far from the closest climate that field trials have sampled. Beyond the coverage threshold, a county counts as under-represented. The gap score also weights the distance by how much maize the county grows.",
  },
  {
    q: 'What does "not in analysis" mean?',
    a: 'Counties outside the top 95 percent of maize production are not part of the analysis. The map draws them without a value, labelled "Not in analysis (outside top 95% of production)", and nothing is invented for them.',
  },
  {
    q: "Are these predictions or forecasts?",
    a: "Neither. Climate projections are scenarios, not forecasts or observations. Yield models are scored on trials they have not seen, and models that use realized growing-season weather are retrospective, so they cannot be used before planting.",
  },
  {
    q: "What are hypothetical costs?",
    a: "Budgets and per-trial costs are stated assumptions in relative units, used only to compare selection strategies. They are not quotes or prices, and the site makes no claim about financial return.",
  },
  {
    q: "Where does the data come from?",
    a: "Public sources: Genomes to Fields trial results (aggregates only), Daymet weather, LOCA2 climate projections, USDA NASS maize production and Census county boundaries. Each source, release and licence status is listed in the Data catalog and Showcase methods documents (see Data and methods).",
  },
  {
    q: "Can I use this for real planting or investment decisions?",
    a: "No. It is a research demonstrator and gives no advice for real planting or investment decisions. A county in the planner is a climate suggestion only, not a recommended trial site.",
  },
  {
    q: "How is it validated?",
    a: "Whole location-years are held out together and checked for leakage, the hidden 2024 labels are never used, and every model is compared with a simple baseline. Every figure carries an evidence label and comes from a precomputed export with a manifest. The limitations are stated on each page.",
  },
];


/** Usage: `<Faq />`. Section with anchor id `faq`. */
export function Faq() {
  return (
    <section id="faq" aria-labelledby="faq-title" className="min-w-0 scroll-mt-20">
      <h3 id="faq-title" className="m-0 text-lg font-bold text-forest">Frequently asked questions</h3>
      <dl className="m-0 mt-3 grid gap-3">
        {FAQ.map((f) => (
          <div key={f.q} className="min-w-0">
            <dt className="m-0 font-bold text-forest">{f.q}</dt>
            <dd className="m-0 mt-1 leading-relaxed text-ink-700">{f.a}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
