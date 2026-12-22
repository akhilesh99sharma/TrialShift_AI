import { useMemo } from "react";
import type { EChartsCoreOption } from "echarts/core";
import { fmt } from "../../data/csv";
import { mae3 } from "./claims";
import { SLUG } from "../../data/exports";
import type { Manifest } from "../../data/loadExport";
import { ChartPanel, FindingText, InfoTip, NotEvaluatedYet, Panel, ProvenancePopover, StackedTable, Term } from "../../ui";
import { esc, Segmented, type Option } from "../select/parts";
import {
  METRICS_SLUG,
  ROLE_FILL,
  ROLE_LONG,
  ROLE_NAME,
  bestMl,
  modelName,
  type CalRow,
  type ModelRow,
} from "./data";

export function RoleBadge({ role }: { role: string }) {
  const cls =
    role === "baseline"
      ? "border-gold-600 bg-gold-100 text-gold-700"
      : role === "ml"
        ? "border-forest bg-forest text-white"
        : "border-border bg-forest-100 text-ink-700";
  return (
    <span className={`inline-flex items-center whitespace-nowrap rounded-md border px-2 py-0.5 text-[0.7rem] font-bold uppercase tracking-wider ${cls}`}>
      {ROLE_NAME[role] ?? role}
    </span>
  );
}

/** Colour key above a chart: one chip per role plus the dashed reference line. */
function Key({ items, line }: { items: { label: string; color: string }[]; line?: { label: string; color: string } }) {
  return (
    <ul className="m-0 mb-2 flex list-none flex-wrap gap-x-5 gap-y-1.5 p-0 text-xs text-ink-700" aria-label="Chart key">
      {items.map((i) => (
        <li key={i.label} className="inline-flex items-center gap-1.5">
          <span aria-hidden="true" className="inline-block size-3 rounded-sm border border-black/10" style={{ background: i.color }} />
          {i.label}
        </li>
      ))}
      {line ? (
        <li className="inline-flex items-center gap-1.5">
          <span aria-hidden="true" className="inline-block w-6 border-t-2 border-dashed" style={{ borderColor: line.color }} />
          {line.label}
        </li>
      ) : null}
    </ul>
  );
}

