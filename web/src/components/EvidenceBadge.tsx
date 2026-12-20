import type { Manifest } from "../data/loadExport";
/** Shows the manifest's evidence_type next to a value (Req 15.5, 17.2). */
export function EvidenceBadge({ manifest }: { manifest: Pick<Manifest, "evidence_type"> }) {
  return (
    <span
      className="evidence-badge inline-flex items-center rounded border border-forest/30 bg-forest-100 px-2 py-0.5 text-[0.7rem] font-bold uppercase tracking-wider text-forest"
      title={`Evidence type: ${manifest.evidence_type}`}
    >
      {manifest.evidence_type}
    </span>
  );
}
