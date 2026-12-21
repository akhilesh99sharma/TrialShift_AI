// Benchmark statements generated from the exported metrics (Requirement 9.4 to 9.6, 9.8).
// Pure functions: every sentence is a function of the arrays passed in, and no number is typed in here.
export interface ModelMetric {
  key: string;
  role: "baseline" | "ml" | "ablation";
  mae: number;
}
export interface Claim {
  id: "full_vs_ridge" | "env_only_vs_ridge" | "holdout_2023";
  text: string;
}
const NAMES: Record<string, string> = {
  ridge: "ridge",
  genomic_ridge: "genomic ridge",
  hgb: "HGB",
  genomic_ridge_env_only: "environment-only genomic ridge",
};
const name = (key: string) => NAMES[key] ?? key;
/** One precision (3 decimals) for every model MAE and every difference. */
export const mae3 = (v: number): string => v.toFixed(3);
/** Signed difference against the baseline at the same precision. */
const diff3 = (v: number): string => {
  const s = mae3(v);
  if (Number(s) === 0) return "0.000";
  return v > 0 ? `+${s}` : s;
};
const joinNames = (parts: string[]) => (parts.length <= 2 ? parts.join(" and ") : `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}`);

function fullModels(rows: ModelMetric[]): ModelMetric[] {
  return rows.filter((r) => r.role === "ml" && Number.isFinite(r.mae));
}
function findBaseline(rows: ModelMetric[], baselineKey: string): ModelMetric | null {
  const b = rows.find((r) => r.key === baselineKey);
  return b && Number.isFinite(b.mae) ? b : null;
}
function against(models: ModelMetric[], base: ModelMetric): string {
  const vals = models.map((m) => `${name(m.key)} ${mae3(m.mae)}`);
  const diffs = models.map((m) => diff3(m.mae - base.mae));
  return `${joinNames(vals)} against ${name(base.key)} ${mae3(base.mae)} (difference ${joinNames(diffs)} Mg/ha)`;
}
/** Verdict sentence start shared by the primary and 2023 statements. */
function verdict(models: ModelMetric[], base: ModelMetric, where: string): string {
  const beat = models.filter((m) => m.mae < base.mae);
  if (beat.length === 0) return `Neither full genotype-plus-environment model beat ${name(base.key)} on ${where}`;
  if (beat.length === models.length) return `Both full genotype-plus-environment models beat ${name(base.key)} on ${where}`;
  const lost = models.filter((m) => m.mae >= base.mae);
  return `Only ${joinNames(beat.map((m) => name(m.key)))} beat ${name(base.key)} on ${where}; ${joinNames(lost.map((m) => name(m.key)))} did not`;
}

export function benchmarkClaims(primary: ModelMetric[], holdout: ModelMetric[] | null, baselineKey = "ridge"): Claim[] {
  const claims: Claim[] = [];
  const base = findBaseline(primary, baselineKey);
  if (!base) return claims;
  const full = fullModels(primary);
  if (full.length === 2) {
    claims.push({ id: "full_vs_ridge", text: `${verdict(full, base, "primary plot MAE")}: ${against(full, base)}.` });
  }
  const env = primary.find((r) => r.role === "ablation" && r.key === "genomic_ridge_env_only" && Number.isFinite(r.mae));
  if (env) {
    const d = env.mae - base.mae;
    const rel = mae3(d) === "0.000" ? "equal to" : d < 0 ? `${mae3(Math.abs(d))} Mg/ha lower than` : `${mae3(d)} Mg/ha higher than`;
    claims.push({
      id: "env_only_vs_ridge",
      text: `The ${name(env.key)} model (${mae3(env.mae)}) is ${rel} ${name(base.key)} (${mae3(base.mae)}) on primary plot MAE. This is not claimed as an improvement, and no paired uncertainty has been computed yet.`,
    });
  }
  const hBase = holdout ? findBaseline(holdout, baselineKey) : null;
  const hFull = holdout ? fullModels(holdout) : [];
  if (hBase && hFull.length === 2) {
    claims.push({ id: "holdout_2023", text: `${verdict(hFull, hBase, "the 2023 holdout")}: ${against(hFull, hBase)}.` });
  }
  return claims;
}
