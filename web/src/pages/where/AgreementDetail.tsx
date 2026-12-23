// County profile section for the exploratory model-agreement view: the per-model values that set the class.
// Every number is read from coverage_projected.csv through buildAgreementDetail; this file only lays it out.
import { fmt } from "../../data/csv";
import { AGREEMENT_LABEL, CLIMATE_MODELS, type AgreementEntry } from "../../data/agreement";

export function AgreementDetail({ entry, pathwayLabel }: { entry: AgreementEntry | undefined; pathwayLabel: string }) {
  return (
    <section className="mt-3 border-t border-border-soft pt-3" aria-label="Climate model values (exploratory)" data-agreement-detail>
      <h4 className="m-0 text-xs font-bold uppercase tracking-[0.08em] text-forest">Climate model values (exploratory)</h4>
      {entry ? (
        <>
          <p className="m-0 mt-1 text-xs leading-snug text-ink-700">
            {pathwayLabel}. Class: <strong>{AGREEMENT_LABEL[entry.cls]}</strong>. A model is above the threshold when its coverage distance is greater than
            the coverage threshold of {fmt(entry.models[0]?.threshold)}.
          </p>
          <div className="mt-2 overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs text-ink-900">
              <caption className="sr-only">Coverage distance of each climate model for this county and the side of the threshold it falls on</caption>
              <thead>
                <tr className="border-b border-border">
                  <th scope="col" className="py-1 pr-2 font-semibold">Climate model</th>
                  <th scope="col" className="py-1 pr-2 text-right font-semibold">Coverage distance</th>
                  <th scope="col" className="py-1 font-semibold">Side of threshold</th>
                </tr>
              </thead>
              <tbody>
                {entry.models.map((m) => (
                  <tr key={m.model} className="border-b border-border-soft last:border-0">
                    <th scope="row" className="py-1 pr-2 font-semibold">{m.model}</th>
                    <td className="py-1 pr-2 text-right tabular-nums">{fmt(m.distance)}</td>
                    <td className="py-1">{m.above ? "Above threshold" : "At or below threshold"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : (
        <p className="m-0 mt-1 text-xs leading-snug text-ink-700">
          {pathwayLabel}. No per-model rows for this county ({CLIMATE_MODELS.join(" and ")}), so no agreement class can be given.
        </p>
      )}
    </section>
  );
}
