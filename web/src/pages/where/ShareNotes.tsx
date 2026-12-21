import { projectedMeans, scenarioShare } from "../map/shares";
import type { Summary } from "../../data/exports";

const pct = (v: number) => `${(v * 100).toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}%`;

/** Short notes under the KPI strip: headline shares, ensemble reading and white areas. Figures come from summary_metrics.json. */
export function ShareNotes({ summary }: { summary: Summary | null }) {
  const m = summary ? projectedMeans(summary) : null;
  return (
    <ul className="m-0 list-disc space-y-1 pl-5 text-sm text-ink-soft" data-testid="share-notes">
      {m ? (
        <li>
          Share of production above the cutoff: {pct(m.historical)} historical. Mean across climate models:{" "}
          {pct(m.ssp245)} for Intermediate emissions (SSP2-4.5) and {pct(m.ssp585)} for High emissions (SSP5-8.5).
        </li>
      ) : null}
      <li>
        In the ensemble map a county flagged by one of two models counts as 0.5. The ensemble averages the per-model
        flags. It does not flag the mean climate.
      </li>
      <li>White areas are counties outside the analysis (outside the top 95% of maize production). They carry no value.</li>
    </ul>
  );
}

/** One sentence under the map: the active scenario's production share with its denominator, the model range and both pathway means. */
export function ActiveShareLine({ summary, scenario, label }: { summary: Summary | null; scenario: string; label: string }) {
  const m = summary ? projectedMeans(summary) : null;
  if (!summary || !m) return null;
  const sc = scenario === "observed" ? null : scenarioShare(summary, scenario);
  const value = scenario === "observed" ? m.historical : sc?.mean;
  if (value === undefined) return null;
  const range = sc && sc.min !== sc.max ? `, models range ${pct(sc.min)} to ${pct(sc.max)}` : "";
  return (
    <p className="shell m-0 py-3 text-sm text-ink-soft" data-testid="active-share">
      {label}: {pct(value)} of study-area maize production (top 95% of counties) is in counties above the climate distance cutoff
      {range}; mean across models {pct(m.ssp245)} for SSP2-4.5 and {pct(m.ssp585)} for SSP5-8.5.
    </p>
  );
}
