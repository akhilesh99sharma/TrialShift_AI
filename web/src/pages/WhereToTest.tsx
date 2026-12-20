import { useEffect, useMemo, useState } from "react";
import { fmt } from "../data/csv";
import { SLUG, useSummary, type Summary, type SummaryBlock } from "../data/exports";
import { geoContract, jsonContract, useSlice, type Slice } from "../data/useSlice";
import type { Manifest } from "../data/loadExport";
import {
  Band,
  ChartPanel,
  HowWeKnow,
  IconChart,
  IconMap,
  IconTarget,
  KpiStrip,
  MapPanel,
  NotEvaluatedYet,
  Panel,
  PageHero,
  ProblemCards,
  ProvenancePopover,
  ScenarioFallback,
  imageSpecOf,
  type EvidencePoint,
  type GlossaryKey,
  type KpiItem,
  type ShapeProps,
  type Shapes,
} from "../ui";
import { DEFAULT_RAMP } from "../ui/map/colours";
import { Skeleton } from "../ui/Skeleton";
import { CountyExtras, type ScenarioData } from "./where/CountyExtras";
import { PRODUCTION_KEY, fmtBushels, hashWithParam, productionUnit, useCountyTables, withProduction } from "./where/countyData";
import { metricUnit } from "./where/countyReport";
import { Limitations, MetricSwitch, TopTable, type MetricDef } from "./where/parts";

type ScenarioId = "observed" | "ssp245" | "ssp585";

