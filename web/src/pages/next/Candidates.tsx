import { useMemo, useRef, useState } from "react";
import { fmt } from "../../data/csv";
import { SLUG } from "../../data/exports";
import { csvContract, useSlice, type Slice } from "../../data/useSlice";
import {
  Band,
  IconAlert,
  IconLayers,
  InfoTip,
  KpiCard,
  MapPanel,
  NotEvaluatedYet,
  Panel,
  ProvenancePopover,
  ScenarioFallback,
  SectionHeader,
  Takeaway,
  Term,
  type ShapeProps,
  type Shapes,
} from "../../ui";
import { Skeleton } from "../../ui/Skeleton";
import { countyContract, DetailRow, FieldSelect, scrollIntoViewSoft, Segmented, withPlotValue } from "../select/parts";

const SCENARIOS = [
  { id: "ssp245", label: "SSP245", slug: SLUG.countySsp245 },
  { id: "ssp585", label: "SSP585", slug: SLUG.countySsp585 },
] as const;
type ScenarioId = (typeof SCENARIOS)[number]["id"];

const candidateContract = csvContract(["region_id", "present_day_analogue_region", "operational_status", "label"]);
const FIRST = 12;

interface Cand {
  fips: string;
  name: string;
  state: string;
  rank: number;
  above: number;
  models: number;
  gap: number | null;
}

const n = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);

function candidatesOf(shapes: Shapes | null): Cand[] {
  if (!shapes) return [];
  const out: Cand[] = [];
  for (const f of shapes.features) {
    const p = f.properties ?? {};
    const rank = n(p.candidate_rank);
    if (rank === null) continue;
    out.push({
      fips: String(p.region_id),
      name: String(p.region_name ?? "County"),
      state: String(p.state ?? ""),
      rank,
      above: n(p.n_models_above) ?? 0,
      models: n(p.n_models) ?? 0,
      gap: n(p.gap_weighted),
    });
  }
  return out.sort((a, b) => a.rank - b.rank);
}

function ModelDots({ above, models }: { above: number; models: number }) {
  return (
    <span className="inline-flex items-center gap-1" role="img" aria-label={`${above} of ${models} climate models agree`}>
      {Array.from({ length: models }, (_, i) => (
        <span key={i} className={`inline-block size-2.5 rounded-full ${i < above ? "bg-forest-700" : "bg-border"}`} />
      ))}
    </span>
  );
}

/**
 * "Where could new trials help? Candidate counties". The candidate-county explorer moved here from the former
 * What to select page: pathway, state filter, minimum models agreeing, the map and the ranked list.
 */
