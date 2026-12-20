// FAQ and About of the Overview (M5g, task 26.4, Req 28.12).
// Every sentence restates text that already exists in README.md, docs/showcase_methods.md, docs/limitations.md or the
// glossary. No figure is typed here. Reachable from the footer as `#/overview#faq` and `#/overview#about`.
import { useEffect, useState, type ReactNode } from "react";
import { Band } from "../../ui";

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
    a: "Public sources: Genomes to Fields trial results (aggregates only), Daymet weather, LOCA2 climate projections, USDA NASS maize production and Census county boundaries. Each source, release and licence status is listed in docs/data_catalog.md and docs/showcase_methods.md.",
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

const ABOUT: { k: string; v: string }[] = [
  { k: "Project", v: "TrialShift AI, a U.S. maize case study on whether today's crop trials prepare us for tomorrow's climate." },
  { k: "Project owner", v: "Akhilesh Sharma, Cornell University." },
  { k: "Context", v: "Academic research project, Semlitz Family Sustainability Fellowship. Target completion: May 2027." },
  {
    k: "Research status",
    v: "Private, local and in development. The project makes no manuscript claim, and the Cornell IP and data review is pending.",
  },
];

type Which = "faq" | "about";

/** One closed-by-default disclosure. The heading sits inside the summary, so the section keeps a heading. */
function Disclosure({
  id,
  title,
  open,
  onToggle,
  children,
}: {
  id: Which;
  title: string;
  open: boolean;
  onToggle: (open: boolean) => void;
  children: ReactNode;
}) {
  return (
    <details
      id={id}
      open={open}
      onToggle={(e) => onToggle((e.currentTarget as HTMLDetailsElement).open)}
      className="faq-details min-w-0 scroll-mt-20 rounded-[10px] border border-border bg-surface shadow-card"
    >
      <summary className="flex min-h-11 cursor-pointer items-center justify-between gap-3 px-4 py-2">
        <h2 id={`${id}-title`} className="m-0 text-lg font-bold text-forest">
          {title}
        </h2>
        <span aria-hidden="true" className="faq-chevron text-forest">
          &#9662;
        </span>
      </summary>
      <div className="border-t border-border-soft px-4 pb-4 pt-3">{children}</div>
    </details>
  );
}

/**
 * Usage (Overview): `<FaqAbout />`. Two closed disclosures side by side: "Frequently asked questions" (`#faq`) and
 * "About this project" (`#about`). Closed, they add about 80 px, which keeps the Overview under its 4,000 px limit
 * (Req 27.6). A link such as `#/overview#faq` opens its section; `beforeprint` and the print stylesheet open both.
 */
export function FaqAbout() {
  const [open, setOpen] = useState<Record<Which, boolean>>({ faq: false, about: false });

  useEffect(() => {
    const openFromHash = () => {
      const m = /#(faq|about)$/.exec(window.location.hash);
      if (m) setOpen((o) => ({ ...o, [m[1] as Which]: true }));
    };
    openFromHash();
    window.addEventListener("hashchange", openFromHash);
    // A printed page shows the answers, so open both for printing and put them back afterwards.
    let before: Record<Which, boolean> | null = null;
    const onBefore = () =>
      setOpen((o) => {
        before = o;
        return { faq: true, about: true };
      });
    const onAfter = () => {
      if (before) setOpen(before);
      before = null;
    };
    window.addEventListener("beforeprint", onBefore);
    window.addEventListener("afterprint", onAfter);
    return () => {
      window.removeEventListener("hashchange", openFromHash);
      window.removeEventListener("beforeprint", onBefore);
      window.removeEventListener("afterprint", onAfter);
    };
  }, []);

  return (
    <Band tone="alt" label="FAQ and About" innerClassName="py-4">
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <Disclosure id="faq" title="Frequently asked questions" open={open.faq} onToggle={(v) => setOpen((o) => ({ ...o, faq: v }))}>
          <dl className="m-0 grid gap-3">
            {FAQ.map((f) => (
              <div key={f.q} className="min-w-0">
                <dt className="m-0 font-bold text-forest">{f.q}</dt>
                <dd className="m-0 mt-1 leading-relaxed text-ink-700">{f.a}</dd>
              </div>
            ))}
          </dl>
        </Disclosure>
        <Disclosure id="about" title="About this project" open={open.about} onToggle={(v) => setOpen((o) => ({ ...o, about: v }))}>
          <dl className="m-0 grid gap-x-6 gap-y-3 sm:grid-cols-[9rem_1fr]">
            {ABOUT.map((a) => (
              <div key={a.k} className="contents">
                <dt className="m-0 text-xs font-bold uppercase tracking-[0.08em] text-ink-500">{a.k}</dt>
                <dd className="m-0 leading-relaxed text-ink-900">{a.v}</dd>
              </div>
            ))}
          </dl>
          <p className="mb-0 mt-4 text-sm leading-relaxed text-ink-500">
            The long-form methods, glossary, evidence register and limitations are in <code>docs/showcase_methods.md</code> and{" "}
            <code>docs/limitations.md</code>.
          </p>
        </Disclosure>
      </div>
    </Band>
  );
}