const SCENARIOS: { id: ScenarioId; label: string; slug: string }[] = [
  { id: "observed", label: "Baseline", slug: SLUG.countyObserved },
  { id: "ssp245", label: "SSP245", slug: SLUG.countySsp245 },
  { id: "ssp585", label: "SSP585", slug: SLUG.countySsp585 },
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

interface ThresholdRule {
  threshold_rule: { type: string; percentile: number };
}

const pct = (v: number) => `${(v * 100).toLocaleString("en-US", { maximumFractionDigits: 1 })}%`;

function blocksFor(s: Summary, scenario: ScenarioId): SummaryBlock[] {
  if (scenario === "observed") return [s.observed_baseline];
  return Object.entries(s.scenario_models)
    .filter(([k]) => k.startsWith(`${scenario}/`))
    .map(([, b]) => b);
}

/** "8.7%" for one value, "8.7% to 12.3%" across models. */
function rangeText(vals: number[], f: (v: number) => string): string | null {
  if (vals.length === 0) return null;
  const lo = Math.min(...vals);
  const hi = Math.max(...vals);
  return lo === hi ? f(lo) : `${f(lo)} to ${f(hi)}`;
}

const manifestOf = (s: Slice<unknown>): Manifest | null => (s.status === "loading" ? null : s.manifest);
const shortRun = (m: Manifest | null) => (m ? m.run_id.slice(0, 8) : null);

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
function initialQuery(): { scenario: ScenarioId; county: string | null; compare: string | null; metric: string } {
  const q = new URLSearchParams(window.location.hash.split("?")[1]?.split("#")[0] ?? "");
  const s = q.get("scenario");
  const scenario = SCENARIOS.some((x) => x.id === s) ? (s as ScenarioId) : "observed";
  const m = q.get("metric");
  // Default measure: coverage distance, for the baseline and for both projected scenarios. It is continuous with
  // spread across all analysis counties (no zeros). Gap score is 0 for 947 of 997 counties in the baseline and for
  // most counties in the projections too, so as a first view it is mostly one pale colour. It stays selectable, and
  // a deep link such as `#/map?metric=gap_weighted` overrides this default.
  return { scenario, county: q.get("county"), compare: q.get("compare"), metric: METRIC_IDS.includes(m ?? "") ? (m as string) : DEFAULT_METRIC };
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
  const rule = useSlice(SLUG.summary, jsonContract<ThresholdRule>(["threshold_rule"]));

  const slices: Record<ScenarioId, Slice<Shapes>> = { observed: obs, ssp245: s245, ssp585: s585 };
  const [initial] = useState(initialQuery);
  const [scenario, setScenario] = useState<ScenarioId>(initial.scenario);
  const [compareId, setCompareId] = useState<ScenarioId>("ssp585");
  const [metricId, setMetricId] = useState(initial.metric);
  const [fips, setFips] = useState<string | null>(initial.county);
  const [compareFips, setCompareFips] = useState<string | null>(initial.compare);
  const [compareArmed, setCompareArmed] = useState(false);
  const tables = useCountyTables();
  const prodReady = tables.production.status === "ready";
  const prodManifest = tables.production.status === "ready" ? tables.production.manifest : null;

  const slice = slices[scenario];
  const sliceShapes = slice.status === "ready" ? slice.data : null;
  const shapes = useMemo(() => withProduction(sliceShapes, tables.productionByFips, prodReady), [sliceShapes, tables.productionByFips, prodReady]);
  const mapManifest = manifestOf(slice);
  const projected = scenario !== "observed";
  const active = SCENARIOS.find((s) => s.id === scenario) ?? SCENARIOS[0];

  const cmpScenarioId: ScenarioId = compareId !== scenario ? compareId : (SCENARIOS.find((s) => s.id !== scenario)?.id ?? "ssp245");
  const cmpSlice = slices[cmpScenarioId];
  const cmpRaw = cmpSlice.status === "ready" ? cmpSlice.data : null;
  const cmpShapes = useMemo(() => withProduction(cmpRaw, tables.productionByFips, prodReady), [cmpRaw, tables.productionByFips, prodReady]);
  const byFipsObs = useByFips(obs);
  const byFips245 = useByFips(s245);
  const byFips585 = useByFips(s585);
  const scenarioData: ScenarioData[] = [
    { id: "observed", label: "Baseline", byFips: byFipsObs, manifest: manifestOf(obs), exportId: SLUG.countyObserved },
    { id: "ssp245", label: "SSP245", byFips: byFips245, manifest: manifestOf(s245), exportId: SLUG.countySsp245 },
    { id: "ssp585", label: "SSP585", byFips: byFips585, manifest: manifestOf(s585), exportId: SLUG.countySsp585 },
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
  const metricManifest = isProduction && prodManifest ? prodManifest : mapManifest;
  const metricExport = isProduction && prodManifest ? SLUG.countyProduction : active.slug;

  const status = mapManifest
    ? `${mapManifest.evidence_type} evidence | ${active.label} | run ${shortRun(mapManifest)}`
    : "Evidence label pending";

  const kpis = kpiItems(summary, { obs, s245, s585 });

  return (
    <>
      <PageHero
        priority
        breadcrumb={[{ label: "Home", href: "#/overview" }, { label: "Climate Gap Map" }]}
        title="Climate Gap Map"
        subtitle="Where do today's maize trial locations fail to represent the climate that counties face now and under two future scenarios?"
        status={status}
        image={imageSpecOf("aerial-patchwork-fields", "100vw")}
      />

      <ProblemCards
        problem={
          <>
            Maize varieties are tested at a limited set of trial locations. A county whose climate is unlike every trial
            location is poorly covered, so the network says little about how a variety would perform there. A changing
            climate can move more counties into that position.
          </>
        }
        answers={
          <>
            Which counties are far, in climate terms, from every trial location today and under two future scenarios,
            and how much of U.S. maize production they carry. The gap score weights each county by its production.
          </>
        }
        howTo={
          <>
            Pick a <strong>Scenario</strong> and a <strong>Metric</strong>. Search for a county or choose a state to zoom,
            click a county for its profile, or use <strong>Compare scenarios</strong> to view baseline and a future
            scenario side by side.
          </>
        }
      />

      <KpiStrip label="National climate gap figures" items={kpis} />

      <Band tone="surface" label="Interactive county map" innerClassName="py-8 sm:py-10">
        <Panel
          id="county-map"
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
                label={`County ${metric.label.toLowerCase()}, ${active.label}`}
                shapes={shapes}
                valueKey={metric.id}
                valueLabel={metric.label}
                valueTerm={metric.term}
                scale={metric.id === "above_threshold" ? "linear" : "quantile"}
                unit={metric.unit}
                evidence={isProduction && prodManifest ? prodManifest.evidence_type : slice.manifest.evidence_type}
                fipsKey="region_id"
                nameKey="region_name"
                scenarios={SCENARIOS.map(({ id, label }) => ({ id, label }))}
                scenario={scenario}
                onScenarioChange={(id) => setScenario(id as ScenarioId)}
                toolbarExtra={<MetricSwitch metrics={metrics} value={metric.id} onChange={setMetricId} />}
                controlsNote={gapNote}
                zeroNote={metric.id === "gap_weighted" ? GAP_ZERO_NOTE : undefined}
                mobileHeightClass="max-sm:h-[max(420px,60svh)]"
                compareWith={{
                  shapes: cmpShapes,
                  scenario: cmpScenarioId,
                  scenarios: SCENARIOS.filter((s) => s.id !== scenario).map(({ id, label }) => ({ id, label })),
                  onScenarioChange: (id) => setCompareId(id as ScenarioId),
                }}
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
                  <CountyExtras
                    info={info}
                    tables={tables}
                    scenarios={scenarioData}
                    activeScenario={scenario}
                    compare={{ fips: compareFips, armed: compareArmed, setArmed: setCompareArmed, setFips: setCompareFips }}
                  />
                )}
                tooltipNote={metric.tooltipNote}
                propLabels={{ region_name: "County", gap_weighted: "Gap score", gap_unweighted: "Gap score (unweighted)" }}
                hideProps={["region_name", PRODUCTION_KEY]}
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

      <Band tone="alt" label="Scenario comparison and top counties" innerClassName="py-8 sm:py-10">
        <div className="grid gap-5 xl:grid-cols-2">
          <Panel
            id="scenario-comparison"
            title="Scenario comparison"
            icon={<IconChart />}
            bodyClassName="p-0 [&_figure]:rounded-none [&_figure]:border-0 [&_figure]:shadow-none"
          >
            <ScenarioChart summary={summary} />
          </Panel>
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
        </div>
      </Band>

      <HowWeKnow points={evidencePoints(summary, rule, { obs, s245 })} />

      <Limitations />
    </>
  );
}

