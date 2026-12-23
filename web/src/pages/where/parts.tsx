import { Band, IconAlert, IconArrow, InfoTip, StackedTable, type GlossaryKey } from "../../ui";

export interface MetricDef {
  id: string;
  label: string;
  term: GlossaryKey;
  unit: string;
  /** Number format for this measure's legend, tooltip and table. Defaults to the page format. */
  format?: (n: number) => string;
  /** One sentence for the hover tooltip. */
  tooltipNote?: string;
}

/** The "Metric" radio group in the map toolbar. */
export function MetricSwitch({
  metrics,
  value,
  onChange,
}: {
  metrics: MetricDef[];
  value: string;
  onChange: (id: string) => void;
}) {
  return (
    <fieldset aria-label="Metric" data-tour="metric" className="m-0 flex min-w-0 max-w-full flex-wrap items-center gap-2 border-0 p-0">
      <span className="flex items-center text-xs font-bold uppercase tracking-[0.08em] text-ink-500">
        Colour counties by
      </span>
      <div className="inline-flex max-w-full flex-wrap rounded-md border border-border bg-surface p-0.5">
        {metrics.map((m) => (
          <label key={m.id} className="cursor-pointer">
            <input
              type="radio"
              name="where-metric"
              value={m.id}
              checked={value === m.id}
              onChange={() => onChange(m.id)}
              className="peer sr-only"
            />
            <span className="block rounded px-3 py-1.5 text-sm font-semibold text-ink-700 transition-colors peer-not-checked:hover:bg-forest-100 peer-checked:bg-forest peer-checked:text-white peer-focus-visible:outline-3 peer-focus-visible:outline-gold-600 max-sm:py-3">
              {m.label}
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

export type MapView = "metric" | "agreement";

/**
 * The "Colour view" radio group: the metric views or the exploratory model-agreement view. Built like `MetricSwitch`
 * (one fieldset, native radios, arrow keys move the choice, Tab leaves the group). Agreement needs a projected pathway.
 */
export function ViewSwitch({
  value,
  onChange,
  agreementAvailable,
  hintId,
}: {
  value: MapView;
  onChange: (v: MapView) => void;
  agreementAvailable: boolean;
  hintId: string;
}) {
  const items: { id: MapView; label: string; disabled: boolean }[] = [
    { id: "metric", label: "Metric values", disabled: false },
    { id: "agreement", label: "Model agreement (exploratory)", disabled: !agreementAvailable },
  ];
  return (
    <fieldset aria-label="Map view" data-tour="view" className="m-0 flex min-w-0 max-w-full flex-wrap items-center gap-2 border-0 p-0">
      <span className="flex items-center text-xs font-bold uppercase tracking-[0.08em] text-ink-500">Map view</span>
      <div className="inline-flex max-w-full flex-wrap rounded-md border border-border bg-surface p-0.5">
        {items.map((m) => (
          <label key={m.id} className={m.disabled ? "cursor-not-allowed" : "cursor-pointer"}>
            <input
              type="radio"
              name="where-view"
              value={m.id}
              checked={value === m.id}
              disabled={m.disabled}
              aria-describedby={m.id === "agreement" && m.disabled ? hintId : undefined}
              onChange={() => onChange(m.id)}
              className="peer sr-only"
            />
            <span className="block rounded px-3 py-1.5 text-sm font-semibold text-ink-700 transition-colors peer-not-checked:hover:bg-forest-100 peer-checked:bg-forest peer-checked:text-white peer-focus-visible:outline-3 peer-focus-visible:outline-gold-600 peer-disabled:text-ink-500 max-sm:py-3">
              {m.label}
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

export interface TopRow {
  fips: string;
  name: string;
  state: string;
  value: number;
  rank: number | null;
}

/** Top counties by the active metric. Selecting a row zooms the map to that county. */
export function TopTable({
  rows,
  metric,
  scenarioLabel,
  selected,
  onPick,
  fmtValue,
}: {
  rows: TopRow[];
  metric: MetricDef;
  scenarioLabel: string;
  selected: string | null;
  onPick: (fips: string) => void;
  fmtValue: (n: number) => string;
}) {
  const max = Math.max(0, ...rows.map((r) => r.value));
  return (
    <StackedTable
      caption={`${scenarioLabel}. Choose a county to zoom the map to it. Values: ${metric.unit}.`}
      titleCols={[0, 1]}
      rowHeaderCol={1}
      columns={[
        { label: "#", text: "Rank" },
        { label: "County", text: "County" },
        { label: metric.label, text: metric.label, align: "right" },
        {
          label: (
            <span className="inline-flex items-center">
              Candidate rank
              <InfoTip term="candidate_region" />
            </span>
          ),
          text: "Candidate rank",
          align: "right",
        },
      ]}
      rows={rows.map((r, i) => ({
        key: r.fips,
        className: selected === r.fips ? "bg-gold-100" : "",
        cells: [
          <span
            key="n"
            className={`inline-flex size-7 items-center justify-center rounded text-xs font-bold tabular-nums ${
              i < 3 ? "bg-forest text-white" : "bg-forest-100 text-forest"
            }`}
          >
            {i + 1}
          </span>,
          <button
            key="b"
            type="button"
            onClick={() => onPick(r.fips)}
            aria-pressed={selected === r.fips}
            className="inline-flex min-h-8 cursor-pointer items-center gap-1.5 border-0 bg-transparent p-0 text-left font-semibold text-forest-700 underline-offset-2 hover:underline max-sm:min-h-11"
          >
            {r.name}, {r.state}
            <IconArrow className="size-3.5 opacity-60" />
          </button>,
          <span key="v" className="flex items-center gap-3 md:justify-end">
            <span aria-hidden="true" className="hidden h-1.5 w-24 overflow-hidden rounded-sm bg-forest-100 md:block">
              <span className="block h-full rounded-sm bg-forest" style={{ width: `${max > 0 ? Math.max(4, (r.value / max) * 100) : 0}%` }} />
            </span>
            <span className="font-semibold text-forest md:w-14 md:text-right">{fmtValue(r.value)}</span>
          </span>,
          r.rank ?? "n/a",
        ],
      }))}
    />
  );
}
/** Limitations band at the foot of the page. */
export function Limitations() {
  const items = [
    "Projections are scenarios, not predictions of what will happen. Two climate models and two pathways show a range, not a probability.",
    "Coverage by trial locations says nothing about operational feasibility. Candidate counties are climate suitability only, and their operational status is not assessed.",
    "The threshold is a percentile of historical distances, so some baseline counties lie above it by construction.",
    "Each county is represented by one climate point, not by its cropland. Outlines are simplified for display and are not survey-grade.",
    "Counties outside the analysis carry no values; nothing is implied for them.",
  ];
  return (
    <Band tone="alt" id="limitations" labelledBy="limitations-title" innerClassName="py-8 sm:py-10">
      <div className="rounded-[10px] border border-border border-l-4 border-l-gold bg-surface p-5 shadow-card sm:p-6">
        <h2 id="limitations-title" className="m-0 flex items-center gap-2 text-xl font-bold tracking-[-0.015em] text-forest">
          <span className="icon-chip icon-chip-sm">
            <IconAlert />
          </span>
          Limitations
        </h2>
        <ul className="mb-0 mt-4 grid gap-2 pl-5 text-sm leading-relaxed text-ink-700 md:grid-cols-2 md:gap-x-10">
          {items.map((t) => (
            <li key={t}>{t}</li>
          ))}
        </ul>
      </div>
    </Band>
  );
}