/** One precision (3 decimals) for every error value and difference on the benchmark page. */
const fmtM = (v: number | null): string => (v === null ? "Not evaluated" : mae3(v));
const diffM = (d: number): string => (mae3(d) === "0.000" ? "0.000" : d > 0 ? `+${mae3(d)}` : mae3(d));
export function Leaderboard({
  rows,
  partition,
  partitionLabel,
  partitionOptions,
  onPartition,
  metric,
  onMetric,
  manifest,
}: {
  rows: ModelRow[];
  partition: string;
  partitionLabel: string;
  partitionOptions?: Option[];
  onPartition?: (v: string) => void;
  metric: "mae" | "rmse";
  onMetric: (v: "mae" | "rmse") => void;
  manifest: Manifest;
}) {
  const val = (r: ModelRow) => (metric === "mae" ? r.mae : r.rmse);
  const sorted = useMemo(
    () => [...rows].sort((a, b) => (val(a) ?? Infinity) - (val(b) ?? Infinity)),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [rows, metric],
  );
  const baseline = rows.find((r) => r.role === "baseline");
  const baseVal = baseline ? val(baseline) : null;
  const M = metric.toUpperCase();

  const option = useMemo<EChartsCoreOption>(
    () =>
      ({
        grid: { left: 8, right: 28, top: 8, bottom: 44, containLabel: true },
        legend: { show: false },
        tooltip: {
          trigger: "item",
          confine: true,
          formatter: (p: { dataIndex: number }) => {
            const r = sorted[p.dataIndex];
            if (!r) return "";
            return `<div style="font:13px/1.45 system-ui,sans-serif"><b>${esc(r.name)}</b><div>${esc(ROLE_LONG[r.role] ?? r.role)}</div><div>${M}: <b>${esc(fmtM(val(r)))}</b> Mg/ha</div><div>R-squared: ${esc(fmt(r.r2))}</div><div style="color:#4a5a52">${esc(r.info)}</div><div style="margin-top:4px;color:#4a5a52">Evidence: PREDICTED</div></div>`;
          },
        },
        xAxis: { type: "value", min: 0, splitLine: { lineStyle: { color: "#e2e8e5" } } },
        yAxis: { type: "category", inverse: true, data: sorted.map((r) => r.name), axisLabel: { width: typeof window !== "undefined" && window.innerWidth < 520 ? 84 : window.innerWidth < 900 ? 138 : 210, overflow: "break", fontSize: 11, color: "#14201b" }, axisTick: { show: false } },
        series: [
          {
            type: "bar",
            barMaxWidth: 28,
            data: sorted.map((r) => {
              const c = ROLE_FILL[r.role] ?? ROLE_FILL.ml;
              return {
                value: val(r),
                itemStyle: { color: c.fill, borderRadius: [0, 4, 4, 0], borderColor: r.role === "baseline" ? "#7a5f0e" : "transparent", borderWidth: r.role === "baseline" ? 1.5 : 0 },
                label: { color: c.text },
              };
            }),
            // Value sits inside the base of each bar, so the dashed baseline line never crosses a number.
            label: { show: true, position: "insideLeft", fontSize: 11, fontWeight: 700, formatter: (p: { value: number | null }) => fmtM(p.value) },
            markLine:
              baseVal === null
                ? undefined
                : {
                    silent: true,
                    symbol: "none",
                    lineStyle: { type: "dashed", color: "#7a5f0e", width: 1.5 },
                    label: { show: false },
                    data: [{ xAxis: baseVal }],
                  },
          },
        ],
      }) as EChartsCoreOption,
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [sorted, metric, baseVal],
  );

  return (
    <Panel
      id="leaderboard"
      tour="leaderboard"
      title="Model leaderboard"
      actions={<ProvenancePopover manifest={manifest} exportId={SLUG.modelCmp} />}
      footer="Error is in Mg per hectare (megagrams per hectare of grain). Lower is better. The axis starts at zero, so small gaps stay small."
    >
      <div className="grid grid-cols-[minmax(0,1fr)] gap-4">
        <div className="flex min-w-0 flex-wrap items-start gap-x-10 gap-y-3 rounded-lg border border-border-soft bg-ivory p-3">
          {partitionOptions && onPartition ? (
          <Segmented
            legend="Test set"
            term="holdout"
            options={partitionOptions}
            value={partition}
            onChange={onPartition}
            hint="Primary split: whole location-years drawn at random. Holdout: the most recent year, kept out of training."
          />
          ) : null}
          <Segmented
            legend="Error measure"
            options={[
              { value: "mae", label: "MAE" },
              { value: "rmse", label: "RMSE" },
            ]}
            value={metric}
            onChange={(v) => onMetric(v as "mae" | "rmse")}
            hint={
              <>
                <Term k="mae">MAE</Term> and <Term k="rmse">RMSE</Term>: lower is better.
              </>
            }
          />
        </div>

        <div>
          <Key
            items={[
              { label: ROLE_LONG.baseline, color: ROLE_FILL.baseline.fill },
              { label: ROLE_LONG.ml, color: ROLE_FILL.ml.fill },
              { label: ROLE_LONG.ablation, color: ROLE_FILL.ablation.fill },
            ]}
            line={baseline ? { label: `${baseline.name} baseline level`, color: "#7a5f0e" } : undefined}
          />
          <ChartPanel
            title={`${M} by model, ${partitionLabel}`}
            description={`Horizontal bar chart of ${M} in megagrams per hectare for each model on the ${partitionLabel} test set, sorted from lowest error to highest. The baseline bar is gold with a dashed reference line. Lower is better. Evidence label PREDICTED.`}
            option={option}
            evidence="PREDICTED"
            unit="Mg/ha"
            xTitle={`${M} (Mg/ha)`}
            yTitle=""
            height={typeof window !== "undefined" && window.innerWidth < 640 ? 46 * sorted.length + 70 : Math.max(220, 26 * sorted.length + 62)}
            table={{
              caption: `Error by model, ${partitionLabel}`,
              columns: ["Model", "Role", "MAE (Mg/ha)", "RMSE (Mg/ha)", "R-squared", "Inputs"],
              rows: sorted.map((r) => [r.name, ROLE_LONG[r.role] ?? r.role, r.mae, r.rmse, r.r2, r.info]),
            }}
          />
        </div>

        <StackedTable
          caption={`Leaderboard, ${partitionLabel}. Ranked by ${M}, lowest first.`}
          titleCols={[0, 1]}
          rowHeaderCol={1}
          compact
          columns={[
            { label: "Rank", text: "Rank" },
            { label: "Model", text: "Model" },
            { label: "Role", text: "Role" },
            { label: "Inputs", text: "Inputs", wide: true },
            { label: "MAE", text: "MAE (Mg/ha)", align: "right" },
            { label: "RMSE", text: "RMSE (Mg/ha)", align: "right" },
            { label: <span className="inline-flex items-center">R-squared<InfoTip term="r2" /></span>, text: "R-squared", align: "right" },
            { label: `${M} vs baseline`, text: `${M} vs baseline`, align: "right" },
          ]}
          rows={sorted.map((r, i) => {
            const d = val(r) !== null && baseVal !== null ? (val(r) as number) - baseVal : null;
            return {
              key: r.key,
              className: r.role === "baseline" ? "bg-gold-100/60" : "",
              cells: [
                <span key="rank" className="text-ink-500">{i + 1}</span>,
                r.name,
                <RoleBadge key="role" role={r.role} />,
                <span key="info" className="text-xs font-normal text-ink-700">{r.info}</span>,
                fmtM(r.mae),
                fmtM(r.rmse),
                fmt(r.r2),
                r.role === "baseline" ? "reference (0.000)" : d === null ? "Not evaluated" : diffM(d),
              ],
            };
          })}
        />
      </div>
    </Panel>
  );
}

