// Data and methods block of the Methods view (task 9.5 moved it out of the footer; task 11.1 mounts it). Anchor: #data-and-methods.
import { DocumentList } from "./documents";

/** Usage: `<DataAndMethods />`. Section with anchor id `data-and-methods`: summary, document list, disclaimer, attribution. */
export function DataAndMethods() {
  return (
    <section id="data-and-methods" aria-labelledby="data-and-methods-title" className="min-w-0 scroll-mt-20">
      <h3 id="data-and-methods-title" className="m-0 text-lg font-bold text-forest">
        Data and methods
      </h3>
      <p className="m-0 mt-2 max-w-prose text-sm leading-relaxed text-ink-700">
        Public trial, weather, climate-projection, crop-statistics and county-boundary files go through six stages,
        from climate features to evidence-labelled exports. Every figure on this site is read from a precomputed export
        that carries a manifest, a run ID and one evidence label: observed, projected, predicted, simulated or
        illustrative. If an export is missing, the site says &quot;Not evaluated yet&quot;.
      </p>
      <h4 className="mb-1.5 mt-4 text-xs font-bold uppercase tracking-wide text-ink-700">Project documents</h4>
      <DocumentList />
      <h4 className="mb-1.5 mt-4 text-xs font-bold uppercase tracking-wide text-ink-700">Research disclaimer</h4>
      <p className="m-0 max-w-prose text-sm leading-relaxed text-ink-700">
        Research project, not a commercial service. Results are model-based research outputs with stated limitations,
        not recommendations for any farm. No account, server or live model is used: the site reads precomputed files
        only.
      </p>
      <p className="mb-0 mt-4 text-xs text-ink-700">
        Basemap: &copy; OpenStreetMap contributors &copy; CARTO. County boundaries: U.S. Census Bureau,
        cb_2021_us_county_20m.
      </p>
    </section>
  );
}