export function Candidates() {
  const s245 = useSlice(SLUG.countySsp245, countyContract);
  const s585 = useSlice(SLUG.countySsp585, countyContract);
  const extra = useSlice(SLUG.candidates, candidateContract);
  const slices: Record<ScenarioId, Slice<Shapes>> = { ssp245: s245, ssp585: s585 };

  const [scenario, setScenario] = useState<ScenarioId>("ssp245");
  const [stateFilter, setStateFilter] = useState("all");
  const [minModels, setMinModels] = useState("");
  const [colourBy, setColourBy] = useState<"gap" | "agree">("gap");
  const [fips, setFips] = useState<string | null>(null);
  const [showAll, setShowAll] = useState(false);
  const mapAnchor = useRef<HTMLDivElement>(null);

  const slice = slices[scenario];
  const shapes = slice.status === "ready" ? slice.data : null;
  const manifest = slice.status === "ready" ? slice.manifest : null;
  const scen = SCENARIOS.find((s) => s.id === scenario)!;

  const cands = useMemo(() => candidatesOf(shapes), [shapes]);
  const states = useMemo(() => [...new Set(cands.map((c) => c.state))].sort(), [cands]);
  const counts = useMemo(() => [...new Set(cands.map((c) => c.above))].sort((a, b) => a - b), [cands]);
  const modelsTotal = cands[0]?.models ?? 0;
  const activeState = states.includes(stateFilter) ? stateFilter : "all";
  const activeMin = counts.map(String).includes(minModels) ? minModels : String(counts[0] ?? 0);

  const filtered = useMemo(
    () => cands.filter((c) => (activeState === "all" || c.state === activeState) && c.above >= Number(activeMin)),
    [cands, activeState, activeMin],
  );
  const shownSet = useMemo(() => new Set(filtered.map((c) => c.fips)), [filtered]);
  const maxGap = useMemo(() => Math.max(0, ...filtered.map((c) => c.gap ?? 0)), [filtered]);

  const plotShapes = useMemo(
    () =>
      shapes
        ? withPlotValue(shapes, (p) =>
            shownSet.has(String(p.region_id)) ? (colourBy === "gap" ? n(p.gap_weighted) : n(p.n_models_above)) : null,
          )
        : null,
    [shapes, shownSet, colourBy],
  );

  const names = useMemo(() => {
    const m = new Map<string, string>();
    for (const f of shapes?.features ?? []) m.set(String(f.properties?.region_id), `${f.properties?.region_name}, ${f.properties?.state}`);
    return m;
  }, [shapes]);
  const extras = useMemo(() => {
    const m = new Map<string, Record<string, string>>();
    if (extra.status === "ready") for (const r of extra.data.rows) m.set(r.region_id, r);
    return m;
  }, [extra]);
  const feasibility = extra.status === "ready" ? extra.data.rows[0] : null;

  const pickFromList = (f: string) => {
    setFips(f);
    scrollIntoViewSoft(mapAnchor.current);
  };

  const unit = colourBy === "gap" ? "score (unitless)" : `of ${modelsTotal} climate models`;
  const allAgree = cands.filter((c) => c.above === c.models).length;
  const visible = showAll ? filtered : filtered.slice(0, FIRST);

  const renderDetail = (p: ShapeProps) => {
    const id = String(p.region_id);
    const x = extras.get(id);
    const analogue = x?.present_day_analogue_region;
    const rank = n(p.candidate_rank);
    return (
      <dl className="m-0 grid gap-1.5">
        <DetailRow label="State" value={String(p.state ?? "n/a")} />
        <DetailRow label="Candidate rank" term="candidate_region" value={rank === null ? "not a candidate" : String(rank)} />
        <DetailRow
          label="Models agreeing"
          term="models_agreeing"
          value={n(p.n_models_above) !== null && n(p.n_models) !== null ? `${n(p.n_models_above)} of ${n(p.n_models)}` : "n/a"}
        />
        <DetailRow label="Gap score" term="gap_score" value={fmt(n(p.gap_weighted))} />
        <DetailRow label="Coverage distance" term="coverage_distance" value={fmt(n(p.coverage_distance))} />
        {analogue ? <DetailRow label="Today's climate there resembles" value={names.get(analogue) ?? `FIPS ${analogue}`} /> : null}
        {x ? <DetailRow label="Operational status" value={x.operational_status} /> : null}
      </dl>
    );
  };

  return (
    <Band tone="surface" id="candidates" labelledBy="candidates-title" innerClassName="py-4 sm:py-5">
      <div className="grid min-w-0 gap-3">
        <SectionHeader
          id="candidates-title"
          eyebrow="Candidate counties"
          title="Where could new trials help? Candidate counties"
          lede={
            <>
              Existing trials sample only some climates. Under a warmer future, some counties move into climates that no
              trial has covered. These are the <Term k="candidate_region">candidates</Term>. Choose a{" "}
              <Term k="scenario">future pathway</Term>, narrow the list, then select a county.
            </>
          }
          actions={manifest ? <ProvenancePopover manifest={manifest} exportId={scen.slug} /> : undefined}
          className="[&>div]:max-w-5xl [&_.lede-lg]:max-w-none"
        />

        <div role="note" className="flex items-start gap-3 rounded-[10px] border border-risk-3/50 border-l-4 border-l-risk-3 bg-[#fbf7ec] px-4 py-3 text-sm leading-relaxed">
          <IconAlert className="mt-0.5 size-5 shrink-0 text-risk-3" />
          <p className="m-0">
            <strong>Climate suitability only.</strong> Operational feasibility is not assessed
            {feasibility ? ` (status in the export: ${feasibility.operational_status})` : ""}. These counties are not
            recommended sites.
          </p>
        </div>

        {slice.status === "loading" ? (
          <Skeleton label="candidate counties" height="20rem" />
        ) : slice.status === "unavailable" || !plotShapes ? (
          <>
            <NotEvaluatedYet label={`candidate counties, ${scen.label}`} reason="The data for this pathway is unavailable." />
            <ScenarioFallback options={SCENARIOS.filter((s) => s.id !== scenario && slices[s.id].status !== "unavailable")} onPick={(id) => setScenario(id as ScenarioId)} />
          </>
        ) : cands.length === 0 ? (
          <NotEvaluatedYet label={`candidate counties, ${scen.label}`} reason="No county in this export has a candidate rank." />
        ) : (
          <>
            <section aria-label="Filter the candidates" className="min-w-0 rounded-[10px] border border-border bg-surface px-4 py-3 shadow-card sm:px-5">
              <div className="flex flex-wrap items-end gap-x-8 gap-y-3">
                <FieldSelect
                  label="State"
                  value={activeState}
                  options={[{ value: "all", label: "All states" }, ...states.map((s) => ({ value: s, label: s }))]}
                  onChange={setStateFilter}
                />
                <Segmented
                  legend="Minimum climate models agreeing"
                  term="models_agreeing"
                  options={counts.map((c) => ({ value: String(c), label: `${c}+` }))}
                  value={activeMin}
                  onChange={setMinModels}
                  hint={`Of ${modelsTotal} climate models in this pathway.`}
                />
                <Segmented
                  legend="Colour counties by"
                  options={[
                    { value: "gap", label: "Gap score" },
                    { value: "agree", label: "Models agreeing" },
                  ]}
                  value={colourBy}
                  onChange={(v) => setColourBy(v as "gap" | "agree")}
                />
              </div>
            </section>

            <ul className="m-0 grid list-none gap-4 p-0 sm:grid-cols-3" aria-label={`Candidates under ${scen.label}`}>
              <li className="flex min-w-0 [&>article]:w-full">
                <KpiCard label="Candidates shown" term="candidate_region" value={filtered.length} unit="counties" manifest={manifest} />
              </li>
              <li className="flex min-w-0 [&>article]:w-full">
                <KpiCard label="States with candidates" value={new Set(filtered.map((c) => c.state)).size} unit="states" manifest={manifest} />
              </li>
              <li className="flex min-w-0 [&>article]:w-full">
                <KpiCard
                  label="Flagged by every model"
                  term="models_agreeing"
                  value={filtered.filter((c) => c.above === c.models).length}
                  unit="counties"
                  manifest={manifest}
                />
              </li>
            </ul>

            <div ref={mapAnchor} className="grid min-w-0 scroll-mt-20 gap-5 xl:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)]">
              <Panel title="Candidate counties for new trials" flush>
                <div className="p-2 sm:p-3">
                  <MapPanel
                    tableAlt={false}
                    label={`Candidate counties, ${scen.label}`}
                    shapes={plotShapes}
                    valueKey="plot_value"
                    scale={colourBy === "gap" ? "quantile" : "linear"}
                    valueLabel={colourBy === "gap" ? "Gap score" : "Climate models agreeing"}
                    valueTerm={colourBy === "gap" ? "gap_score" : "models_agreeing"}
                    unit={unit}
                    evidence={slice.manifest.evidence_type}
                    fipsKey="region_id"
                    nameKey="region_name"
                    scenarios={SCENARIOS.map(({ id, label }) => ({ id, label }))}
                    scenario={scenario}
                    onScenarioChange={(id) => setScenario(id as ScenarioId)}
                    selectedFips={fips}
                    onSelect={(f) => setFips(f)}
                    renderDetail={renderDetail}
                    formatValue={fmt}
                    heightClass="h-[18rem] sm:h-[24rem]"
            mobileHeightClass="max-sm:h-[max(420px,60svh)]"
                    stacked
                  />
                </div>
              </Panel>

              <Panel
                title="Ranked candidates"
                term="candidate_region"
                level={3}
                flush
                footer={`${filtered.length} counties match the filters. Select a county to zoom the map.`}
              >
                {filtered.length === 0 ? (
                  <div className="p-4">
                    <NotEvaluatedYet label="candidates for these filters" reason="No county matches this state and agreement level." />
                  </div>
                ) : (
                  <>
                    <ol className="m-0 max-h-[27rem] xl:max-h-[36rem] list-none overflow-y-auto p-0">
                      {visible.map((c) => (
                        <li key={c.fips} className="border-b border-border-soft last:border-b-0">
                          <button
                            type="button"
                            onClick={() => pickFromList(c.fips)}
                            aria-pressed={fips === c.fips}
                            className={`flex w-full cursor-pointer items-center gap-3 border-0 px-4 py-3 text-left hover:bg-ivory focus-visible:outline-3 focus-visible:outline-gold-600 ${
                              fips === c.fips ? "bg-gold-100" : "bg-surface"
                            }`}
                          >
                            <span className="inline-flex size-9 shrink-0 items-center justify-center rounded-md bg-forest text-sm font-bold tabular-nums text-white">
                              {c.rank}
                            </span>
                            <span className="min-w-0 flex-1">
                              <span className="block text-sm font-bold leading-snug text-forest">
                                {c.name}, {c.state}
                              </span>
                              <span className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-ink-500">
                                <ModelDots above={c.above} models={c.models} />
                                {c.above} of {c.models} models
                              </span>
                              <span className="mt-1.5 flex items-center gap-2 text-xs text-ink-500">
                                <span aria-hidden="true" className="h-1.5 flex-1 overflow-hidden rounded-sm bg-forest-100">
                                  <span
                                    className="block h-full rounded-sm bg-forest-700"
                                    style={{ width: `${maxGap > 0 && c.gap !== null ? Math.max(4, (c.gap / maxGap) * 100) : 0}%` }}
                                  />
                                </span>
                                <span className="shrink-0 font-semibold tabular-nums text-ink-900">Gap score {fmt(c.gap)}</span>
                              </span>
                            </span>
                          </button>
                        </li>
                      ))}
                    </ol>
                    {filtered.length > FIRST ? (
                      <div className="border-t border-border-soft p-3">
                        <button
                          type="button"
                          onClick={() => setShowAll((v) => !v)}
                          className="inline-flex min-h-11 w-full cursor-pointer items-center justify-center gap-2 rounded-md border border-border bg-surface px-4 py-2 text-sm font-semibold text-forest hover:bg-ivory"
                        >
                          <IconLayers className="size-4" />
                          {showAll ? "Show fewer" : `Show all ${filtered.length}`}
                        </button>
                      </div>
                    ) : null}
                  </>
                )}
              </Panel>
            </div>
            <p className="m-0 text-xs text-ink-500">
              White counties (not in the analysis) and tan counties (no value at these filters) are not candidates under the current filters.
              <InfoTip term="candidate_region" />
            </p>

            <Takeaway
              template="Under {scenario}, {n} counties are candidate regions, {k} of them flagged by all {m} climate models. {top} ranks first."
              values={{ scenario: scen.label, n: cands.length, k: allAgree, m: modelsTotal, top: `${cands[0].name}, ${cands[0].state}` }}
            />
          </>
        )}
        {SCENARIOS.filter((s) => slices[s.id].status === "unavailable" && s.id !== scenario).map((s) => (
          <div key={s.id}>
            <NotEvaluatedYet label={`pathway slice ${s.label}`} />
          </div>
        ))}
      </div>
    </Band>
  );
}
