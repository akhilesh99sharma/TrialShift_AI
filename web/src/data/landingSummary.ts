export type LandingSummary = {
  nCounties: number;
  projectedPeriod: string;
  baselineYears: [number, number];
};
export type LandingSummaryResult =
  | { ok: true; value: LandingSummary }
  | { ok: false; errors: string[] };
const PERIOD = /^(\d{4})-(\d{4})$/;
function isRecord(x: unknown): x is Record<string, unknown> {
  return typeof x === "object" && x !== null && !Array.isArray(x);
}
/** Pure check of the landing summary. Accepts exactly the valid shapes (Property 27). */
export function validateLandingSummary(input: unknown): LandingSummaryResult {
  const errors: string[] = [];
  if (!isRecord(input)) return { ok: false, errors: ["summary is not an object"] };
  const { nCounties, projectedPeriod, baselineYears } = input;
  if (typeof nCounties !== "number" || !Number.isInteger(nCounties) || nCounties <= 0) {
    errors.push("nCounties must be a positive integer");
  }
  const m = typeof projectedPeriod === "string" ? PERIOD.exec(projectedPeriod) : null;
  if (!m || !(Number(m[1]) < Number(m[2]))) {
    errors.push("projectedPeriod must be YYYY-YYYY with start before end");
  }
  const yearsOk =
    Array.isArray(baselineYears) &&
    baselineYears.length === 2 &&
    baselineYears.every((y) => typeof y === "number" && Number.isInteger(y)) &&
    (baselineYears[0] as number) < (baselineYears[1] as number);
  if (!yearsOk) errors.push("baselineYears must be two integers with start before end");
  if (errors.length > 0) return { ok: false, errors };
  return {
    ok: true,
    value: {
      nCounties: nCounties as number,
      projectedPeriod: projectedPeriod as string,
      baselineYears: [(baselineYears as number[])[0], (baselineYears as number[])[1]],
    },
  };
}