export interface PartitionSummary {
  partition: string;
  label: string;
  rows: ModelRow[];
  cal: CalRow[];
}

/** Key findings: one honest sentence per test set, built from the exported rows. */
export function Findings({ parts }: { parts: PartitionSummary[] }) {
  const cards = parts.map((p) => {
    const base = p.rows.find((r) => r.role === "baseline");
    const best = bestMl(p.rows);
    const beat = !!best && !!base && best.mae !== null && base.mae !== null && best.mae < base.mae;
    const okN = p.cal.filter((c) => c.ok).length;
    const target = p.cal.find((c) => c.target !== null)?.target ?? null;
    const label = p.label.replace(/^Primary/, "primary");
    return {
      key: p.partition,
      label: p.label,
      beat,
      accuracy: {
        template: beat
          ? "On the {label}, {best} beat the {base} baseline: mean absolute error {a} against {b} Mg/ha."
          : "On the {label}, no machine-learning model beat the {base} baseline. The best, {best}, had a mean absolute error of {a} against {b} Mg/ha.",
        values: { label, best: best ? modelName(best.key) : null, base: base ? modelName(base.key) : null, a: best?.mae == null ? null : +best.mae.toPrecision(3), b: base?.mae == null ? null : +base.mae.toPrecision(3) },
      },
      coverage: {
        template: "{ok} of {n} models met the calibration check for their {t}% prediction intervals.",
        values: { ok: p.cal.length ? okN : null, n: p.cal.length || null, t: target === null ? null : +(target * 100).toPrecision(3) },
      },
    };
  });
  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-2">
      {cards.map((c) => (
        <article key={c.key} className="flex min-w-0 flex-col gap-2 rounded-[10px] border border-border border-l-4 border-l-gold bg-surface p-4 shadow-card">
          <p className="eyebrow m-0">{c.label}</p>
          <h3 className="m-0 text-lg font-bold leading-snug tracking-[-0.01em] text-forest">
            {c.beat ? "A machine-learning model beat the baseline" : "No machine-learning model beat the baseline"}
          </h3>
          <p className="m-0 text-[0.9375rem] leading-relaxed text-ink-700">
            <FindingText template={c.accuracy.template} values={c.accuracy.values} />
          </p>
          <p className="m-0 border-t border-border-soft pt-3 text-sm leading-relaxed text-ink-700">
            <FindingText template={c.coverage.template} values={c.coverage.values} />
          </p>
        </article>
      ))}
    </div>
  );
}

