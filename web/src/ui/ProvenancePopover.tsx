import { createContext, useContext, type ReactNode } from "react";
import type { Manifest } from "../data/loadExport";
import { EvidenceBadge } from "../components/EvidenceBadge";
import { GLOSSARY } from "./glossary";
import { IconShield } from "./icons";
import { Popover } from "./Popover";
import { StaleShapesNote } from "./StaleShapesNote";

/**
 * A parent that already prints the evidence badge (KpiCard, HowWeKnow point, finding, chart header) wraps its
 * provenance control in <ProvenanceBadgeContext.Provider value={false}>, so the badge appears once.
 */
export const ProvenanceBadgeContext = createContext(true);

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <span className="mt-2 block first:mt-0">
      <span className="block text-xs font-bold uppercase tracking-wide text-forest-700">{label}</span>
      <span className="block break-words text-charcoal">{children}</span>
    </span>
  );
}

/**
 * Usage: `<ProvenancePopover manifest={m} exportId="climate_gap/summary" source="US Census Bureau cb_2021_us_county_20m" />`
 * Shows the Evidence_Label badge and an (i) button. The popover lists generated_at, source, run_id,
 * units, scenario, period, split, assumptions and limitations from the manifest, keeping large text
 * blocks off the page. The text stays in the DOM for assistive technology (see `Popover`).
 * `extra` adds one-line notes such as the county boundary source (Req 23.13).
 */
export function ProvenancePopover({
  manifest,
  exportId,
  extra,
}: {
  manifest: Manifest;
  exportId?: string;
  extra?: string[];
}) {
  const showBadge = useContext(ProvenanceBadgeContext);
  const label = GLOSSARY[manifest.evidence_type.toLowerCase() as "observed"]?.definition;
  return (
    <span className="inline-flex items-center gap-1">
      {showBadge ? <EvidenceBadge manifest={manifest} /> : null}
      <Popover
        wide
        label="Provenance and evidence for this result"
        trigger={<IconShield className="size-[1.15rem]" />}
      >
        <span className="block font-semibold text-forest">Where this result comes from</span>
        <span className="mt-2 block">
          <Row label="Evidence label">
            {manifest.evidence_type}
            {label ? <span className="block text-charcoal-muted">{label}</span> : null}
          </Row>
          <Row label="Generated at">{manifest.generated_at}</Row>
          <Row label="Source">{manifest.source ?? "not stated"}</Row>
          <Row label="Run ID">
            <code className="break-all">{manifest.run_id}</code>
          </Row>
          {exportId ? (
            <Row label="Export">
              <code className="break-all">{exportId}</code>
            </Row>
          ) : null}
          {manifest.units ? <Row label="Units">{manifest.units}</Row> : null}
          {manifest.scenario ? <Row label="Scenario">{manifest.scenario}</Row> : null}
          {manifest.period ? <Row label="Period">{manifest.period}</Row> : null}
          {manifest.split ? <Row label="Split">{manifest.split}</Row> : null}
          {manifest.assumptions ? <Row label="Assumptions">{manifest.assumptions}</Row> : null}
          {manifest.limitations ? (
            <Row label="Limitations">
              {manifest.limitations}
              <StaleShapesNote texts={[manifest.limitations]} />
            </Row>
          ) : null}
          {!manifest.limitations && manifest.assumptions ? <StaleShapesNote texts={[manifest.assumptions]} /> : null}
          {extra?.map((line) => (
            <Row key={line} label="Note">
              {line}
            </Row>
          ))}
        </span>
      </Popover>
    </span>
  );
}


