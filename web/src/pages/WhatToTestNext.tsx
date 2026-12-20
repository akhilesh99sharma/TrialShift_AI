import { STEP_RAMP_COLOURS } from "../ui/map/colours";
import { useMemo, useRef, useState } from "react";
import type { EChartsCoreOption } from "echarts/core";
import { distinct, fmt, num } from "../data/csv";
import { SLUG, useCovBudget } from "../data/exports";
import { geoContract, useSlice } from "../data/useSlice";
import {
  Band,
  ChartPanel,
  HowWeKnow,
  IconAlert,
  InfoTip,
  KpiStrip,
  LimitationsPanel,
  MapPanel,
  NotEvaluatedYet,
  PageHero,
  Panel,
  ProblemCards,
  ProvenancePopover,
  SectionHeader,
  SectionTabs,
  Takeaway,
  Term,
  imageSpecOf,
  useHashTab,
  type EvidencePoint,
  type SectionTab,
  type ShapeProps,
  type Shapes,
} from "../ui";
import { BudgetSlider } from "./next/BudgetSlider";
import { Candidates } from "./next/Candidates";
import { Retrospective } from "./next/Retrospective";
import { Skeleton } from "../ui/Skeleton";
import { Choice } from "./next/PlannerControls";
import { SiteCountControl } from "./next/SiteCountControl";
import { cellForCount, greedyCounts, seriesByCount, valueAtCount } from "./next/countView";
import {
  assumptionsContract,
  MATCHED_SLUG,
  matchedContract,
  pct,
  RETRO_SLUG,
  retroContract,
  SELECTION_SLUG,
  selectedContract,
  STRATEGY_ORDER,
  styleOf,
} from "./next/data";
import { countyContract, DetailRow, esc, HypotheticalBadge, scrollIntoViewSoft, withPlotValue } from "./select/parts";

/** The five Planner sections. The id is the value of `?tab=` in the hash; the first one is the fallback. */
const TABS: readonly SectionTab[] = [
  { id: "ranked", label: "Ranked locations" },
  { id: "coverage", label: "Coverage gain" },
  { id: "costs", label: "Cost what-if" },
  { id: "past", label: "Past seasons" },
  { id: "table", label: "Table and download" },
];
const TAB_IDS = TABS.map((t) => t.id);

/** Strategies that have an exported site count (random picks do not). */
const COUNT_STRATEGIES = ["greedy", "stratified", "coverage_only"] as const;

// Selection order: step 1 is the darkest forest, later steps fade to a pale gold.
const STEP_RAMP = STEP_RAMP_COLOURS;

