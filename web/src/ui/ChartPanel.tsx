import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import type { EChartsCoreOption } from "echarts/core";
import type { EvidenceType } from "../data/loadExport";
import { EvidenceBadge } from "../components/EvidenceBadge";
import { ProvenanceBadgeContext } from "./ProvenancePopover";
import { StackedTable } from "./StackedTable";

export interface ChartTable {
  caption: string;
  columns: string[];
  rows: Array<Array<string | number | null>>;
}

const PALETTE = ["#0f3d2e", "#c9a227", "#a85a2a", "#5f8f78", "#4a5a52", "#7a5f0e"];

function esc(s: unknown): string {
  return String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

/** Default tooltip: series, value with unit, and the Evidence_Label (Req 23.9). */
function makeTooltip(unit: string, evidence: EvidenceType) {
  return (params: unknown) => {
    const list = (Array.isArray(params) ? params : [params]) as Array<{
      seriesName?: string;
      name?: string;
      value?: unknown;
      marker?: string;
      axisValueLabel?: string;
    }>;
    const head = list[0]?.axisValueLabel ?? list[0]?.name ?? "";
    const rows = list
      .map((p) => {
        const v = Array.isArray(p.value) ? p.value.map((x) => (typeof x === "number" ? +x.toPrecision(4) : x)).join(", ") : p.value;
        return `<div>${p.marker ?? ""}${esc(p.seriesName ?? "")}: <b>${esc(v ?? "no value")}</b> ${esc(unit)}</div>`;
      })
      .join("");
    return `<div style="font:13px/1.45 system-ui,sans-serif">${head ? `<div><b>${esc(head)}</b></div>` : ""}${rows}<div style="margin-top:4px;color:#4a5a52">Evidence: ${esc(evidence)}</div></div>`;
  };
}

/** Space needed under a category axis whose labels are rotated, from the longest label, so the axis title clears them. */
function rotatedGap(axis: Record<string, unknown>): number | null {
  const rot = Math.abs(Number((axis.axisLabel as { rotate?: number } | undefined)?.rotate ?? 0));
  const data = axis.data;
  if (rot < 20 || !Array.isArray(data)) return null;
  const longest = Math.max(...data.map((d) => String(d).length));
  return Math.round(longest * 5.8 * Math.sin((rot * Math.PI) / 180) + 28);
}
function withAxisTitle(axis: unknown, title: string, gap: number): unknown {
  const apply = (a: Record<string, unknown>) => ({ name: title, nameLocation: "middle", nameGap: rotatedGap(a) ?? gap, nameTextStyle: { color: "#14201b", fontWeight: 600 }, ...a });
  if (Array.isArray(axis)) return axis.map((a, i) => (i === 0 ? apply(a as Record<string, unknown>) : a));
  return apply((axis ?? {}) as Record<string, unknown>);
}

/**
 * Usage:
 * ```
 * <ChartPanel title="Coverage by budget" description="Line chart of coverage against budget" evidence="SIMULATED"
 *   xTitle="Budget (relative units)" yTitle="Coverage gap closed (share)" unit="share"
 *   option={{ xAxis: { type: "value" }, yAxis: { type: "value" }, series: [{ name: "Greedy", type: "line", data: pairs }] }}
 *   table={{ caption: "Coverage by budget", columns: ["Budget", "Share"], rows }} />
 * ```
 * Wraps Apache ECharts (loaded lazily). Responsive via ResizeObserver, tooltips show value, unit and the
 * Evidence_Label, axis titles carry units, and a "View as table" alternative is always offered when `table`
 * is given. Pass your own `tooltip.formatter` in `option` to override the default tooltip.
 * Animation is disabled when the visitor prefers reduced motion. Data must come from exports.
 */
export function ChartPanel({
  title,
  description,
  option,
  evidence,
  unit,
  xTitle,
  yTitle,
  table,
  height = 340,
  actions,
}: {
  title: string;
  /** Text description for assistive technology (what the chart shows). */
  description: string;
  option: EChartsCoreOption;
  evidence: EvidenceType;
  unit: string;
  xTitle: string;
  yTitle: string;
  table?: ChartTable;
  height?: number;
  actions?: ReactNode;
}) {
  const el = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState(false);
  const headingId = useId();
  const descId = useId();

  useEffect(() => {
    if (!el.current) return;
    let disposed = false;
    let chart: { setOption: (o: unknown, notMerge?: boolean) => void; resize: () => void; dispose: () => void } | null = null;
    let ro: ResizeObserver | null = null;
    (async () => {
      try {
        const { echarts } = await import("./echartsSetup");
        if (disposed || !el.current) return;
        chart = echarts.init(el.current, undefined, { renderer: "canvas" });
        const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
        const o = option as Record<string, unknown>;
        const tooltip = { trigger: "axis", confine: true, formatter: makeTooltip(unit, evidence), ...((o.tooltip as object) ?? {}) };
        chart.setOption(
          {
            color: PALETTE,
            textStyle: { fontFamily: "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif" },
            animation: !reduce,
            legend: { top: 0, ...((o.legend as object) ?? {}) },
            grid: { left: 60, right: 24, top: 48, bottom: 56, containLabel: true },
            ...o,
            ...(() => {
              // Extra room for a legend that wraps on a narrow screen, and for the title under rotated category labels.
              const xa = o.xAxis as Record<string, unknown> | undefined;
              const need = xa && !Array.isArray(xa) ? rotatedGap(xa) : null;
              const narrowLegend = !!o.legend && (o.legend as { show?: boolean }).show !== false && (el.current?.clientWidth ?? 1000) < 520;
              if (need === null && !narrowLegend) return {};
              const g = { left: 60, right: 24, top: 48, bottom: 56, containLabel: true, ...((o.grid as object) ?? {}) };
              return {
                grid: {
                  ...g,
                  top: narrowLegend ? Math.max(g.top, 104) : g.top,
                  bottom: need === null ? g.bottom : Math.max(g.bottom, need + 8),
                },
              };
            })(),
            tooltip,
            xAxis: o.xAxis ? withAxisTitle(o.xAxis, xTitle, 30) : o.xAxis,
            yAxis: o.yAxis ? withAxisTitle(o.yAxis, yTitle, 42) : o.yAxis,
          },
          true,
        );
        ro = new ResizeObserver(() => chart?.resize());
        ro.observe(el.current);
      } catch {
        if (!disposed) setFailed(true);
      }
    })();
    return () => {
      disposed = true;
      ro?.disconnect();
      chart?.dispose();
    };
  }, [option, unit, evidence, xTitle, yTitle]);

  return (
    <figure className="m-0 min-w-0 rounded-[10px] border border-border bg-surface p-4 shadow-card" aria-labelledby={headingId}>
      <figcaption className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <h3 id={headingId} className="m-0 text-base font-bold tracking-[-0.01em] text-forest">
          {title}
        </h3>
        <span className="flex items-center gap-2">
          <EvidenceBadge manifest={{ evidence_type: evidence }} />
          <ProvenanceBadgeContext.Provider value={false}>{actions}</ProvenanceBadgeContext.Provider>
        </span>
      </figcaption>
      <p id={descId} className="sr-only">
        {description}
      </p>
      {failed ? (
        <p role="status" className="m-0 rounded-xl border border-dashed border-border bg-ivory-deep p-4 text-sm text-charcoal-muted">
          The chart could not be drawn. The table below has the same values.
        </p>
      ) : (
        <div ref={el} role="img" aria-labelledby={headingId} aria-describedby={descId} style={{ height }} className="w-full min-w-0" />
      )}
      {table ? (
        <details className="mt-3" open={failed}>
          <summary className="cursor-pointer text-sm font-semibold text-teal-text">View as table</summary>
          <div className="mt-2">
            <StackedTable
              caption={table.caption}
              scrollClass="max-h-72 overflow-y-auto"
              compact
              columns={table.columns.map((c) => ({ label: c, text: c }))}
              rows={table.rows.map((r, i) => ({
                key: String(i),
                cells: r.map((cell) => (cell === null ? "no value" : typeof cell === "number" ? cell.toLocaleString("en-US", { maximumFractionDigits: 4 }) : cell)),
              }))}
            />
          </div>
        </details>
      ) : null}
    </figure>
  );
}
