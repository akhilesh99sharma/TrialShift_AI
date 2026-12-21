/** Shown when the caller gives no specific reason, so a card is never left unexplained. */
const DEFAULT_REASON = "This export is missing or not computed for the current selection, so nothing is shown rather than a guess.";
/** Rendered when a slice's manifest is missing or status is not "computed" (Req 17.4, 15.6). Pass a specific `reason` where one is known. */
export function NotEvaluatedYet({ label, reason }: { label?: string; reason?: string }) {
  return (
    <div className="not-evaluated" role="status">
      <strong>Not evaluated yet</strong>
      {label ? <span>: {label}</span> : null}
      <div>{reason ?? DEFAULT_REASON}</div>
    </div>
  );
}
