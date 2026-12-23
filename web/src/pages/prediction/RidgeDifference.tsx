import type { ReactNode } from "react";
import { Panel } from "../../ui/Panel";
import { StackedTable } from "../../ui/StackedTable";
import { mae3 } from "./claims";
import { modelName } from "./data";
import { RIDGE, type RidgeDiffRow } from "./ridgeDiff";

/** One precision (3 decimals) with an explicit sign, shared by the table, the graphic and its text alternative. */
const signed = (d: number): string => {
  const s = mae3(d);
  return Number(s) === 0 ? "0.000" : d > 0 ? `+${s}` : s;
};
const interval = (r: RidgeDiffRow): string => `${signed(r.ciLow)} to ${signed(r.ciHigh)}`;
/** Distinct values of a count column, ascending, joined for one sentence ("29" or "29, 31"). */
const distinctCounts = (xs: number[]): string => [...new Set(xs)].sort((a, b) => a - b).map((n) => n.toLocaleString("en-US")).join(", ");

// Colours with AA contrast (4.5:1 or better) on white.
const INK = "#14201b";
const MARK = "#0f3d2e";
const ZERO = "#7a5f0e";
const GRID = "#4a5a52";

const W = 340;
const PAD_X = 20;
const ROW_H = 54;
const TOP = 26;

/** Interval graphic: one row per model, dot at the difference, bar from interval low to high, labelled zero line. */
function IntervalGraphic({ rows }: { rows: RidgeDiffRow[] }) {
  const lo = Math.min(0, ...rows.map((r) => r.ciLow));
  const hi = Math.max(0, ...rows.map((r) => r.ciHigh));
  const span = hi - lo || 1;
  const x = (v: number) => PAD_X + ((v - lo) / span) * (W - 2 * PAD_X);
  const plotBottom = TOP + rows.length * ROW_H;
  const H = plotBottom + 68;
  const zeroX = x(0);
  const alt =
    `Differences in mean absolute error from the ${RIDGE.reference} baseline, in Mg per hectare, with intervals. Zero means no difference. ` +
    rows.map((r) => `${modelName(r.model)}: difference ${signed(r.meanDifference)}, interval ${interval(r)}`).join(". ") +
    ".";
  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={alt} className="block h-auto w-full max-w-md" data-testid="ridge-intervals">
      <rect x={0} y={0} width={W} height={H} fill="#ffffff" />
      <line x1={zeroX} x2={zeroX} y1={TOP - 8} y2={plotBottom} stroke={ZERO} strokeWidth={2} />
      <text x={Math.min(Math.max(zeroX, 80), W - 80)} y={TOP - 12} textAnchor="middle" fontSize={12} stroke="none" fontWeight={700} fill={INK}>
        0 = same error as {RIDGE.reference}
      </text>
      {rows.map((r, i) => {
        const y = TOP + i * ROW_H;
        const cy = y + 34;
        return (
          <g key={r.model}>
            <title>{`${modelName(r.model)}: difference ${signed(r.meanDifference)}, interval ${interval(r)}`}</title>
            <text x={PAD_X} y={y + 18} fontSize={13} stroke="none" fontWeight={600} fill={INK}>
              {modelName(r.model)}
            </text>
            <line x1={x(r.ciLow)} x2={x(r.ciHigh)} y1={cy} y2={cy} stroke={MARK} strokeWidth={3} />
            <line x1={x(r.ciLow)} x2={x(r.ciLow)} y1={cy - 6} y2={cy + 6} stroke={MARK} strokeWidth={2} />
            <line x1={x(r.ciHigh)} x2={x(r.ciHigh)} y1={cy - 6} y2={cy + 6} stroke={MARK} strokeWidth={2} />
            <circle cx={x(r.meanDifference)} cy={cy} r={5} fill={MARK} stroke="#ffffff" strokeWidth={1.5} />
          </g>
        );
      })}
      <line x1={PAD_X} x2={W - PAD_X} y1={plotBottom + 4} y2={plotBottom + 4} stroke={GRID} strokeWidth={1} />
      <text x={PAD_X} y={plotBottom + 22} textAnchor="start" fontSize={12} stroke="none" fill={INK}>
        {signed(lo)}
      </text>
      <text x={W - PAD_X} y={plotBottom + 22} textAnchor="end" fontSize={12} stroke="none" fill={INK}>
        {signed(hi)}
      </text>
      <text x={W / 2} y={plotBottom + 42} textAnchor="middle" fontSize={12} stroke="none" fill={INK}>
        Model error minus {RIDGE.reference} error (Mg/ha)
      </text>
      <text x={W / 2} y={plotBottom + 58} textAnchor="middle" fontSize={12} stroke="none" fill={INK}>
        Dot is the difference, bar is the interval
      </text>
    </svg>
  );
}

/** Difference from the ridge baseline: a table and an interval graphic, every value read from the exported rows. */
export function RidgeDifference({ rows, provenance }: { rows: RidgeDiffRow[]; provenance?: ReactNode }) {
  if (rows.length === 0) return null;
  const sites = distinctCounts(rows.map((r) => r.nSites));
  const draws = distinctCounts(rows.map((r) => r.nValidDraws));
  return (
    <Panel
      id="ridge-difference"
      title="How far is each model from the ridge baseline?"
      actions={provenance}
      footer="Differences are model error minus ridge error, in Mg per hectare. Negative means the model had the lower error. The verdict text is the pipeline's own."
    >
      <div className="grid min-w-0 gap-4">
        <p className="m-0 max-w-3xl text-[0.9375rem] leading-relaxed text-ink-700" data-testid="ridge-diff-basis">
          Reference: {RIDGE.reference}. Weighting: plot-weighted. Partition: {RIDGE.partition}. Intervals come from a site-clustered bootstrap, which
          resamples sites (not single plots). Sites: {sites}. Valid bootstrap draws: {draws}.
        </p>
        <StackedTable
          caption="Difference from the ridge baseline (plot-weighted, primary partition)"
          titleCols={[0]}
          rowHeaderCol={0}
          columns={[
            { label: "Model", text: "Model" },
            { label: "Model MAE (Mg/ha)", text: "Model MAE (Mg/ha)", align: "right" },
            { label: "Ridge MAE (Mg/ha)", text: "Ridge MAE (Mg/ha)", align: "right" },
            { label: "Difference (Mg/ha)", text: "Difference (Mg/ha)", align: "right" },
            { label: "Interval low to high", text: "Interval low to high", align: "right" },
            { label: "Verdict", text: "Verdict", wide: true },
          ]}
          rows={rows.map((r) => ({
            key: r.model,
            cells: [modelName(r.model), mae3(r.maeModel), mae3(r.maeReference), signed(r.meanDifference), interval(r), r.verdict],
          }))}
        />
        <div className="min-w-0">
          <IntervalGraphic rows={rows} />
        </div>
      </div>
    </Panel>
  );
}
