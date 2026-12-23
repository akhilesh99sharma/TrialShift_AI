import { useEffect, useId, useMemo, useState } from "react";
import { fmt } from "../data/csv";
import { SLUG, useSummary, type Summary } from "../data/exports";
import { csvContract, geoContract, useSlice, type Slice } from "../data/useSlice";
import type { Manifest } from "../data/loadExport";
import {
  Band,
  ChartPanel,
  IconChart,
  IconMap,
  IconTarget,
  MapPanel,
  NotEvaluatedYet,
  Panel,
  ProvenancePopover,
  ScenarioFallback,
  type GlossaryKey,
  type ShapeProps,
  type Shapes,
} from "../ui";
import { DEFAULT_RAMP } from "../ui/map/colours";
import { sharedScaleValues } from "../ui/map/scale";
import { Skeleton } from "../ui/Skeleton";
import { ToolHeader } from "../ui/ToolHeader";
import { ActiveShareLine } from "./where/ShareNotes";
import { Disclosure } from "./where/Disclosure";
import { CountyExtras, type ScenarioData } from "./where/CountyExtras";
import { PRODUCTION_KEY, fmtBushels, hashWithParam, productionUnit, useCountyTables, withProduction } from "./where/countyData";
import { metricUnit } from "./where/countyReport";
import { Limitations, MetricSwitch, TopTable, ViewSwitch, type MapView, type MetricDef } from "./where/parts";
import { AgreementDetail } from "./where/AgreementDetail";
import { AGREEMENT_KEY, agreementCategories } from "./where/agreementView";
import {
  CLIMATE_MODELS,
  agreementCounts,
  buildAgreement,
  buildAgreementDetail,
  validateAgreementInputs,
  type AgreementClass,
  type AgreementInputs,
  type Pathway,
} from "../data/agreement";

/** Per-model coverage rows. Loaded only when the agreement view is first chosen. */
const COVERAGE_SLUG = "climate_gap/coverage_projected.csv";
const COVERAGE_COLUMNS = ["region_id", "pathway", "model", "coverage_distance", "above_threshold", "threshold"];
const NO_SLICE_REASON = "no export for this slice";
const intOrNull = (v: unknown): number | null => (typeof v === "number" && Number.isInteger(v) ? v : null);
const AGREEMENT_NOTE = (
  <>
    <p className="m-0">
      <strong>Exploratory.</strong> Only two climate models ({CLIMATE_MODELS.join(" and ")}) exist for each pathway, so this view is coarse.
    </p>
    <p className="m-0 mt-1">Agreement between two models is not a probability and not a forecast. It shows whether both models fall on the same side of the coverage threshold.</p>
  </>
);

type ScenarioId = "observed" | "ssp245" | "ssp585";

const SCENARIOS: { id: ScenarioId; label: string; slug: string }[] = [
  { id: "observed", label: "Historical", slug: SLUG.countyObserved },
  { id: "ssp245", label: "Intermediate emissions (SSP2-4.5)", slug: SLUG.countySsp245 },
  { id: "ssp585", label: "Very high emissions (SSP5-8.5)", slug: SLUG.countySsp585 },
];

function countyContract(raw: unknown): Shapes {
  const fc = raw as Shapes | null;
  if (!fc || fc.type !== "FeatureCollection" || !Array.isArray(fc.features) || fc.features.length === 0) {
    throw new Error("expected a non-empty FeatureCollection");
  }
  for (const f of fc.features) {
    if (!f.properties || typeof f.properties.region_id !== "string") throw new Error("county without region_id");
  }
  return fc;
}

const manifestOf = (s: Slice<unknown>): Manifest | null => (s.status === "loading" ? null : s.manifest);

/** Properties of every county of one scenario export, by FIPS. */
function useByFips(s: Slice<Shapes>): Map<string, ShapeProps> | null {
  return useMemo(() => {
    if (s.status !== "ready") return null;
    const m = new Map<string, ShapeProps>();
    for (const f of s.data.features) m.set(String(f.properties?.region_id), (f.properties ?? {}) as ShapeProps);
    return m;
  }, [s]);
}

