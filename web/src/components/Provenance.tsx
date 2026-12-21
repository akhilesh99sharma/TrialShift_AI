import type { ReactNode } from "react";
import type { Manifest } from "../data/loadExport";
import { EvidenceBadge } from "./EvidenceBadge";
import { NotEvaluatedYet } from "./NotEvaluatedYet";
import type { Slice } from "../data/useSlice";
import { StaleShapesNote } from "../ui/StaleShapesNote";
import { Skeleton } from "../ui/Skeleton";

/**
 * Provenance block for one visualization or table (Req 17.10, 17.11, 18.5):
 * Evidence_Label, last run date, source, run_id, units, constraints, attribution, limitations.
 */
export function Provenance({
  manifest,
  exportId,
  constraints,
}: {
  manifest: Manifest;
  exportId: string;
  constraints?: string[];
}) {
  const fixed: string[] = [];
  if (manifest.scenario) fixed.push(`Scenario: ${manifest.scenario}`);
  if (manifest.period) fixed.push(`Period: ${manifest.period}`);
  if (manifest.split) fixed.push(`Split: ${manifest.split}`);
  const all = [...fixed, ...(constraints ?? [])];
  return (
    <footer className="provenance">
      <p className="provenance-line">
        <EvidenceBadge manifest={manifest} /> <span className="muted">Export</span>{" "}
        <code className="break-all">{exportId}</code>
      </p>
      <dl className="provenance-grid">
        <dt>Last run (generated_at)</dt>
        <dd>{manifest.generated_at}</dd>
        <dt>Source</dt>
        <dd>{manifest.source ?? "not stated"}</dd>
        <dt>Run ID</dt>
        <dd>
          <code className="break-all">{manifest.run_id}</code>
        </dd>
        {manifest.units ? (
          <>
            <dt>Units</dt>
            <dd>{manifest.units}</dd>
          </>
        ) : null}
        {all.length > 0 ? (
          <>
            <dt>Constraints</dt>
            <dd>{all.join("; ")}</dd>
          </>
        ) : null}
        <dt>Attribution</dt>
        <dd>{manifest.data_version ?? manifest.source ?? "not stated"}</dd>
      </dl>
      {manifest.assumptions || manifest.limitations ? (
        <details>
          <summary>Assumptions and limitations from the manifest</summary>
          {manifest.assumptions ? <p>{manifest.assumptions}</p> : null}
          {manifest.limitations ? <p>{manifest.limitations}</p> : null}
          <StaleShapesNote as="p" texts={[manifest.assumptions, manifest.limitations]} />
        </details>
      ) : null}
    </footer>
  );
}

/** Renders a slice's three states; an unavailable slice never shows a value (Req 17.4, 18.8). */
export function SliceView<T>({
  slice,
  label,
  children,
}: {
  slice: Slice<T>;
  label: string;
  children: (data: T, manifest: Manifest) => ReactNode;
}) {
  if (slice.status === "loading") {
    return (
      <Skeleton label={label} height="7rem" />
    );
  }
  if (slice.status === "unavailable") {
    return (
      <NotEvaluatedYet
        label={label}
        reason={`The data for this slice is unavailable (${slice.reason}).`}
      />
    );
  }
  return <>{children(slice.data, slice.manifest)}</>;
}
