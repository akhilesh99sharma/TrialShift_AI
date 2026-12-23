// Export metadata, source versions and the evidence register (task 11.4, Req 17, 19).
// Run IDs, generated dates and evidence labels come from the published manifests via showcase_index.json.
import { useEffect, useState } from "react";
import { useIndex, type IndexEntry } from "../../data/exports";
import type { EvidenceType, Manifest } from "../../data/loadExport";
import { EvidenceBadge } from "../../components/EvidenceBadge";
import { SOURCES } from "./sources";
import { Skeleton } from "../../ui/Skeleton";
const H2 = "m-0 text-lg font-bold text-forest outline-none";
const LABELS: { type: EvidenceType; meaning: string }[] = [
  { type: "OBSERVED", meaning: "Measured in the past: trial results, weather records and county statistics." },
  { type: "PROJECTED", meaning: "Climate or conditions under a stated future scenario. A scenario, not a forecast." },
  { type: "PREDICTED", meaning: "A model's estimate, tested on past seasons the model did not train on." },
  { type: "SIMULATED", meaning: "The result of a stated what-if calculation, such as a hypothetical budget." },
  { type: "ILLUSTRATIVE", meaning: "Demonstration data only. It is never shown as a research result." },
];
const ORDER = LABELS.map((l) => l.type as string);
interface RunRow {
  runId: string;
  generated: string;
  labels: string[];
  exports: number;
}
/** One row per run ID, in order of first appearance. Exported for tests. */
export function groupRuns(entries: IndexEntry[]): RunRow[] {
  const byRun = new Map<string, RunRow>();
  for (const e of entries) {
    const row = byRun.get(e.run_id) ?? { runId: e.run_id, generated: e.generated_at, labels: [], exports: 0 };
    row.exports += 1;
    if (!row.labels.includes(e.evidence_type)) row.labels.push(e.evidence_type);
    if (e.generated_at > row.generated) row.generated = e.generated_at;
    byRun.set(e.run_id, row);
  }
  return [...byRun.values()].map((r) => ({ ...r, labels: r.labels.sort((a, b) => ORDER.indexOf(a) - ORDER.indexOf(b)) }));
}
const day = (iso: string) => (iso || "").slice(0, 10) || "not recorded";
/** Reads one manifest per distinct data_version, from the manifests of the first export of each run. */
function useSourceVersions(entries: IndexEntry[]): { source: string; version: string }[] | null {
  const [rows, setRows] = useState<{ source: string; version: string }[] | null>(null);
  const key = entries.map((e) => e.manifest).join("|");
  useEffect(() => {
    let live = true;
    if (entries.length === 0) {
      setRows(null);
      return;
    }
    const firstPerRun = [...new Map(entries.map((e) => [e.run_id, e])).values()];
    Promise.all(
      firstPerRun.map((e) =>
        fetch(`${import.meta.env.BASE_URL}data/${e.manifest}`)
          .then((r) => (r.ok ? (r.json() as Promise<Manifest>) : null))
          .catch(() => null),
      ),
    ).then((ms) => {
      if (!live) return;
      const seen = new Map<string, { source: string; version: string }>();
      for (const m of ms) {
        if (!m || !m.data_version) continue;
        seen.set(`${m.source}|${m.data_version}`, { source: m.source ?? "not recorded", version: m.data_version });
      }
      setRows([...seen.values()]);
    });
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return rows;
}
/** Usage: `<ExportMetadata />`. Sections `export-metadata`, `source-versions` and `evidence-register`. */
export function ExportMetadata() {
  const idx = useIndex();
  const runs = idx.status === "ready" ? groupRuns(idx.entries) : [];
  const versions = useSourceVersions(idx.status === "ready" ? idx.entries : []);
  const unavailable = <p className="m-0 mt-2 text-ink-700">Not evaluated yet: the export index could not be read.</p>;
  return (
    <>
      <section id="export-metadata" aria-labelledby="export-metadata-title" className="min-w-0 scroll-mt-20">
        <h3 id="export-metadata-title" className={H2}>Export metadata</h3>
        <p className="m-0 mt-2 max-w-[70ch] leading-relaxed text-ink-700">
          Every figure comes from a precomputed export with a manifest. These are the runs behind the exports on this site.
        </p>
        {idx.status === "loading" && <Skeleton label="the export index" height="4rem" lines={2} className="mt-2" />}
        {idx.status === "failed" && unavailable}
        {idx.status === "ready" && (
          <div className="relative mt-2 overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <caption className="sr-only">Runs behind the published exports</caption>
              <thead>
                <tr className="border-b border-border text-ink-700">
                  <th scope="col" className="py-1 pr-4">Run ID</th>
                  <th scope="col" className="py-1 pr-4">Generated</th>
                  <th scope="col" className="py-1 pr-4">Evidence labels</th>
                  <th scope="col" className="py-1">Exports</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => (
                  <tr key={r.runId} className="border-b border-border align-top">
                    <td className="py-1 pr-4"><code className="break-all text-[0.8rem]">{r.runId}</code></td>
                    <td className="py-1 pr-4">{day(r.generated)}</td>
                    <td className="py-1 pr-4">
                      <span className="flex flex-wrap gap-1">
                        {r.labels.map((l) => (
                          <EvidenceBadge key={l} manifest={{ evidence_type: l as EvidenceType }} />
                        ))}
                      </span>
                    </td>
                    <td className="py-1">{r.exports}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <section id="source-versions" aria-labelledby="source-versions-title" className="min-w-0 scroll-mt-20">
        <h3 id="source-versions-title" className={H2}>Source versions</h3>
        <p className="m-0 mt-2 max-w-[70ch] leading-relaxed text-ink-700">
          Data versions recorded in the export manifests: {SOURCES.map((s) => s.name).join(", ")}.
        </p>
        {versions === null ? (
          idx.status === "loading" ? (
            <Skeleton label="the manifests" height="3rem" lines={1} className="mt-2" />
          ) : (
            <p className="m-0 mt-2 text-ink-700">Not evaluated yet.</p>
          )
        ) : versions.length === 0 ? (
          <p className="m-0 mt-2 text-ink-700">The manifests record no data version.</p>
        ) : (
          <ul className="m-0 mt-2 grid list-none grid-cols-1 gap-1 p-0 text-sm text-ink-900">
            {versions.map((v) => (
              <li key={`${v.source}|${v.version}`} className="min-w-0 [overflow-wrap:anywhere]">
                {v.source}: <code className="break-all text-[0.8rem]">{v.version}</code>
              </li>
            ))}
          </ul>
        )}
      </section>
      <section id="evidence-register" aria-labelledby="evidence-register-title" className="min-w-0 scroll-mt-20">
        <h3 id="evidence-register-title" className={H2}>Evidence register</h3>
        <p className="m-0 mt-2 max-w-[70ch] leading-relaxed text-ink-700">
          Each &quot;How we know&quot; point on a page carries one of these labels. The (i) beside a point opens its
          manifest, with the run ID and limits.
        </p>
        <dl className="m-0 mt-3 grid max-w-[70ch] gap-2">
          {LABELS.map((l) => (
            <div key={l.type} className="flex min-w-0 flex-wrap items-baseline gap-2">
              <dt><EvidenceBadge manifest={{ evidence_type: l.type }} /></dt>
              <dd className="m-0 leading-relaxed text-ink-700">{l.meaning}</dd>
            </div>
          ))}
        </dl>
        {idx.status === "ready" && (
          <p className="m-0 mt-3 text-sm text-ink-700">
            Exports per label:{" "}
            {LABELS.map((l) => `${l.type.toLowerCase()} ${idx.entries.filter((e) => e.evidence_type === l.type).length}`).join(", ")}.
          </p>
        )}
      </section>
    </>
  );
}
