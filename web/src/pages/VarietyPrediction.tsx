import { useMemo, useState, type ReactNode } from "react";
import { num } from "../data/csv";
import { SLUG } from "../data/exports";
import { NotEvaluatedYet } from "../components/NotEvaluatedYet";
import { Term } from "../ui/InfoTip";
import { IconAlert } from "../ui/icons";
import { Band } from "../ui/Layout";
import { Panel } from "../ui/Panel";
import { LimitationsPanel } from "../ui/Panels";
import { ProvenancePopover } from "../ui/ProvenancePopover";
import { readHashParam } from "../ui/SectionTabs";
import { Skeleton } from "../ui/Skeleton";
import { ToolHeader } from "../ui/ToolHeader";
import { Calibration, Leaderboard, Ranking, type PartitionSummary, type RankRow } from "./prediction/sections";
import { RidgeDifference } from "./prediction/RidgeDifference";
import { validatePairedRidge } from "./prediction/ridgeDiff";
import { METRICS_SLUG, PAIRED_SLUG, SPLIT_SLUG, distinct, calRowsOf, modelName, modelRowsOf, partitionLabelOf, usePredictionData } from "./prediction/data";
import { populations } from "./prediction/populations";
import { benchmarkClaims, mae3, type Evidence, type ModelMetric } from "./prediction/claims";
import type { Option } from "./select/parts";
import { Segmented } from "./select/parts";

/** The two tasks a reader can choose, in the reader's words. The keys are the partitions in the exports. */
const TASKS: Option[] = [
  { value: "primary", label: "Trials across years" },
  { value: "future_like", label: "2023 only" },
];
/** Exact whole-number count with a thousands separator. fmt() rounds to three significant figures, which would turn 4,596 into 4600. */
const count = (n: number) => n.toLocaleString("en-US");
/** The three main models shown in the main result. */
const MAIN_MODELS = ["ridge", "genomic_ridge", "hgb"];
/** Replaces the exported "no repeated folds" limitation once the repeated, rolling-year and leave-location-out summaries are loaded (no numbers). */
const SPLIT_LIMIT =
  "The original grouped split and the most-recent-year holdout are the primary results. Repeated grouped splits, rolling years and leave-location-out are summarised in the statements above. The repeated splits share test records, so differences between models can still be smaller than their uncertainty suggests.";
const ROLE_WORD: Record<string, string> = { baseline: "baseline", ml: "full model", ablation: "ablation" };
/** Claims that describe each task (Requirement 9.4 to 9.6); the primary view also carries the 2023 result beside it. */
const CLAIMS_FOR: Record<string, string[]> = {
  primary: ["full_vs_ridge", "split_dependence", "env_only_vs_ridge", "holdout_2023"],
  future_like: ["holdout_2023"],
};

function Explore({ id, title, children, tour }: { id: string; title: string; children: ReactNode; tour?: string }) {
  return (
    <details id={id} className="group rounded-lg border border-border bg-surface">
      <summary data-tour={tour} className="cursor-pointer rounded-lg px-4 py-3 text-base font-semibold text-forest-700 focus-visible:outline-3 focus-visible:outline-teal">
        {title}
      </summary>
      <div className="min-w-0 border-t border-border-soft p-4">{children}</div>
    </details>
  );
}