export function Calibration({
  rows,
  partitionLabel,
  manifest,
}: {
  rows: CalRow[];
  partitionLabel: string;
  manifest: Manifest;
}) {
  const sorted = useMemo(() => [...rows].sort((a, b) => Math.abs((a.observed ?? 0) - (a.target ?? 0)) - Math.abs((b.observed ?? 0) - (b.target ?? 0))), [rows]);
  const target = rows.find((r) => r.target !== null)?.target ?? null;
  const pct = (x: number | null) => (x === null ? null : +(x * 100).toPrecision(4));
  const option = useMemo<EChartsCoreOption>(
    () =>
      ({
        grid: { left: 8, right: 28, top: 8, bottom: 44, containLabel: true },
        legend: { show: false },
        tooltip: {
          trigger: "item",
          confine: true,
          formatter: (p: { dataIndex: number }) => {
            const r = sorted[p.dataIndex];
            if (!r) return "";
            return `<div style="font:13px/1.45 system-ui,sans-serif"><b>${esc(r.name)}</b><div>Observed coverage: <b>${esc(fmt(pct(r.observed)))}</b> % of test records</div><div>Target: ${esc(fmt(pct(r.target)))} %</div><div>Mean interval width: ${esc(fmt(r.width))} Mg/ha</div><div>Calibration check: ${r.ok ? "met" : "not met"}</div><div style="margin-top:4px;color:#4a5a52">Evidence: PREDICTED</div></div>`;
          },
        },
        xAxis: { type: "value", min: 0, max: 100, splitLine: { lineStyle: { color: "#e2e8e5" } } },
        yAxis: { type: "category", inverse: true, data: sorted.map((r) => r.name), axisLabel: { width: typeof window !== "undefined" && window.innerWidth < 520 ? 84 : window.innerWidth < 900 ? 138 : 210, overflow: "break", fontSize: 11, color: "#14201b" }, axisTick: { show: false } },
        series: [
          {
            type: "bar",
            barMaxWidth: 26,
            data: sorted.map((r) => ({
              value: pct(r.observed),
              itemStyle: { color: r.ok ? "#0f3d2e" : "#a85a2a", borderRadius: [0, 4, 4, 0] },
              label: { color: "#ffffff" },
            })),
            label: { show: true, position: "insideLeft", fontSize: 11, fontWeight: 700, formatter: (p: { value: number | null }) => fmtM(p.value) },
            markLine:
              target === null
                ? undefined
                : { silent: true, symbol: "none", lineStyle: { type: "dashed", color: "#7a5f0e", width: 1.5 }, label: { show: false }, data: [{ xAxis: pct(target) }] },
          },
        ],
      }) as EChartsCoreOption,
    [sorted, target],
  );
  return (
    <Panel
      id="calibration"
      tour="calibration"
      className="flex h-full flex-col"
      bodyClassName="flex-1"
      title="Can the uncertainty ranges be trusted?"
      term="calibration"
      actions={<ProvenancePopover manifest={manifest} exportId={SLUG.calibration} />}
      footer="A range is well calibrated when the measured yield falls inside it about as often as the target says. The calibration check is the export's own pass or fail flag."
    >
      <div className="grid gap-6">
        <p className="m-0 max-w-3xl text-[0.9375rem] leading-relaxed text-ink-700">
          Each prediction comes with a <Term k="conformal_interval">conformal interval</Term>, a range meant to contain the measured yield at a stated rate.
          Showing {partitionLabel}: bars reach the share of test records that fell inside their interval, and the dashed line marks the target.
        </p>
        {rows.length === 0 ? (
          <NotEvaluatedYet label="interval calibration" />
        ) : (
          <>
            <div>
              <Key
                items={[
                  { label: "Calibration check met", color: "#0f3d2e" },
                  { label: "Not met", color: "#a85a2a" },
                ]}
                line={target === null ? undefined : { label: `Target (${fmt(pct(target))}%)`, color: "#7a5f0e" }}
              />
              <ChartPanel
                title={`Observed coverage of the ${target === null ? "" : `${fmt(pct(target))}% `}intervals, ${partitionLabel}`}
                description="Horizontal bar chart of the share of test records inside each model's prediction interval, with a dashed line at the target share. Dark green bars met the calibration check, rust bars did not. Evidence label PREDICTED."
                option={option}
                evidence="PREDICTED"
                unit="% of test records"
                xTitle="Records inside the interval (%)"
                yTitle=""
                height={typeof window !== "undefined" && window.innerWidth < 640 ? 46 * sorted.length + 70 : Math.max(230, 26 * sorted.length + 70)}
                table={{
                  caption: `Interval calibration, ${partitionLabel}`,
                  columns: ["Model", "Target (share)", "Observed (share)", "Calibration check", "Mean width (Mg/ha)"],
                  rows: sorted.map((r) => [r.name, r.target, r.observed, r.ok ? "met" : "not met", r.width]),
                }}
              />
            </div>
            <details className="rounded-lg border border-border-soft bg-ivory/60 px-3 py-2" data-calibration-details>
              <summary className="cursor-pointer text-sm font-semibold text-forest-700">Calibration table with roles and checks</summary>
              <div className="mt-2">
                <StackedTable
                  caption={`Interval calibration, ${partitionLabel}`}
                  compact
                  columns={[
                    { label: "Model", text: "Model" },
                    { label: "Role", text: "Role" },
                    { label: "Target", text: "Target", align: "right" },
                    { label: "Observed", text: "Observed", align: "right" },
                    { label: "Mean width (Mg/ha)", text: "Mean width (Mg/ha)", align: "right" },
                    { label: "Check", text: "Check" },
                  ]}
                  rows={sorted.map((r) => ({
                    key: r.key,
                    cells: [
                      r.name,
                      <RoleBadge key="role" role={r.role} />,
                      `${fmt(pct(r.target))}%`,
                      `${fmt(pct(r.observed))}%`,
                      fmt(r.width),
                      <span key="check" className={`inline-flex rounded-md border px-2 py-0.5 text-[0.7rem] font-bold uppercase tracking-wider ${r.ok ? "border-forest-600 bg-forest-100 text-forest" : "border-risk-3 bg-[#fdf7ec] text-ink-900"}`}>
                        {r.ok ? "Met" : "Not met"}
                      </span>,
                    ],
                  }))}
                />
              </div>
            </details>
          </>
        )}
      </div>
    </Panel>
  );
}

