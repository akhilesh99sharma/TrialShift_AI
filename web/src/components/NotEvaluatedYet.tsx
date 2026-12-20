/** Rendered when a slice's manifest is missing or status is not "computed" (Req 17.4, 15.6). */
export function NotEvaluatedYet({ label, reason }: { label?: string; reason?: string }) {
  return (
    <div className="not-evaluated" role="status">
      <strong>Not evaluated yet</strong>
      {label ? <span>: {label}</span> : null}
      {reason ? <div>{reason}</div> : null}
    </div>
  );
}