function kpiItems(
  summary: Slice<Summary>,
  slices: { obs: Slice<Shapes>; s245: Slice<Shapes>; s585: Slice<Shapes> },
): KpiItem[] {
  const ready = summary.status === "ready" ? summary : null;
  const src = ready ? `summary_metrics.json, run ${shortRun(ready.manifest)}` : undefined;
  const evidenceOf = (s: Slice<unknown>) => (s.status === "ready" ? { evidence_type: s.manifest.evidence_type } : null);
  const range = (id: ScenarioId) => (ready ? rangeText(blocksFor(ready.data, id).map((b) => b.share_above_weighted), pct) : null);
  return [
    {
      label: "Above threshold, baseline",
      term: "coverage_threshold",
      value: ready ? pct(ready.data.observed_baseline.share_above_weighted) : null,
      unit: "of production-weighted counties",
      source: src,
      manifest: evidenceOf(slices.obs),
    },
    {
      label: "Above threshold, SSP245",
      term: "coverage_threshold",
      value: range("ssp245"),
      unit: "range across climate models",
      source: src,
      manifest: evidenceOf(slices.s245),
    },
    {
      label: "Above threshold, SSP585",
      term: "coverage_threshold",
      value: range("ssp585"),
      unit: "range across climate models",
      source: src,
      manifest: evidenceOf(slices.s585),
    },
    {
      label: "Counties scored",
      term: "production_weight",
      value: ready ? ready.data.observed_baseline.n_regions : null,
      unit: "counties",
      source: src,
      manifest: ready ? { evidence_type: ready.manifest.evidence_type } : null,
    },
    {
      label: "Coverage threshold",
      term: "coverage_threshold",
      value: ready ? fmt(ready.data.threshold) : null,
      unit: "standardized units",
      source: src,
      manifest: ready ? { evidence_type: ready.manifest.evidence_type } : null,
    },
  ];
}

function evidencePoints(
  summary: Slice<Summary>,
  rule: Slice<ThresholdRule>,
  slices: { obs: Slice<Shapes>; s245: Slice<Shapes> },
): EvidencePoint[] {
  const obsM = slices.obs.status === "ready" ? slices.obs.manifest : null;
  const projM = slices.s245.status === "ready" ? slices.s245.manifest : null;
  const percentile = rule.status === "ready" ? rule.data.threshold_rule.percentile : null;
  const threshold = summary.status === "ready" ? fmt(summary.data.threshold) : null;
  return [
    {
      text: (
        <>
          <strong>Data sources.</strong> Observed baseline climate comes from Daymet, projected change from LOCA2, trial
          sites from the G2F network and production weights from USDA NASS corn-for-grain.
        </>
      ),
      evidence: obsM?.evidence_type ?? null,
      provenance: obsM ? <ProvenancePopover manifest={obsM} exportId={SLUG.countyObserved} /> : undefined,
    },
    {
      text:
        percentile !== null && threshold !== null ? (
          <>
            <strong>Threshold method.</strong> A county is poorly covered when its climate distance to the nearest trial
            location exceeds {threshold} standardized units, the {percentile}th percentile of historical county distances.
          </>
        ) : (
          <>
            <strong>Threshold method.</strong> Not evaluated yet.
          </>
        ),
      evidence: summary.status === "ready" ? summary.manifest.evidence_type : null,
      provenance: summary.status === "ready" ? <ProvenancePopover manifest={summary.manifest} exportId={SLUG.summary} /> : undefined,
    },
    {
      text: (
        <>
          <strong>Delta method.</strong> Future climate is the observed baseline plus the modelled change for each county
          and month{projM?.period ? `, for ${projM.period}` : ""}. Two climate models and two pathways are shown.
        </>
      ),
      evidence: projM?.evidence_type ?? null,
      provenance: projM ? <ProvenancePopover manifest={projM} exportId={SLUG.countySsp245} /> : undefined,
    },
    {
      text: (
        <>
          <strong>Evidence labels.</strong> The baseline is labelled observed and every future scenario is labelled
          projected: a scenario, not an observation. Full methods are in <code>docs/showcase_methods.md</code>.
        </>
      ),
      evidence: projM?.evidence_type ?? null,
    },
  ];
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
