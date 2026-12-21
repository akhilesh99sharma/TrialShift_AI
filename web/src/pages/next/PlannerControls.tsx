import { useId, type ReactNode } from "react";
import { InfoTip, type GlossaryKey } from "../../ui";

export interface ChoiceOption {
  value: string;
  label: string;
}

/**
 * Formal segmented radio group for the planner toolbar: a square-cornered track, the chosen option in forest with a
 * gold underline. Real radio inputs, so arrow keys move between choices.
 */
export function Choice({
  legend,
  term,
  options,
  value,
  onChange,
  hint,
}: {
  legend: ReactNode;
  term?: GlossaryKey;
  options: ChoiceOption[];
  value: string;
  onChange: (v: string) => void;
  hint?: ReactNode;
}) {
  const name = useId();
  return (
    <fieldset className="m-0 min-w-0 border-0 p-0">
      <legend className="mb-2 flex items-center gap-1 p-0 text-xs font-bold uppercase tracking-[0.08em] text-ink-500">
        {legend}
        {term ? <InfoTip term={term} /> : null}
      </legend>
      <div className="flex max-w-full flex-wrap overflow-hidden rounded-md border border-border bg-ivory">
        {options.map((o) => (
          <label key={o.value} className="min-w-0 flex-1 cursor-pointer">
            <input
              type="radio"
              name={name}
              value={o.value}
              checked={value === o.value}
              onChange={() => onChange(o.value)}
              className="peer sr-only"
            />
            <span className="block border-b-[3px] border-transparent px-4 py-2 text-center [overflow-wrap:anywhere] text-sm font-semibold text-ink-700 transition-colors peer-not-checked:hover:bg-forest-100 peer-checked:border-gold peer-checked:bg-forest peer-checked:text-white peer-focus-visible:outline-3 peer-focus-visible:-outline-offset-3 peer-focus-visible:outline-gold-600">
              {o.label}
            </span>
          </label>
        ))}
      </div>
      {hint ? <p className="mb-0 mt-1.5 text-xs text-ink-500">{hint}</p> : null}
    </fieldset>
  );
}
