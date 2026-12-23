import { useId, useMemo, useState } from "react";
import { useSlice } from "../../data/useSlice";
import { SLUG } from "../../data/exports";
import { NotEvaluatedYet } from "../../components/NotEvaluatedYet";
import { Skeleton } from "../../ui/Skeleton";
import { downloadText } from "../where/countyReport";
import { Choice } from "./PlannerControls";
import { comparisonCsv } from "./comparisonCsv";
import {
  compareScenarios,
  countiesOf,
  scenarioKey,
  scenariosOf,
  validateAllocation,
  withinCounts,
  type Scenario,
} from "./pairing";
import { selectedContract } from "./data";

const DISTANCES = [50, 100, 150] as const;
type Km = (typeof DISTANCES)[number];

const SSP_CODE = /^ssp(\d)(\d)(\d)$/i;
const sspLabel = (p: string) => p.toUpperCase().replace(SSP_CODE, "SSP$1-$2.$3");
const scenarioLabel = (s: Scenario) => `${sspLabel(s.pathway)}, ${s.cost} cost, budget ${s.budget}`;

/** Same columns as the planner's own contract, plus the comparison's structure and range checks. */
function allocationContract(raw: unknown) {
  const t = selectedContract(raw);
  const v = validateAllocation(t.rows, "allocation/selected_counties.csv", t.columns);
  if (!v.ok) throw new Error(v.errors.slice(0, 3).join("; "));
  return t;
}

const focusRing = "focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-gold-600";

function ScenarioSelect({ label, value, scenarios, onChange }: { label: string; value: string; scenarios: Scenario[]; onChange: (k: string) => void }) {
  const id = useId();
  return (
    <div className="grid min-w-0 content-start gap-1">
      <label htmlFor={id} className="text-xs font-bold uppercase tracking-[0.08em] text-ink-500">
        {label}
      </label>
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className={`min-h-11 w-full min-w-0 rounded-md border border-border bg-ivory px-2 py-1 text-sm text-ink-900 sm:min-h-9 ${focusRing}`}
      >
        {scenarios.map((s) => (
          <option key={scenarioKey(s)} value={scenarioKey(s)}>
            {scenarioLabel(s)}
          </option>
        ))}
      </select>
    </div>
  );
}

