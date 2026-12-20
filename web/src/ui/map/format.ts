/** Labels for property names a county profile may show. A page can add its own through `propLabels`. */
export const KNOWN_LABELS: Record<string, string> = {
  fips: "FIPS",
  region_id: "FIPS",
  state: "State",
  state_abbr: "State",
  state_fips: "State FIPS",
  coverage_distance: "Coverage distance",
  above_threshold: "Above threshold",
  gap_weighted: "Gap score (production-weighted)",
  gap_unweighted: "Gap score (unweighted)",
  production_weight_normalized: "Production weight",
  threshold: "Coverage threshold",
  candidate_rank: "Candidate rank",
  n_models_above: "Models above threshold",
  n_models: "Models in ensemble",
  in_analysis: "In analysis",
};

export function prettyKey(key: string, labels?: Record<string, string>): string {
  const hit = labels?.[key] ?? KNOWN_LABELS[key];
  if (hit) return hit;
  const spaced = key.replace(/_/g, " ").trim();
  return spaced.charAt(0).toUpperCase() + spaced.slice(1);
}

export function formatProp(v: unknown): string {
  if (v === null || v === undefined || v === "") return "no value";
  if (typeof v === "boolean") return v ? "Yes" : "No";
  if (typeof v === "number") {
    if (!Number.isFinite(v)) return "no value";
    return Number.isInteger(v) ? v.toLocaleString("en-US") : v.toLocaleString("en-US", { maximumSignificantDigits: 4 });
  }
  return String(v);
}

/** Lower-case a county search string and drop a trailing "County", "Parish" or "Borough" word. */
export function normalizeQuery(q: string): string {
  return q
    .trim()
    .toLowerCase()
    .replace(/\s+(county|parish|borough|census area|municipality)\b.*$/, "");
}