/** Deep link state kept in the hash query, for example `#/map?scenario=ssp245&county=19169`. */
function initialQuery(): { scenario: ScenarioId; county: string | null; compare: string | null; metric: string; metricLinked: boolean } {
  const q = new URLSearchParams(window.location.hash.split("?")[1]?.split("#")[0] ?? "");
  const s = q.get("scenario");
  const scenario = SCENARIOS.some((x) => x.id === s) ? (s as ScenarioId) : "observed";
  const m = q.get("metric");
  // Default measure: coverage distance, for the baseline and for both projected scenarios. It is continuous with
  // spread across all analysis counties (no zeros). Gap score is 0 for 947 of 997 counties in the baseline and for
  // most counties in the projections too, so as a first view it is mostly one pale colour. It stays selectable, and
  // a deep link such as `#/map?metric=gap_weighted` overrides this default.
  const metricLinked = METRIC_IDS.includes(m ?? "");
  return { scenario, county: q.get("county"), compare: q.get("compare"), metric: metricLinked ? (m as string) : DEFAULT_METRIC, metricLinked };
}
const DEFAULT_METRIC = "coverage_distance";
const METRIC_IDS = ["gap_weighted", "coverage_distance", "above_threshold", PRODUCTION_KEY];
const GAP_ZERO_NOTE = {
  legend: "0 = covered",
  tooltip: "Score 0: a trial site in the matched climate already covers this county.",
};