/** The Trial Planner (route #/planner): where would a limited budget of new trials close the most climate gap. */
export function WhatToTestNext() {
  const cov = useCovBudget();
  const matched = useSlice(MATCHED_SLUG, matchedContract);
  const sel = useSlice(SLUG.selected, selectedContract);
  const geo245 = useSlice(SELECTION_SLUG.ssp245, countyContract);
  const geo585 = useSlice(SELECTION_SLUG.ssp585, countyContract);
  const trials = useSlice(SLUG.trials, geoContract(["location_id"]));
  const assumptions = useSlice(SLUG.assumptions, assumptionsContract);
  const retro = useSlice(RETRO_SLUG, retroContract);

  const [pathway, setPathway] = useState("");
  const [cost, setCost] = useState("");
  const [budgetIdx, setBudgetIdx] = useState<number | null>(null);
  // Count view (default): the number of new trial sites. The cost multipliers and budget are an optional what-if view.
  const [whatIf, setWhatIf] = useState(false);
  const [sites, setSites] = useState<number | null>(null);
  const [overlay, setOverlay] = useState<"selected" | "trials">("selected");
  const [fips, setFips] = useState<string | null>(null);
  const mapAnchor = useRef<HTMLDivElement>(null);
  const [tab, setTab] = useHashTab(TAB_IDS);

  const covRows = cov.status === "ready" ? cov.data.rows : [];
  const pathways = distinct(covRows, "pathway");
  const costs = useMemo(() => {
    const seen = new Map<string, { name: string; value: number; label: string }>();
    for (const r of covRows) {
      const v = Number(r.cost_value);
      if (!seen.has(r.cost_assumption) && Number.isFinite(v)) seen.set(r.cost_assumption, { name: r.cost_assumption, value: v, label: r.cost_label });
    }
    return [...seen.values()].sort((a, b) => a.value - b.value);
  }, [covRows]);
  const budgets = useMemo(
    () => [...new Set(covRows.map((r) => Number(r.budget)).filter(Number.isFinite))].sort((a, b) => a - b),
    [covRows],
  );

  const activePathway = pathways.includes(pathway) ? pathway : (pathways[0] ?? "");
  const counts = useMemo(() => greedyCounts(covRows, activePathway), [covRows, activePathway]);
  const k = sites !== null && counts.includes(sites) ? sites : counts.includes(5) ? 5 : counts[Math.min(1, counts.length - 1)];
  // In the count view the exported greedy cell that chose exactly k counties drives the map and the list.
  const countCell = !whatIf && k !== undefined ? cellForCount(covRows, activePathway, k, costs.map((c) => c.name)) : null;
  const userCost = costs.find((c) => c.name === cost) ?? costs[Math.floor(costs.length / 2)];
  const userIdx = budgetIdx !== null && budgetIdx < budgets.length ? budgetIdx : Math.min(1, budgets.length - 1);
  const activeCost = (countCell ? costs.find((c) => c.name === countCell.cost) : undefined) ?? userCost;
  const idx = countCell && budgets.includes(countCell.budget) ? budgets.indexOf(countCell.budget) : userIdx;
  const budget = budgets[idx];
  const countMode = !whatIf && countCell !== null;
  const ready = cov.status === "ready" && !!activeCost && budget !== undefined && activePathway !== "";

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

  // Count view: each strategy is drawn only at the site counts that have an exported row. Random picks have no
  // exported site count, so they are not drawn here (they stay in the what-if view).
  const countSeries = useMemo(
    () => COUNT_STRATEGIES.map((s) => ({ s, points: seriesByCount(covRows, activePathway, s) })),
    [covRows, activePathway],
  );
  const countOption = useMemo<EChartsCoreOption | null>(() => {
    if (!ready || k === undefined || countSeries.every((x) => x.points.length === 0)) return null;
    const P = (v: number) => +(v * 100).toPrecision(4);
    return {
      legend: { data: countSeries.filter((x) => x.points.length > 0).map((x) => styleOf(x.s).short), top: 0 },
      grid: { left: 56, right: 28, top: 56, bottom: 56, containLabel: true },
      tooltip: {
        trigger: "item",
        confine: true,
        formatter: (p: unknown) => {
          const q = p as { seriesName: string; value: [number, number]; color: string };
          return `<div style="font:13px/1.45 system-ui,sans-serif"><div><span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:${esc(q.color)};margin-right:6px"></span><b>${esc(q.seriesName)}</b></div><div>${esc(q.value[0])} new trial ${q.value[0] === 1 ? "site" : "sites"}: <b>${esc(fmt(q.value[1]))}</b> % of baseline distance closed</div><div style="margin-top:4px;color:#4a5a52">Evidence: SIMULATED</div></div>`;
        },
      },
      xAxis: { type: "value", min: 0, minInterval: 1 },
      yAxis: { type: "value", min: 0, axisLabel: { formatter: "{value}%" } },
      series: countSeries
        .filter((x) => x.points.length > 0)
        .map(({ s, points }) => {
          const st = styleOf(s);
          return {
            name: st.short,
            type: "line",
            symbol: "circle",
            symbolSize: 8,
            lineStyle: { width: s === "greedy" ? 3.5 : 2, color: st.color },
            itemStyle: { color: st.color },
            z: s === "greedy" ? 5 : 3,
            data: points.map((p) => ({
              value: [p.k, P(p.value)],
              ...(s === "greedy" && p.k === k ? { symbolSize: 14, itemStyle: { color: st.color, borderColor: "#ffffff", borderWidth: 2.5 } } : {}),
            })),
            ...(s === "greedy"
              ? {
                  markLine: {
                    silent: true,
                    symbol: "none",
                    lineStyle: { type: "dashed", color: "#7a5f0e", width: 1.5 },
                    label: { formatter: "Chosen number of sites", color: "#7a5f0e", fontSize: 11, position: "insideEndTop" },
                    data: [{ xAxis: k }],
                  },
                }
              : {}),
          };
        }),
    } as EChartsCoreOption;
  }, [ready, countSeries, k]);

  const atBudget = useMemo(
    () => covRows.filter((r) => cell(r) && Number(r.budget) === budget),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [covRows, activePathway, activeCost?.name, budget],
  );
  const randomBand = useMemo(() => {
    if (matched.status !== "ready") return null;
    const r = matched.data.rows.find((x) => cell(x) && x.strategy === "random" && Number(x.budget) === budget);
    const base = num(r?.baseline_weighted_distance);
    const lo = num(r?.coverage_p5);
    const hi = num(r?.coverage_p95);
    return base && lo !== null && hi !== null ? { lo: lo / base, hi: hi / base } : null;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [matched, activePathway, activeCost?.name, budget]);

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

  // Count view: the exported row with exactly k sites, or null ("Not evaluated yet"). What-if view: the row at the budget.
  const valueAt = (s: string) =>
    countMode && k !== undefined
      ? valueAtCount(covRows, activePathway, s, k)
      : num(atBudget.find((r) => r.strategy === s)?.coverage_fraction_of_baseline_distance);
  const sitesAt = (s: string) => num(atBudget.find((r) => r.strategy === s)?.n_selected ?? undefined);
  const covManifest = cov.status === "ready" ? cov.manifest : null;

  // Map of the selected counties.
  const geoSlice = activePathway === "ssp585" ? geo585 : geo245;
  const geoSlug = SELECTION_SLUG[activePathway === "ssp585" ? "ssp585" : "ssp245"];
  const stepKey = activeCost && budget !== undefined ? `step_${activeCost.name}_b${budget}` : "";
  const shapes = geoSlice.status === "ready" ? geoSlice.data : null;
  const hasStep = !!shapes && shapes.features.some((f) => typeof f.properties?.[stepKey] === "number");
  const plotShapes = useMemo<Shapes | null>(
    () =>
      shapes && hasStep
        ? withPlotValue(shapes, (p) => (typeof p[stepKey] === "number" ? (p[stepKey] as number) : null))
        : null,
    [shapes, hasStep, stepKey],
  );
  const picked = useMemo(
    () =>
      sel.status === "ready"
        ? sel.data.rows
            .filter((r) => r.pathway === activePathway && r.cost_assumption === activeCost?.name && Number(r.budget) === budget)
            .sort((a, b) => Number(a.step) - Number(b.step))
        : [],
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [sel, activePathway, activeCost?.name, budget],
  );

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
        {countMode ? null : <DetailRow label="Cost (hypothetical)" value={fmt(num(r.candidate_cost))} />}
        <DetailRow label="Marginal gain" term="marginal_gain" value={fmt(num(r.marginal_gain))} />
        <DetailRow label="Coverage so far" value={fmt(num(r.cumulative_coverage))} />
        <DetailRow label="Operational status" value={r.operational_status} />
      </dl>
    ) : (
      <p className="m-0 text-sm text-ink-500">
        {countMode ? "Not selected at this pathway and number of sites." : "Not selected at this pathway, cost and budget."}
      </p>
    );
  };

  const costLabel = (c: { name: string; value: number }) => `${c.name[0].toUpperCase()}${c.name.slice(1)} (x${fmt(c.value)})`;
  const greedyVal = valueAt("greedy");
  const randomVal = valueAt("random");

  const pickCounty = (id: string) => {
    setFips(id);
    // Beside the map from 1280 px; below that the map is above the list, so bring it into view.
    if (!window.matchMedia?.("(min-width: 1280px)").matches) scrollIntoViewSoft(mapAnchor.current);
  };

  const countKs = [...new Set(countSeries.flatMap((x) => x.points.map((p) => p.k)))].sort((a, b) => a - b);
  const countTable = {
    caption: `Coverage closed by number of new trial sites, ${activePathway.toUpperCase()}. Empty cells were not evaluated at that count.`,
    columns: ["New trial sites", ...countSeries.map((x) => `${styleOf(x.s).short} (share)`)],
    rows: countKs.map((n) => [n, ...countSeries.map((x) => x.points.find((p) => p.k === n)?.value ?? null)]),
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

  const nChosen = sitesAt("greedy");
  const kpis = ready && countMode && k !== undefined
    ? [
        { label: "New trial sites", term: "new_trial_site" as const, value: k, unit: k === 1 ? "site" : "sites", manifest: covManifest },
        { label: "Greedy coverage", term: styleOf("greedy").term, value: pct(valueAt("greedy")), unit: "of baseline distance closed", manifest: covManifest },
        {
          label: "Random mean",
          term: styleOf("random").term,
          value: null,
        },
        {
          label: "Equal spread",
          term: styleOf("stratified").term,
          value: pct(valueAt("stratified")),
          unit: "of baseline distance closed",
          manifest: covManifest,
        },
        {
          label: "Coverage only",
          term: styleOf("coverage_only").term,
          value: pct(valueAt("coverage_only")),
          unit: "of baseline distance closed",
          manifest: covManifest,
        },
      ]
    : ready
    ? [
        { label: "Greedy coverage", term: styleOf("greedy").term, value: pct(valueAt("greedy")), unit: "of baseline distance closed", manifest: covManifest },
        {
          label: "Random mean",
          term: styleOf("random").term,
          value: pct(valueAt("random")),
          unit: randomBand ? `5th to 95th percentile: ${pct(randomBand.lo)} to ${pct(randomBand.hi)}` : "of baseline distance closed",
          manifest: covManifest,
        },
        { label: "Equal spread", term: styleOf("stratified").term, value: pct(valueAt("stratified")), unit: "of baseline distance closed", manifest: covManifest },
        { label: "Coverage only", term: styleOf("coverage_only").term, value: pct(valueAt("coverage_only")), unit: "of baseline distance closed", manifest: covManifest },
        { label: "Counties chosen", value: nChosen, unit: nChosen === 1 ? "county" : "counties", manifest: covManifest },
      ]
    : [
        { label: "Greedy coverage", value: null },
        { label: "Random mean", value: null },
        { label: "Equal spread", value: null },
        { label: "Coverage only", value: null },
        { label: "Counties chosen", value: null },
      ];

  const seeds = assumptions.status === "ready" ? (assumptions.data.random_baseline_seeds ?? null) : retro.status === "ready" ? (retro.data.n_random_seeds ?? null) : null;
  const evalSY = retro.status === "ready" ? retro.data.panels.n_evaluation_site_years : null;
  const selSY = retro.status === "ready" ? (retro.data.panels.n_selection_site_years ?? null) : null;
  const evidencePoints: EvidencePoint[] = [
    {
      text: "Every rule is compared with matched baselines: equal spread by state, coverage only and random picks, at the same number of sites (or the same budget in the what-if view). Where a baseline was not evaluated at a site count, the page says so.",
      evidence: covManifest?.evidence_type ?? null,
      provenance: covManifest ? <ProvenancePopover manifest={covManifest} exportId={SLUG.covBudget} /> : undefined,
    },
    {
      text:
        seeds !== null
          ? `Random picks are repeated ${seeds.toLocaleString("en-US")} times per setting, so the band shows how much luck alone can do (5th to 95th percentile).`
          : "Random picks are repeated many times per setting, so the band shows how much luck alone can do.",
      evidence: assumptions.status === "ready" ? assumptions.manifest.evidence_type : null,
      provenance: assumptions.status === "ready" ? <ProvenancePopover manifest={assumptions.manifest} exportId={SLUG.assumptions} /> : undefined,
    },
    {
      text:
        evalSY !== null
          ? `The past-seasons check picks counties on one panel of site-years${selSY !== null ? ` (${selSY.toLocaleString("en-US")})` : ""} and scores them on a separate, disjoint panel of ${evalSY.toLocaleString("en-US")} site-years.`
          : "The past-seasons check picks counties on one panel of site-years and scores them on a separate, disjoint panel.",
      evidence: retro.status === "ready" ? retro.manifest.evidence_type : null,
      provenance: retro.status === "ready" ? <ProvenancePopover manifest={retro.manifest} exportId={RETRO_SLUG} /> : undefined,
    },
    {
      text: "The main view counts new trial sites and treats each as equal, so no cost is assumed. In the optional what-if view, costs and budgets are hypothetical relative units chosen for comparison, not prices. Counties are climate candidates, not assessed sites.",
      evidence: assumptions.status === "ready" ? assumptions.manifest.evidence_type : null,
      provenance: assumptions.status === "ready" ? <ProvenancePopover manifest={assumptions.manifest} exportId={SLUG.assumptions} /> : undefined,
    },
  ];

  return (
    <>
      <PageHero
        priority
        compact
        breadcrumb={[{ label: "Home", href: "#/overview" }, { label: "Trial Planner" }]}
        title="Trial Planner"
        subtitle="If only a few new counties can host trials, which ones should they be to close the most climate gap?"
        status="Decision tool | Number of new trial sites"
        image={imageSpecOf("field-plots", "100vw")}
      />

      <ProblemCards
        problem={
          <p className="m-0">
            Only a few new trial sites can be added. In the wrong places, the climates counties will face stay
            untested.
          </p>
        }
        answers={
          <p className="m-0">
            Which counties close the most climate gap for a given number of{" "}
            <Term k="new_trial_site">new trial sites</Term>, and does a <Term k="greedy_allocation">greedy rule</Term>{" "}
            beat simpler choices?
          </p>
        }
        howTo={
          <p className="m-0">
            Choose a pathway and a number of new trial sites. Every site counts the same. Unequal costs are in
            &ldquo;What if costs differ?&rdquo; (<HypotheticalBadge>hypothetical</HypotheticalBadge>).
          </p>
        }
      />

      <Band tone="surface" id="plan" label="Plan your trials" innerClassName="py-4 sm:py-5">
        {cov.status === "loading" ? (
          <Skeleton label="precomputed scenarios" height="24rem" />
        ) : cov.status === "unavailable" || !ready ? (
          <NotEvaluatedYet label="coverage versus budget" reason="The data for this slice is unavailable." />
        ) : (
          <Panel
            id="plan-panel"
            title="Plan your trials"
            actions={
              <span className="flex flex-wrap items-center gap-1">
                <button
                  type="button"
                  aria-expanded={whatIf}
                  aria-controls={whatIf ? "what-if-controls" : undefined}
                  onClick={() => {
                    setWhatIf((v) => !v);
                    setFips(null);
                  }}
                  className="inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-md border border-border bg-ivory px-3 py-1 text-sm sm:min-h-9 font-semibold text-forest hover:bg-forest-100 focus-visible:outline-3 focus-visible:outline-gold-600"
                >
                  <span aria-hidden="true">{whatIf ? "\u2212" : "+"}</span>
                  What if costs differ?
                </button>
                <HypotheticalBadge>Hypothetical</HypotheticalBadge>
              </span>
            }
            footer={
              countMode && k !== undefined ? undefined : (
                <span aria-live="polite">
                  Showing <strong>{activePathway.toUpperCase()}</strong>, <strong>{activeCost.name}</strong> cost
                  (hypothetical, x{fmt(activeCost.value)}) and a budget of <strong>{budget}</strong> hypothetical relative
                  units. Every combination was simulated in advance, so the slider offers only the budgets in the export.
                </span>
              )
            }
          >
            <div className="grid gap-6">
            {countMode && k !== undefined ? (
              <span className="sr-only" aria-live="polite">
                Showing {activePathway.toUpperCase()} and {k} new trial {k === 1 ? "site" : "sites"}. Every site counts the same, so no
                cost is assumed.
              </span>
            ) : null}
            <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-[1fr_2fr] xl:gap-8">
              <Choice
                legend="Climate pathway"
                term="scenario"
                options={pathways.map((p) => ({ value: p, label: p.toUpperCase() }))}
                value={activePathway}
                onChange={(v) => {
                  setPathway(v);
                  setFips(null);
                }}
              />
              {!whatIf && k !== undefined ? (
                <SiteCountControl
                  counts={counts}
                  value={k}
                  onChange={(n) => {
                    setSites(n);
                    setFips(null);
                  }}
                />
              ) : (
                <p className="m-0 self-end text-sm text-ink-700">
                  The what-if view is open: the budget below sets how many sites each strategy can afford, using
                  hypothetical costs. Close it to go back to a plain count of new trial sites.
                </p>
              )}
            </div>
            {whatIf ? (
              <div id="what-if-controls" className="grid gap-6 md:grid-cols-2 xl:grid-cols-[1.3fr_1.2fr] xl:gap-8">
              <Choice
                legend={
                  <>
                    Cost assumption <HypotheticalBadge />
                  </>
                }
                options={costs.map((c) => ({ value: c.name, label: costLabel(c) }))}
                value={activeCost.name}
                onChange={(v) => {
                  setCost(v);
                  setFips(null);
                }}
                hint="Cost per site-year in hypothetical relative units. The multiplier is in brackets."
              />
              <div className="md:col-span-2 xl:col-span-1">
                <BudgetSlider
                  levels={budgets}
                  index={idx}
                  onChange={(i) => {
                    setBudgetIdx(i);
                    setFips(null);
                  }}
                />
              </div>
              </div>
            ) : null}
            </div>
          </Panel>
        )}
      </Band>

      <KpiStrip label="Results at the chosen setting" items={kpis} />

      <SectionTabs label="Trial Planner sections" tabs={TABS} active={tab} onSelect={setTab} idPrefix="planner">
      {tab === "ranked" && ready ? (
        <Band tone="surface" id="selected" labelledBy="selected-title" innerClassName="py-6 sm:py-8">
          <div className="grid min-w-0 gap-6">
            <SectionHeader
              id="selected-title"
              eyebrow="The picks"
              title="Which counties does the greedy rule pick?"
              lede={
                countMode ? (
                  <>
                    Counties are chosen one at a time, each adding the most new coverage. Every site counts the same;
                    costs only appear in the cost what-if (<HypotheticalBadge>hypothetical</HypotheticalBadge>). The
                    map shades them by selection order, darkest first.
                  </>
                ) : (
                  <>
                    Counties are chosen one at a time, each adding the most new coverage per{" "}
                    <HypotheticalBadge>hypothetical</HypotheticalBadge> cost. The map shades them by selection order,
                    darkest first.
                  </>
                )
              }
              actions={geoSlice.status === "ready" ? <ProvenancePopover manifest={geoSlice.manifest} exportId={geoSlug} /> : undefined}
            />
            <div role="note" className="flex items-start gap-3 rounded-[10px] border border-risk-3/50 border-l-4 border-l-risk-3 bg-[#fbf7ec] px-4 py-3 text-sm leading-relaxed">
              <IconAlert className="mt-0.5 size-5 shrink-0 text-risk-3" />
              <p className="m-0">
                <strong>Selected candidate counties.</strong> These are <Term k="candidate_region">climate candidates</Term>,
                not recommendations of practical sites. Operational feasibility (land, cooperators, logistics) is not
                assessed.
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
                    <NotEvaluatedYet label={countMode ? `selection for ${activePathway.toUpperCase()}, ${k} new trial sites` : `selection for ${activePathway.toUpperCase()}, ${activeCost?.name} cost, budget ${budget}`} />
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
                    <MapPanel
                      label={countMode ? `Selected counties, ${activePathway.toUpperCase()}, ${k} new trial sites` : `Selected counties, ${activePathway.toUpperCase()}, ${activeCost?.name} cost, budget ${budget}`}
                      shapes={plotShapes}
                      valueKey="plot_value"
                      valueLabel="Selection order"
                      unit="step (1 = chosen first)"
                      evidence={geoSlice.manifest.evidence_type}
                      fipsKey="region_id"
                      nameKey="region_name"
                      scenarios={pathways.map((p) => ({ id: p, label: p.toUpperCase() }))}
                      scenario={activePathway}
                      onScenarioChange={(p) => {
                        setPathway(p);
                        setFips(null);
                      }}
                      points={points}
                      pointsLabel={overlay === "selected" ? "Selected-county markers" : "G2F trial locations"}
                      selectedFips={fips}
                      onSelect={(f) => setFips(f)}
                      renderDetail={renderDetail}
                      formatValue={(v) => String(Math.round(v))}
                      ramp={STEP_RAMP}
                      heightClass="h-[18rem] sm:h-[26rem]"
            mobileHeightClass="max-sm:h-[max(420px,60svh)]"
                    />
                  </div>
                )}
              </Panel>

              <Panel
                id="selected-counties"
                title="Selected candidate counties, in order"
                level={3}
                flush
                actions={countMode ? undefined : <HypotheticalBadge>Costs hypothetical</HypotheticalBadge>}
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
                  <>
                    <div className="hidden max-h-[30rem] overflow-y-auto md:block">
                      <table className="w-full table-fixed border-collapse text-sm">
                        <caption className="sr-only">Selected candidate counties in selection order{countMode ? "" : " (costs hypothetical)"}</caption>
                        <thead className="sticky top-0 bg-ivory text-left text-[0.7rem] uppercase tracking-wider text-ink-500">
                          <tr>
                            <th scope="col" className="w-12 px-3 py-2 text-right">Step</th>
                            <th scope="col" className="px-2 py-2">County</th>
                            {countMode ? null : <th scope="col" className="w-32 px-2 py-2 text-right">Cost</th>}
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
                              {countMode ? null : <td className="px-2 py-2 text-right tabular-nums">{fmt(num(r.candidate_cost))}</td>}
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
                              <span className={`mt-1 grid gap-2 text-xs text-ink-500 ${countMode ? "grid-cols-2" : "grid-cols-3"}`}>
                                {countMode ? null : (
                                  <span>
                                    Cost
                                    <b className="block text-sm font-semibold tabular-nums text-ink-900">{fmt(num(r.candidate_cost))}</b>
                                  </span>
                                )}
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
                  </>
                )}
              </Panel>
            </div>

            {picked.length > 0 && num(picked[picked.length - 1].cumulative_coverage) !== null ? (
              <Takeaway
                template={
                  countMode
                    ? "With {n} new trial {word} the greedy rule starts with {first}. Together they reach a coverage of {cov} standardized distance units."
                    : "At this setting the greedy rule picks {n} {word}, starting with {first}. Together they reach a coverage of {cov} standardized distance units."
                }
                values={{
                  n: picked.length,
                  word: countMode ? (picked.length === 1 ? "site" : "sites") : picked.length === 1 ? "county" : "counties",
                  first: `${picked[0].region_name}, ${picked[0].state}`,
                  cov: fmt(num(picked[picked.length - 1].cumulative_coverage)),
                }}
              />
            ) : null}
          </div>
        </Band>
      ) : null}

      {tab === "coverage" && ready && (countMode ? countOption : option) ? (
        countMode && countOption && k !== undefined ? (
        <Band tone="alt" id="coverage" labelledBy="coverage-title" innerClassName="py-6 sm:py-8">
          <div className="grid min-w-0 gap-6">
            <SectionHeader
              id="coverage-title"
              eyebrow="Compare strategies"
              title="How much of the gap does each strategy close?"
              lede={
                <>
                  Each line is the share of the baseline climate distance that a strategy closes as more new trial
                  sites are added (<Term k="coverage_fraction">coverage fraction</Term>). Higher means more of the gap
                  is covered. A strategy is drawn only at the site counts the exports evaluated.
                </>
              }
              actions={covManifest ? <ProvenancePopover manifest={covManifest} exportId={SLUG.covBudget} /> : undefined}
            />
            <ChartPanel
              title={`Coverage closed by number of new trial sites, ${activePathway.toUpperCase()}`}
              description={`Line chart of the share of baseline weighted climate distance closed, against the number of new trial sites, for greedy selection, equal spread by state and coverage only, each drawn only at the site counts that were evaluated. The chosen ${k} ${k === 1 ? "site" : "sites"} is marked. Evidence label SIMULATED.`}
              option={countOption}
              evidence="SIMULATED"
              unit="% of baseline distance closed"
              xTitle="Number of new trial sites"
              yTitle="Coverage closed (% of baseline distance)"
              height={380}
              table={countTable}
            />
            <p className="m-0 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-500">
              {COUNT_STRATEGIES.map((s) => (
                <span key={s} className="inline-flex items-center">
                  {styleOf(s).short}
                  <InfoTip term={styleOf(s).term} />
                </span>
              ))}
            </p>
            <p className="m-0 text-sm text-ink-700">
              Random picks are not drawn here: the exports hold them per budget, not per number of sites, so no site
              count is shown for them. They appear in the cost what-if (<HypotheticalBadge>hypothetical</HypotheticalBadge>).
            </p>
            {greedyVal !== null ? (
              <Takeaway
                template="With {k} new trial {word} the greedy rule closed {g} of the baseline climate distance."
                values={{ k, word: k === 1 ? "site" : "sites", g: pct(greedyVal) }}
              />
            ) : null}
          </div>
        </Band>
        ) : option ? (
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
        ) : null
      ) : null}

      {tab === "table" ? <Candidates /> : null}

      {tab === "costs" ? (
      <Band tone="surface" id="assumptions" labelledBy="assumptions-title" innerClassName="py-6 sm:py-8">
        <div className="grid min-w-0 gap-6">
          <SectionHeader
            id="assumptions-title"
            eyebrow="What if costs differ?"
            title="Assumptions behind the simulation"
            lede={
              <>
                The main Planner view counts new trial sites and treats each as equal, so it needs no cost. To test
                unequal costs, open &ldquo;What if costs differ?&rdquo; above the tabs. The simulation is only as good as
                its inputs, so the stated assumptions are listed here, read from the export. Every cost and budget is{" "}
                <HypotheticalBadge>hypothetical</HypotheticalBadge>.
              </>
            }
            actions={assumptions.status === "ready" ? <ProvenancePopover manifest={assumptions.manifest} exportId={SLUG.assumptions} /> : undefined}
          />
          <div className="grid min-w-0 gap-5">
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

      {tab === "past" ? <Retrospective /> : null}
      </SectionTabs>

      <Band tone="surface" id="limitations" label="Limitations" innerClassName="py-3 sm:py-4">
        <LimitationsPanel id="next-limits" title="What this simulation does not show">
          <ul className="m-0 grid list-none gap-x-8 gap-y-1 p-0 lg:grid-cols-3">
            <li>The main view counts new trial sites and assumes no cost. In the what-if view, budgets and costs are hypothetical assumptions used to compare strategies, not prices.</li>
            <li>A selected county is a climate-space suggestion only. No site has been assessed for land, cooperators or logistics.</li>
            <li>Results come from simulation on exported scores and are not field outcomes.</li>
          </ul>
        </LimitationsPanel>
      </Band>

      <HowWeKnow tone="alt" points={evidencePoints} />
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
