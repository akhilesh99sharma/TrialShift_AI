import { useId } from "react";

export interface Choice {
  value: string;
  label: string;
}

/** Native radio group: keyboard operable, and accepts only the listed (precomputed) values. */
export function ChoiceGroup({
  legend,
  name,
  value,
  choices,
  onChange,
  hint,
}: {
  legend: string;
  name: string;
  value: string;
  choices: Choice[];
  onChange: (v: string) => void;
  hint?: string;
}) {
  const id = useId();
  return (
    <fieldset className="control" aria-describedby={hint ? `${id}-hint` : undefined}>
      <legend>{legend}</legend>
      <div className="choice-row">
        {choices.map((c) => (
          <label key={c.value} className="choice">
            <input
              type="radio"
              name={`${name}-${id}`}
              value={c.value}
              checked={value === c.value}
              onChange={() => onChange(c.value)}
            />
            <span>{c.label}</span>
          </label>
        ))}
      </div>
      {hint ? (
        <p id={`${id}-hint`} className="hint">
          {hint}
        </p>
      ) : null}
    </fieldset>
  );
}

/** Native select limited to the listed values. */
export function SelectControl({
  label,
  value,
  choices,
  onChange,
}: {
  label: string;
  value: string;
  choices: Choice[];
  onChange: (v: string) => void;
}) {
  const id = useId();
  return (
    <div className="control">
      <label htmlFor={id}>{label}</label>
      <select id={id} value={value} onChange={(e) => onChange(e.target.value)}>
        {choices.map((c) => (
          <option key={c.value} value={c.value}>
            {c.label}
          </option>
        ))}
      </select>
    </div>
  );
}