export function WhereToTest() {
  const obs = useSlice(SLUG.countyObserved, countyContract);
  const s245 = useSlice(SLUG.countySsp245, countyContract);
  const s585 = useSlice(SLUG.countySsp585, countyContract);
  const trials = useSlice(SLUG.trials, geoContract(["location_id"]));
  const summary = useSummary();

  const slices: Record<ScenarioId, Slice<Shapes>> = { observed: obs, ssp245: s245, ssp585: s585 };
  const [initial] = useState(initialQuery);
  const [scenario, setScenario] = useState<ScenarioId>(initial.scenario);
  const [compareId, setCompareId] = useState<ScenarioId>("ssp585");
  const [metricId, setMetricId] = useState(initial.metric);
  const [view, setView] = useState<MapView>("metric");
  // The per-model CSV is requested the first time the agreement view is chosen, and never before.
  const [agreementWanted, setAgreementWanted] = useState(false);
  const viewHintId = useId();
  const [fips, setFips] = useState<string | null>(initial.county);
  const [compareFips, setCompareFips] = useState<string | null>(initial.compare);
  const [compareArmed, setCompareArmed] = useState(false);
  // "More analysis" actions, closed by default. A `?metric=` deep link opens the metric switch and the top ten.
  const [metricOpen, setMetricOpen] = useState(initial.metricLinked);
  const [topOpen, setTopOpen] = useState(initial.metricLinked);
  const [chartsOpen, setChartsOpen] = useState(false);
  const tables = useCountyTables();
  const prodReady = tables.production.status === "ready";
  const prodManifest = tables.production.status === "ready" ? tables.production.manifest : null;

  const slice = slices[scenario];
  const sliceShapes = slice.status === "ready" ? slice.data : null;
  const shapes = useMemo(() => withProduction(sliceShapes, tables.productionByFips, prodReady), [sliceShapes, tables.productionByFips, prodReady]);
  const mapManifest = manifestOf(slice);
  const projected = scenario !== "observed";
  const active = SCENARIOS.find((s) => s.id === scenario) ?? SCENARIOS[0];

  // Exploratory model agreement. The class of a county comes from the per-model rows for the selected pathway.
  const geosReady = obs.status === "ready" && s245.status === "ready" && s585.status === "ready";
  const parseCoverage = (raw: unknown): AgreementInputs => {
    const table = csvContract(COVERAGE_COLUMNS)(raw);
    const analysisIds = new Set<string>();
    const countyCounts: AgreementInputs["countyCounts"] = [];
    if (obs.status === "ready") for (const f of obs.data.features) analysisIds.add(String(f.properties?.region_id));
    for (const [src, s] of [["county_gap_ssp245.geojson", s245], ["county_gap_ssp585.geojson", s585]] as const) {
      if (s.status !== "ready") continue;
      for (const f of s.data.features) {
        const p = f.properties ?? {};
        countyCounts.push({ id: String(p.region_id), source: src, nModels: intOrNull(p.n_models), nModelsAbove: intOrNull(p.n_models_above) });
      }
    }
    // The aggregate row (`ensemble_mean`) is not a climate model; every other row must name a known model.
    const coverageRows = table.rows.filter((r) => r.model !== "ensemble_mean");
    const res = validateAgreementInputs({ coverageRows, countyCounts, analysisIds });
    if (!res.ok) throw new Error(res.errors.slice(0, 3).join("; "));
    return res.value;
  };
  const coverage = useSlice(agreementWanted && geosReady ? COVERAGE_SLUG : null, parseCoverage);
  const agreementAvailable = projected;
  const agreementOn = view === "agreement" && agreementAvailable;
  const agreementFailed = coverage.status === "unavailable" && coverage.reason !== NO_SLICE_REASON;
  const agreementActive = agreementOn && coverage.status === "ready";
  const pathway = scenario as Pathway;
  const agreementDetail = useMemo(
    () => (agreementActive && coverage.status === "ready" ? buildAgreementDetail(coverage.data.coverageRows, pathway) : null),
    [agreementActive, coverage, pathway],
  );
  const agreementShapes = useMemo<Shapes | null>(() => {
    if (!agreementActive || !shapes || !agreementDetail || coverage.status !== "ready") return null;
    const ids = shapes.features.map((f) => String(f.properties?.region_id));
    const classes = buildAgreement(coverage.data.coverageRows, pathway, ids);
    return {
      ...shapes,
      features: shapes.features.map((f) => ({ ...f, properties: { ...f.properties, [AGREEMENT_KEY]: classes.get(String(f.properties?.region_id)) } })),
    } as Shapes;
  }, [agreementActive, shapes, agreementDetail, coverage, pathway]);
  const agreementCats = useMemo(() => {
    if (!agreementShapes) return undefined;
    const m = new Map<string, AgreementClass>();
    for (const f of agreementShapes.features) m.set(String(f.properties?.region_id), f.properties?.[AGREEMENT_KEY] as AgreementClass);
    return { key: AGREEMENT_KEY, items: agreementCategories(agreementCounts(m)), note: AGREEMENT_NOTE };
  }, [agreementShapes]);
  const mapShapes = agreementCats && agreementShapes ? agreementShapes : shapes;
  const viewStatus = agreementOn && !agreementActive ? (agreementFailed ? "Model agreement is not available: the per-model data could not be loaded or did not pass its checks. Showing the metric view." : "Loading the per-model data for the agreement view.") : null;

  const cmpScenarioId: ScenarioId = compareId !== scenario ? compareId : (SCENARIOS.find((s) => s.id !== scenario)?.id ?? "ssp245");
  const cmpSlice = slices[cmpScenarioId];
  const cmpRaw = cmpSlice.status === "ready" ? cmpSlice.data : null;
  const cmpShapes = useMemo(() => withProduction(cmpRaw, tables.productionByFips, prodReady), [cmpRaw, tables.productionByFips, prodReady]);
  const byFipsObs = useByFips(obs);
  const byFips245 = useByFips(s245);
  const byFips585 = useByFips(s585);
  const scenarioData: ScenarioData[] = [
    { id: "observed", label: "Historical", byFips: byFipsObs, manifest: manifestOf(obs), exportId: SLUG.countyObserved },
    { id: "ssp245", label: "Intermediate emissions (SSP2-4.5)", byFips: byFips245, manifest: manifestOf(s245), exportId: SLUG.countySsp245 },
    { id: "ssp585", label: "Very high emissions (SSP5-8.5)", byFips: byFips585, manifest: manifestOf(s585), exportId: SLUG.countySsp585 },
  ];
  const metrics: MetricDef[] = [
    { id: "gap_weighted", label: "Gap score", term: "gap_score", unit: "score (unitless)" },
    { id: "coverage_distance", label: "Coverage distance", term: "coverage_distance", unit: "standardized covariate units" },
    {
      id: "above_threshold",
      label: "Above threshold",
      term: "coverage_threshold",
      unit: metricUnit("above_threshold", projected),
    },
    {
      id: PRODUCTION_KEY,
      label: "Maize production",
      term: "maize_production",
      unit: productionUnit(prodManifest),
      format: fmtBushels,
      tooltipNote: "Mean annual production, 1995-2014. The production weight in the county profile is this county's share of the total.",
    },
  ].filter((m) => (shapes ? shapes.features.some((f) => typeof f.properties?.[m.id] === "number") : true)) as MetricDef[];
  const metric = metrics.find((m) => m.id === metricId) ?? metrics.find((m) => m.id === DEFAULT_METRIC) ?? metrics[0];
  // Counts for the gap-score note, read from the loaded export of the active scenario.
  const gapCounts = useMemo(() => {
    let zero = 0;
    let scored = 0;
    for (const f of shapes?.features ?? []) {
      const v = f.properties?.gap_weighted;
      if (typeof v !== "number" || !Number.isFinite(v)) continue;
      scored++;
      if (v === 0) zero++;
    }
    return { zero, scored };
  }, [shapes]);
  const gapNote =
    metric.id === "gap_weighted" && gapCounts.scored > 0 ? (
      <p className="m-0 rounded-md border border-border-soft bg-surface px-3 py-2 text-sm leading-relaxed text-ink-700" data-gap-note>
        <strong className="text-forest">{gapCounts.zero * 2 > gapCounts.scored ? "Most" : "Many"} analysis counties score 0.</strong>{" "}
        {gapCounts.zero.toLocaleString("en-US")} of {gapCounts.scored.toLocaleString("en-US")} analysis counties have a gap score of 0
        because a trial site in a matched climate already covers them. Only the remaining{" "}
        {(gapCounts.scored - gapCounts.zero).toLocaleString("en-US")} get colour. Choose <strong>Coverage distance</strong> to see how
        far every county is from its nearest trial climate.
      </p>
    ) : null;

  // The compared county is kept in the hash query (`#/map?county=19169&compare=19153`), so the view can be shared.
  useEffect(() => {
    const h = window.location.hash;
    let next = hashWithParam(h, "compare", compareFips);
    if (compareFips && fips) next = hashWithParam(next, "county", fips);
    if (next !== h) window.history.replaceState(window.history.state, "", `${window.location.pathname}${window.location.search}${next}`);
  }, [compareFips, fips]);

  const points = useMemo<Shapes | null>(
    () =>
      trials.status === "ready"
        ? ({
            type: "FeatureCollection",
            features: trials.data.map((f) => ({
              type: "Feature",
              geometry: f.geometry,
              properties: f.properties,
            })),
          } as unknown as Shapes)
        : null,
    [trials],
  );

  const top = useMemo(() => {
    if (!shapes) return [];
    const num = (p: ShapeProps, k: string) => (typeof p[k] === "number" ? (p[k] as number) : null);
    return shapes.features
      .map((f) => f.properties as ShapeProps)
      .filter((p) => num(p, metric.id) !== null)
      .sort(
        (a, b) =>
          (num(b, metric.id) as number) - (num(a, metric.id) as number) ||
          (num(b, "coverage_distance") ?? 0) - (num(a, "coverage_distance") ?? 0),
      )
      .slice(0, 10)
      .map((p) => ({
        fips: String(p.region_id),
        name: String(p.region_name ?? "County"),
        state: String(p.state ?? ""),
        value: num(p, metric.id) as number,
        rank: num(p, "candidate_rank"),
      }));
  }, [shapes, metric.id]);

  const isProduction = metric.id === PRODUCTION_KEY;
  // One colour scale for all three scenarios, built from every scenario export, so a value has the same colour on every view.
  // Production does not change with the scenario, so it keeps its own scale.
  const scaleValues = useMemo<number[] | undefined>(() => {
    if (isProduction || obs.status !== "ready" || s245.status !== "ready" || s585.status !== "ready") return undefined;
    const of = (d: Shapes) => d.features.map((f) => (f.properties as ShapeProps | null)?.[metric.id]).filter((v): v is number => typeof v === "number");
    return sharedScaleValues(sharedScaleValues(of(obs.data), of(s245.data)), of(s585.data));
  }, [isProduction, metric.id, obs, s245, s585]);
  const metricManifest = isProduction && prodManifest ? prodManifest : mapManifest;
  const metricExport = isProduction && prodManifest ? SLUG.countyProduction : active.slug;

  return (
    <>
      <ToolHeader
        image="storm-farmland"
        copyLink
        question="Which counties have gaps in testing?"
        instruction="A county can have a climate gap even if a trial is geographically close: what counts is whether any trial site has a similar climate. Pick a scenario, then select a county on the map."
      >
        <fieldset aria-label="Scenario" className="m-0 min-w-0 max-w-full border-0 p-0" data-tour="scenario">
          <div className="inline-flex max-w-full flex-wrap rounded-md border border-border bg-surface p-0.5">
            {SCENARIOS.map((s) => (
              <label key={s.id} className="cursor-pointer">
                <input
                  type="radio"
                  name="map-scenario"
                  value={s.id}
                  checked={scenario === s.id}
                  onChange={() => setScenario(s.id)}
                  className="peer sr-only"
                />
                <span className="block rounded px-3 py-1.5 text-sm font-semibold text-ink-700 transition-colors peer-not-checked:hover:bg-forest-100 peer-checked:bg-forest peer-checked:text-white peer-focus-visible:outline-3 peer-focus-visible:outline-gold-600 max-sm:py-2">
                  {s.label}
                </span>
              </label>
            ))}
          </div>
        </fieldset>
      </ToolHeader>
      <Band tone="surface" label="Interactive county map" innerClassName="py-8 sm:py-10">
        <Panel
          id="county-map"
          tour="map"
          title={`County climate gap map, ${active.label}`}
          icon={<IconMap />}
          actions={metricManifest ? <ProvenancePopover manifest={metricManifest} exportId={metricExport} /> : undefined}
          bodyClassName="!p-2 sm:!p-4"
        >
          {slice.status === "loading" ? (
            <Skeleton label="scenario slice" height="26rem" />
          ) : slice.status === "unavailable" ? (
            <>
              <NotEvaluatedYet label={`county map, ${active.label}`} reason="The data for this scenario is unavailable." />
              <ScenarioFallback
                options={SCENARIOS.filter((s) => s.id !== scenario && slices[s.id].status !== "unavailable")}
                onPick={(id) => setScenario(id as ScenarioId)}
              />
            </>
          ) : (
            <>
              <MapPanel
                label={agreementCats ? `County model agreement (exploratory), ${active.label}` : `County ${metric.label.toLowerCase()}, ${active.label}`}
                shapes={mapShapes}
                valueKey={agreementCats ? AGREEMENT_KEY : metric.id}
                valueLabel={agreementCats ? "Model agreement (exploratory)" : metric.label}
                valueTerm={agreementCats ? undefined : metric.term}
                scale={metric.id === "above_threshold" ? "linear" : "quantile"}
                scaleValues={agreementCats ? undefined : scaleValues}
                thresholdLegend={!agreementCats && metric.id === "above_threshold"}
                categories={agreementCats}
                unit={agreementCats ? "class per county, by pathway" : metric.unit}
                evidence={isProduction && prodManifest ? prodManifest.evidence_type : slice.manifest.evidence_type}
                fipsKey="region_id"
                nameKey="region_name"
                scenarios={SCENARIOS.map(({ id, label }) => ({ id, label }))}
                scenario={scenario}
                onScenarioChange={(id) => setScenario(id as ScenarioId)}
                hideScenarioPicker
                controlsBelowMapOnMobile
                toolbarExtra={
                  <div className="flex min-w-0 max-w-full flex-wrap items-center gap-2">
                    <ViewSwitch
                      value={agreementOn ? "agreement" : "metric"}
                      onChange={(v) => {
                        setView(v);
                        if (v === "agreement") setAgreementWanted(true);
                      }}
                      agreementAvailable={agreementAvailable}
                      hintId={viewHintId}
                    />
                    <p id={viewHintId} className="m-0 text-xs text-ink-700" hidden={agreementAvailable}>
                      Model agreement needs a projected scenario (SSP2-4.5 or SSP5-8.5).
                    </p>
                    {viewStatus ? (
                      <p role="status" className="m-0 w-full text-xs text-ink-900" data-agreement-status>
                        {viewStatus}
                      </p>
                    ) : null}
                    {agreementCats ? null : (
                    <button
                      type="button"
                      aria-expanded={metricOpen}
                      aria-controls="metric-switch"
                      onClick={() => setMetricOpen((o) => !o)}
                      data-tour={metricOpen ? undefined : "metric"}
                      className="rounded-md border border-border bg-surface px-3 py-1.5 text-sm font-semibold text-forest hover:bg-forest-100 focus-visible:outline-3 focus-visible:outline-gold-600 max-sm:py-3"
                    >
                      Colour by: {metric.label} {metricOpen ? "(hide options)" : "(change)"}
                    </button>
                    )}
                    {metricOpen && !agreementCats ? (
                      <div id="metric-switch">
                        <MetricSwitch metrics={metrics} value={metric.id} onChange={setMetricId} />
                      </div>
                    ) : null}
                  </div>
                }
                controlsNote={agreementCats ? null : gapNote}
                zeroNote={!agreementCats && metric.id === "gap_weighted" ? GAP_ZERO_NOTE : undefined}
                mobileHeightClass="max-sm:h-[max(420px,60svh)]"
                compareWith={
                  agreementCats
                    ? undefined
                    : {
                        shapes: cmpShapes,
                        scenario: cmpScenarioId,
                        scenarios: SCENARIOS.filter((s) => s.id !== scenario).map(({ id, label }) => ({ id, label })),
                        onScenarioChange: (id) => setCompareId(id as ScenarioId),
                      }
                }
                points={points}
                pointsLabel="G2F trial locations"
                selectedFips={fips}
                onSelect={(f) => {
                  setFips(f);
                  if (!f) {
                    setCompareFips(null);
                    setCompareArmed(false);
                  } else if (f === compareFips) setCompareFips(null);
                }}
                interceptPick={(f) => {
                  if (!compareArmed || !fips || f === fips || !tables.profileByFips.has(f)) return false;
                  setCompareFips(f);
                  setCompareArmed(false);
                  return true;
                }}
                profileExtras={(info) => (
                  <>
                    {agreementCats && info.inAnalysis ? <AgreementDetail entry={agreementDetail?.get(info.fips)} pathwayLabel={active.label} /> : null}
                    <CountyExtras
                      info={info}
                      tables={tables}
                      scenarios={scenarioData}
                      activeScenario={scenario}
                      compare={{ fips: compareFips, armed: compareArmed, setArmed: setCompareArmed, setFips: setCompareFips }}
                    />
                  </>
                )}
                tooltipNote={metric.tooltipNote}
                propLabels={{ region_name: "County", gap_weighted: "Gap score", gap_unweighted: "Gap score (unweighted)" }}
                hideProps={["region_name", PRODUCTION_KEY, AGREEMENT_KEY]}
                formatValue={metric.format ?? fmt}
                ramp={DEFAULT_RAMP}
                boundarySource="US Census Bureau, cartographic boundary file cb_2021_us_county_20m"
                heightClass="h-[30rem] sm:h-[38rem] xl:h-[42rem]"
              />
              {trials.status !== "loading" && !points ? (
                <div className="mt-3">
                  <NotEvaluatedYet label="G2F trial locations" />
                </div>
              ) : null}
            </>
          )}
          {SCENARIOS.filter((s) => slices[s.id].status === "unavailable" && s.id !== scenario).map((s) => (
            <div key={s.id} className="mt-3">
              <NotEvaluatedYet label={`scenario slice ${s.label}`} />
            </div>
          ))}
        </Panel>
      </Band>

      <ActiveShareLine summary={summary.status === "ready" ? summary.data : null} scenario={scenario} label={active.label} />
      <Band tone="alt" label="More analysis" innerClassName="py-8 sm:py-10">
        <div className="grid gap-4">
          <h2 className="m-0 text-xl font-bold text-forest">More analysis</h2>
          <Disclosure
            id="top-counties-disclosure"
            open={topOpen}
            onToggle={setTopOpen}
            title={`Top 10 counties by ${metric.label.toLowerCase()}`}
            hint="table"
          >
            <Panel
              id="top-counties"
              title={`Top 10 counties by ${metric.label.toLowerCase()}`}
              term={metric.term}
              icon={<IconTarget />}
              actions={metricManifest ? <ProvenancePopover manifest={metricManifest} exportId={metricExport} /> : undefined}
            >
              {shapes ? (
                <TopTable
                  rows={top}
                  metric={metric}
                  scenarioLabel={active.label}
                  selected={fips}
                  onPick={(f) => {
                    setFips(f);
                    document.getElementById("county-map")?.scrollIntoView({ behavior: "smooth", block: "start" });
                  }}
                  fmtValue={metric.format ?? fmt}
                />
              ) : (
                <NotEvaluatedYet label="top counties" />
              )}
            </Panel>
          </Disclosure>
          <Disclosure
            id="scenario-comparison-disclosure"
            open={chartsOpen}
            onToggle={setChartsOpen}
            title="Detailed scenario charts"
            hint="baseline and climate models"
          >
            <Panel
              id="scenario-comparison"
              title="Scenario comparison"
              icon={<IconChart />}
              bodyClassName="p-0 [&_figure]:rounded-none [&_figure]:border-0 [&_figure]:shadow-none"
            >
              <ScenarioChart summary={summary} />
            </Panel>
          </Disclosure>
        </div>
      </Band>
      <Limitations />
    </>
  );
}

