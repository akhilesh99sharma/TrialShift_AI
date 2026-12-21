import { randomRange, type PlanResult } from "./plan";

const LABEL = "% reduction in production-weighted climate distance";

interface Row {
  name: string;
  value: number | null;
  lo?: number;
  hi?: number;
  text: string;
  strong?: boolean;
}

function pct(f: number): string {
  return `${(f * 100).toFixed(1)}%`;
}

function rows(plan: PlanResult): Row[] {
  const r = plan.random;
  const { lo, hi } = randomRange(plan);
  const opt = (name: string, l: PlanResult["stratified"]): Row =>
    l.status === "found" ? { name, value: l.value, text: pct(l.value) } : { name, value: null, text: "Not evaluated yet" };
  return [
    { name: "Greedy plan", value: plan.greedy.fraction, text: pct(plan.greedy.fraction), strong: true },
    {
      name: "Random mean",
      value: r.meanFraction,
      lo,
      hi,
      text: `${pct(r.meanFraction)} (5th to 95th percentile ${pct(lo)} to ${pct(hi)})`,
    },
    opt("Equal spread (stratified)", plan.stratified),
    opt("Coverage only", plan.coverageOnly),
  ];
}

const clamp = (f: number) => Math.max(0, Math.min(100, f * 100));

/** One 0 to 100% scale for the greedy plan and its comparison strategies, all read from the single PlanResult. */
export function SameScaleComparison({ plan, planKey }: { plan: PlanResult; planKey: string | undefined }) {
  const data = rows(plan);
  const summary = data.map((d) => `${d.name}: ${d.text}`).join("; ");
  return (
    <section
      data-plan-view="cards"
      data-plan-key={planKey}
      aria-label={`${LABEL}. ${summary}`}
      className="shell py-3"
    >
      <h2 className="m-0 text-base font-semibold text-ink-900">Plan against comparison strategies</h2>
      <p className="m-0 mb-2 text-sm text-ink-700">{LABEL}, on one 0 to 100% scale.</p>
      <ul className="m-0 grid list-none gap-2 p-0">
        {data.map((d) => (
          <li key={d.name} data-compare={d.name} className="grid items-center gap-x-3 gap-y-1 sm:grid-cols-[14rem_1fr_auto]">
            <span className={`text-sm ${d.strong ? "font-semibold" : ""}`}>{d.name}</span>
            <span className="relative block h-3 rounded bg-border" aria-hidden="true">
              {d.value !== null ? (
                <span
                  className={`absolute left-0 top-0 h-3 rounded ${d.strong ? "bg-ink-900" : "bg-ink-500"}`}
                  style={{ width: `${clamp(d.value)}%` }}
                />
              ) : null}
              {d.lo !== undefined && d.hi !== undefined ? (
                <span
                  className="absolute top-1 h-1 bg-ivory"
                  style={{ left: `${clamp(d.lo)}%`, width: `${Math.max(0, clamp(d.hi) - clamp(d.lo))}%` }}
                />
              ) : null}
            </span>
            <span className={`text-sm tabular-nums ${d.value === null ? "not-evaluated text-ink-500" : ""}`}>{d.text}</span>
          </li>
        ))}
      </ul>
      <div className="mt-1 flex justify-between text-xs text-ink-500" aria-hidden="true">
        <span>0%</span>
        <span>50%</span>
        <span>100%</span>
      </div>
      <div className="sr-only">
      <table>
        <caption>{LABEL}</caption>
        <thead>
          <tr><th scope="col">Strategy</th><th scope="col">Value</th></tr>
        </thead>
        <tbody>
          {data.map((d) => (
            <tr key={d.name}><th scope="row">{d.name}</th><td>{d.text}</td></tr>
          ))}
        </tbody>
      </table>
      </div>
    </section>
  );
}
