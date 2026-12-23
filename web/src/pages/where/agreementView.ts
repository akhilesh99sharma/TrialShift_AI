// Presentation of the exploratory model-agreement view: colour, pattern and wording per class.
// Classes and counts come from src/data/agreement.ts; nothing here computes a result.
import type { MapCategory } from "../../ui/MapPanel";
import { AGREEMENT_CLASSES, AGREEMENT_LABEL, type AgreementClass } from "../../data/agreement";

/** Property written onto each county feature for the view. */
export const AGREEMENT_KEY = "agreement_class";

/**
 * Fills against the white of non-analysis counties (3:1 or more for the two solid classes). The hatched and dotted classes are
 * told apart by their dark ink pattern (10:1 against the base colour), so no class depends on colour alone.
 */
const STYLE: Record<AgreementClass, Pick<MapCategory, "color" | "pattern" | "patternName" | "definition">> = {
  both_above: {
    color: "#0f3d2e",
    pattern: "solid",
    patternName: "solid dark green",
    definition: "Both climate models put the county above the coverage threshold.",
  },
  both_below: {
    color: "#3a8ab8",
    pattern: "solid",
    patternName: "solid blue",
    definition: "Both climate models put the county at or below the coverage threshold.",
  },
  disagree: {
    color: "#efc929",
    pattern: "hatch",
    patternName: "diagonal hatch on gold",
    definition: "One climate model puts the county above the threshold and the other at or below it.",
  },
  no_data: {
    color: "#d9c9a8",
    pattern: "dots",
    patternName: "dots on tan",
    definition: "The county has no per-model rows for this pathway.",
  },
};

export function agreementCategories(counts: Record<AgreementClass, number>): MapCategory[] {
  return AGREEMENT_CLASSES.map((id) => ({ id, label: AGREEMENT_LABEL[id], count: counts[id], ...STYLE[id] }));
}