export function VarietyPrediction() {
  const { models, calib, metrics, split, limits, validation, paired } = usePredictionData();
  // Deep links: #/prediction?task=future_like (or ?partition=future_like) opens that task.
  const [partition, setPartition] = useState(() => readHashParam("task") ?? readHashParam("partition") ?? "");
  const [metric, setMetric] = useState<"mae" | "rmse">("mae");
  const table = models.status === "ready" ? models.data : null;
  const splitMeta = split.status === "ready" ? split.data : null;
  const partitions = table ? distinct(table.rows, "partition") : [];
  const active = partitions.includes(partition) ? partition : (partitions[0] ?? "");
  const labelOf = (p: string) => partitionLabelOf(splitMeta, p);
  const taskOptions = TASKS.filter((t) => partitions.includes(t.value));
  const rows = useMemo(() => (table ? modelRowsOf(table, active) : []), [table, active]);
  const parts: PartitionSummary[] = partitions.map((p) => ({
    partition: p,
    label: labelOf(p),
    rows: table ? modelRowsOf(table, p) : [],
    cal: [],
  }));
  const calView = calib.status === "ready" ? calRowsOf(calib.data, active) : [];
  const rankRows: RankRow[] =
    metrics.status === "ready"
      ? metrics.data.rows
          .filter((r) => r.partition === active)
          .map((r) => ({
            key: r.model,
            name: modelName(r.model),
            role: rows.find((x) => x.key === r.model)?.role ?? "ml",
            spearman: num(r.spearman_within_env_mean),
            topk: num(r.topk_precision_mean),
          }))
      : [];
  const roleOrder = ["baseline", "ml", "ablation"];
  rankRows.sort((a, b) => roleOrder.indexOf(a.role) - roleOrder.indexOf(b.role));

  // Populations of the selected task only (Requirement 8), through populations.ts.
  const pops = splitMeta && metrics.status === "ready" && active ? populations(splitMeta, metrics.data.rows, active) : null;
  const pop = pops && "full" in pops ? pops : null;
  const modelManifest = models.status === "ready" ? models.manifest : null;
  const ready = models.status === "ready" && partitions.length > 0;
  // Why the unseen-hybrid task is not scored: the exported skip reason for this task (split_metadata.json), else a plain statement.
  const skip = splitMeta?.skipped_tasks?.find((t) => t.task === "new_hybrid" && t.partition === active);
  const unseenReason = skip?.reason
    ? `${skip.reason.charAt(0).toUpperCase()}${skip.reason.slice(1)}. Too few unseen hybrids to score without a misleading number.`
    : "The pipeline did not score hybrids that never appear in training.";

  // Main result: the three main models on the selected task.
  const mainRows = MAIN_MODELS.map((k) => rows.find((r) => r.key === k)).filter((r): r is NonNullable<typeof r> => !!r && r.mae !== null);
  const maxMae = Math.max(...mainRows.map((r) => r.mae as number), 0);

  // Takeaway: statements generated from the exported rows by claims.ts, filtered to the selected task.
  const metricsOf = (p: string): ModelMetric[] =>
    (parts.find((x) => x.partition === p)?.rows ?? [])
      .filter((r) => r.mae !== null && (r.role === "baseline" || r.role === "ml" || r.role === "ablation"))
      .map((r) => ({ key: r.key, role: r.role as ModelMetric["role"], mae: r.mae as number }));
  const evidence: Evidence | null =
    validation.status === "ready" && paired.status === "ready"
      ? {
          validation: validation.data.rows.map((r) => ({
            design: r.design,
            model: r.model,
            n_units: Number(r.n_units),
            mean_mae_plot_weighted: Number(r.mean_mae_plot_weighted),
            units_lowest_mae_of_main_models: num(r.units_lowest_mae_of_main_models),
          })),
          paired: paired.data.rows.map((r) => ({
            partition: r.partition,
            model: r.model,
            reference: r.reference,
            weighting: r.weighting,
            mean_difference: Number(r.mean_difference),
            ci_low: Number(r.ci_low),
            ci_high: Number(r.ci_high),
          })),
        }
      : null;
  const pairedCheck = paired.status === "ready" ? validatePairedRidge(paired.data.rows, PAIRED_SLUG, paired.data.columns) : null;
  const ridgeRows = pairedCheck && pairedCheck.ok ? pairedCheck.value : [];
  const allClaims = partitions.includes("primary")
    ? benchmarkClaims(metricsOf("primary"), partitions.includes("future_like") ? metricsOf("future_like") : null, "ridge", evidence)
    : [];
  const claims = allClaims.filter((c) => (CLAIMS_FOR[active] ?? CLAIMS_FOR.primary).includes(c.id));

  // How the result was checked: every number from an export.
  const leak = metrics.status === "ready" ? metrics.data.rows : [];
  const leakOk = leak.filter((r) => r.leakage_checks_passed.toLowerCase() === "true").length;
  const labels2024 = limits.status === "ready" ? limits.data.find((l) => /2024/.test(l)) : undefined;
  const checks: { text: string; prov?: ReactNode }[] = [
    {
      text: splitMeta
        ? `Test sets keep whole location-years together (grouped by ${splitMeta.group_key.replace("_", "-")}), so a model never sees a test season in training.`
        : "Not evaluated yet: split definition.",
      prov: split.status === "ready" ? <ProvenancePopover manifest={split.manifest} exportId={SPLIT_SLUG} /> : undefined,
    },
    {
      text:
        leak.length > 0
          ? `Leakage checks passed for ${leakOk} of ${leak.length} model runs. Each check tests that no test record or hybrid label reached training.`
          : "Not evaluated yet: leakage checks.",
      prov: metrics.status === "ready" ? <ProvenancePopover manifest={metrics.manifest} exportId={METRICS_SLUG} /> : undefined,
    },
    {
      text: labels2024 ?? "Not evaluated yet: hidden labels statement.",
      prov: limits.status === "ready" ? <ProvenancePopover manifest={limits.manifest} exportId={SLUG.limitations} /> : undefined,
    },
  ];

  return (
    <>
      <ToolHeader
        image="corn-ears"
        copyLink
        question="How close were the yield estimates?"
        instruction="Held-out trials are location-years the models never saw in training. We hide them, predict their yield, then compare with the measured yield."
        chips={[{ label: "Research project, retrospective" }]}
      >
        {taskOptions.length > 0 ? (
          <div data-tour="task">
          <Segmented
            legend="Task"
            options={taskOptions}
            value={active}
            onChange={setPartition}
            hint="Trials across years: held-out location-years from every year. 2023 only: the most recent year, kept out of training."
          />
          </div>
        ) : null}
      </ToolHeader>
      <Band tone="alt" label="Main result" id="model-leaderboard">
        {models.status === "loading" ? (
          <Skeleton label="prediction benchmark" height="14rem" />
        ) : !ready || !modelManifest ? (
          <NotEvaluatedYet label="prediction benchmark" reason="The data for this slice is unavailable." />
        ) : (
          <Panel
            id="main-result"
            tour="leaderboard"
            title="Which models generalize to held-out trials?"
            actions={<ProvenancePopover manifest={modelManifest} exportId={SLUG.modelCmp} />}
          >
            <div className="grid gap-3">
              <p className="m-0 text-[0.9375rem] text-ink-700">
                Average absolute error (<Term k="mae">MAE</Term>) on {TASKS.find((t) => t.value === active)?.label ?? labelOf(active)},
                in t/ha (tonnes per hectare, the same as Mg/ha). <strong>Lower is better.</strong>
              </p>
              <div className="min-w-0 overflow-x-auto">
              <table className="w-full border-collapse text-left text-sm" data-testid="main-result">
                <caption className="sr-only">Average absolute error by model, t/ha, lower is better</caption>
                <thead>
                  <tr className="text-xs text-ink-500">
                    <th scope="col" className="py-1 pr-3 font-semibold">Model</th>
                    <th scope="col" className="py-1 pr-3 text-right font-semibold">Error (t/ha)</th>
                    <th scope="col" className="w-1/2 py-1 font-semibold"><span className="sr-only">Bar</span></th>
                  </tr>
                </thead>
                <tbody>
                  {mainRows.map((r) => (
                    <tr key={r.key} className="border-t border-border-soft">
                      <th scope="row" className="py-2 pr-3 font-semibold">
                        {r.name} <span className="font-normal text-ink-500">({ROLE_WORD[r.role] ?? r.role})</span>
                      </th>
                      <td className="py-2 pr-3 text-right tabular-nums font-bold">{mae3(r.mae as number)}</td>
                      <td className="py-2" aria-hidden="true">
                        <div className="h-3 rounded-r bg-forest" style={{ width: `${maxMae > 0 ? ((r.mae as number) / maxMae) * 100 : 0}%` }} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              </div>
              <p className="m-0 text-sm text-ink-700" data-testid="scored-sample">
                {pop
                  ? `Scored on ${count(pop.evaluated.plots)} plots of ${count(pop.evaluated.hybrids)} previously observed hybrids in ${count(pop.evaluated.envs)} test environments. Full holdout: ${count(pop.full.plots)} plots, ${count(pop.full.hybrids)} hybrids, ${count(pop.full.envs)} environments.`
                  : "Not evaluated yet: scored sample for this task."}
              </p>
              {claims.length > 0 ? (
                <ul className="m-0 grid gap-2 pl-5 text-[0.9375rem] leading-relaxed text-ink-700" data-testid="benchmark-claims">
                  {claims.map((c) => (
                    <li key={c.id} data-claim={c.id}>{c.text}</li>
                  ))}
                </ul>
              ) : null}
            </div>
          </Panel>
        )}
        <div className="mt-3 text-sm leading-snug text-ink-700" data-testid="unseen-hybrid-task">
          <NotEvaluatedYet label="unseen-hybrid task" reason={unseenReason} />
          <p className="m-0 mt-1">Hybrids never observed in training are not scored on this page.</p>
        </div>
        <div className="mt-3 flex items-start gap-3 rounded-lg border border-risk-3/50 bg-white/60 p-3" data-testid="realized-weather-warning">
          <IconAlert className="mt-0.5 size-5 shrink-0 text-risk-3" />
          <p className="m-0 text-sm">
            <strong>Retrospective, not a recommendation.</strong> Most models use the season&apos;s real weather, which is not
            known before planting (<Term k="retrospective_features">retrospective features</Term>), so they show what was
            possible on past seasons. This page does not recommend any hybrid or variety.
          </p>
        </div>
      </Band>
      <Band tone="surface" label="Explore the analysis" id="explore-analysis">
        <h2 className="m-0 mb-3 text-2xl font-bold tracking-[-0.02em] text-forest">Explore the analysis</h2>
        <div className="grid gap-3">
          <Explore id="explore-leaderboard" tour="explore" title="Ranking of all models, extra metrics and ablations">
            {ready && modelManifest ? (
              <Leaderboard
                rows={rows}
                partition={active}
                partitionLabel={labelOf(active)}
                metric={metric}
                onMetric={setMetric}
                manifest={modelManifest}
              />
            ) : (
              <NotEvaluatedYet label="model leaderboard" />
            )}
          </Explore>
          <Explore id="uncertainty" title="Uncertainty: do the prediction ranges hold?">
            {calib.status === "loading" ? (
              <Skeleton label="calibration" height="14rem" />
            ) : calib.status === "ready" ? (
              <Calibration rows={calView} partitionLabel={labelOf(active)} manifest={calib.manifest} />
            ) : (
              <NotEvaluatedYet label="interval calibration" />
            )}
            {ridgeRows.length > 0 && paired.status === "ready" ? (
              <div className="mt-4">
                <RidgeDifference rows={ridgeRows} provenance={<ProvenancePopover manifest={paired.manifest} exportId={PAIRED_SLUG} />} />
              </div>
            ) : null}
          </Explore>
          <Explore id="ranking-band" title="Ranking hybrids within an environment">
            {metrics.status === "loading" ? (
              <Skeleton label="ranking metrics" height="10rem" />
            ) : metrics.status === "ready" ? (
              <Ranking rows={rankRows} partitionLabel={labelOf(active)} manifest={metrics.manifest} />
            ) : (
              <NotEvaluatedYet label="ranking metrics" />
            )}
          </Explore>
          <Explore id="explore-failures" title="Failure cases and limitations">
            <LimitationsPanel id="prediction-limits" title="What this does not show">
              {limits.status === "ready" ? (
                <ul className="m-0 grid gap-2 pl-5 leading-relaxed">
                  {limits.data.map((l) => (
                    <li key={l}>{evidence && /No repeated folds are used/.test(l) ? SPLIT_LIMIT : l}</li>
                  ))}
                </ul>
              ) : limits.status === "loading" ? (
                <Skeleton label="limitations" height="8rem" lines={2} />
              ) : (
                <NotEvaluatedYet label="benchmark limitations" />
              )}
            </LimitationsPanel>
          </Explore>
          <Explore id="explore-checks" title="How the result was checked">
            <ul className="m-0 grid gap-2 pl-5 text-[0.9375rem] leading-relaxed text-ink-700">
              {checks.map((c) => (
                <li key={c.text}>
                  {c.text} {c.prov}
                </li>
              ))}
            </ul>
          </Explore>
        </div>
      </Band>
    </>
  );
}

