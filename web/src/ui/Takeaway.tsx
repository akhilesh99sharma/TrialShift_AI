import { NotEvaluatedYet } from "../components/NotEvaluatedYet";
import { IconInfo } from "./icons";

/** Wording rules shared with Requirement 15: no "forecast", no ROI or money text. */
const BANNED = /forecast|\broi\b|return on investment|[$€£]|\bdollars?\b|\busd\b|\bprofit/i;

type Value = string | number | null | undefined;

/**
 * Usage: `<Takeaway template="{n} of {total} counties lie beyond the coverage threshold." values={{ n, total }} />`
 * One sentence per section, built from a template and values read from exports. Each `{name}` must have a
 * value; if any is null, undefined or not finite, or if the finished text breaks the wording rules, the
 * component renders "Not evaluated yet" instead of a sentence. Numbers are formatted for display only.
 */
export function takeawayText(template: string, values: Record<string, Value>): { text: string } | { error: "missing" | "wording" } {
  const names = [...template.matchAll(/\{(\w+)\}/g)].map((m) => m[1]);
  const missing = names.some((n) => {
    const v = values[n];
    return v === null || v === undefined || (typeof v === "number" && !Number.isFinite(v));
  });
  if (missing) return { error: "missing" };
  const text = template.replace(/\{(\w+)\}/g, (_, n: string) => {
    const v = values[n];
    return typeof v === "number" ? v.toLocaleString("en-US", { maximumFractionDigits: 3 }) : String(v);
  });
  if (BANNED.test(text)) return { error: "wording" };
  return { text };
}

/**
 * Usage: `<FindingText template="..." values={{...}} />`
 * The same checked sentence as `Takeaway`, as bare text, for use inside a `KeyFinding` callout.
 */
export function FindingText({ template, values }: { template: string; values: Record<string, Value> }) {
  const r = takeawayText(template, values);
  if ("error" in r) return <span className="text-base font-semibold text-charcoal-muted">Not evaluated yet: key finding</span>;
  return <>{r.text}</>;
}

export function Takeaway({ template, values }: { template: string; values: Record<string, Value> }) {
  const r = takeawayText(template, values);
  if ("error" in r) {
    return r.error === "missing" ? (
      <NotEvaluatedYet label="key takeaway" />
    ) : (
      <NotEvaluatedYet label="key takeaway" reason="The sentence did not pass the wording rules." />
    );
  }
  const text = r.text;
  return (
    <p className="m-0 flex items-start gap-3 rounded-xl border border-teal/25 bg-teal-50 px-4 py-3 text-sm leading-relaxed text-charcoal">
      <IconInfo className="mt-0.5 size-5 shrink-0 text-teal-text" />
      <span>
        <strong className="font-semibold text-forest">Key takeaway. </strong>
        {text}
      </span>
    </p>
  );
}
