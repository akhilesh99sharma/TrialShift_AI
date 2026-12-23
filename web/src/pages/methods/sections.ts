// Section map of the Methods page (spec codex-design-completion, task 5.1, Req 5.1). Order is the confirmed order.
// Each section renders as one <section id aria-labelledby> with one <h2>. `blocks` names the existing content blocks
// it holds, in reading order; MethodsView maps each block id to its component. No block appears twice.

/** Existing content blocks of the Methods page. Ids match the anchor of each block where it has one. */
export type BlockId =
  | "m-compare"
  | "m-gap"
  | "m-weights"
  | "m-limits"
  | "data-and-methods"
  | "sources"
  | "export-metadata"
  | "glossary"
  | "faq"
  | "how-to-cite"
  | "about"
  | "credits";

export interface MethodsSection {
  /** Anchor id of the section element. Where a block already owns an anchor (`faq`, `glossary`...), the section id differs so both anchors still exist. */
  readonly id: string;
  /** Text of the section's single H2. The H2 id is `${id}-title`. */
  readonly title: string;
  readonly blocks: readonly BlockId[];
}

export const METHODS_SECTIONS: readonly MethodsSection[] = [
  { id: "data-and-sources", title: "Data and sources", blocks: ["data-and-methods", "sources"] },
  { id: "methods-and-definitions", title: "Methods and definitions", blocks: ["m-compare", "m-gap", "m-weights"] },
  { id: "uncertainty-and-limitations", title: "Uncertainty and limitations", blocks: ["m-limits"] },
  { id: "export-metadata-section", title: "Export metadata", blocks: ["export-metadata"] },
  { id: "glossary-section", title: "Glossary", blocks: ["glossary"] },
  { id: "faq-section", title: "FAQ", blocks: ["faq"] },
  { id: "how-to-cite-section", title: "How to cite", blocks: ["how-to-cite"] },
  { id: "about-and-credits", title: "About and credits", blocks: ["about", "credits"] },
];

/** Old H2 anchors and the section that now holds each. Used by the retention test and by the delivery notes. */
export const BLOCK_SECTION: Readonly<Record<BlockId, string>> = Object.fromEntries(
  METHODS_SECTIONS.flatMap((s) => s.blocks.map((b) => [b, s.id])),
) as Record<BlockId, string>;
