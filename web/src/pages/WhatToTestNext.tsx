import { STEP_RAMP_COLOURS } from "../ui/map/colours";
import { lazy, Suspense, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import type { EChartsCoreOption } from "echarts/core";
import { distinct, fmt, num } from "../data/csv";
import { SLUG, useCovBudget } from "../data/exports";
import { geoContract, useSlice } from "../data/useSlice";
import { Band } from "../ui/Layout";
import { ChartPanel } from "../ui/ChartPanel";
import { IconAlert } from "../ui/icons";
import { InfoTip, Term } from "../ui/InfoTip";
import { LimitationsPanel } from "../ui/Panels";
import { MapPanel, type ShapeProps, type Shapes } from "../ui/MapPanel";
import { NotEvaluatedYet } from "../components/NotEvaluatedYet";
import { Panel } from "../ui/Panel";
import { ProvenancePopover } from "../ui/ProvenancePopover";
import { SectionHeader } from "../ui/SectionHeader";
import { Takeaway } from "../ui/Takeaway";
import { ToolHeader } from "../ui/ToolHeader";
import { BudgetSlider } from "./next/BudgetSlider";
import { Candidates } from "./next/Candidates";
import { Retrospective } from "./next/Retrospective";
import { Skeleton } from "../ui/Skeleton";
import { Choice } from "./next/PlannerControls";
import { GapPanel } from "./next/GapPanel";
import { FirstPick } from "./next/FirstPick";
import { CountyInPlan, countyFromHash } from "./next/CountyInPlan";
import { usePlanner } from "./next/usePlanner";
import { SameScaleComparison } from "./next/SameScaleComparison";
import { horizonLabel, reductionSentence, type PlanResult } from "./next/plan";
import { downloadText } from "./where/countyReport";
import { keyString } from "../data/keyed";
import {
  assumptionsContract,
  MATCHED_SLUG,
  matchedContract,
  pct,
  SELECTION_SLUG,
  selectedContract,
  STRATEGY_ORDER,
  styleOf,
} from "./next/data";
import { countyContract, DetailRow, esc, HypotheticalBadge, scrollIntoViewSoft, withPlotValue } from "./select/parts";

// Loaded when the comparison section is first opened.
const PairedComparison = lazy(() => import("./next/PairedComparison"));

/** `?tab=` values. "ranked" is the plan itself; the others open the matching optional section below it. */
const TAB_IDS = ["ranked", "coverage", "costs", "past", "table"] as const;

// Selection order: step 1 is the darkest forest, later steps fade to a pale gold.
const STEP_RAMP = STEP_RAMP_COLOURS;

/** CSV of the selected plan: one row per county in selection order, read from the PlanResult. */
function planCsv(plan: PlanResult): string {
  const q = (v: string) => (/[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v);
  const head = ["plan_key", "pathway", "cost_assumption", "budget", "step", "region_id", "region_name", "state", "candidate_cost", "marginal_gain", "cumulative_coverage"];
  const lines = plan.greedy.steps.map((s) =>
    [keyString(plan.key), plan.key.pathway, plan.key.cost, String(plan.key.level), String(s.step), s.regionId, s.regionName, s.state, s.candidateCost ?? "", s.marginalGain ?? "", s.cumulativeCoverage ?? ""]
      .map((v) => q(String(v)))
      .join(","),
  );
  // Header comment lines (Requirements 4.7, 12.1, 12.3): a "#" line each, before the column header row.
  const meta = [
    `# ${horizonLabel()}`,
    `# pathway: ${plan.key.pathway}`,
    `# cost_assumption: ${plan.key.cost} (hypothetical)`,
    `# budget: ${plan.key.level} hypothetical relative units`,
    `# period: ${plan.period ?? "not stated"}`,
    "# evidence_label: SIMULATED",
    `# run_id: ${plan.key.run}`,
    "# Each county is represented by its projected mid-century climate. Not a recommendation for next-season field placement.",
  ];
  return [...meta, head.join(","), ...lines].join("\n") + "\n";
}
/** The Trial Planner (route #/planner): where would a limited budget of new trials close the most climate gap. */
export function WhatToTestNext() {
  const cov = useCovBudget();
  const matched = useSlice(MATCHED_SLUG, matchedContract);
  const sel = useSlice(SLUG.selected, selectedContract);
  const geo245 = useSlice(SELECTION_SLUG.ssp245, countyContract);
  const geo585 = useSlice(SELECTION_SLUG.ssp585, countyContract);
  const trials = useSlice(SLUG.trials, geoContract(["location_id"]));
  const assumptions = useSlice(SLUG.assumptions, assumptionsContract);

  const [overlay, setOverlay] = useState<"selected" | "trials">("selected");
  const [fips, setFips] = useState<string | null>(null);
  // ?county= carried from the map county profile.
  const [carriedCounty] = useState(() => countyFromHash(window.location.hash));
  // A ?cost= deep link opens the advanced cost disclosure.
  const [costOpen, setCostOpen] = useState(() => /[?&]cost=/.test(window.location.hash));
  const mapAnchor = useRef<HTMLDivElement>(null);
  const covRows = cov.status === "ready" ? cov.data.rows : [];
  const {
    tab, pathways, costs, budgets, activePathway, activeCost, idx, budget, ready, setPathway, setCost, setBudgetIdx, resolution,
  } = usePlanner({
    tabIds: TAB_IDS,
    covRows,
    matchedRows: matched.status === "ready" ? matched.data.rows : null,
    selectionRows: sel.status === "ready" ? sel.data.rows : null,
    manifest: matched.status === "ready" ? matched.manifest : null,
    assumptions: assumptions.status === "ready" ? assumptions.data : null,
  });
  const cell = (r: Record<string, string>) => r.pathway === activePathway && r.cost_assumption === activeCost?.name;

  // Coverage versus budget lines and the random 5th to 95th percentile band.
  const lines = useMemo(() => {
    if (!ready) return null;
    const strategies = STRATEGY_ORDER.filter((s) => covRows.some((r) => r.strategy === s)).concat(
      distinct(covRows, "strategy").filter((s) => !STRATEGY_ORDER.includes(s)),
    );
    const frac = (s: string, b: number) => {
      const r = covRows.find((x) => cell(x) && x.strategy === s && Number(x.budget) === b);
      return r ? num(r.coverage_fraction_of_baseline_distance) : null;
    };
    const band =
      matched.status === "ready"
        ? budgets.map((b) => {
            const r = matched.data.rows.find((x) => cell(x) && x.strategy === "random" && Number(x.budget) === b);
            const base = num(r?.baseline_weighted_distance);
            const p5 = num(r?.coverage_p5);
            const p95 = num(r?.coverage_p95);
            return base && p5 !== null && p95 !== null ? { lo: p5 / base, hi: p95 / base } : null;
          })
        : budgets.map(() => null);
    return { strategies, byStrategy: Object.fromEntries(strategies.map((s) => [s, budgets.map((b) => frac(s, b))])), band };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, covRows, matched, budgets, activePathway, activeCost?.name]);

  const option = useMemo<EChartsCoreOption | null>(() => {
    if (!lines) return null;
    const P = (v: number | null) => (v === null ? null : +(v * 100).toPrecision(4));
    const hasBand = lines.band.some((b) => b !== null);
    const bandName = "Random picks, 5th to 95th percentile";
    const series: unknown[] = [];
    if (hasBand) {
      series.push(
        { name: "band-base", type: "line", stack: "band", silent: true, symbol: "none", lineStyle: { opacity: 0 }, tooltip: { show: false }, data: lines.band.map((b) => (b ? P(b.lo) : null)) },
        { name: bandName, type: "line", stack: "band", silent: true, symbol: "none", lineStyle: { opacity: 0 }, areaStyle: { color: "#4a5a52", opacity: 0.16 }, data: lines.band.map((b) => (b ? P(b.hi - b.lo) : null)) },
      );
    }
    for (const s of lines.strategies) {
      const st = styleOf(s);
      series.push({
        name: st.short,
        type: "line",
        symbol: "circle",
        symbolSize: 7,
        lineStyle: { width: s === "greedy" ? 3.5 : 2, type: s === "random" ? "dashed" : "solid", color: st.color },
        itemStyle: { color: st.color },
        z: s === "greedy" ? 5 : 3,
        data: lines.byStrategy[s].map((v, i) => ({
          value: P(v),
          ...(i === idx ? { symbolSize: 14, itemStyle: { color: st.color, borderColor: "#ffffff", borderWidth: 2.5 } } : {}),
        })),
        ...(s === "greedy"
          ? {
              markLine: {
                silent: true,
                symbol: "none",
                lineStyle: { type: "dashed", color: "#7a5f0e", width: 1.5 },
                label: { formatter: "Chosen budget", color: "#7a5f0e", fontSize: 11, position: "insideEndTop" },
                data: [{ xAxis: String(budgets[idx]) }],
              },
            }
          : {}),
      });
    }
    return {
      legend: { data: [...lines.strategies.map((s) => styleOf(s).short), ...(hasBand ? [bandName] : [])], top: 0 },
      grid: { left: 56, right: 28, top: 56, bottom: 56, containLabel: true },
      tooltip: {
        trigger: "axis",
        confine: true,
        formatter: (p: unknown) => {
          const first = (p as Array<{ dataIndex: number }>)[0];
          const i = first?.dataIndex ?? 0;
          const rows = lines.strategies
            .map((s) => {
              const v = lines.byStrategy[s][i];
              return `<div><span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:${styleOf(s).color};margin-right:6px"></span>${esc(styleOf(s).short)}: <b>${esc(v === null ? "no value" : fmt(v * 100))}</b> %</div>`;
            })
            .join("");
          const b = lines.band[i];
          const range = b ? `<div style="color:#4a5a52">Random 5th to 95th percentile: ${esc(fmt(b.lo * 100))} to ${esc(fmt(b.hi * 100))} %</div>` : "";
          return `<div style="font:13px/1.45 system-ui,sans-serif"><div><b>Budget ${esc(budgets[i])}</b> (hypothetical relative units)</div>${rows}${range}<div style="margin-top:4px;color:#4a5a52">Evidence: SIMULATED</div></div>`;
        },
      },
      xAxis: { type: "category", data: budgets.map(String), boundaryGap: false },
      yAxis: { type: "value", min: 0, axisLabel: { formatter: "{value}%" } },
      series,
    } as EChartsCoreOption;
  }, [lines, idx, budgets]);

  const atBudget = useMemo(
    () => covRows.filter((r) => cell(r) && Number(r.budget) === budget),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [covRows, activePathway, activeCost?.name, budget],
  );

  // How many pathway x cost x budget cells have greedy above the random 95th percentile.
  const cells = useMemo(() => {
    if (matched.status !== "ready") return null;
    const rows = matched.data.rows;
    let total = 0;
    let above = 0;
    for (const r of rows.filter((x) => x.strategy === "random")) {
      const p95 = num(r.coverage_p95);
      const g = rows.find(
        (x) => x.strategy === "greedy" && x.pathway === r.pathway && x.cost_assumption === r.cost_assumption && x.budget === r.budget,
      );
      const gv = num(g?.coverage);
      if (p95 === null || gv === null) continue;
      total += 1;
      if (gv > p95) above += 1;
    }
    return total > 0 ? { above, total } : null;
  }, [matched]);

  const valueAt = (s: string) => num(atBudget.find((r) => r.strategy === s)?.coverage_fraction_of_baseline_distance);
  const covManifest = cov.status === "ready" ? cov.manifest : null;

  // One PlanResult feeds the cards, chart, map, table and download (Requirement 4.2).
  const plan = resolution?.status === "ready" ? resolution.plan : null;
  const planKeyStr = plan ? keyString(plan.key) : undefined;
  // Map of the selected counties.
  const geoSlice = activePathway === "ssp585" ? geo585 : geo245;
  const geoSlug = SELECTION_SLUG[activePathway === "ssp585" ? "ssp585" : "ssp245"];
  const stepKey = plan ? `step_${plan.key.cost}_b${plan.key.level}` : "";
  const shapes = geoSlice.status === "ready" ? geoSlice.data : null;
  const hasStep = !!shapes && shapes.features.some((f) => typeof f.properties?.[stepKey] === "number");
  const plotShapes = useMemo<Shapes | null>(
    () =>
      shapes && hasStep
        ? withPlotValue(shapes, (p) => (typeof p[stepKey] === "number" ? (p[stepKey] as number) : null))
        : null,
    [shapes, hasStep, stepKey],
  );
  // Rows of the selected plan, in selection order. The map, table and download all read these.
  const picked = useMemo(() => (plan ? plan.greedy.steps.map((s) => s.row) : []), [plan]);
  const points = useMemo<Shapes | null>(() => {
    if (overlay === "trials") {
      return trials.status === "ready"
        ? ({
            type: "FeatureCollection",
            features: trials.data.map((f) => ({ type: "Feature", geometry: f.geometry, properties: f.properties })),
          } as unknown as Shapes)
        : null;
    }
    const feats = picked.flatMap((r) => {
      const lat = num(r.lat);
      const lon = num(r.lon);
      return lat === null || lon === null
        ? []
        : [{ type: "Feature", geometry: { type: "Point", coordinates: [lon, lat] }, properties: { region_id: r.region_id, step: Number(r.step) } }];
    });
    return feats.length > 0 ? ({ type: "FeatureCollection", features: feats } as unknown as Shapes) : null;
  }, [overlay, trials, picked]);

  const renderDetail = (p: ShapeProps) => {
    const r = picked.find((x) => x.region_id === String(p.region_id));
    return r ? (
      <dl className="m-0 grid gap-1.5">
        <DetailRow label="State" value={r.state} />
        <DetailRow label="Chosen at step" value={r.step} />
        <DetailRow label="Cost (hypothetical)" value={fmt(num(r.candidate_cost))} />
        <DetailRow label="Marginal gain" term="marginal_gain" value={fmt(num(r.marginal_gain))} />
        <DetailRow label="Coverage so far" value={fmt(num(r.cumulative_coverage))} />
        <DetailRow label="Operational status" value={r.operational_status} />
      </dl>
    ) : (
      <p className="m-0 text-sm text-ink-500">
        Not selected at this pathway, cost and budget.
      </p>
    );
  };

  const newStateMultiplier = assumptions.status === "ready" ? assumptions.data.cost_structure?.new_state_multiplier : undefined;
  const costLabel = (c: { name: string; value: number }) => `${c.name[0].toUpperCase()}${c.name.slice(1)} (x${fmt(c.value)})`;
  const greedyVal = valueAt("greedy");
  const randomVal = valueAt("random");

  const pickCounty = (id: string) => {
    setFips(id);
    // Beside the map from 1280 px; below that the map is above the list, so bring it into view.
    if (!window.matchMedia?.("(min-width: 1280px)").matches) scrollIntoViewSoft(mapAnchor.current);
  };

  const budgetTable = {
    caption: `Coverage closed by budget, ${activePathway.toUpperCase()}, ${activeCost?.name ?? ""} cost (hypothetical)`,
    columns: ["Budget (hypothetical units)", ...(lines?.strategies.map((s) => `${styleOf(s).short} (share)`) ?? []), "Random 5th pct", "Random 95th pct"],
    rows: lines
      ? budgets.map((b, i) => [
          b,
          ...lines.strategies.map((s) => lines.byStrategy[s][i]),
          lines.band[i]?.lo ?? null,
          lines.band[i]?.hi ?? null,
        ])
      : [],
  };

  const pathwayLabel = sspCode(activePathway);
  return (
    <>
      <ToolHeader
        image="aerial-patchwork-fields"
        copyLink
        question="Where could new trials help?"
        instruction="Pick a climate pathway and a budget. The page shows which counties would add the most new climate coverage."
        chips={[{ label: "SIMULATED" }, { label: "2041–2060 network", kind: "horizon" }, { label: "Hypothetical costs" }]}
      >
        {cov.status === "loading" ? (
          <Skeleton label="precomputed scenarios" height="8rem" />
        ) : cov.status === "unavailable" || !ready ? (
          <NotEvaluatedYet label="coverage versus budget" reason="The data for this slice is unavailable." />
        ) : (
          <div id="plan" data-tour="plan" className="grid w-full gap-6 md:grid-cols-2 xl:grid-cols-[1fr_1.2fr_1.3fr] xl:gap-8">
            <Choice
              legend="Climate pathway"
              term="scenario"
              options={pathways.map((p) => ({ value: p, label: sspCode(p) }))}
              value={activePathway}
              onChange={(v) => {
                setPathway(v);
                setFips(null);
              }}
            />
            <BudgetSlider
              levels={budgets}
              index={idx}
              onChange={(i) => {
                setBudgetIdx(i);
                setFips(null);
              }}
            />
            <div className="grid content-start gap-2" data-testid="cost-default">
              <p className="m-0 text-sm font-bold text-ink-700">
                Cost assumption <HypotheticalBadge />
              </p>
              <p className="m-0 text-sm text-ink-700" data-testid="cost-named">
                <strong>{costLabel(activeCost)}</strong>, hypothetical. Cost per site-year in relative units.
              </p>
              <p className="m-0 text-xs text-ink-500" data-testid="multiplier-note">
                Counties in a state without a recorded trial cost {newStateMultiplier !== undefined ? `x${fmt(newStateMultiplier)}` : "more"} the
                amount above (hypothetical). Trial states come from the nearest trial point to each county centroid.
              </p>
              <details
                className="rounded-md border border-border bg-ivory px-3 py-2"
                open={costOpen}
                onToggle={(e) => setCostOpen((e.currentTarget as HTMLDetailsElement).open)}
              >
                <summary className="cursor-pointer text-sm font-semibold text-forest focus-visible:outline-3 focus-visible:outline-gold-600">
                  Advanced: compare cost assumptions
                </summary>
                <div className="mt-2">
                  <Choice
                    legend="Cost assumption"
                    options={costs.map((c) => ({ value: c.name, label: costLabel(c) }))}
                    value={activeCost.name}
                    onChange={(v) => {
                      setCost(v);
                      setFips(null);
                    }}
                    hint="Cost per site-year in hypothetical relative units. The multiplier is in brackets."
                  />
                </div>
              </details>
            </div>
          </div>
        )}
      </ToolHeader>
      {plan ? (
        <Band tone="surface" label="The result" innerClassName="py-3">
          <div className="grid gap-2">
            <div data-plan-view="horizon" className="m-0 rounded-md border border-border bg-ivory px-3 py-2 text-sm text-ink-700">
              <p className="m-0 font-semibold">{horizonLabel()}</p>
              <p className="m-0">
                Each candidate county is represented by its projected mid-century climate ({plan.period ?? "2041-2060"}). This is not a
                recommendation for next-season field placement.
              </p>
            </div>
            <p className="m-0 text-base text-ink-900" aria-live="polite">
              Spending <strong>{plan.greedy.spend.toFixed(1)}</strong> of the <strong>{budget}</strong> hypothetical budget units selects{" "}
              <strong>{plan.greedy.nSelected}</strong> {plan.greedy.nSelected === 1 ? "county" : "counties"} ({pathwayLabel}, {activeCost.name} cost).
            </p>
            <p data-plan-key={planKeyStr} className="m-0 text-sm text-ink-700">{reductionSentence(plan.greedy.fraction, pathwayLabel)}</p>
          </div>
        </Band>
      ) : null}
      {plan ? <FirstPick plan={plan} /> : null}
        {plan && carriedCounty ? <CountyInPlan fips={carriedCounty} plan={plan} selection={shapes} /> : null}
      {ready ? (
        <Band tone="surface" id="selected" labelledBy="selected-title" innerClassName="py-6 sm:py-8">
          <div className="grid min-w-0 gap-6">
            <SectionHeader
              id="selected-title"
              eyebrow="One plan, three views: map, ranked list, download"
              title="Selected counties"
              lede={
                  <>
                    Counties are chosen one at a time, each adding the most new coverage per{" "}
                    <HypotheticalBadge>hypothetical</HypotheticalBadge> cost. The map shades them by selection order,
                    darkest first.
                  </>
              }
              actions={geoSlice.status === "ready" ? <ProvenancePopover manifest={geoSlice.manifest} exportId={geoSlug} /> : undefined}
            />
            <div role="note" className="flex items-start gap-3 rounded-[10px] border border-risk-3/50 border-l-4 border-l-risk-3 bg-[#fbf7ec] px-4 py-3 text-sm leading-relaxed">
              <IconAlert className="mt-0.5 size-5 shrink-0 text-risk-3" />
              <p className="m-0">
                <strong>Feasibility.</strong> These are <Term k="candidate_region">climate candidates</Term>. Land, cooperators and logistics
                are not assessed.
              </p>
            </div>

            <div ref={mapAnchor} className="grid min-w-0 scroll-mt-20 gap-5">
              <Panel
                id="selection-map"
                title="Selection map"
                level={3}
                flush
                footer="White counties are outside the analysis. Tan counties are in the analysis but were not chosen at this setting. Markers show the selected counties, or the existing trial locations if you switch the marker option."
              >
                {geoSlice.status === "loading" ? (
                  <Skeleton label="selected counties" height="22rem" />
                ) : geoSlice.status === "unavailable" ? (
                  <div className="p-4">
                    <NotEvaluatedYet label={`selected counties, ${activePathway.toUpperCase()}`} reason="The data for this pathway is unavailable." />
                  </div>
                ) : !plotShapes ? (
                  <div className="p-4">
                    <NotEvaluatedYet label={`selection for ${activePathway.toUpperCase()}, ${activeCost?.name} cost, budget ${budget}`} />
                  </div>
                ) : (
                  <div className="grid gap-3 p-2 sm:p-3">
                    <div className="px-1 pt-1">
                      <Choice
                        legend="Mark on the map"
                        options={[
                          { value: "selected", label: "Selected counties" },
                          { value: "trials", label: "Existing trial locations" },
                        ]}
                        value={overlay}
                        onChange={(v) => setOverlay(v as "selected" | "trials")}
                      />
                    </div>
                    <div data-plan-view="map" data-plan-key={planKeyStr}>
                    <MapPanel
                      tableAlt={false}
                      label={`Selected counties, ${activePathway.toUpperCase()}, ${activeCost?.name} cost, budget ${budget}`}
                      shapes={plotShapes}
                      valueKey="plot_value"
                      valueLabel="Selection order"
                      unit="step (1 = chosen first)"
                      evidence={geoSlice.manifest.evidence_type}
                      fipsKey="region_id"
                      nameKey="region_name"
                      hideScenarioPicker
                      points={points}
                      pointsLabel={overlay === "selected" ? "Selected-county markers" : "G2F trial locations"}
                      selectedFips={fips}
                      onSelect={(f) => setFips(f)}
                      renderDetail={renderDetail}
                      formatValue={(v) => String(Math.round(v))}
                      ramp={STEP_RAMP}
                      heightClass="h-[30rem] sm:h-[36rem] xl:h-[40rem]"
            mobileHeightClass="max-sm:h-[max(420px,60svh)]"
                    />
                    </div>
                  </div>
                )}
              </Panel>

              <Panel
                id="selected-counties"
                title="Selected candidate counties, in order"
                level={3}
                flush
                actions={
                  <span className="flex flex-wrap items-center gap-1 text-xs text-ink-500">
                    <span data-plan-view="selection-period">{horizonLabel()}, period {plan?.period ?? "2041-2060"}</span>
                    <HypotheticalBadge>Costs hypothetical</HypotheticalBadge>
                  </span>
                }
                footer={
                  picked.length > 0
                    ? `Select a county to zoom the map. Climate-suitability candidates only (label ${picked[0].label}; operational status ${picked[0].operational_status}).`
                    : "Select a county to zoom the map."
                }
              >
                {sel.status === "loading" ? (
                  <Skeleton label="selection table" height="14rem" />
                ) : sel.status === "unavailable" || picked.length === 0 ? (
                  <div className="p-4">
                    <NotEvaluatedYet label="selected-county table for this setting" />
                  </div>
                ) : (
                  <div data-plan-view="table" data-plan-key={planKeyStr}>
                    <div className="hidden max-h-[30rem] overflow-y-auto md:block">
                      <table className="w-full table-fixed border-collapse text-sm">
                        <caption className="sr-only">Selected candidate counties in selection order (costs hypothetical)</caption>
                        <thead className="sticky top-0 bg-ivory text-left text-[0.7rem] uppercase tracking-wider text-ink-500">
                          <tr>
                            <th scope="col" className="w-12 px-3 py-2 text-right">Step</th>
                            <th scope="col" className="px-2 py-2">County</th>
                            <th scope="col" className="w-32 px-2 py-2 text-right">Cost</th>
                            <th scope="col" className="w-32 px-2 py-2 text-right">
                              <span className="inline-flex items-center">
                                Gain
                                <InfoTip term="marginal_gain" />
                              </span>
                            </th>
                            <th scope="col" className="w-32 px-3 py-2 text-right">Total</th>
                          </tr>
                        </thead>
                        <tbody>
                          {picked.map((r) => (
                            <tr key={`${r.step}-${r.region_id}`} className={`border-t border-border-soft ${fips === r.region_id ? "bg-gold-100" : ""}`}>
                              <td className="px-3 py-2 text-right font-bold tabular-nums text-forest">{r.step}</td>
                              <td className="px-2 py-2">
                                <button
                                  type="button"
                                  aria-pressed={fips === r.region_id}
                                  onClick={() => pickCounty(r.region_id)}
                                  className="cursor-pointer border-0 bg-transparent p-0 text-left font-semibold text-forest underline-offset-2 hover:underline focus-visible:outline-3 focus-visible:outline-gold-600"
                                >
                                  {r.region_name}, {r.state}
                                </button>
                              </td>
                              <td className="px-2 py-2 text-right tabular-nums">{fmt(num(r.candidate_cost))}</td>
                              <td className="px-2 py-2 text-right tabular-nums">{fmt(num(r.marginal_gain))}</td>
                              <td className="px-3 py-2 text-right tabular-nums">{fmt(num(r.cumulative_coverage))}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    <ol className="m-0 grid list-none gap-0 p-0 md:hidden" aria-label="Selected candidate counties in selection order">
                      {picked.map((r) => (
                        <li key={`${r.step}-${r.region_id}`} className={`border-b border-border-soft last:border-b-0 ${fips === r.region_id ? "bg-gold-100" : ""}`}>
                          <button
                            type="button"
                            aria-pressed={fips === r.region_id}
                            onClick={() => pickCounty(r.region_id)}
                            className="flex w-full cursor-pointer items-start gap-3 border-0 bg-transparent px-4 py-3 text-left focus-visible:outline-3 focus-visible:outline-gold-600"
                          >
                            <span className="inline-flex size-9 shrink-0 items-center justify-center rounded-md bg-forest text-sm font-bold tabular-nums text-white">
                              {r.step}
                            </span>
                            <span className="min-w-0 flex-1">
                              <span className="block text-sm font-bold text-forest">
                                {r.region_name}, {r.state}
                              </span>
                              <span className={`mt-1 grid gap-2 text-xs text-ink-500 grid-cols-3`}>
                                <span>
                                    Cost
                                    <b className="block text-sm font-semibold tabular-nums text-ink-900">{fmt(num(r.candidate_cost))}</b>
                                  </span>
                                <span>
                                  Gain
                                  <b className="block text-sm font-semibold tabular-nums text-ink-900">{fmt(num(r.marginal_gain))}</b>
                                </span>
                                <span>
                                  Total
                                  <b className="block text-sm font-semibold tabular-nums text-ink-900">{fmt(num(r.cumulative_coverage))}</b>
                                </span>
                              </span>
                            </span>
                          </button>
                        </li>
                      ))}
                    </ol>
                  </div>
                )}
              </Panel>
              {plan ? (
                <p className="m-0">
                  <button
                    type="button"
                    data-plan-view="download"
                    data-plan-key={planKeyStr}
                    onClick={() => downloadText(`planner-${plan.key.pathway}-${plan.key.cost}-b${plan.key.level}.csv`, planCsv(plan))}
                    className="inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-md border border-border bg-ivory px-3 py-1 text-sm font-semibold text-forest hover:bg-forest-100 focus-visible:outline-3 focus-visible:outline-gold-600 sm:min-h-9"
                  >
                    Download plan CSV
                  </button>
                  <span data-plan-view="download-note" className="ml-2 text-xs text-ink-500">
                    {horizonLabel()}, period {plan.period ?? "2041-2060"}, <HypotheticalBadge>cost hypothetical</HypotheticalBadge>
                  </span>
                </p>
              ) : null}
            </div>

          </div>
        </Band>
      ) : null}
      <div data-slot="same-scale-comparison">{plan ? <SameScaleComparison plan={plan} planKey={planKeyStr} /> : null}</div>
      <Band tone="alt" label="Optional detail" innerClassName="py-4 sm:py-5">
        <div data-tour="planner-tabs" className="grid gap-3">
          <p className="m-0 text-sm text-ink-700">Optional detail about this plan. Each section opens on demand, or from a <code>?tab=</code> link.</p>
          <Optional id="opt-coverage" title="Alternative strategies" hint="How other rules compare, and the gain at each budget" forced={tab === "coverage"}>
      {ready && option ? (
        <Band tone="alt" id="coverage" labelledBy="coverage-title" innerClassName="py-6 sm:py-8">
          <div className="grid min-w-0 gap-6">
            <SectionHeader
              id="coverage-title"
              eyebrow="Compare strategies"
              title="How much of the gap does each strategy close?"
              lede={
                <>
                  Each line is the share of the baseline climate distance that a strategy closes as the budget grows (
                  <Term k="coverage_fraction">coverage fraction</Term>). Higher means more of the gap is covered.
                </>
              }
              actions={covManifest ? <ProvenancePopover manifest={covManifest} exportId={SLUG.covBudget} /> : undefined}
            />
            <div data-plan-view="chart" data-plan-key={planKeyStr}>
            <ChartPanel
              title={`Coverage closed by budget, ${activePathway.toUpperCase()}, ${activeCost.name} cost`}
              description={`Line chart of the share of baseline weighted climate distance closed, against budget in hypothetical relative units, for greedy selection, equal spread by state, coverage only and the random average with a 5th to 95th percentile band. The chosen budget of ${budget} is marked. Evidence label SIMULATED.`}
              option={option}
              evidence="SIMULATED"
              unit="% of baseline distance closed"
              xTitle="Budget (hypothetical relative units)"
              yTitle="Coverage closed (% of baseline distance)"
              height={380}
              table={budgetTable}
              actions={<HypotheticalBadge>Costs hypothetical</HypotheticalBadge>}
            />
            </div>
            <p className="m-0 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-500">
              {STRATEGY_ORDER.map((s) => (
                <span key={s} className="inline-flex items-center">
                  {styleOf(s).short}
                  <InfoTip term={styleOf(s).term} />
                </span>
              ))}
            </p>
            {cells ? (
              <Takeaway
                template="Greedy selection closed more of the gap than the 95th percentile of random picks in {x} of {y} combinations of pathway, cost and budget. At the chosen setting it closed {g}, against {r} for the random average."
                values={{ x: cells.above, y: cells.total, g: pct(greedyVal), r: pct(randomVal) }}
              />
            ) : null}
          </div>
        </Band>
      ) : null}

          </Optional>
          <Optional id="opt-table" title="All candidate counties" hint="Full table and download" forced={tab === "table"}>
            <Candidates />
          </Optional>
          <Optional id="opt-costs" title="Cost assumptions and marginal gains" hint="What was assumed, and what each pick adds (hypothetical)" forced={tab === "costs"}>
      {assumptions ? (
      <Band tone="surface" id="assumptions" labelledBy="assumptions-title" innerClassName="py-6 sm:py-8">
        <div className="grid min-w-0 gap-6">
          <SectionHeader
            id="assumptions-title"
            eyebrow="What if costs differ?"
            title="Assumptions behind the simulation"
            lede={
              <>
                Change the cost assumption and budget above the tabs to test other settings. The simulation is only as good as
                its inputs, so the stated assumptions are listed here, read from the export. Every cost and budget is{" "}
                <HypotheticalBadge>hypothetical</HypotheticalBadge>.
              </>
            }
            actions={assumptions.status === "ready" ? <ProvenancePopover manifest={assumptions.manifest} exportId={SLUG.assumptions} /> : undefined}
          />
          <div className="grid min-w-0 gap-5">
            <GapPanel />
            <Panel title="Assumptions" level={3} flush>
              {assumptions.status === "loading" ? (
                <Skeleton label="assumptions" height="10rem" />
              ) : assumptions.status === "unavailable" ? (
                <div className="p-4">
                  <NotEvaluatedYet label="allocation assumptions" />
                </div>
              ) : (
                <dl className="m-0 text-sm">
                  <Fact label="Decision unit" term="decision_unit" value={assumptions.data.decision_unit.replace("_", " ")} />
                  <Fact label="Budget levels (hypothetical)" term="budget" value={assumptions.data.budget_levels.join(", ")} />
                  <Fact
                    label="Cost assumptions (hypothetical)"
                    term="hypothetical_cost"
                    value={Object.entries(assumptions.data.cost_assumptions)
                      .map(([k, v]) => `${k} x${fmt(v.value)}`)
                      .join(", ")}
                  />
                  {assumptions.data.cost_structure?.new_state_multiplier !== undefined ? (
                    <Fact
                      label="Extra cost multiplier, states without a trial (hypothetical)"
                      value={`x${fmt(assumptions.data.cost_structure.new_state_multiplier)}`}
                    />
                  ) : null}
                  {assumptions.data.candidate_pool ? (
                    <Fact
                      label="Candidate counties per pathway"
                      term="candidate_region"
                      value={Object.entries(assumptions.data.candidate_pool)
                        .map(([k, v]) => `${k.toUpperCase()}: ${v.n_candidates}`)
                        .join(", ")}
                    />
                  ) : null}
                  {assumptions.data.trial_locations !== undefined ? (
                    <Fact label="Existing trial locations" term="trial_location" value={String(assumptions.data.trial_locations)} />
                  ) : null}
                  {assumptions.data.random_baseline_seeds !== undefined ? (
                    <Fact label="Random draws per setting" term="random_baseline" value={String(assumptions.data.random_baseline_seeds)} />
                  ) : null}
                  {assumptions.data.genotype_aware_extension ? (
                    <Fact label="Variety-by-site extension" value={assumptions.data.genotype_aware_extension} />
                  ) : null}
                </dl>
              )}
            </Panel>
          </div>
        </div>
      </Band>
      ) : null}

          </Optional>
          <Optional id="opt-past" title="Past-season validation" hint="Would this rule have worked in earlier seasons?" forced={tab === "past"}>
            <Retrospective />
          </Optional>

        </div>
        <div className="mt-3">
          <Optional id="opt-compare" title="Compare two scenarios (exploratory)" hint="Shared counties and nearest-county distances" forced={false}>
            <Suspense fallback={<div className="p-4"><Skeleton label="scenario comparison" height="8rem" /></div>}>
              <PairedComparison />
            </Suspense>
          </Optional>
        </div>
      </Band>

      <Band tone="surface" id="limitations" label="Limitations" innerClassName="py-3 sm:py-4">
        <LimitationsPanel id="next-limits" title="What this simulation does not show">
          <ul className="m-0 grid list-none gap-x-8 gap-y-1 p-0 lg:grid-cols-3">
            <li>Budgets and costs are hypothetical assumptions used to compare strategies, not prices.</li>
            <li>A selected county is a climate-space suggestion only. No site has been assessed for land, cooperators or logistics.</li>
            <li>Results come from simulation on exported scores and are not field outcomes.</li>
          </ul>
        </LimitationsPanel>
      </Band>

    </>
  );
}

function Fact({ label, term, value }: { label: string; term?: Parameters<typeof InfoTip>[0]["term"]; value: string }) {
  return (
    <div className="grid gap-1 border-t border-border-soft px-4 py-3 first:border-t-0 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)] sm:gap-4">
      <dt className="flex items-center text-xs font-bold uppercase tracking-wide text-ink-500">
        {label}
        {term ? <InfoTip term={term} /> : null}
      </dt>
      <dd className="m-0 break-words font-semibold text-forest">{value}</dd>
    </div>
  );
}

const SSP_CODE = /^ssp(\d)(\d)(\d)$/i;
/** "ssp245" shown as "SSP2-4.5". */
function sspCode(p: string): string {
  return p.toUpperCase().replace(SSP_CODE, "SSP$1-$2.$3");
}
/** A labelled optional section. Its content mounts only once opened; a matching ?tab= value opens it and scrolls to it. */
function Optional({ id, title, hint, forced, children }: { id: string; title: string; hint: string; forced: boolean; children: ReactNode }) {
  const [open, setOpen] = useState(forced);
  const ref = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    if (!forced) return;
    setOpen(true);
    scrollIntoViewSoft(ref.current);
  }, [forced]);
  return (
    <details ref={ref} id={id} open={open} onToggle={(e) => setOpen((e.currentTarget as HTMLDetailsElement).open)} className="rounded-md border border-border bg-surface">
      <summary className="flex min-h-11 cursor-pointer flex-wrap items-baseline gap-x-3 px-4 py-2 font-semibold text-forest focus-visible:outline-3 focus-visible:outline-gold-600">
        <span>{title}</span>
        <span className="text-xs font-normal text-ink-500">Optional. {hint}</span>
      </summary>
      {open ? <div>{children}</div> : null}
    </details>
  );
}
