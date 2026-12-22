import type { ReactNode } from "react";
import { GLOSSARY, type GlossaryKey } from "./glossary";
import { Popover } from "./Popover";

/**
 * Usage: `<InfoTip term="gap_score" />` puts an (i) button beside a technical term or metric.
 * The definition comes from `glossary.ts`; an unknown key is a TypeScript error.
 * Opens on hover, focus or click. Closes on Escape, outside click or blur.
 */
export function InfoTip({ term }: { term: GlossaryKey }) {
  const entry = GLOSSARY[term];
  return (
    <Popover label={`About ${entry.term}`}>
      <span className="block font-semibold text-forest">{entry.term}</span>
      <span className="mt-1 block text-charcoal-muted">{entry.definition}</span>
    </Popover>
  );
}

/**
 * Usage: `<Term k="coverage_distance" />` renders the glossary term followed by its (i) button.
 * Pass children to show different wording than the glossary term, for example `<Term k="mae">MAE</Term>`.
 */
export function Term({ k, children }: { k: GlossaryKey; children?: ReactNode }) {
  return (
    // Inline (not inline-flex) so a long term can wrap at 200% text size; the button keeps its own alignment.
    <span>
      <span>{children ?? GLOSSARY[k].term}</span>{"\u2009"}
      <InfoTip term={k} />
    </span>
  );
}
