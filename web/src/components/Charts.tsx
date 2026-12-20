import { useEffect, useRef, useState } from "react";
import type { RefObject } from "react";
import { fmt } from "../data/csv";

function useWidth(): [RefObject<HTMLDivElement | null>, number] {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(0);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const read = () => setW(el.clientWidth);
    read();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(read);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, w];
}

export interface LinePoint {
  x: number;
  y: number;
}
export interface LineSeries {
  id: string;
  name: string;
  points: LinePoint[];
}

const H = 320;
const M = { l: 62, r: 16, t: 14, b: 54 };

/** Line chart with axis titles that carry units, a legend, hover values and an optional highlighted x. */
export function LineChart({
  series,
  xTitle,
  yTitle,
  title,
  altText,
  highlightX,
}: {
  series: LineSeries[];
  xTitle: string;
  yTitle: string;
  title: string;
  altText: string;
  highlightX?: number;
}) {
  const [ref, width] = useWidth();
  const [tip, setTip] = useState<{ s: string; x: number; y: number } | null>(null);
  const xs = [...new Set(series.flatMap((s) => s.points.map((p) => p.x)))].sort((a, b) => a - b);
  const ys = series.flatMap((s) => s.points.map((p) => p.y));
  const xMin = xs.length ? xs[0] : 0;
  const xMax = xs.length ? xs[xs.length - 1] : 1;
  const yMin = Math.min(0, ...ys);
  const yMax = ys.length ? Math.max(...ys) : 1;
  const w = Math.max(width, 260);
  const px = (x: number) => M.l + (xMax === xMin ? 0.5 : (x - xMin) / (xMax - xMin)) * (w - M.l - M.r);
  const py = (y: number) => H - M.b - (yMax === yMin ? 0 : (y - yMin) / (yMax - yMin)) * (H - M.t - M.b);
  const yTicks = Array.from({ length: 5 }, (_, i) => yMin + ((yMax - yMin) * i) / 4);
  return (
    <figure className="chart-figure">
      <div ref={ref} className="chart-wrap" role="img" aria-label={`${title}. ${altText}`}>
        <svg width={w} height={H} aria-hidden="true">
          {yTicks.map((t) => (
            <g key={t}>
              <line x1={M.l} x2={w - M.r} y1={py(t)} y2={py(t)} className="grid" />
              <text x={M.l - 6} y={py(t) + 4} textAnchor="end" className="tick">
                {fmt(t)}
              </text>
            </g>
          ))}
          {xs.map((x) => (
            <text key={x} x={px(x)} y={H - M.b + 18} textAnchor="middle" className="tick">
              {fmt(x)}
            </text>
          ))}
          <line x1={M.l} x2={w - M.r} y1={H - M.b} y2={H - M.b} className="axis" />
          <line x1={M.l} x2={M.l} y1={M.t} y2={H - M.b} className="axis" />
          {highlightX !== undefined && xs.includes(highlightX) ? (
            <line x1={px(highlightX)} x2={px(highlightX)} y1={M.t} y2={H - M.b} className="highlight" />
          ) : null}
          {series.map((s, i) => (
            <g key={s.id} className={`series series-${(i % 4) + 1}`}>
              <polyline
                fill="none"
                points={s.points.map((p) => `${px(p.x)},${py(p.y)}`).join(" ")}
                className="line"
              />
              {s.points.map((p) => (
                <circle
                  key={p.x}
                  cx={px(p.x)}
                  cy={py(p.y)}
                  r={5}
                  className="dot"
                  onPointerEnter={() =>
                    setTip({ s: `${s.name}: ${fmt(p.y)} at ${fmt(p.x)}`, x: px(p.x), y: py(p.y) })
                  }
                  onPointerLeave={() => setTip(null)}
                />
              ))}
            </g>
          ))}
          <text x={(M.l + w - M.r) / 2} y={H - 8} textAnchor="middle" className="axis-title">
            {xTitle}
          </text>
          <text
            transform={`translate(14 ${(M.t + H - M.b) / 2}) rotate(-90)`}
            textAnchor="middle"
            className="axis-title"
          >
            {yTitle}
          </text>
        </svg>
        {tip ? (
          <div className="map-tip" style={{ left: Math.min(tip.x + 10, w - 180), top: tip.y - 8 }} role="tooltip">
            {tip.s}
          </div>
        ) : null}
      </div>
      <figcaption>
        <ul className="legend-bins" aria-label="Legend">
          {series.map((s, i) => (
            <li key={s.id}>
              <svg width="28" height="14" aria-hidden="true" className={`series series-${(i % 4) + 1}`}>
                <line x1="2" x2="26" y1="7" y2="7" className="line" />
                <circle cx="14" cy="7" r="4" className="dot" />
              </svg>
              {s.name}
            </li>
          ))}
        </ul>
      </figcaption>
    </figure>
  );
}

export interface Bar {
  id: string;
  label: string;
  value: number;
  group: number;
  note?: string;
}

/** Horizontal bars (HTML, wraps on narrow screens) from a zero line; axis title carries units. */
export function BarList({
  bars,
  axisTitle,
  title,
  altText,
  groupNames,
}: {
  bars: Bar[];
  axisTitle: string;
  title: string;
  altText: string;
  groupNames: string[];
}) {
  const vals = bars.map((b) => b.value);
  const lo = Math.min(0, ...vals);
  const hi = Math.max(0, ...vals);
  const span = hi - lo || 1;
  return (
    <figure className="chart-figure">
      <div role="img" aria-label={`${title}. ${altText}`}>
        <ul className="bars">
          {bars.map((b) => (
            <li key={b.id}>
              <span className="bar-label">
                {b.label}
                {b.note ? <span className="muted"> ({b.note})</span> : null}
              </span>
              <span className="bar-track">
                <span
                  className={`bar bar-g${(b.group % 3) + 1}`}
                  style={{
                    left: `${((Math.min(0, b.value) - lo) / span) * 100}%`,
                    width: `${(Math.abs(b.value) / span) * 100}%`,
                  }}
                />
                <span className="bar-zero" style={{ left: `${((0 - lo) / span) * 100}%` }} />
              </span>
              <span className="bar-value">{fmt(b.value)}</span>
            </li>
          ))}
        </ul>
        <p className="axis-caption">
          {axisTitle}. Scale runs from {fmt(lo)} to {fmt(hi)}; the vertical rule marks zero.
        </p>
      </div>
      <figcaption>
        <ul className="legend-bins" aria-label="Legend">
          {groupNames.map((g, i) => (
            <li key={g}>
              <span className={`swatch bar-g${(i % 3) + 1}`} aria-hidden="true" />
              {g}
            </li>
          ))}
        </ul>
      </figcaption>
    </figure>
  );
}
