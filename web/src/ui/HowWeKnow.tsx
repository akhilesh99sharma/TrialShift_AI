import type { ReactNode } from "react";
import type { EvidenceType } from "../data/loadExport";
import { EvidenceBadge } from "../components/EvidenceBadge";
import { Band, type BandTone } from "./Layout";
import { IconShield } from "./icons";
import { ProvenanceBadgeContext } from "./ProvenancePopover";

export interface EvidencePoint {
  /** One plain sentence. Any number in it must come from an export. */
  text: ReactNode;
  /** Evidence label of the export behind the point. `null` renders "Not evaluated". */
  evidence: EvidenceType | null;
  /** Usually a `<ProvenancePopover manifest={m} exportId="..." />`, which carries the (i) link to the manifest. */
  provenance?: ReactNode;
}

/**
 * Usage: `<HowWeKnow points={[{ text: "...", evidence: "PROJECTED", provenance: <ProvenancePopover .../> }]} />`
 * A compact evidence strip with 3 or 4 points, each with its evidence badge and an (i) link to provenance, and a
 * line that points to the long form in `docs/showcase_methods.md` (footer anchor "Data and methods").
 * Every page shows one (Req 25.5).
 */
export function HowWeKnow({
  points,
  title = "How we know",
  tone = "surface",
}: {
  points: EvidencePoint[];
  title?: string;
  tone?: BandTone;
}) {
  return (
    <Band tone={tone} label={title} innerClassName="py-4 sm:py-5">
      <div className="grid gap-4 lg:grid-cols-[13rem_1fr] lg:gap-8 xl:grid-cols-[17rem_1fr]">
        <div className="min-w-0">
          <p className="eyebrow mb-2">Evidence</p>
          <h2 className="m-0 flex items-center gap-2 text-2xl font-bold tracking-[-0.02em] text-forest">
            <IconShield className="size-6 text-forest-700" />
            {title}
          </h2>
          <p className="mb-0 mt-3 text-sm leading-relaxed text-ink-500">
            Each point is read from a precomputed export. Open the (i) for its run ID and limits. Full methods:{" "}
            <a href="#/overview#data-and-methods" className="font-semibold text-forest-700 underline underline-offset-2">
              Data and methods
            </a>{" "}
            (<code>docs/showcase_methods.md</code>).
          </p>
        </div>
        <ul className="m-0 grid list-none gap-2.5 p-0 md:grid-cols-2 xl:grid-cols-4">
          {points.map((p, i) => (
            <li key={i} className="flex min-w-0 flex-col gap-1.5 rounded-lg border border-border border-l-4 border-l-gold bg-surface p-3.5">
              <div className="min-w-0 text-sm leading-relaxed text-ink-900">{p.text}</div>
              <div className="mt-auto flex flex-wrap items-center gap-2">
                {p.evidence ? (
                  <EvidenceBadge manifest={{ evidence_type: p.evidence }} />
                ) : (
                  <span className="evidence-badge not-evaluated-badge">Not evaluated</span>
                )}
                <ProvenanceBadgeContext.Provider value={false}>{p.provenance}</ProvenanceBadgeContext.Provider>
              </div>
            </li>
          ))}
        </ul>
      </div>
    </Band>
  );
}