function ScenarioChart({ summary }: { summary: Slice<Summary> }) {
  const data = useMemo(() => {
    if (summary.status !== "ready") return null;
    return [
      { key: "Baseline", b: summary.data.observed_baseline },
      ...Object.entries(summary.data.scenario_models).map(([k, b]) => ({ key: k.replace("/", " / "), b })),
    ];
  }, [summary]);
  if (summary.status === "loading") return null;
  if (!data || summary.status !== "ready") {
    return (
      <div className="p-5">
        <NotEvaluatedYet label="scenario comparison" />
      </div>
    );
  }
  const names = data.map((d) => d.key);
  const shares = data.map((d) => +(d.b.share_above_weighted * 100).toPrecision(4));
  const gaps = data.map((d) => +d.b.gap_score_weighted.toPrecision(4));
  const tooltip = {
    trigger: "axis",
    formatter: (params: unknown) => {
      const list = params as { axisValueLabel: string; marker: string; seriesName: string; value: number }[];
      const unitOf = (n: string) => (n.startsWith("Share") ? "% of production-weighted counties" : "(unitless)");
      return `<b>${list[0]?.axisValueLabel}</b>${list
        .map((p) => `<div>${p.marker}${p.seriesName}: <b>${p.value}</b> ${unitOf(p.seriesName)}</div>`)
        .join("")}<div style="margin-top:4px;color:#4a5a52">Evidence: ${summary.manifest.evidence_type}</div>`;
    },
  };
  return (
    <div className="min-w-0">
      <ChartPanel
        title="Share above threshold and gap score, by scenario and climate model"
        description="Bar chart comparing the production-weighted share of counties above the coverage threshold and the production-weighted gap score for the baseline and each climate model under SSP245 and SSP585."
        evidence={summary.manifest.evidence_type}
        unit=""
        xTitle="Scenario / climate model"
        yTitle="Share above threshold (%)"
        height={typeof window !== "undefined" && window.innerWidth < 640 ? 400 : 470}
        option={{
          tooltip,
          legend: { top: 0 },
          grid: { left: 60, right: 60, top: 48, bottom: typeof window !== "undefined" && window.innerWidth < 640 ? 120 : 90, containLabel: true },
          xAxis: { type: "category", data: names, nameGap: typeof window !== "undefined" && window.innerWidth < 640 ? 118 : 78, axisLabel: { interval: 0, rotate: typeof window !== "undefined" && window.innerWidth < 640 ? 45 : 20 } },
          yAxis: [
            { type: "value", min: 0 },
            { type: "value", min: 0, name: "Gap score (unitless)", nameLocation: "middle", nameGap: 50, splitLine: { show: false } },
          ],
          series: [
            { name: "Share above threshold", type: "bar", data: shares },
            { name: "Gap score", type: "bar", yAxisIndex: 1, data: gaps },
          ],
        }}
        table={{
          caption: "Production-weighted share above threshold and gap score by scenario and model",
          columns: ["Scenario / model", "Share above threshold (%)", "Gap score (unitless)"],
          rows: names.map((n, i) => [n, shares[i], gaps[i]]),
        }}
        actions={<ProvenancePopover manifest={summary.manifest} exportId={SLUG.summary} />}
      />
    </div>
  );
}

export type { GlossaryKey };