/** Exploratory comparison of two planner scenarios: shared counties and nearest-county distances. */
export default function PairedComparison() {
  const sel = useSlice(SLUG.selected, allocationContract);
  const rows = sel.status === "ready" ? sel.data.rows : null;
  const scenarios = useMemo(() => (rows ? scenariosOf(rows) : []), [rows]);
  const [aKey, setAKey] = useState<string | null>(null);
  const [bKey, setBKey] = useState<string | null>(null);
  const [km, setKm] = useState<Km>(DISTANCES[1]);
  const [exportError, setExportError] = useState<string | null>(null);

  const byKey = useMemo(() => new Map(scenarios.map((s) => [scenarioKey(s), s])), [scenarios]);
  // Defaults: the first Scenario against the same cost and budget on the other pathway, when present.
  const first = scenarios[0];
  const defaultB = first
    ? (scenarios.find((s) => s.cost === first.cost && s.budget === first.budget && s.pathway !== first.pathway) ?? scenarios[1] ?? first)
    : undefined;
  const a = byKey.get(aKey ?? "") ?? first;
  const b = byKey.get(bKey ?? "") ?? defaultB;

  const result = useMemo(() => {
    if (!rows || !a || !b) return null;
    const ca = countiesOf(rows, a);
    const cb = countiesOf(rows, b);
    return { ca, cb, cmp: compareScenarios(ca, cb) };
  }, [rows, a, b]);

  if (sel.status === "loading") return <div className="p-4"><Skeleton label="allocation scenarios" height="8rem" /></div>;
  if (sel.status === "unavailable" || !rows || !a || !b || !result) {
    return (
      <div className="p-4">
        <NotEvaluatedYet label="exploratory scenario comparison" reason="The allocation data is unavailable." />
      </div>
    );
  }

  const { ca, cb, cmp } = result;
  const counts = withinCounts(cmp, km);
  const overlapCounties = ca.filter((c) => cmp.overlap.includes(c.id));
  const live = cmp.emptySide
    ? `Exploratory comparison: Scenario ${cmp.emptySide} has no counties.`
    : cmp.sameScenario
      ? `Exploratory comparison: the two scenarios are the same. ${cmp.overlap.length} counties in both.`
      : `Exploratory comparison: ${cmp.overlap.length} ${cmp.overlap.length === 1 ? "county is" : "counties are"} in both scenarios.`;

  const download = () => {
    setExportError(null);
    try {
      downloadText(`scenario-comparison-exploratory-${km}km.csv`, comparisonCsv(cmp, a, b, km, overlapCounties));
    } catch (e) {
      setExportError(`The CSV could not be created: ${e instanceof Error ? e.message : "unknown error"}.`);
    }
  };

  const nearby = [
    ...cmp.aOnly.map((x) => ({ ...x, side: "A" })),
    ...cmp.bOnly.map((x) => ({ ...x, side: "B" })),
  ];

  return (
    <section aria-labelledby="paired-title" className="grid min-w-0 gap-4 p-4" data-testid="paired-comparison">
      <div className="grid gap-1">
        <h3 id="paired-title" className="m-0 text-base font-bold text-forest">
          Compare two scenarios (exploratory)
        </h3>
        <p className="m-0 text-sm text-ink-700">
          Shows which counties two scenarios share and how far apart the others are. Climate suitability only, operational status not
          assessed. This is an exploratory comparison, not a recommendation.
        </p>
      </div>

      <div className="grid min-w-0 gap-4 md:grid-cols-2" role="group" aria-label="Exploratory comparison: choose two scenarios">
        <ScenarioSelect label="Scenario A (exploratory)" value={scenarioKey(a)} scenarios={scenarios} onChange={setAKey} />
        <ScenarioSelect label="Scenario B (exploratory)" value={scenarioKey(b)} scenarios={scenarios} onChange={setBKey} />
      </div>

      <Choice
        legend="Distance, exploratory"
        options={DISTANCES.map((d) => ({ value: String(d), label: `${d} km` }))}
        value={String(km)}
        onChange={(v) => setKm(Number(v) as Km)}
        hint="Counts counties whose nearest county in the other scenario is at most this far away, inclusive."
      />

      <p role="status" aria-live="polite" className="m-0 text-sm font-semibold text-ink-900">
        {live}
      </p>

      {cmp.emptySide ? (
        <p className="m-0 rounded-md border border-border bg-ivory px-3 py-2 text-sm text-ink-700">
          Scenario {cmp.emptySide} has no counties, so no distances are shown.
        </p>
      ) : (
        <>
          {cmp.sameScenario ? (
            <p className="m-0 rounded-md border border-border bg-ivory px-3 py-2 text-sm text-ink-700">
              Scenario A and Scenario B are the same, so every county is in both. Choose two different scenarios to see distances.
            </p>
          ) : null}
          <div className="max-w-full rounded-md border border-border">
            <table className="w-full table-fixed border-collapse text-sm">
              <caption className="sr-only">
                Exploratory comparison of Scenario A and Scenario B at {km} km. Climate suitability only, operational status not assessed.
              </caption>
              <thead className="bg-ivory text-left text-[0.7rem] uppercase tracking-wider text-ink-500">
                <tr>
                  <th scope="col" className="w-[34%] px-3 py-2">Measure</th>
                  <th scope="col" className="px-2 py-2 text-right">Scenario A</th>
                  <th scope="col" className="px-3 py-2 text-right">Scenario B</th>
                </tr>
              </thead>
              <tbody className="[&_td]:break-words [&_th]:break-words">
                {(
                  [
                    ["Description", scenarioLabel(a), scenarioLabel(b)],
                    ["Counties", ca.length, cb.length],
                    ["In both scenarios", cmp.overlap.length, cmp.overlap.length],
                    ["Only in this one", cmp.aOnly.length, cmp.bOnly.length],
                    [`Within ${km} km`, counts.a, counts.b],
                    [`Farther than ${km} km`, cmp.aOnly.length - counts.a, cmp.bOnly.length - counts.b],
                  ] as [string, string | number, string | number][]
                ).map(([name, x, y]) => (
                  <tr key={name} className="border-t border-border-soft">
                    <th scope="row" className="px-3 py-2 text-left font-semibold text-ink-900">{name}</th>
                    <td className="px-2 py-2 text-right tabular-nums">{x}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{y}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="grid min-w-0 gap-1">
            <h4 className="m-0 text-sm font-bold text-ink-900">Counties in both scenarios ({cmp.overlap.length})</h4>
            {overlapCounties.length === 0 ? (
              <p className="m-0 text-sm text-ink-700">No county is in both scenarios.</p>
            ) : (
              <ul
                aria-label="Counties in both scenarios (exploratory)"
                tabIndex={0}
                className={`m-0 grid max-h-40 list-none gap-0.5 overflow-y-auto rounded-md border border-border p-2 text-sm text-ink-900 ${focusRing}`}
              >
                {overlapCounties.map((c) => (
                  <li key={c.id}>
                    {c.name}, {c.state} <span className="text-ink-500">({c.id})</span>
                  </li>
                ))}
              </ul>
            )}
          </div>

          {nearby.length > 0 ? (
            <div className="grid min-w-0 gap-1">
              <h4 className="m-0 text-sm font-bold text-ink-900">Counties in one scenario only: nearest county in the other</h4>
              <div role="region" aria-label="Nearest-county distances (exploratory)" tabIndex={0} className={`max-h-72 max-w-full overflow-auto rounded-md border border-border ${focusRing}`}>
                <table className="w-full table-fixed border-collapse text-sm">
                  <caption className="sr-only">Nearest-county distance in km for each county found in only one scenario, rounded to 1 km</caption>
                  <thead className="sticky top-0 bg-ivory text-left text-[0.7rem] uppercase tracking-wider text-ink-500">
                    <tr>
                      <th scope="col" className="px-3 py-2">County</th>
                      <th scope="col" className="w-[22%] px-2 py-2 text-right">Nearest (km)</th>
                      <th scope="col" className="w-[30%] px-3 py-2">At {km} km</th>
                    </tr>
                  </thead>
                  <tbody className="[&_td]:break-words">
                    {nearby.map((x) => (
                      <tr key={`${x.side}-${x.c.id}`} className="border-t border-border-soft">
                        <td className="px-3 py-2">
                          {x.c.name}, {x.c.state} <span className="text-ink-500">({x.side} only)</span>
                        </td>
                        <td className="px-2 py-2 text-right tabular-nums">{x.km}</td>
                        <td className="px-3 py-2">{x.km !== null && x.km <= km ? "Within" : "Farther"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : null}
        </>
      )}

      <div className="grid justify-items-start gap-1">
        <button
          type="button"
          onClick={download}
          className={`inline-flex min-h-11 cursor-pointer items-center rounded-md border border-border bg-ivory px-3 py-1 text-sm font-semibold text-forest hover:bg-forest-100 sm:min-h-9 ${focusRing}`}
        >
          Export comparison (CSV, exploratory)
        </button>
        {exportError ? (
          <p role="alert" className="m-0 text-sm font-semibold text-ink-900">
            {exportError}
          </p>
        ) : null}
      </div>
    </section>
  );
}