export interface RankRow {
  key: string;
  name: string;
  role: string;
  spearman: number | null;
  topk: number | null;
}

function Meter({ value }: { value: number | null }) {
  if (value === null) return <span className="text-ink-500">Not defined</span>;
  const w = Math.max(0, Math.min(1, value)) * 100;
  return (
    <span className="inline-flex items-center gap-2 md:justify-end">
      <span aria-hidden="true" className="hidden h-2 w-24 overflow-hidden rounded-full bg-forest-100 sm:inline-block">
        <span className="block h-full rounded-full bg-forest" style={{ width: `${w}%` }} />
      </span>
      <span className="tabular-nums md:w-12 md:text-right">{fmt(value)}</span>
    </span>
  );
}

export function Ranking({ rows, partitionLabel, manifest }: { rows: RankRow[]; partitionLabel: string; manifest: Manifest }) {
  return (
    <Panel
      id="ranking"
      tour="ranking"
      className="flex h-full flex-col"
      bodyClassName="flex-1"
      title="Do models rank hybrids correctly?"
      actions={<ProvenancePopover manifest={manifest} exportId={METRICS_SLUG} />}
      footer="Higher is better for both measures. These are evaluation statistics for the test set, not a selection of hybrids."
    >
      <div className="grid gap-5">
        <p className="m-0 max-w-3xl text-[0.9375rem] leading-relaxed text-ink-700">
          For a short list, order matters more than exact yield. Within each test environment, models are scored on putting hybrids in the right
          order (<Term k="spearman">Spearman correlation</Term>) and on finding the true best ones (<Term k="top_k">top-k overlap</Term>). Models without
          genotype information predict the same value for every hybrid in an environment, so they show Not defined.
        </p>
        {rows.length === 0 ? (
          <NotEvaluatedYet label="ranking metrics" />
        ) : (
          <StackedTable
            caption={`Mean over test environments, ${partitionLabel}.`}
            compact
            columns={[
              { label: "Model", text: "Model" },
              { label: "Role", text: "Role" },
              { label: <span className="inline-flex items-center">Spearman<InfoTip term="spearman" /></span>, text: "Spearman", align: "right" },
              { label: <span className="inline-flex items-center">Top-k overlap<InfoTip term="top_k" /></span>, text: "Top-k overlap", align: "right" },
            ]}
            rows={rows.map((r) => ({
              key: r.key,
              cells: [r.name, <RoleBadge key="role" role={r.role} />, <Meter key="sp" value={r.spearman} />, <Meter key="tk" value={r.topk} />],
            }))}
          />
        )}
      </div>
    </Panel>
  );
}
