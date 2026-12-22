export type LandingSummary = {
  nCounties: number;
  projectedPeriod: string;
  baselineYears: [number, number];
  /** G2F trial locations and location-years with usable weather (summary_metrics.trial). */
  usableLocations: number;
  usableLocationYears: number;
  /** Production-weighted share of study-area maize production in counties above the historical cutoff (weights fixed). */
  shareAboveWeighted: { observed: number; ssp245: number; ssp585: number };
};
export type LandingSummaryResult =
  | { ok: true; value: LandingSummary }
  | { ok: false; errors: string[] };
const PERIOD = /^(\d{4})-(\d{4})$/;
function isRecord(x: unknown): x is Record<string, unknown> {
  return typeof x === "object" && x !== null && !Array.isArray(x);
}
const posInt = (x: unknown): x is number => typeof x === "number" && Number.isInteger(x) && x > 0;
const share = (x: unknown): x is number => typeof x === "number" && Number.isFinite(x) && x >= 0 && x <= 1;
/** Pure check of the landing summary. Accepts exactly the valid shapes (Property 27). */
export function validateLandingSummary(input: unknown): LandingSummaryResult {
  const errors: string[] = [];
  if (!isRecord(input)) return { ok: false, errors: ["summary is not an object"] };
  const { nCounties, projectedPeriod, baselineYears, usableLocations, usableLocationYears, shareAboveWeighted } = input;
  if (!posInt(nCounties)) errors.push("nCounties must be a positive integer");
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
  if (!posInt(usableLocations)) errors.push("usableLocations must be a positive integer");
  if (!posInt(usableLocationYears)) errors.push("usableLocationYears must be a positive integer");
  else if (posInt(usableLocations) && usableLocationYears < usableLocations) {
    errors.push("usableLocationYears must be at least usableLocations");
  }
  const sharesOk =
    isRecord(shareAboveWeighted) && share(shareAboveWeighted.observed) && share(shareAboveWeighted.ssp245) && share(shareAboveWeighted.ssp585);
  if (!sharesOk) errors.push("shareAboveWeighted must hold observed, ssp245 and ssp585 shares between 0 and 1");
  if (errors.length > 0) return { ok: false, errors };
  const s = shareAboveWeighted as { observed: number; ssp245: number; ssp585: number };
  return {
    ok: true,
    value: {
      nCounties: nCounties as number,
      projectedPeriod: projectedPeriod as string,
      baselineYears: [(baselineYears as number[])[0], (baselineYears as number[])[1]],
      usableLocations: usableLocations as number,
      usableLocationYears: usableLocationYears as number,
      shareAboveWeighted: { observed: s.observed, ssp245: s.ssp245, ssp585: s.ssp585 },
    },
  };
}
