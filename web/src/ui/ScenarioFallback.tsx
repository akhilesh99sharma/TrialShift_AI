/**
 * Shown under a "Not evaluated yet" notice when the chosen scenario slice is unavailable. The scenario switch lives
 * inside the map, which is not drawn in that state, so this gives a way back to the scenarios that do have data.
 */
export function ScenarioFallback({
  options,
  onPick,
}: {
  options: { id: string; label: string }[];
  onPick: (id: string) => void;
}) {
  if (options.length === 0) return null;
  return (
    <div className="mt-3 flex flex-wrap items-center gap-2" role="group" aria-label="Other scenarios">
      <span className="text-sm font-semibold text-charcoal-muted">Show another scenario:</span>
      {options.map((o) => (
        <button
          key={o.id}
          type="button"
          onClick={() => onPick(o.id)}
          className="min-h-9 rounded-md border border-border bg-surface px-3.5 py-1.5 text-sm font-semibold text-forest hover:bg-mint-50"
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}
