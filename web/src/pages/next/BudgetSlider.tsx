import { useId } from "react";
import { InfoTip } from "../../ui";
import { HypotheticalBadge } from "../select/parts";

/**
 * Slider that snaps to the precomputed budget levels only. There is no free-entry field, so a value outside the
 * export can never be requested.
 */
export function BudgetSlider({
  levels,
  index,
  onChange,
}: {
  levels: number[];
  index: number;
  onChange: (i: number) => void;
}) {
  const id = useId();
  const last = Math.max(1, levels.length - 1);
  return (
    <div className="min-w-0">
      <div className="mb-2 flex flex-wrap items-center gap-1 text-xs font-bold uppercase tracking-[0.08em] text-ink-500">
        <label htmlFor={id} className="inline-flex items-center gap-1">
          Budget
          <InfoTip term="budget" />
        </label>
        <HypotheticalBadge>Hypothetical units</HypotheticalBadge>
      </div>
      <div className="rounded-md border border-border bg-ivory px-5 pb-1 pt-3">
        <input
          id={id}
          type="range"
          min={0}
          max={levels.length - 1}
          step={1}
          value={index}
          onChange={(e) => onChange(Number(e.target.value))}
          aria-valuetext={`Budget ${levels[index]} (hypothetical relative units)`}
          className="block h-6 w-full cursor-pointer accent-forest focus-visible:outline-3 focus-visible:outline-gold-600"
        />
        <div className="relative mx-2 mt-1 h-6" aria-hidden="true">
          {levels.map((l, i) => (
            <span
              key={l}
              className={`absolute -translate-x-1/2 text-xs tabular-nums ${i === index ? "font-bold text-forest" : "text-ink-500"}`}
              style={{ left: `${(i / last) * 100}%` }}
            >
              {l}
            </span>
          ))}
        </div>
      </div>
      <p className="mb-0 mt-1.5 text-xs text-ink-500">Only the precomputed budget levels can be chosen.</p>
    </div>
  );
}
