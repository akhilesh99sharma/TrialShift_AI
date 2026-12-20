import { useId } from "react";
import { InfoTip } from "../../ui";
/**
 * Slider that snaps to the precomputed site counts only. There is no free-entry field, so a count that was not
 * evaluated can never be requested. Each new site counts the same, so no cost is assumed.
 */
export function SiteCountControl({
  counts,
  value,
  onChange,
}: {
  counts: number[];
  value: number;
  onChange: (k: number) => void;
}) {
  const id = useId();
  const index = Math.max(0, counts.indexOf(value));
  const last = Math.max(1, counts.length - 1);
  return (
    <div className="min-w-0">
      <div className="mb-2 flex flex-wrap items-center gap-1 text-xs font-bold uppercase tracking-[0.08em] text-ink-500">
        <label htmlFor={id} className="inline-flex items-center gap-1">
          How many new trial sites?
          <InfoTip term="new_trial_site" />
        </label>
      </div>
      <div className="rounded-md border border-border bg-ivory px-5 pb-1 pt-3">
        <input
          id={id}
          type="range"
          min={0}
          max={counts.length - 1}
          step={1}
          value={index}
          onChange={(e) => onChange(counts[Number(e.target.value)])}
          aria-valuetext={`${value} new trial ${value === 1 ? "site" : "sites"}`}
          className="block h-6 w-full cursor-pointer accent-forest focus-visible:outline-3 focus-visible:outline-gold-600"
        />
        <div className="relative mx-2 mt-1 h-6" aria-hidden="true">
          {counts.map((c, i) => (
            <span
              key={c}
              className={`absolute -translate-x-1/2 text-xs tabular-nums ${c === value ? "font-bold text-forest" : "text-ink-500"}`}
              style={{ left: `${(i / last) * 100}%` }}
            >
              {c}
            </span>
          ))}
        </div>
      </div>
      <p className="mb-0 mt-1.5 text-xs text-ink-500">
        Every site counts the same. Only the precomputed counts can be chosen.
      </p>
    </div>
  );
}
