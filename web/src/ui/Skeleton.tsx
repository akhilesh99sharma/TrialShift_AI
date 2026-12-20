/**
 * Usage: `<Skeleton label="scenario slice" height="22rem" />`
 * Loading placeholder that keeps the height of the content it stands in for, so the page does not jump when the
 * data arrives. It is one polite `role="status"` region with `aria-busy`, and a visually hidden "Loading <label>"
 * message, so assistive technology hears the state once and tests that look for the status text still work.
 * The grey bars are `aria-hidden`. The shimmer runs only when the visitor has not asked for reduced motion.
 */
export function Skeleton({
  label,
  height = "6rem",
  lines = 3,
  className = "",
}: {
  /** What is loading, for example "candidate counties". Shown only to assistive technology. */
  label: string;
  /** CSS min-height of the placeholder, chosen to match the final content. */
  height?: string;
  /** Number of grey bars drawn inside. */
  lines?: number;
  className?: string;
}) {
  return (
    <div role="status" aria-busy="true" className={`skeleton ${className}`} style={{ minHeight: height }}>
      <span className="sr-only">Loading {label}</span>
      <div aria-hidden="true" className="skeleton-body">
        {Array.from({ length: lines }, (_, i) => (
          <span key={i} className="skeleton-bar" style={{ width: `${i === lines - 1 ? 55 : 100 - (i % 2) * 12}%` }} />
        ))}
      </div>
    </div>
  );
}
