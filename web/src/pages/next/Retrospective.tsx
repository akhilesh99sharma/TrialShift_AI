import { useMemo } from "react";
import type { EChartsCoreOption } from "echarts/core";
import { fmt } from "../../data/csv";
import { SLUG } from "../../data/exports";
import { urlContract, useSlice } from "../../data/useSlice";
import {
  ChartPanel,
  FindingText,
  Band,
  IllustratedEmpty,
  KpiCard,
  NotEvaluatedYet,
  Panel,
  ProvenancePopover,
  SectionHeader,
  Term,
} from "../../ui";
import { Skeleton } from "../../ui/Skeleton";
import { HypotheticalBadge, esc } from "../select/parts";
import { RETRO_SLUG, retroContract, STRATEGIES } from "./data";

export function Retrospective() {
  const retro = useSlice(RETRO_SLUG, retroContract);
  const fig = useSlice(SLUG.figRetro, urlContract);

  const data = retro.status === "ready" ? retro.data : null;
  const identifiable = data?.benefit === "identifiable";

  const rows = useMemo(
    () =>
      (data?.per_budget ?? []).map((b) => {
        const g = b.greedy_coverage.mae;
        const r = b.random.mae.mean;
        return {
          budget: b.budget,
          greedy: g,
          stratified: b.stratified_by_year.mae,
          rand: r,
          p5: b.random.mae.p5,
          p95: b.random.mae.p95,
          spG: b.greedy_coverage.spearman_within_env,
          spR: b.random.spearman_within_env.mean,
          share: b.greedy_mae_lower_than_share_of_random_draws,
          worse: g !== null && r !== null ? g >= r : null,
        };
      }),
    [data],
  );

  const option = useMemo<EChartsCoreOption>(() => {
    const bar = (key: "greedy" | "stratified" | "rand", name: string, color: string) => ({
      name,
      type: "bar",
      barMaxWidth: 34,
      itemStyle: { color, borderRadius: [5, 5, 0, 0] },
      data: rows.map((r) => r[key]),
    });
    return {
      grid: { left: 56, right: 24, top: 48, bottom: 56, containLabel: true },
      legend: { data: [STRATEGIES.greedy.short, STRATEGIES.stratified.short, STRATEGIES.random.short], top: 0 },
      tooltip: {
        trigger: "axis",
        confine: true,
        axisPointer: { type: "shadow" },
        formatter: (p: unknown) => {
          const list = p as Array<{ dataIndex: number }>;
          const r = rows[list[0]?.dataIndex ?? -1];
          if (!r) return "";
          return `<div style="font:13px/1.45 system-ui,sans-serif"><b>Budget ${esc(r.budget)}</b> <span style="color:#46524d">(hypothetical relative units)</span><div>Greedy: <b>${esc(fmt(r.greedy))}</b> Mg/ha</div><div>Equal spread: ${esc(fmt(r.stratified))} Mg/ha</div><div>Random average: ${esc(fmt(r.rand))} Mg/ha (5th to 95th percentile ${esc(fmt(r.p5))} to ${esc(fmt(r.p95))})</div><div style="margin-top:4px;color:#46524d">Evidence: SIMULATED</div></div>`;
        },
      },
      xAxis: { type: "category", data: rows.map((r) => String(r.budget)) },
      yAxis: { type: "value", min: 0 },
      series: [
        bar("greedy", STRATEGIES.greedy.short, STRATEGIES.greedy.color),
        bar("stratified", STRATEGIES.stratified.short, STRATEGIES.stratified.color),
        bar("rand", STRATEGIES.random.short, STRATEGIES.random.color),
      ],
    } as EChartsCoreOption;
  }, [rows]);

  const takeaway = useMemo(() => {
    if (!data || !identifiable || rows.length === 0) return null;
    const known = rows.filter((r) => r.worse !== null);
    if (known.length === 0) return null;
    const better = known.filter((r) => r.worse === false).length;
    const worse = known.filter((r) => r.worse === true).map((r) => String(r.budget));
    const years = data.panels.evaluation_years.join(", ");
    const base = "In the retrospective check on {years} trials, greedy selection had a lower error than the random average at {better} of {total} budget levels";
    const tail = " With one evaluation year of {sites} site-years, differences between strategies can be within noise.";
    return worse.length > 0
      ? {
          template: `${base} and a higher error at budget {worse} (hypothetical units).${tail}`,
          values: { years, better, total: known.length, worse: worse.join(" and "), sites: data.panels.n_evaluation_site_years },
        }
      : {
          template: `${base}.${tail}`,
          values: { years, better, total: known.length, sites: data.panels.n_evaluation_site_years },
        };
  }, [data, identifiable, rows]);

  const manifest = retro.status === "ready" ? retro.manifest : null;
  const refMae = data?.reference_all_selection_panel?.mae ?? null;

  return (
    <Band tone="alt" id="retrospective" labelledBy="retrospective-title" innerClassName="py-6 sm:py-8">
      <div className="grid min-w-0 gap-6">
        <SectionHeader
          id="retrospective-title"
          eyebrow="Reality check"
          title="Does it work on past seasons?"
          lede={
            <>
              A simulation can flatter its own rule, so the picks are also tested on real past trials. A model is
              trained only on the site-years each strategy would have chosen, then scored on later trials it never
              saw. This is a <Term k="retrospective_features">retrospective</Term> test with hypothetical budgets.
            </>
          }
          actions={manifest ? <ProvenancePopover manifest={manifest} exportId={RETRO_SLUG} /> : undefined}
        />

        {retro.status === "loading" ? (
          <Skeleton label="retrospective check" height="12rem" />
        ) : retro.status === "unavailable" || !data ? (
          <NotEvaluatedYet label="retrospective check" reason="The data for this slice is unavailable." />
        ) : !identifiable ? (
          <IllustratedEmpty title="Not identifiable">
            <p className="m-0">
              The past trials cannot separate the strategies, so no comparison is shown
              {data.panels.reason ? `. Reason in the export: ${data.panels.reason}` : ""}.
            </p>
          </IllustratedEmpty>
        ) : (
          <>
            {takeaway ? (
              <div role="note" className="rounded-[10px] border border-border border-l-4 border-l-gold bg-surface px-5 py-4 shadow-card">
                <p className="eyebrow mb-1">Honest result</p>
                <p className="m-0 text-base font-semibold leading-relaxed text-forest">
                  <FindingText template={takeaway.template} values={takeaway.values} />
                </p>
                <p className="mb-0 mt-1 text-xs text-ink-500">Source: retrospective check on past trials (budgets hypothetical)</p>
              </div>
            ) : null}

            <ul className="m-0 grid list-none gap-4 p-0 sm:grid-cols-3">
              <li className="flex min-w-0 [&>article]:w-full">
                <KpiCard label="Reference error" value={fmt(refMae)} unit="Mg/ha, trained on every selection site-year" manifest={manifest} />
              </li>
              <li className="flex min-w-0 [&>article]:w-full">
                <KpiCard
                  label="Evaluation site-years"
                  value={data.panels.n_evaluation_site_years}
                  unit="site-years"
                  manifest={manifest}
                  source={`evaluation year${data.panels.evaluation_years.length === 1 ? "" : "s"} ${data.panels.evaluation_years.join(", ")}`}
                />
              </li>
              <li className="flex min-w-0 [&>article]:w-full">
                <KpiCard label="Random draws per budget" term="random_baseline" value={data.n_random_seeds ?? null} unit="draws" manifest={manifest} />
              </li>
            </ul>

            <ChartPanel
              title="Prediction error after training on each strategy's picks"
              description="Grouped bar chart of the mean absolute error, in Mg per hectare, of a model trained on the site-years chosen by greedy selection, equal spread by year and the random average, at each hypothetical budget. Lower is better. Evidence label SIMULATED."
              option={option}
              evidence="SIMULATED"
              unit="Mg/ha"
              xTitle="Budget (hypothetical relative units)"
              yTitle="Mean absolute error (Mg/ha)"
              height={340}
              table={{
                caption: "Retrospective error by budget (hypothetical units)",
                columns: [
                  "Budget (hypothetical)",
                  "Greedy MAE (Mg/ha)",
                  "Equal spread MAE (Mg/ha)",
                  "Random average MAE (Mg/ha)",
                  "Random 5th pct",
                  "Random 95th pct",
                  "Greedy Spearman",
                  "Random Spearman",
                ],
                rows: rows.map((r) => [r.budget, r.greedy, r.stratified, r.rand, r.p5, r.p95, r.spG, r.spR]),
              }}
              actions={<HypotheticalBadge>Budgets hypothetical</HypotheticalBadge>}
            />
            <p className="m-0 text-sm text-ink-500">
              Random picks vary a lot between draws, so the average hides a wide range: see the 5th to 95th percentile in
              the table under the chart.
            </p>

            {fig.status === "ready" ? (
              <Panel title="Publication figure for this check" level={3}>
                <details>
                  <summary className="cursor-pointer text-sm font-semibold text-forest">Show the figure</summary>
                  <figure className="m-0 mt-3 min-w-0">
                    <a href={fig.data} target="_blank" rel="noopener noreferrer" className="block" title="Open the figure full size in a new tab">
                      <img
                        className="h-auto w-full bg-white"
                        src={fig.data}
                        alt={`Retrospective error and within-environment ranking for each selection strategy. Evidence label ${fig.manifest.evidence_type}.`}
                      />
                      <span className="mt-1 block text-sm font-semibold text-forest-700 underline underline-offset-2">Open full size in a new tab</span>
                    </a>
                  </figure>
                </details>
              </Panel>
            ) : null}
          </>
        )}
      </div>
    </Band>
  );
}
