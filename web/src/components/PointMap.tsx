import { useEffect, useMemo, useRef, useState } from "react";
import type { KeyboardEvent as ReactKeyEvent, PointerEvent as ReactPointerEvent } from "react";
import { fmt } from "../data/csv";

export interface MapPoint {
  id: string;
  lon: number;
  lat: number;
  value?: number | null;
  title: string;
  lines?: string[];
}

const BINS = 5;
const W = 1000;
const MIN_K = 1;
const MAX_K = 40;
const POINT_R = 4.5;

/**
 * Local-data map: SVG points on a plain background. No tiles, fonts or other external
 * requests are made (no tile source is approved in the Decision_Log; Req 17.2, 17.12).
 * Zoom: buttons, + / - keys, or Ctrl + wheel. Pan: drag or arrow keys. Hover shows a tooltip.
 */
export function PointMap({
  title,
  points,
  markers = [],
  markerName,
  valueName,
  valueUnits,
  altText,
}: {
  title: string;
  points: MapPoint[];
  markers?: MapPoint[];
  markerName?: string;
  valueName: string;
  valueUnits: string;
  altText: string;
}) {
  const [view, setView] = useState({ k: 1, tx: 0, ty: 0 });
  const [hover, setHover] = useState<{ p: MapPoint; x: number; y: number } | null>(null);
  const svgRef = useRef<SVGSVGElement>(null);
  const wrapRef = useRef<HTMLDivElement>(null);
  const drag = useRef<{ x: number; y: number; tx: number; ty: number } | null>(null);

  const geom = useMemo(() => {
    const all = [...points, ...markers];
    const lat0 = all.length ? all.reduce((s, p) => s + p.lat, 0) / all.length : 0;
    const cx = Math.cos((lat0 * Math.PI) / 180);
    let minX = Infinity;
    let maxX = -Infinity;
    let minY = Infinity;
    let maxY = -Infinity;
    for (const p of all) {
      const x = p.lon * cx;
      const y = -p.lat;
      minX = Math.min(minX, x);
      maxX = Math.max(maxX, x);
      minY = Math.min(minY, y);
      maxY = Math.max(maxY, y);
    }
    if (!all.length) {
      minX = maxX = minY = maxY = 0;
    }
    const pad = Math.max(maxX - minX, maxY - minY, 1) * 0.04;
    minX -= pad;
    maxX += pad;
    minY -= pad;
    maxY += pad;
    const scale = W / (maxX - minX);
    const H = Math.max(200, (maxY - minY) * scale);
    const proj = (p: MapPoint) => ({ x: (p.lon * cx - minX) * scale, y: (-p.lat - minY) * scale });
    const lonLines: { v: number; x: number }[] = [];
    const latLines: { v: number; y: number }[] = [];
    const lonLo = minX / cx;
    const lonHi = maxX / cx;
    for (let v = Math.ceil(lonLo / 10) * 10; v <= lonHi; v += 10) {
      lonLines.push({ v, x: (v * cx - minX) * scale });
    }
    for (let v = Math.ceil(-maxY / 10) * 10; v <= -minY; v += 10) {
      latLines.push({ v, y: (-v - minY) * scale });
    }
    return { H, proj, lonLines, latLines };
  }, [points, markers]);

  const range = useMemo(() => {
    const vals = points.map((p) => p.value).filter((v): v is number => typeof v === "number");
    if (!vals.length) return null;
    return { min: Math.min(...vals), max: Math.max(...vals) };
  }, [points]);

  const binOf = (v: number): number => {
    if (!range || range.max === range.min) return 1;
    const b = Math.floor(((v - range.min) / (range.max - range.min)) * BINS) + 1;
    return Math.min(BINS, Math.max(1, b));
  };

  useEffect(() => {
    setView({ k: 1, tx: 0, ty: 0 });
    setHover(null);
  }, [geom]);

  const zoomAt = (factor: number, cx: number, cy: number) =>
    setView((v) => {
      const k = Math.min(MAX_K, Math.max(MIN_K, v.k * factor));
      const r = k / v.k;
      return { k, tx: cx - (cx - v.tx) * r, ty: cy - (cy - v.ty) * r };
    });

  const toSvg = (clientX: number, clientY: number) => {
    const rect = svgRef.current!.getBoundingClientRect();
    const s = W / rect.width;
    return { x: (clientX - rect.left) * s, y: (clientY - rect.top) * s, s };
  };

  useEffect(() => {
    const el = svgRef.current;
    if (!el) return;
    const onWheel = (e: WheelEvent) => {
      if (!e.ctrlKey && !e.metaKey) return; // plain scroll keeps scrolling the page
      e.preventDefault();
      const p = toSvg(e.clientX, e.clientY);
      zoomAt(e.deltaY < 0 ? 1.25 : 0.8, p.x, p.y);
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, []);

  const onKeyDown = (e: ReactKeyEvent) => {
    const step = 40;
    const mid = { x: W / 2, y: geom.H / 2 };
    const move = (dx: number, dy: number) => {
      e.preventDefault();
      setView((v) => ({ ...v, tx: v.tx + dx, ty: v.ty + dy }));
    };
    if (e.key === "ArrowLeft") move(step, 0);
    else if (e.key === "ArrowRight") move(-step, 0);
    else if (e.key === "ArrowUp") move(0, step);
    else if (e.key === "ArrowDown") move(0, -step);
    else if (e.key === "+" || e.key === "=") {
      e.preventDefault();
      zoomAt(1.5, mid.x, mid.y);
    } else if (e.key === "-") {
      e.preventDefault();
      zoomAt(1 / 1.5, mid.x, mid.y);
    } else if (e.key === "0") {
      e.preventDefault();
      setView({ k: 1, tx: 0, ty: 0 });
    }
  };

  const showTip = (p: MapPoint, e: ReactPointerEvent) => {
    if (drag.current) return;
    const rect = wrapRef.current!.getBoundingClientRect();
    setHover({ p, x: e.clientX - rect.left, y: e.clientY - rect.top });
  };

  const k = view.k;
  const valued = useMemo(
    () =>
      points.map((p) => {
        const a = geom.proj(p);
        const b = typeof p.value === "number" ? binOf(p.value) : 0;
        return { p, a, b };
      }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [points, geom, range],
  );
  const marked = useMemo(() => markers.map((p) => ({ p, a: geom.proj(p) })), [markers, geom]);

  const step = range ? (range.max - range.min) / BINS : 0;

  return (
    <figure className="map-figure">
      <div
        ref={wrapRef}
        className="map-wrap"
        tabIndex={0}
        role="group"
        aria-label={`${title}. ${altText} Keyboard: arrow keys pan, plus and minus zoom, 0 resets.`}
        onKeyDown={onKeyDown}
      >
        <svg
          ref={svgRef}
          className="map-svg"
          viewBox={`0 0 ${W} ${geom.H}`}
          style={{ aspectRatio: `${W} / ${geom.H}`, touchAction: k > 1 ? "none" : "pan-y" }}
          aria-hidden="true"
          onPointerDown={(e) => {
            drag.current = { x: e.clientX, y: e.clientY, tx: view.tx, ty: view.ty };
            (e.currentTarget as SVGSVGElement).setPointerCapture(e.pointerId);
          }}
          onPointerMove={(e) => {
            const d = drag.current;
            if (!d) return;
            const s = toSvg(e.clientX, e.clientY).s;
            setHover(null);
            setView((v) => ({ ...v, tx: d.tx + (e.clientX - d.x) * s, ty: d.ty + (e.clientY - d.y) * s }));
          }}
          onPointerUp={() => {
            drag.current = null;
          }}
          onPointerCancel={() => {
            drag.current = null;
          }}
          onPointerLeave={() => setHover(null)}
        >
          <rect x="0" y="0" width={W} height={geom.H} className="map-bg" />
          <g transform={`translate(${view.tx} ${view.ty}) scale(${k})`}>
            {geom.lonLines.map((l) => (
              <line key={`lo${l.v}`} x1={l.x} x2={l.x} y1={0} y2={geom.H} className="graticule" />
            ))}
            {geom.latLines.map((l) => (
              <line key={`la${l.v}`} y1={l.y} y2={l.y} x1={0} x2={W} className="graticule" />
            ))}
            {valued.map(({ p, a, b }) => (
              <circle
                key={p.id}
                cx={a.x}
                cy={a.y}
                r={POINT_R / k}
                className={b ? `pt bin-${b}` : "pt bin-none"}
                onPointerEnter={(e) => showTip(p, e)}
                onPointerLeave={() => setHover(null)}
              />
            ))}
            {marked.map(({ p, a }) => {
              const s = (POINT_R * 1.3) / k;
              return (
                <rect
                  key={p.id}
                  x={a.x - s}
                  y={a.y - s}
                  width={2 * s}
                  height={2 * s}
                  transform={`rotate(45 ${a.x} ${a.y})`}
                  className="pt marker"
                  onPointerEnter={(e) => showTip(p, e)}
                  onPointerLeave={() => setHover(null)}
                />
              );
            })}
          </g>
        </svg>
        {hover ? (
          <div className="map-tip" style={{ left: hover.x + 12, top: hover.y + 12 }} role="tooltip">
            <strong>{hover.p.title}</strong>
            {hover.p.lines?.map((l) => (
              <div key={l}>{l}</div>
            ))}
          </div>
        ) : null}
        <div className="map-buttons">
          <button type="button" onClick={() => zoomAt(1.5, W / 2, geom.H / 2)} aria-label="Zoom in">
            +
          </button>
          <button type="button" onClick={() => zoomAt(1 / 1.5, W / 2, geom.H / 2)} aria-label="Zoom out">
            &minus;
          </button>
          <button type="button" onClick={() => setView({ k: 1, tx: 0, ty: 0 })}>
            Reset view
          </button>
        </div>
      </div>
      <figcaption>
        <div className="legend" aria-label={`Legend for ${valueName}`}>
          {range ? (
            <>
              <strong>{valueName}</strong> ({valueUnits}): minimum {fmt(range.min)}, maximum {fmt(range.max)}
              <ul className="legend-bins">
                {Array.from({ length: BINS }, (_, i) => (
                  <li key={i}>
                    <svg width="16" height="16" aria-hidden="true">
                      <circle cx="8" cy="8" r="6" className={`pt bin-${i + 1}`} />
                    </svg>
                    {fmt(range.min + i * step)} to {fmt(i === BINS - 1 ? range.max : range.min + (i + 1) * step)}
                  </li>
                ))}
              </ul>
            </>
          ) : points.length === 0 && markers.length === 0 ? (
            <span>No points to plot.</span>
          ) : null}
          {markerName && markers.length > 0 ? (
            <div>
              <svg width="16" height="16" aria-hidden="true">
                <rect x="3" y="3" width="10" height="10" transform="rotate(45 8 8)" className="pt marker" />
              </svg>{" "}
              {markerName}
            </div>
          ) : null}
        </div>
        <p className="hint">
          Plain background, equirectangular projection, graticule every 10 degrees. No map tiles are loaded
          (no tile source is approved). Ctrl + scroll or the buttons zoom; drag pans.
        </p>
      </figcaption>
    </figure>
  );
}
