import { useCallback, useEffect, useId, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import type { FeatureCollection, Geometry, Position } from "geojson";
import type { GeoJSONSource, Map as MlMap, StyleSpecification } from "maplibre-gl";
import type { EvidenceType } from "../data/loadExport";
import { EvidenceBadge } from "../components/EvidenceBadge";
import { NotEvaluatedYet } from "../components/NotEvaluatedYet";
import type { GlossaryKey } from "./glossary";
import { InfoTip } from "./InfoTip";
import { Skeleton } from "./Skeleton";
import { IconClose, IconMap } from "./icons";
import { useMapBackground, type Background } from "./map/background";
import { formatProp, normalizeQuery, prettyKey } from "./map/format";
import { boundsOfFeatures, LOWER_48, type Bounds } from "./map/geo";
import { DEFAULT_RAMP, NODATA_FILL, NODATA_STROKE, NO_VALUE } from "./map/colours";
import { scaleDomain } from "./map/scale";
import { MapTable } from "./map/MapTable";

export { DEFAULT_RAMP };

/** County (or point) features as exported by the pipeline. Properties carry FIPS, name and the plotted values. */
export type Shapes = FeatureCollection<Geometry, Record<string, unknown> | null>;
export type ShapeProps = Record<string, unknown>;

export interface MapScenario {
  id: string;
  label: string;
}

/** A second scenario drawn beside the main map with a synchronised camera (optional compare mode). */
export interface MapCompare {
  shapes: Shapes | null | undefined;
  /** Id of the scenario drawn on the second map. */
  scenario: string;
  scenarios: MapScenario[];
  onScenarioChange: (id: string) => void;
}

/** One class of a categorical map view: a colour plus a pattern, so colour is never the only channel. */
export interface MapCategory {
  id: string;
  label: string;
  definition: string;
  color: string;
  pattern: "solid" | "hatch" | "dots";
  /** Plain-words name of the pattern, shown in the legend. */
  patternName: string;
  /** Counties in this class, counted by the page from the exports. */
  count: number;
}
/** Categorical view: counties are coloured by the class id held in `key`, instead of a numeric ramp. */
export interface MapCategories {
  key: string;
  items: MapCategory[];
  /** Visible notes under the class list (limits of the view). */
  note: ReactNode;
}

export interface MapPanelProps {
  /** Categorical view (for example model agreement). Replaces the numeric legend, fill and table value column. */
  categories?: MapCategories;
  /** Accessible name of the map, for example "County gap score, observed baseline". */
  label: string;
  /** County shapes with values in properties. `null` or `undefined` renders "Not evaluated yet". */
  shapes: Shapes | null | undefined;
  /** Property holding the plotted number. Missing or non-numeric values stay unfilled (never zero). */
  valueKey: string;
  /** Unit text shown with every value, for example "score (unitless)". */
  unit: string;
  /** Name of the plotted quantity, for example "Gap score". */
  valueLabel: string;
  valueTerm?: GlossaryKey;
  /** Evidence_Label of the plotted values (from the export manifest). */
  evidence: EvidenceType;
  /** Precomputed scenarios. Switching only calls `onScenarioChange`; the page swaps `shapes`. */
  scenarios?: MapScenario[];
  scenario?: string;
  onScenarioChange?: (id: string) => void;
  /** Hide the built-in scenario picker when the page already offers one (labels in compare mode still come from `scenarios`). */
  hideScenarioPicker?: boolean;
  /** Below 640 px, show the map first and the controls under it, so the map is in the first viewport. */
  controlsBelowMapOnMobile?: boolean;
  /** Property names. Defaults: "fips" and "name". */
  fipsKey?: string;
  nameKey?: string;
  /** Optional trial-location points layer with a visibility toggle. */
  points?: Shapes | null;
  pointsLabel?: string;
  /** Controlled selection by FIPS. Omit for internal selection. */
  selectedFips?: string | null;
  onSelect?: (fips: string | null, props: ShapeProps | null) => void;
  /** Extra detail rows for the selected county. Replaces the generic list of every property. */
  renderDetail?: (props: ShapeProps) => ReactNode;
  formatValue?: (n: number) => string;
  /** County boundary citation, shown beside the basemap attribution. */
  boundarySource?: string;
  /** Tailwind height classes for the map area. */
  heightClass?: string;
  /** Light-to-dark colour ramp (colorblind-safe sequential). */
  ramp?: string[];
  /**
   * "linear" (default) spreads the ramp evenly from the data minimum to the maximum.
   * "quantile" colours counties by equal-count bins (quintiles for a five-colour ramp), so a few
   * extreme counties do not turn the rest pale. Use it for skewed measures. The legend still states
   * the true minimum and maximum and lists every bin edge.
   */
  scale?: "linear" | "quantile";
  /**
   * Values that set the colour scale (linear range and quantile bins) instead of this panel's own values. Two panels shown
   * together pass the same array, the union of both maps' values, so equal colours mean equal values. The legend says the scale is shared.
   */
  scaleValues?: number[];
  /**
   * Draw every U.S. county as an outline (non-analysis counties filled near white) and the state borders from the
   * local exports, centre the first view on the lower 48 states and enable county search and the state selector.
   * Default true.
   */
  background?: boolean;
  /** Extra controls rendered in the toolbar, for example a metric switch. */
  toolbarExtra?: ReactNode;
  /** Adds a "Compare" toggle that draws a second scenario beside the map, with synchronised pan and zoom. */
  compareWith?: MapCompare;
  /** Readable names for property keys in the county profile. */
  propLabels?: Record<string, string>;
  /** Property keys left out of the county profile. */
  hideProps?: string[];
  /** Property holding a rank to show in the tooltip when present. Default "candidate_rank". */
  rankKey?: string;
  /**
   * Explains a plotted value of exactly 0 (for example "0 = covered" for the gap score). When set and the plotted
   * measure has zeros, the legend gets a separate swatch with the zero count and a zero-valued county's tooltip and
   * profile carry the `tooltip` wording. Counts come from the plotted shapes, never from text.
   */
  zeroNote?: { legend: string; tooltip: string };
  /** A note rendered inside the controls box, under the toolbar rows (for example the gap-score explanation). */
  controlsNote?: ReactNode;
  /** Extra height classes applied only at 640 px and below, for example `max-sm:h-[max(420px,60svh)]`. */
  mobileHeightClass?: string;
  /**
   * Extra content in the county profile, below the standard rows, for the selected county (also for a county outside the
   * analysis, where `inAnalysis` is false and `props` is null). Other maps leave it out.
   */
  profileExtras?: (info: { fips: string; name: string; state: string; inAnalysis: boolean; props: ShapeProps | null }) => ReactNode;
  /** Called with the FIPS of a county picked on the map or in the search. Return true to swallow the pick (the selection stays). */
  interceptPick?: (fips: string) => boolean;
  /** One sentence added to the hover tooltip, for example what the plotted measure means. */
  tooltipNote?: string;
  /** Put the legend and the county profile under the map (two columns from 768 px) instead of beside it. For maps in a narrow column. */
  stacked?: boolean;
  /**
   * For the "above threshold" measure (Req 22): the legend names within-cutoff close matches (0), above-cutoff counties (1) and
   * counties where the two climate models disagree (the exported ensemble flag 0.5), and the map draws a hatch over the 0.5 counties.
   * The values and counts come from the plotted exports; nothing is derived.
   */
  thresholdLegend?: boolean;
  /** Set false where a ranked list beside the map already is its tabular alternative (the planner). Default true. */
  tableAlt?: boolean;
}
/** Ensemble flag the export writes when exactly one of two climate models puts a county above the cutoff. */
export const MODEL_DISAGREE = 0.5;
const NEVER_FILTER = ["==", ["get", "__never__"], "__never__"];
const HATCH_INK = "#14201b";

/** CSS background for a legend swatch or table chip of a category (same pattern as the map layers). */
export function categoryBackground(c: Pick<MapCategory, "color" | "pattern">): string {
  if (c.pattern === "hatch") return `repeating-linear-gradient(45deg, ${HATCH_INK} 0 1.5px, ${c.color} 1.5px 4px)`;
  if (c.pattern === "dots") return `radial-gradient(circle at center, ${HATCH_INK} 0.9px, transparent 1.2px) 0 0 / 4px 4px, ${c.color}`;
  return c.color;
}
/** MapLibre `fill-color` expression for a categorical view. */
function categoryFill(cat: MapCategories): unknown {
  return ["match", ["get", cat.key], ...cat.items.flatMap((c) => [c.id, c.color]), NO_VALUE];
}
/** MapLibre filter that is true for counties of the classes drawn with `pattern`. */
function categoryFilter(cat: MapCategories | undefined, pattern: "hatch" | "dots"): unknown {
  const ids = (cat?.items ?? []).filter((c) => c.pattern === pattern).map((c) => c.id);
  return ids.length > 0 ? ["match", ["get", cat!.key], ids, true, false] : NEVER_FILTER;
}

/** Approved basemap: CARTO Positron, no API key (Decision_Log, Req 23.13). */
const POSITRON_STYLE = "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json";
export const BASEMAP_ATTRIBUTION = "© OpenStreetMap contributors © CARTO";
const DEFAULT_BOUNDARY = "US Census Bureau, cartographic boundary file cb_2021_us_county_20m";
const OUTSIDE_TEXT = "Not in analysis (outside top 95% of production)";
const BLANK_STYLE: StyleSpecification = {
  version: 8,
  sources: {},
  layers: [{ id: "background", type: "background", paint: { "background-color": "#eef2f0" } }],
};
const EMPTY_FC = { type: "FeatureCollection", features: [] } as unknown as Shapes;
const NO_FILTER = ["==", ["get", "fips"], ""];

function prefersReducedMotion() {
  return typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
}

async function fetchBasemapStyle(): Promise<StyleSpecification | null> {
  const ctl = new AbortController();
  const timer = window.setTimeout(() => ctl.abort(), 8000);
  try {
    const res = await fetch(POSITRON_STYLE, { signal: ctl.signal });
    if (!res.ok) return null;
    return (await res.json()) as StyleSpecification;
  } catch {
    return null;
  } finally {
    window.clearTimeout(timer);
  }
}

function numberOf(v: unknown): number | null {
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

function boundsOf(shapes: Shapes): Bounds {
  return boundsOfFeatures(shapes.features, LOWER_48);
}

function hexToRgb(h: string): [number, number, number] {
  const n = parseInt(h.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

function colorAt(v: number, min: number, max: number, ramp: string[]): string {
  if (max === min) return ramp[ramp.length - 1];
  const t = Math.min(1, Math.max(0, (v - min) / (max - min))) * (ramp.length - 1);
  const i = Math.min(ramp.length - 2, Math.floor(t));
  const a = hexToRgb(ramp[i]);
  const b = hexToRgb(ramp[i + 1]);
  const f = t - i;
  return `rgb(${a.map((x, k) => Math.round(x + (b[k] - x) * f)).join(",")})`;
}

/**
 * Equal-count bins. `edges` are the interior bin edges (strictly increasing). When more than one bin's worth of
 * counties share the lowest value (for example many zeros), those counties form the first bin on their own and the
 * remaining counties are split into equal-count bins.
 */
export interface QuantileScale {
  edges: number[];
  colors: string[];
  bins: { lo: number; hi: number; color: string; count: number }[];
}
export function quantileScale(values: number[], min: number, max: number, ramp: string[]): QuantileScale {
  const sorted = [...values].sort((a, b) => a - b);
  const lowerTied = values.filter((v) => v === min).length / values.length > 1 / ramp.length;
  const pool = lowerTied ? sorted.filter((v) => v > min) : sorted;
  const nb = lowerTied ? ramp.length - 1 : ramp.length;
  const at = (q: number) => {
    const pos = q * (pool.length - 1);
    const i = Math.floor(pos);
    const f = pos - i;
    return i + 1 < pool.length ? pool[i] + (pool[i + 1] - pool[i]) * f : pool[i];
  };
  const edges: number[] = lowerTied && pool.length > 0 ? [pool[0]] : [];
  for (let k = 1; k < nb && pool.length > 0; k++) {
    const e = at(k / nb);
    if (e > min && e < max && (edges.length === 0 || e > edges[edges.length - 1])) edges.push(e);
  }
  const n = edges.length + 1;
  const colors = Array.from({ length: n }, (_, i) => ramp[n === 1 ? ramp.length - 1 : Math.round((i * (ramp.length - 1)) / (n - 1))]);
  const lows = [min, ...edges];
  const highs = lowerTied && edges.length > 0 ? [min, ...edges.slice(1), max] : [...edges, max];
  const counts = colors.map(() => 0);
  for (const v of values) {
    let i = 0;
    while (i < edges.length && v >= edges[i]) i++;
    counts[i]++;
  }
  return { edges, colors, bins: colors.map((color, i) => ({ lo: lows[i], hi: highs[i], color, count: counts[i] })) };
}
function quantileColor(v: number, q: QuantileScale): string {
  let i = 0;
  while (i < q.edges.length && v >= q.edges[i]) i++;
  return q.colors[i];
}
function fillExpression(valueKey: string, min: number, max: number, ramp: string[], q: QuantileScale | null): unknown {
  if (!Number.isFinite(min)) return NO_VALUE;
  const isNum = ["==", ["typeof", ["get", valueKey]], "number"];
  if (min === max) return ["case", isNum, ramp[ramp.length - 1], NO_VALUE];
  if (q) {
    if (q.edges.length === 0) return ["case", isNum, q.colors[0], NO_VALUE];
    const steps = q.edges.flatMap((e, i) => [e, q.colors[i + 1]]);
    return ["case", isNum, ["step", ["get", valueKey], q.colors[0], ...steps], NO_VALUE];
  }
  const stops = ramp.flatMap((c, i) => [min + ((max - min) * i) / (ramp.length - 1), c]);
  return ["case", isNum, ["interpolate", ["linear"], ["get", valueKey], ...stops], NO_VALUE];
}

function defaultFormat(n: number) {
  return n.toLocaleString("en-US", { maximumSignificantDigits: 4 });
}

/** Plain SVG renderer used only when WebGL is unavailable. Equirectangular, no basemap. */
function SvgShapes({
  shapes,
  valueKey,
  min,
  max,
  ramp,
  quantile,
  fipsKey,
  selected,
  hatch,
  categories,
  onPick,
  onHover,
}: {
  hatch: boolean;
  categories?: MapCategories;
  shapes: Shapes;
  valueKey: string;
  min: number;
  max: number;
  ramp: string[];
  quantile: QuantileScale | null;
  fipsKey: string;
  selected: string | null;
  onPick: (props: ShapeProps) => void;
  onHover: (props: ShapeProps | null, x: number, y: number) => void;
}) {
  const paths = useMemo(() => {
    const [[w, s], [e, n]] = boundsOf(shapes);
    const k = Math.cos((((s + n) / 2) * Math.PI) / 180);
    const W = (e - w) * k;
    const H = n - s;
    const pt = ([x, y]: Position) => `${((x - w) * k).toFixed(3)},${(n - y).toFixed(3)}`;
    const ring = (r: Position[]) => `M${r.map(pt).join("L")}Z`;
    const d = (g: Geometry | null): string => {
      if (!g) return "";
      if (g.type === "Polygon") return g.coordinates.map(ring).join("");
      if (g.type === "MultiPolygon") return g.coordinates.map((p) => p.map(ring).join("")).join("");
      return "";
    };
    return { W, H, items: shapes.features.map((f) => ({ d: d(f.geometry), props: f.properties ?? {} })) };
  }, [shapes]);
  return (
    <svg
      viewBox={`0 0 ${paths.W} ${paths.H}`}
      className="absolute inset-0 size-full bg-ivory-deep"
      preserveAspectRatio="xMidYMid meet"
      role="img"
      aria-label="County shapes on a plain background"
      onMouseLeave={() => onHover(null, 0, 0)}
    >
      <defs>
        <pattern id="svg-hatch" width="1.2" height="1.2" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <line x1="0" y1="0" x2="0" y2="1.2" stroke={HATCH_INK} strokeWidth="0.22" />
        </pattern>
        <pattern id="svg-dots" width="1.2" height="1.2" patternUnits="userSpaceOnUse">
          <circle cx="0.6" cy="0.6" r="0.2" fill={HATCH_INK} />
        </pattern>
      </defs>
      {paths.items.map((it, i) => {
        const v = numberOf(it.props[valueKey]);
        const fips = String(it.props[fipsKey] ?? i);
        return (
          <path
            key={fips}
            d={it.d}
            fill={
              categories
                ? (categories.items.find((c) => c.id === it.props[categories.key])?.color ?? NO_VALUE)
                : v === null
                  ? NO_VALUE
                  : quantile
                    ? quantileColor(v, quantile)
                    : colorAt(v, min, max, ramp)
            }
            stroke={selected === fips ? "#0f3d2e" : "#6f8077"}
            strokeWidth={selected === fips ? 2.5 : 0.5}
            vectorEffect="non-scaling-stroke"
            onMouseMove={(ev) => onHover(it.props, ev.clientX, ev.clientY)}
            onClick={() => onPick(it.props)}
          />
        );
      })}
      {categories
        ? paths.items.map((it, i) => {
            const pattern = categories.items.find((c) => c.id === it.props[categories.key])?.pattern;
            return pattern === "hatch" || pattern === "dots" ? (
              <path key={`h${i}`} d={it.d} fill={pattern === "hatch" ? "url(#svg-hatch)" : "url(#svg-dots)"} stroke="none" pointerEvents="none" />
            ) : null;
          })
        : hatch
          ? paths.items.map((it, i) =>
              numberOf(it.props[valueKey]) === MODEL_DISAGREE ? (
                <path key={`h${i}`} d={it.d} fill="url(#svg-hatch)" stroke="none" pointerEvents="none" />
              ) : null,
            )
          : null}
    </svg>
  );
}

interface HoverInfo {
  side: "a" | "b";
  x: number;
  y: number;
  w: number;
  h: number;
  props: ShapeProps;
  outside: boolean;
}

const PHONE_QUERY = "(max-width: 640px)";
const isPhone = () => typeof window !== "undefined" && window.matchMedia(PHONE_QUERY).matches;
const PHONE_SOUTH = 25.6;
const PHONE_NORTH = 49.45;
const mercatorY = (lat: number) => Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360));

/**
 * Camera for a frame that is much narrower than the outline is wide (a phone). Fitting the whole width would leave
 * empty bands above and below, so the camera fills the frame height with the bounds' latitude span and shows the
 * middle of the longitude span at that scale. "Reset view" and a resize return to this camera. Returns null when the
 * bounds already fit by width (the ordinary `fitBounds` is used then).
 */
export function phoneCamera(map: MlMap, b: Bounds, pad = 4): { center: [number, number]; zoom: number } | null {
  const el = map.getContainer();
  const w = el.clientWidth;
  const h = el.clientHeight;
  if (w <= 0 || h <= pad * 2 + 40) return null;
  // For the lower 48 the frame shows the middle of the country, whose land runs from the southern tip of Texas to the Lake of
  // the Woods; the Florida Keys and Maine are outside it, so the south and north limits are tightened to avoid empty bands.
  const isLower48 = b[0][1] === LOWER_48[0][1] && b[1][1] === LOWER_48[1][1];
  const south = isLower48 ? PHONE_SOUTH : b[0][1];
  const north = isLower48 ? PHONE_NORTH : b[1][1];
  const spanY = mercatorY(north) - mercatorY(south);
  const halfLon = ((spanY * w) / (h - pad * 2) / 2) * (180 / Math.PI);
  const cx = (b[0][0] + b[1][0]) / 2;
  if (halfLon * 2 >= b[1][0] - b[0][0]) return null;
  const cam = map.cameraForBounds([[cx - halfLon, south], [cx + halfLon, north]], { padding: { top: pad, bottom: pad, left: 0, right: 0 } });
  if (!cam || !cam.center) return null;
  const c = cam.center as unknown as { lng?: number; lat: number; lon?: number } | [number, number];
  const center: [number, number] = Array.isArray(c) ? [c[0], c[1]] : [c.lng ?? c.lon ?? 0, c.lat];
  return { center, zoom: cam.zoom ?? 3 };
}
interface GlMapProps {
  side: "a" | "b";
  label: string;
  shapes: Shapes;
  fill: unknown;
  hatchFilter: unknown;
  dotsFilter: unknown;
  fipsKey: string;
  bg: Background | null;
  points?: Shapes | null;
  showPoints: boolean;
  selected: string | null;
  bounds: Bounds;
  boundarySource: string;
  getCamera?: () => { center: [number, number]; zoom: number } | null;
  onPick: (props: ShapeProps, outside: boolean) => void;
  onHover: (h: HoverInfo | null) => void;
  onMap: (side: "a" | "b", map: MlMap | null) => void;
  onMode: (mode: "gl" | "svg") => void;
  onNotice: (msg: string) => void;
}

/** One MapLibre map with the background, value, outline, highlight and trial-point layers. */
function GlMap(props: GlMapProps) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MlMap | null>(null);
  const live = useRef(props);
  live.current = props;
  const [ready, setReady] = useState(false);
  const { shapes, fill, bg, points, showPoints, selected, fipsKey } = props;

  useEffect(() => {
    let cancelled = false;
    let map: MlMap | null = null;
    let onResize: (() => void) | null = null;
    (async () => {
      let ml: typeof import("maplibre-gl");
      try {
        ml = await import("maplibre-gl");
        // Vite does not emit the worker file by itself in production builds, so point MapLibre at it.
        const worker = await import("maplibre-gl/dist/maplibre-gl-worker.mjs?url");
        ml.setWorkerUrl(worker.default);
        await import("maplibre-gl/dist/maplibre-gl.css");
      } catch {
        if (!cancelled) {
          live.current.onMode("svg");
          live.current.onNotice("The map library could not be loaded. County shapes are shown on a plain background.");
        }
        return;
      }
      const style = await fetchBasemapStyle();
      if (cancelled || !container.current) return;
      if (!style) live.current.onNotice("The basemap could not be loaded. County shapes are shown on a plain background.");
      const cam = live.current.getCamera?.() ?? null;
      try {
        map = new ml.Map({
          container: container.current,
          style: style ?? BLANK_STYLE,
          ...(cam ? { center: cam.center, zoom: cam.zoom } : { bounds: live.current.bounds, fitBoundsOptions: { padding: 12 } }),
          attributionControl: false,
          dragRotate: false,
          pitchWithRotate: false,
          touchPitch: false,
        });
      } catch {
        if (!cancelled) {
          live.current.onMode("svg");
          live.current.onNotice("Interactive map graphics are not available in this browser. County shapes are shown on a plain background.");
        }
        return;
      }
      mapRef.current = map;
      if (!cam && isPhone()) {
        const pc = phoneCamera(map, live.current.bounds);
        if (pc) map.jumpTo(pc);
      }
      // Refit on resize or rotation until the visitor moves the map themselves.
      let moved = false;
      const markMoved = (e: { originalEvent?: unknown }) => {
        if (e.originalEvent) moved = true;
      };
      map.on("dragstart", markMoved);
      map.on("zoomstart", markMoved);
      onResize = () => {
        if (!map || moved || live.current.side !== "a") return;
        map.resize();
        const pc = isPhone() ? phoneCamera(map, live.current.bounds) : null;
        if (pc) map.jumpTo(pc);
        else map.fitBounds(live.current.bounds, { padding: 12, duration: 0 });
      };
      window.addEventListener("resize", onResize);
      const side = live.current.side;      live.current.onMode("gl");
      map.touchZoomRotate.disableRotation();
      if (side === "a") {
        map.addControl(new ml.NavigationControl({ showCompass: false }), "top-right");
        map.addControl(
          new ml.AttributionControl({ compact: isPhone() ? true : false, customAttribution: [live.current.boundarySource] }),
          "bottom-right",
        );
        if (isPhone()) {
          // The compact attribution opens by default; on a phone start it closed so the text does not cover counties.
          const el = map.getContainer().querySelector(".maplibregl-ctrl-attrib");
          el?.classList.remove("maplibregl-compact-show");
          el?.removeAttribute("open");
        }
      } else {
        map.addControl(new ml.AttributionControl({ compact: true }), "bottom-right");
      }
      map
        .getCanvas()
        .setAttribute("aria-label", `${live.current.label}. Map. Arrow keys pan, plus and minus zoom.`);

      map.on("error", (e) => {
        const id = (e as unknown as { sourceId?: string }).sourceId;
        if (id && !["counties", "trial-points", "bg-counties", "bg-states"].includes(id)) {
          live.current.onNotice("Some basemap tiles could not be loaded. County shapes remain fully usable.");
        }
      });

      map.on("load", () => {
        if (!map) return;
        const l = live.current;
        const firstSymbol = map.getStyle().layers.find((x) => x.type === "symbol")?.id;
        map.addSource("bg-counties", { type: "geojson", data: EMPTY_FC as Shapes });
        map.addSource("bg-states", { type: "geojson", data: EMPTY_FC as Shapes });
        map.addSource("counties", { type: "geojson", data: l.shapes });
        map.addSource("trial-points", { type: "geojson", data: (l.points ?? EMPTY_FC) as Shapes });
        // Order, bottom to top: white non-analysis fill, value fill, county outlines, state borders, highlights, points.
        // Fills are opaque so the drawn colours equal the tokens (measured in the colour tests).
        map.addLayer(
          {
            id: "bg-fill",
            type: "fill",
            source: "bg-counties",
            filter: ["==", ["get", "in_analysis"], false] as never,
            paint: { "fill-color": NODATA_FILL, "fill-opacity": 1 },
          },
          firstSymbol,
        );
        map.addLayer(
          { id: "county-fill", type: "fill", source: "counties", paint: { "fill-color": NO_VALUE, "fill-opacity": 1 } },
          firstSymbol,
        );
        const hc = document.createElement("canvas");
        hc.width = 8;
        hc.height = 8;
        const hx = hc.getContext("2d");
        if (hx) {
          hx.strokeStyle = HATCH_INK;
          hx.lineWidth = 1.6;
          hx.beginPath();
          for (const o of [-8, 0, 8]) {
            hx.moveTo(o, 8);
            hx.lineTo(o + 8, 0);
          }
          hx.stroke();
          map.addImage("hatch", hx.getImageData(0, 0, 8, 8), { pixelRatio: 1 });
          map.addLayer(
            { id: "disagree-hatch", type: "fill", source: "counties", filter: live.current.hatchFilter as never, paint: { "fill-pattern": "hatch", "fill-opacity": 1 } },
            firstSymbol,
          );
        }
        const dc = document.createElement("canvas");
        dc.width = 8;
        dc.height = 8;
        const dx = dc.getContext("2d");
        if (dx) {
          dx.fillStyle = HATCH_INK;
          dx.beginPath();
          dx.arc(4, 4, 1.5, 0, Math.PI * 2);
          dx.fill();
          map.addImage("dots", dx.getImageData(0, 0, 8, 8), { pixelRatio: 1 });
          map.addLayer(
            { id: "category-dots", type: "fill", source: "counties", filter: live.current.dotsFilter as never, paint: { "fill-pattern": "dots", "fill-opacity": 1 } },
            firstSymbol,
          );
        }
        map.addLayer(
          {
            id: "bg-line",
            type: "line",
            source: "bg-counties",
            paint: {
              "line-color": NODATA_STROKE,
              "line-width": ["interpolate", ["linear"], ["zoom"], 3, 0.5, 6, 0.6, 9, 0.75] as never,
              "line-opacity": 1,
            },
          },
          firstSymbol,
        );
        map.addLayer(
          {
            id: "county-line",
            type: "line",
            source: "counties",
            paint: { "line-color": "#6f8077", "line-width": ["interpolate", ["linear"], ["zoom"], 3, 0.5, 9, 0.75] as never, "line-opacity": 0.75 },
          },
          firstSymbol,
        );
        map.addLayer(
          {
            id: "state-line",
            type: "line",
            source: "bg-states",
            layout: { "line-join": "round", "line-cap": "round" },
            paint: {
              "line-color": "#3a4d44",
              "line-width": ["interpolate", ["linear"], ["zoom"], 3, 0.7, 6, 1.3, 9, 2.2] as never,
              "line-opacity": 0.9,
            },
          },
          firstSymbol,
        );
        const none = ["==", ["get", l.fipsKey], ""];
        map.addLayer({ id: "bg-hover", type: "line", source: "bg-counties", filter: NO_FILTER as never, paint: { "line-color": "#14201b", "line-width": 2 } });
        map.addLayer({ id: "county-hover", type: "line", source: "counties", filter: none as never, paint: { "line-color": "#14201b", "line-width": 2 } });
        map.addLayer({ id: "bg-selected", type: "line", source: "bg-counties", filter: NO_FILTER as never, paint: { "line-color": "#a8841a", "line-width": 3.5 } });
        map.addLayer({ id: "county-selected", type: "line", source: "counties", filter: none as never, paint: { "line-color": "#a8841a", "line-width": 3.5 } });
        map.addLayer({
          id: "trial-points",
          type: "circle",
          source: "trial-points",
          paint: { "circle-radius": 4.5, "circle-color": "#c9a227", "circle-stroke-color": "#1f2a26", "circle-stroke-width": 1.2 },
        });

        const clearHover = () => {
          map?.setFilter("bg-hover", NO_FILTER as never);
          map?.setFilter("county-hover", ["==", ["get", live.current.fipsKey], ""] as never);
        };
        for (const layer of ["county-fill", "bg-fill"] as const) {
          const outside = layer === "bg-fill";
          map.on("mousemove", layer, (ev) => {
            const f = ev.features?.[0];
            if (!f || !map) return;
            const p = (f.properties ?? {}) as ShapeProps;
            map.getCanvas().style.cursor = "pointer";
            clearHover();
            if (outside) map.setFilter("bg-hover", ["==", ["get", "fips"], String(p.fips ?? "")] as never);
            else map.setFilter("county-hover", ["==", ["get", live.current.fipsKey], String(p[live.current.fipsKey] ?? "")] as never);
            const box = map.getContainer();
            live.current.onHover({ side: live.current.side, x: ev.point.x, y: ev.point.y, w: box.clientWidth, h: box.clientHeight, props: p, outside });
          });
          map.on("mouseleave", layer, () => {
            if (!map) return;
            map.getCanvas().style.cursor = "";
            clearHover();
            live.current.onHover(null);
          });
          map.on("click", layer, (ev) => {
            const f = ev.features?.[0];
            if (f) live.current.onPick((f.properties ?? {}) as ShapeProps, outside);
          });
        }
        setReady(true);
        live.current.onMap(live.current.side, map);
      });
    })();

    return () => {
      cancelled = true;
      if (onResize) window.removeEventListener("resize", onResize);
      live.current.onMap(live.current.side, null);
      map?.remove();
      mapRef.current = null;
      setReady(false);
    };
    // The map is created once per mount; later changes are pushed by the effects below.
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    (map.getSource("counties") as GeoJSONSource | undefined)?.setData(shapes);
    map.setPaintProperty("county-fill", "fill-color", fill as never);
  }, [ready, shapes, fill]);
  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map || !map.getLayer("disagree-hatch")) return;
    map.setFilter("disagree-hatch", props.hatchFilter as never);
  }, [ready, props.hatchFilter]);
  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map || !map.getLayer("category-dots")) return;
    map.setFilter("category-dots", props.dotsFilter as never);
  }, [ready, props.dotsFilter]);

  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    (map.getSource("bg-counties") as GeoJSONSource | undefined)?.setData((bg?.counties ?? EMPTY_FC) as Shapes);
    (map.getSource("bg-states") as GeoJSONSource | undefined)?.setData((bg?.states ?? EMPTY_FC) as Shapes);
  }, [ready, bg]);

  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    (map.getSource("trial-points") as GeoJSONSource | undefined)?.setData((points ?? EMPTY_FC) as Shapes);
    map.setLayoutProperty("trial-points", "visibility", points && showPoints ? "visible" : "none");
  }, [ready, points, showPoints]);

  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    map.setFilter("county-selected", ["==", ["get", fipsKey], selected ?? ""] as never);
    map.setFilter("bg-selected", ["==", ["get", "fips"], selected ?? ""] as never);
  }, [ready, selected, fipsKey]);

  return <div ref={container} className="size-full" data-map-canvas />;
}

interface SearchEntry {
  fips: string;
  label: string;
  name: string;
  lower: string;
  fipsKey: string;
  inAnalysis: boolean;
}

/** Type-ahead over county names ("Name, ST") and FIPS codes, as an ARIA combobox. */
function CountySearch({ entries, onPick }: { entries: SearchEntry[]; onPick: (fips: string) => void }) {
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const listId = useId();
  const results = useMemo(() => {
    const s = normalizeQuery(q);
    if (s.length < 2) return [];
    const scored: { e: SearchEntry; r: number }[] = [];
    for (const e of entries) {
      const name = e.name.toLowerCase();
      let r = -1;
      if (e.lower.startsWith(s) || name.startsWith(s)) r = 0;
      else if (e.lower.includes(s)) r = 1;
      else if (e.fipsKey.startsWith(s)) r = 2;
      if (r >= 0) scored.push({ e, r });
    }
    scored.sort((a, b) => a.r - b.r || Number(b.e.inAnalysis) - Number(a.e.inAnalysis) || a.e.label.localeCompare(b.e.label));
    return scored.slice(0, 8).map((x) => x.e);
  }, [q, entries]);
  const showList = open && results.length > 0;

  const choose = (e: SearchEntry) => {
    setQ(e.label);
    setOpen(false);
    onPick(e.fips);
  };
  const onKey = (ev: KeyboardEvent<HTMLInputElement>) => {
    if (ev.key === "ArrowDown") {
      ev.preventDefault();
      setOpen(true);
      setActive((a) => Math.min(results.length - 1, a + 1));
    } else if (ev.key === "ArrowUp") {
      ev.preventDefault();
      setActive((a) => Math.max(0, a - 1));
    } else if (ev.key === "Enter") {
      const e = results[active] ?? results[0];
      if (e) {
        ev.preventDefault();
        choose(e);
      }
    } else if (ev.key === "Escape") {
      setOpen(false);
    }
  };
  return (
    <div className="relative min-w-[12rem] flex-1 max-sm:min-w-0 max-sm:basis-full sm:max-w-80" role="search">
      <label htmlFor={`${listId}-in`} className="sr-only">
        Search for a county
      </label>
      <input
        id={`${listId}-in`}
        type="text"
        role="combobox"
        aria-expanded={showList}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={showList ? `${listId}-${active}` : undefined}
        autoComplete="off"
        spellCheck={false}
        placeholder="Search county, e.g. Story, IA"
        value={q}
        onChange={(e) => {
          setQ(e.target.value);
          setOpen(true);
          setActive(0);
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onKeyDown={onKey}
        className="min-h-9 w-full rounded-md border border-border bg-surface px-3 py-1.5 text-sm text-ink-900 placeholder:text-ink-500 max-sm:min-h-11"
      />
      {showList ? (
        <ul
          id={listId}
          role="listbox"
          aria-label="Matching counties"
          className="absolute left-0 top-full z-30 m-0 mt-1 w-full min-w-64 list-none overflow-hidden rounded-md border border-border bg-surface p-0 shadow-pop"
        >
          {results.map((e, i) => (
            <li
              key={e.fips}
              id={`${listId}-${i}`}
              role="option"
              aria-selected={i === active}
              onMouseDown={(ev) => {
                ev.preventDefault();
                choose(e);
              }}
              onMouseEnter={() => setActive(i)}
              className={`flex cursor-pointer items-center justify-between gap-3 px-3 py-2 text-sm ${i === active ? "bg-forest-100" : ""}`}
            >
              <span className="font-semibold text-ink-900">{e.label}</span>
              <span className="shrink-0 text-xs text-ink-500">{e.inAnalysis ? "In analysis" : "Not in analysis"}</span>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

const BTN =
  "inline-flex min-h-9 items-center justify-center gap-1.5 rounded-md border border-border bg-surface px-3 py-1.5 text-sm font-semibold text-forest hover:bg-forest-100 max-sm:min-h-11";
const SELECT =
  "min-h-9 min-w-0 max-w-full rounded-md border border-border bg-surface px-2.5 py-1.5 text-sm font-medium text-ink-900 max-sm:min-h-11";

function Segmented({
  name,
  label,
  term,
  items,
  value,
  onChange,
}: {
  name: string;
  label: string;
  term?: GlossaryKey;
  items: MapScenario[];
  value: string | undefined;
  onChange: (id: string) => void;
}) {
  return (
    <fieldset aria-label={label} className="m-0 flex min-w-0 max-w-full flex-wrap items-center gap-2 border-0 p-0">
      <span className="flex items-center text-xs font-bold uppercase tracking-[0.08em] text-ink-500">
        {label}
        {term ? <InfoTip term={term} /> : null}
      </span>
      <div className="inline-flex max-w-full flex-wrap rounded-md border border-border bg-surface p-0.5">
        {items.map((s) => (
          <label key={s.id} className="cursor-pointer">
            <input
              type="radio"
              name={name}
              value={s.id}
              checked={value === s.id}
              onChange={() => onChange(s.id)}
              className="peer sr-only"
            />
            <span className="block rounded px-3 py-1.5 text-sm font-semibold text-ink-700 transition-colors peer-not-checked:hover:bg-forest-100 peer-checked:bg-forest peer-checked:text-white peer-focus-visible:outline-3 peer-focus-visible:outline-gold-600 max-sm:py-3">
              {s.label}
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

/**
 * Usage:
 * ```
 * <MapPanel label="County gap score" shapes={shapes} valueKey="gap_score" valueLabel="Gap score" valueTerm="gap_score"
 *   unit="score" evidence={manifest.evidence_type}
 *   scenarios={[{id:"observed",label:"Observed"},{id:"ssp245",label:"SSP245"},{id:"ssp585",label:"SSP585"}]}
 *   scenario={scenario} onScenarioChange={setScenario}
 *   selectedFips={fips} onSelect={(f) => setFips(f)} points={trialPoints} />
 * ```
 * MapLibre county choropleth on the approved CARTO Positron basemap, built from local GeoJSON.
 * By default (`background`) every U.S. county is drawn as an outline, counties outside the analysis are filled near
 * white and state borders are drawn heavier, from `exports/us_counties.json` and `exports/us_states.json`.
 * The first view is the lower 48 states.
 * Interactions: county search (type-ahead, zooms and selects), state zoom selector, rich hover tooltip (name, state,
 * value with unit, rank when present, evidence), county profile panel on click (a bottom sheet below 1024 px),
 * optional two-scenario compare mode with synchronised pan and zoom (`compareWith`), fullscreen, zoom and pan with
 * on-screen buttons and keyboard (focus the map, arrows pan, + and - zoom), trial-points toggle, scenario switch.
 * Legend from the plotted minimum and maximum plus a white "Not in analysis" swatch.
 * Attribution "© OpenStreetMap contributors © CARTO" and the boundary source are always visible.
 * Failure handling: if the style or tiles fail, counties are drawn on a plain background with a notice;
 * if WebGL is unavailable, an SVG renderer takes over; with no shapes it shows "Not evaluated yet".
 * Map libraries load lazily, so pages that never mount a map do not pay for them.
 */
export function MapPanel(props: MapPanelProps) {
  const {
    label,
    shapes,
    valueKey,
    unit,
    valueLabel,
    valueTerm,
    evidence,
    scenarios,
    scenario,
    onScenarioChange,
  hideScenarioPicker,
  controlsBelowMapOnMobile,
    fipsKey = "fips",
    nameKey = "name",
    points,
    pointsLabel = "Trial locations",
    renderDetail,
    formatValue = defaultFormat,
    boundarySource = DEFAULT_BOUNDARY,
    heightClass = "h-[24rem] sm:h-[30rem]",
    ramp = DEFAULT_RAMP,
    scale = "linear",
    background = true,
    toolbarExtra,
    compareWith,
    propLabels,
    hideProps,
    rankKey = "candidate_rank",
    zeroNote,
    controlsNote,
    mobileHeightClass,
    stacked = false,
  thresholdLegend = false,
  tableAlt = true,
  categories,
  } = props;
  const legendBodyId = useId();
  const [legendOpen, setLegendOpen] = useState(false);
  const profileRef = useRef<HTMLElement>(null);
  const [sheetPad, setSheetPad] = useState(0);

  const bg = useMapBackground(background);
  const figure = useRef<HTMLElement>(null);
  const fromMap = useRef(false);
  const [maps, setMaps] = useState<{ a: MlMap | null; b: MlMap | null }>({ a: null, b: null });
  const [mode, setMode] = useState<"loading" | "gl" | "svg">("loading");
  const [notice, setNotice] = useState<string | null>(null);
  const [innerSel, setInnerSel] = useState<string | null>(null);
  const [outsideSel, setOutsideSel] = useState<string | null>(null);
  const [showPoints, setShowPoints] = useState(true);
  const [compareOn, setCompareOn] = useState(false);
  const [full, setFull] = useState(false);
  const [stateSel, setStateSel] = useState("");
  const [hover, setHover] = useState<HoverInfo | null>(null);
  const [svgTip, setSvgTip] = useState<{ props: ShapeProps; x: number; y: number } | null>(null);
  const hasShapes = !!shapes && shapes.features.length > 0;
  const selected = props.selectedFips !== undefined ? props.selectedFips : innerSel;
  const cmpShapes = compareWith?.shapes && compareWith.shapes.features.length > 0 ? compareWith.shapes : null;
  const compareActive = compareOn && !!cmpShapes && mode !== "svg";

  const range = useMemo(() => {
    const own: number[] = [];
    const sets = [shapes, compareActive ? cmpShapes : null];
    for (const set of sets) {
      for (const f of set?.features ?? []) {
        const v = numberOf(f.properties?.[valueKey]);
        if (v !== null) {
          own.push(v);
        }
      }
    }
    const { values, min, max, any } = scaleDomain(own, props.scaleValues);
    const quantile = any && scale === "quantile" && max > min ? quantileScale(values, min, max, ramp) : null;
    // Zero counts for the "0 = covered" legend swatch come from the main map's shapes; `anyZero` also looks at the comparison map.
    let zeros = 0;
    let plotted = 0;
    for (const f of shapes?.features ?? []) {
      const v = numberOf(f.properties?.[valueKey]);
      if (v === null) continue;
      plotted++;
      if (v === 0) zeros++;
    }
    const anyZero = own.some((v) => v === 0);
    return { min, max, any, quantile, zeros, plotted, anyZero };
  }, [shapes, cmpShapes, compareActive, valueKey, scale, ramp, props.scaleValues]);
  const fill = useMemo(
    () => (categories ? categoryFill(categories) : fillExpression(valueKey, range.min, range.max, ramp, range.quantile)),
    [valueKey, range, ramp, categories],
  );
  const hatchFilter = useMemo(
    () => (categories ? categoryFilter(categories, "hatch") : thresholdLegend ? ["==", ["get", valueKey], MODEL_DISAGREE] : NEVER_FILTER),
    [thresholdLegend, valueKey, categories],
  );
  const dotsFilter = useMemo(() => categoryFilter(categories, "dots"), [categories]);
  // Counts of the three above-threshold states, read from the plotted export (the 0.5 flag is written by the export, never inferred).
  const tiers = useMemo(() => {
    const t = { close: 0, above: 0, disagree: 0 };
    if (!thresholdLegend) return t;
    for (const f of shapes?.features ?? []) {
      const v = numberOf(f.properties?.[valueKey]);
      if (v === 0) t.close++;
      else if (v === 1) t.above++;
      else if (v === MODEL_DISAGREE) t.disagree++;
    }
    return t;
  }, [shapes, valueKey, thresholdLegend]);

  const byFips = useMemo(() => {
    const m = new Map<string, ShapeProps>();
    for (const f of shapes?.features ?? []) m.set(String(f.properties?.[fipsKey]), f.properties ?? {});
    return m;
  }, [shapes, fipsKey]);
  const cmpByFips = useMemo(() => {
    const m = new Map<string, ShapeProps>();
    for (const f of cmpShapes?.features ?? []) m.set(String(f.properties?.[fipsKey]), f.properties ?? {});
    return m;
  }, [cmpShapes, fipsKey]);

  // Below 1024 px the county profile is a fixed bottom sheet. Reserve its height at the foot of the figure so the page
  // can scroll the legend button and caption clear of the sheet instead of leaving them underneath it.
  const profileOpen = outsideSel !== null || (selected != null && byFips.has(selected));
  useEffect(() => {
    const el = profileRef.current;
    if (!profileOpen || !el || typeof ResizeObserver === "undefined") {
      setSheetPad(0);
      return;
    }
    const mq = window.matchMedia("(max-width: 1023.98px)");
    const update = () =>
      setSheetPad(mq.matches && getComputedStyle(el).position === "fixed" ? Math.ceil(el.getBoundingClientRect().height) : 0);
    update();
    const ro = new ResizeObserver(update);
    ro.observe(el);
    mq.addEventListener("change", update);
    return () => {
      ro.disconnect();
      mq.removeEventListener("change", update);
    };
  }, [profileOpen]);

  const defaultBounds = useMemo<Bounds>(
    () => (background || !shapes ? LOWER_48 : boundsOf(shapes)),
    [background, shapes],
  );

  const searchEntries = useMemo<SearchEntry[]>(() => {
    if (bg) {
      return bg.list.map((c) => {
        const l = `${c.name}, ${c.stateAbbr}`;
        return { fips: c.fips, label: l, name: c.name, lower: l.toLowerCase(), fipsKey: c.fips, inAnalysis: c.inAnalysis };
      });
    }
    return (shapes?.features ?? []).map((f) => {
      const p = f.properties ?? {};
      const name = String(p[nameKey] ?? "County");
      const st = typeof p.state === "string" ? `, ${p.state}` : "";
      const fp = String(p[fipsKey] ?? "");
      return { fips: fp, label: `${name}${st}`, name, lower: `${name}${st}`.toLowerCase(), fipsKey: fp, inAnalysis: true };
    });
  }, [bg, shapes, nameKey, fipsKey]);

  // Latest props for map event handlers, which are registered once.
  const selRef = useRef(selected);
  selRef.current = selected;
  const live = useRef({ ...props, fipsKey, nameKey });
  live.current = { ...props, fipsKey, nameKey };

  const select = useCallback((p: ShapeProps | null, fromMapClick: boolean) => {
    const l = live.current;
    const fips = p ? String(p[l.fipsKey] ?? "") || null : null;
    if (fromMapClick && fips && l.interceptPick?.(fips)) return;
    fromMap.current = fromMapClick && fips !== selRef.current;
    setOutsideSel(null);
    setInnerSel(fips);
    l.onSelect?.(fips, p);
  }, []);

  const fitTo = useCallback((b: Bounds, opts?: { padding?: number; maxZoom?: number }) => {
    maps.a?.fitBounds(b, {
      padding: opts?.padding ?? 12,
      // An explicit `maxZoom: undefined` overrides the MapLibre default and makes the target zoom NaN, so only pass it when set.
      ...(opts?.maxZoom !== undefined ? { maxZoom: opts.maxZoom } : {}),
      duration: prefersReducedMotion() ? 0 : 600,
    });
  }, [maps.a]);

  const focusFips = useCallback(
    (fips: string) => {
      const f = byFips.has(fips)
        ? shapes?.features.find((x) => String(x.properties?.[fipsKey]) === fips)
        : bg?.byFips.get(fips)?.feature;
      if (f) fitTo(boundsOfFeatures([f], LOWER_48, true), { padding: 90, maxZoom: 7 });
    },
    [byFips, shapes, fipsKey, bg, fitTo],
  );

  /** Select a county by FIPS (search result): analysis counties select normally, others open the outside profile. */
  const chooseFips = useCallback(
    (fips: string) => {
      const p = byFips.get(fips);
      if (p) select(p, true);
      else if (bg?.byFips.has(fips)) {
        setOutsideSel(fips);
      }
      focusFips(fips);
    },
    [byFips, bg, select, focusFips],
  );

  const onPick = useCallback(
    (p: ShapeProps, outside: boolean) => {
      if (outside) {
        setOutsideSel(String(p.fips ?? "") || null);
      } else select(p, true);
    },
    [select],
  );

  const onMap = useCallback((side: "a" | "b", map: MlMap | null) => {
    setMaps((m) => (m[side] === map ? m : { ...m, [side]: map }));
  }, []);
  const onMode = useCallback((m: "gl" | "svg") => setMode((prev) => (prev === "svg" ? prev : m)), []);
  const onNotice = useCallback((m: string) => setNotice(m), []);
  const getCamera = useCallback(() => {
    const a = maps.a;
    if (!a) return null;
    const c = a.getCenter();
    return { center: [c.lng, c.lat] as [number, number], zoom: a.getZoom() };
  }, [maps.a]);

  // A page-controlled selection changes: drop an outside selection and recentre unless the click came from the map.
  useEffect(() => {
    if (props.selectedFips === undefined) return;
    setOutsideSel(null);
  }, [props.selectedFips]);
  useEffect(() => {
    if (!maps.a || !selected || !shapes) return;
    if (!fromMap.current) focusFips(selected);
    fromMap.current = false;
    // Only a changed selection should move the camera.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected, maps.a]);

  // Synchronised camera in compare mode.
  useEffect(() => {
    const { a, b } = maps;
    if (!compareActive || !a || !b) return;
    let lock = false;
    const link = (from: MlMap, to: MlMap) => () => {
      if (lock) return;
      lock = true;
      try {
        to.jumpTo({ center: from.getCenter(), zoom: from.getZoom() });
      } finally {
        lock = false;
      }
    };
    const ab = link(a, b);
    const ba = link(b, a);
    a.on("move", ab);
    b.on("move", ba);
    ab();
    return () => {
      a.off("move", ab);
      b.off("move", ba);
    };
  }, [compareActive, maps]);

  // The map box changes size with compare and fullscreen.
  useEffect(() => {
    const id = window.requestAnimationFrame(() => {
      maps.a?.resize();
      maps.b?.resize();
    });
    return () => window.cancelAnimationFrame(id);
  }, [full, compareActive, maps]);

  useEffect(() => {
    if (!full) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = prev;
    };
  }, [full]);

  // Camera zoom is mirrored to a data attribute (no re-render) so checks and assistive tooling can read it.
  useEffect(() => {
    const a = maps.a;
    if (!a) return;
    const write = () => {
      if (figure.current) figure.current.dataset.mapZoom = a.getZoom().toFixed(2);
    };
    write();
    a.on("moveend", write);
    return () => {
      a.off("moveend", write);
    };
  }, [maps.a]);

  if (!hasShapes) {
    return <NotEvaluatedYet label={label} reason="County shapes are unavailable, so no map is drawn." />;
  }

  const effectiveSel = outsideSel ?? selected;
  const sp = outsideSel ? null : selected ? byFips.get(selected) ?? null : null;
  const outsideCounty = outsideSel ? bg?.byFips.get(outsideSel) ?? null : null;
  const sv = sp ? numberOf(sp[valueKey]) : null;
  const scenarioLabel = scenarios?.find((s) => s.id === scenario)?.label;
  const cmpLabel = compareWith?.scenarios.find((s) => s.id === compareWith.scenario)?.label ?? "Comparison";
  const stateOf = (p: ShapeProps): string => {
    if (typeof p.state === "string" && p.state) return p.state;
    if (typeof p.state_abbr === "string" && p.state_abbr) return p.state_abbr;
    return bg?.byFips.get(String(p[fipsKey] ?? p.fips ?? ""))?.stateAbbr ?? "";
  };
  const catOf = (p: ShapeProps | null | undefined) => (categories ? (categories.items.find((c) => c.id === p?.[categories.key]) ?? null) : null);
  const mapHeight = full ? "h-[calc(100dvh-14rem)] min-h-[20rem]" : `${heightClass} ${mobileHeightClass ?? ""}`.trim();
  const covered = !!zeroNote && range.any && range.anyZero;
  // The swatch shows the colour a zero county is actually filled with.
  const zeroColor = !range.any ? NO_VALUE : range.quantile ? quantileColor(0, range.quantile) : colorAt(0, range.min, range.max, ramp);

  const clearSelection = () => {
    setOutsideSel(null);
    select(null, true);
  };
  const resetCamera = () => {
    const a = maps.a;
    const pc = a && isPhone() ? phoneCamera(a, defaultBounds) : null;
    if (a && pc) a.easeTo({ ...pc, duration: prefersReducedMotion() ? 0 : 600 });
    else fitTo(defaultBounds);
  };
  const resetView = () => {
    setStateSel("");
    resetCamera();
  };
  const zoomToState = (fips: string) => {
    setStateSel(fips);
    const st = bg?.stateList.find((s) => s.fips === fips);
    if (st) fitTo(st.bounds, { padding: 24 });
    else resetCamera();
  };

  const tipFor = (h: HoverInfo) => {
    const p = h.props;
    const fips = String(p[h.outside ? "fips" : fipsKey] ?? "");
    const name = h.outside ? String(p.name ?? "County") : String(p[nameKey] ?? "County");
    const st = stateOf(p);
    const title = st ? `${name}, ${st}` : name;
    const flip = h.x > h.w * 0.55;
    const style = {
      top: Math.min(Math.max(h.y + 14, 8), Math.max(8, h.h - 150)),
      ...(flip ? { right: Math.max(8, h.w - h.x + 14) } : { left: h.x + 14 }),
    };
    const rank = numberOf(p[rankKey]);
    const a = byFips.get(fips);
    const b = compareActive ? cmpByFips.get(fips) : undefined;
    const va = a ? numberOf(a[valueKey]) : null;
    const vb = b ? numberOf(b[valueKey]) : null;
    const row = (lbl: string, v: number | null) => (
      <div className="flex items-baseline justify-between gap-3">
        <span className="text-ink-500">{lbl}</span>
        <span className="font-semibold tabular-nums text-forest">{v === null ? "no published value" : formatValue(v)}</span>
      </div>
    );
    return (
      <div role="tooltip" data-map-tooltip className="pointer-events-none absolute z-20 w-60 rounded-md border border-border bg-surface p-2.5 text-[13px] leading-snug shadow-pop" style={style}>
        {h.outside ? (
          <p className="m-0 text-ink-900">
            <strong className="text-forest">{title}</strong>: {OUTSIDE_TEXT}
          </p>
        ) : (
          <>
            <p className="m-0 font-bold text-forest">{title}</p>
            <p className="m-0 mb-1 text-xs text-ink-500">FIPS {fips}</p>
            {categories ? (
              <div className="flex items-baseline justify-between gap-3">
                <span className="text-ink-500">{valueLabel}</span>
                <span className="font-semibold text-forest" data-tooltip-class>
                  {catOf(a ?? p)?.label ?? "No model data"}
                </span>
              </div>
            ) : compareActive ? (
              <>
                {row(`${valueLabel}, ${scenarioLabel ?? "left"}`, va)}
                {row(`${valueLabel}, ${cmpLabel}`, vb)}
              </>
            ) : (
              row(valueLabel, h.side === "b" ? vb : va ?? numberOf(p[valueKey]))
            )}
            <p className="m-0 text-xs text-ink-500">{unit}</p>
            {props.tooltipNote ? (
              <p className="m-0 mt-1 text-xs text-ink-700" data-tooltip-note>
                {props.tooltipNote}
              </p>
            ) : null}
            {zeroNote && (compareActive ? va === 0 || vb === 0 : (h.side === "b" ? vb : va ?? numberOf(p[valueKey])) === 0) ? (
              <p className="m-0 mt-1 text-xs font-semibold text-ink-900" data-zero-tip>
                {zeroNote.tooltip}
              </p>
            ) : null}
            {rank !== null ? <p className="m-0 mt-1 text-xs text-ink-900">Candidate rank {rank}</p> : null}
            <p className="m-0 mt-1 text-xs text-ink-500">Evidence: {evidence}</p>
          </>
        )}
      </div>
    );
  };

  const glBox = (side: "a" | "b", sh: Shapes, lbl: string) => (
    <div
      className={`relative min-w-0 overflow-hidden rounded-lg border border-border bg-ivory-deep ${mapHeight}`}
      onMouseLeave={() => setHover(null)}
    >
      <GlMap
        side={side}
        label={lbl}
        shapes={sh}
        fill={fill}
        hatchFilter={hatchFilter}
        dotsFilter={dotsFilter}
        fipsKey={fipsKey}
        bg={bg}
        points={points}
        showPoints={showPoints}
        selected={effectiveSel}
        bounds={defaultBounds}
        boundarySource={boundarySource}
        getCamera={side === "b" ? getCamera : undefined}
        onPick={onPick}
        onHover={setHover}
        onMap={onMap}
        onMode={onMode}
        onNotice={onNotice}
      />
      {mode === "loading" && side === "a" ? (
        <div className="absolute inset-0 z-[1] overflow-hidden rounded-lg">
          <Skeleton label="map" height="100%" lines={4} className="h-full" />
        </div>
      ) : null}
      {hover && hover.side === side ? tipFor(hover) : null}
    </div>
  );

  // With a county profile open beside the map the legend keeps its title and scale and folds the rest behind the button, so the
  // legend and the profile together fit the map frame (Req 27.5).
  const compactLegend = !stacked && profileOpen;
  const profileHidden = new Set([...(hideProps ?? []), "region_id", "fips", nameKey]);
  const hasProfile = !!sp || !!outsideCounty;

  return (
    <figure
      ref={figure}
      className={full ? "fixed inset-0 z-[60] m-0 min-w-0 overflow-auto bg-surface p-3 sm:p-5" : controlsBelowMapOnMobile ? "m-0 min-w-0 max-sm:flex max-sm:flex-col" : "m-0 min-w-0"}
      style={sheetPad > 0 ? { paddingBottom: sheetPad } : undefined}
      aria-label={label}
      data-bg-county-count={bg ? bg.counties.features.length : undefined}
      data-bg-analysis-count={bg ? bg.list.filter((c) => c.inAnalysis).length : undefined}
      data-state-zoom={stateSel || undefined}
      onKeyDown={(e) => {
        if (e.key !== "Escape") return;
        if (full) setFull(false);
        // The bottom sheet closes on Escape (the county search handles its own Escape for its list).
        else if (sheetPad > 0 && (e.target as HTMLElement).getAttribute("aria-expanded") !== "true") clearSelection();
      }}
    >
      <div className={`mb-3 flex flex-wrap items-center gap-x-5 gap-y-3 rounded-lg border border-border bg-ivory p-3 ${controlsBelowMapOnMobile && !full ? "max-sm:order-2 max-sm:mb-0 max-sm:mt-3" : ""}`} role="group" aria-label="Map controls">
        <div className="flex flex-wrap items-center gap-x-5 gap-y-3" data-tour="scenario" data-tour-focus="map-controls">
          {scenarios && scenarios.length > 0 && !hideScenarioPicker ? (
            <Segmented name={`scenario-${label}`} label="Scenario" term="scenario" items={scenarios} value={scenario} onChange={(id) => onScenarioChange?.(id)} />
          ) : null}
          {toolbarExtra}
        </div>
        <div className="flex min-w-0 flex-1 flex-wrap items-center gap-2 max-sm:basis-full sm:min-w-[min(40rem,100%)]">
          {mode !== "svg" ? <CountySearch entries={searchEntries} onPick={chooseFips} /> : null}
          {bg && mode !== "svg" ? (
            <label className="flex items-center gap-2 text-sm font-medium text-ink-700">
              <span className="sr-only sm:not-sr-only">State</span>
              <select aria-label="Zoom to a state" value={stateSel} onChange={(e) => zoomToState(e.target.value)} className={SELECT}>
                <option value="">Lower 48 states</option>
                {bg.stateList.map((s) => (
                  <option key={s.fips} value={s.fips}>
                    {s.name}
                  </option>
                ))}
              </select>
            </label>
          ) : null}
          {points ? (
            <label className="inline-flex min-h-9 cursor-pointer items-center gap-2 px-1 text-sm font-medium text-ink-900">
              <input type="checkbox" checked={showPoints} onChange={(e) => setShowPoints(e.target.checked)} />
              {pointsLabel}
            </label>
          ) : null}
          <span className="ml-auto flex flex-wrap items-center gap-2">
            {compareWith && mode !== "svg" ? (
              <button
                type="button"
                aria-pressed={compareOn}
                disabled={!cmpShapes}
                onClick={() => setCompareOn((v) => !v)}
                className={`${BTN} ${compareOn ? "!border-forest !bg-forest !text-white hover:!bg-forest-700" : ""} disabled:opacity-50`}
              >
                Compare scenarios
              </button>
            ) : null}
            {mode === "gl" ? (
              <button type="button" onClick={resetView} className={BTN}>
                Reset view
              </button>
            ) : null}
            <button type="button" aria-pressed={full} onClick={() => setFull((v) => !v)} className={BTN}>
              {full ? "Exit fullscreen" : "Fullscreen"}
            </button>
          </span>
        </div>
        {controlsNote ? <div className="w-full">{controlsNote}</div> : null}
      </div>

      {notice ? (
        <p role="status" className="mb-3 rounded-md border border-gold/60 bg-gold-100 px-3 py-2 text-sm text-ink-900" data-map-notice>
          {notice}
        </p>
      ) : null}

      <div className={`grid gap-4 ${stacked ? "" : "lg:grid-cols-[minmax(0,1fr)_21rem]"}`}>
        <div className={`grid min-w-0 gap-3 ${compareActive ? "md:grid-cols-2" : ""}`}>
          <div className="flex min-w-0 flex-col gap-2">
            {compareActive ? (
              <p className="m-0 flex min-h-9 items-center text-sm font-bold text-forest" data-compare-title="a">
                {scenarioLabel ?? "Left"}
              </p>
            ) : null}
            {mode !== "svg" ? (
              glBox("a", shapes!, label)
            ) : (
              <div className={`relative min-w-0 overflow-hidden rounded-lg border border-border bg-ivory-deep ${mapHeight}`}>
                <SvgShapes
                  shapes={shapes!}
                  valueKey={valueKey}
                  min={range.min}
                  max={range.max}
                  ramp={ramp}
                  quantile={range.quantile}
                  hatch={!!thresholdLegend}
                  categories={categories}
                  fipsKey={fipsKey}
                  selected={selected}
                  onPick={(p) => select(p, true)}
                  onHover={(p, x, y) => setSvgTip(p ? { props: p, x, y } : null)}
                />
                {svgTip ? (
                  <div
                    className="pointer-events-none fixed z-40 max-w-60 rounded-md bg-surface p-2 text-[13px] shadow-pop"
                    style={{ left: svgTip.x + 12, top: svgTip.y + 12 }}
                  >
                    <strong>{String(svgTip.props[nameKey] ?? "County")}</strong>
                    <div>FIPS {String(svgTip.props[fipsKey] ?? "n/a")}</div>
                    <div>
                      {valueLabel}:{" "}
                      {categories
                        ? (catOf(svgTip.props)?.label ?? "No model data")
                        : numberOf(svgTip.props[valueKey]) === null
                          ? "no published value"
                          : `${formatValue(numberOf(svgTip.props[valueKey])!)} ${unit}`}
                    </div>
                    <div>Evidence: {evidence}</div>
                  </div>
                ) : null}
              </div>
            )}
          </div>
          {compareActive && compareWith && cmpShapes ? (
            <div className="flex min-w-0 flex-col gap-2">
              <label className="flex min-h-9 items-center gap-2 text-sm font-bold text-forest" data-compare-title="b">
                <span>Compare with</span>
                <select
                  aria-label="Scenario shown on the second map"
                  value={compareWith.scenario}
                  onChange={(e) => compareWith.onScenarioChange(e.target.value)}
                  className={SELECT}
                >
                  {compareWith.scenarios.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.label}
                    </option>
                  ))}
                </select>
              </label>
              {glBox("b", cmpShapes, `${label}, ${cmpLabel}`)}
            </div>
          ) : null}
        </div>

        <aside
          className={
            stacked
              ? "grid min-w-0 gap-4 md:grid-cols-[1.7fr_1fr] md:items-start"
              : "flex min-w-0 flex-col gap-4 lg:min-h-0 lg:overflow-hidden lg:[contain:size]"
          }
          aria-label="Map legend and details"
          data-map-aside
        >
          {/*
            Legend. The title, the scale with its minimum and maximum, and the zero swatch are always visible. At 640 px
            and below the rest (bin edges, "no value", "not in analysis") sits behind a disclosure button that starts
            collapsed; from 640 px up the button is hidden and everything is shown.
          */}
          <section className={`rounded-lg border border-border bg-surface p-4 max-sm:p-3 ${stacked ? "" : compactLegend ? "lg:min-h-0 lg:shrink lg:overflow-y-auto" : "lg:shrink-0"}`} aria-label="Legend">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <h3 className="m-0 flex items-center gap-1 text-sm font-bold text-forest">
                  {valueLabel}
                  {valueTerm ? <InfoTip term={valueTerm} /> : null}
                </h3>
                <p className="m-0 text-xs text-ink-500">{unit}</p>
              </div>
              <button
                type="button"
                aria-expanded={legendOpen}
                aria-controls={legendBodyId}
                onClick={() => setLegendOpen((v) => !v)}
                data-legend-toggle
                className={`inline-flex min-h-11 min-w-11 shrink-0 cursor-pointer items-center justify-center gap-1.5 rounded-md border border-border bg-surface px-3 text-sm font-semibold text-forest hover:bg-forest-100 sm:hidden ${compactLegend ? "lg:inline-flex" : ""}`}
              >
                Legend details
                <svg viewBox="0 0 12 12" className={`size-3 transition-transform ${legendOpen ? "rotate-180" : ""}`} aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M2 4.5l4 4 4-4" />
                </svg>
              </button>
            </div>
            {categories ? (
              <div data-legend-categories>
                <ul className="m-0 mt-2 grid list-none gap-2 p-0 text-xs text-ink-900">
                  {categories.items.map((c) => (
                    <li key={c.id} className="flex items-start gap-2" data-legend-class={c.id}>
                      <span
                        aria-hidden="true"
                        className="mt-0.5 inline-block size-4 shrink-0 rounded-sm border border-ink-700"
                        style={{ background: categoryBackground(c) }}
                      />
                      <span className="min-w-0">
                        <strong className="font-semibold">{c.label}</strong>
                        <span className="tabular-nums text-ink-700"> ({c.count.toLocaleString("en-US")} {c.count === 1 ? "county" : "counties"}; {c.patternName})</span>
                        <br />
                        <span className="text-ink-700">{c.definition}</span>
                      </span>
                    </li>
                  ))}
                </ul>
                <div className="mt-3 text-xs leading-snug text-ink-700" data-legend-category-note>
                  {categories.note}
                </div>
              </div>
            ) : range.any ? (
              <>
                {range.quantile ? (
                  <div
                    className="mt-2 flex h-3 overflow-hidden rounded border border-border"
                    role="img"
                    aria-label="Colour bins from lowest to highest plotted value, each holding about the same number of counties"
                  >
                    {range.quantile.bins.map((b, i) => (
                      <span key={i} className="h-full flex-1" style={{ background: b.color }} />
                    ))}
                  </div>
                ) : (
                  <div
                    className="mt-2 h-3 rounded border border-border"
                    style={{ background: `linear-gradient(to right, ${ramp.join(",")})` }}
                    role="img"
                    aria-label="Colour scale from lowest to highest plotted value"
                  />
                )}
                <div className="mt-1 flex justify-between text-xs tabular-nums text-ink-900">
                  <span data-legend-min>{formatValue(range.min)}</span>
                  <span data-legend-max>{formatValue(range.max)}</span>
                </div>
                {covered && zeroNote ? (
                  <p className="mb-0 mt-2 flex items-center gap-2 text-xs text-ink-900" data-legend-zero>
                    <span className="inline-block size-3 shrink-0 rounded-sm border border-ink-500" style={{ background: zeroColor }} />
                    <span>
                      <strong className="font-semibold">{zeroNote.legend}</strong>
                      <span className="text-ink-500" data-legend-zero-count>
                        {" "}
                        {range.zeros.toLocaleString("en-US")} of {range.plotted.toLocaleString("en-US")} {range.plotted === 1 ? "county" : "counties"}
                        {compareActive ? ` (${scenarioLabel ?? "left map"})` : ""}
                      </span>
                    </span>
                  </p>
                ) : null}
              </>
            ) : (
              <p className="mt-2 text-sm text-ink-500">No values to plot.</p>
            )}
            {thresholdLegend && range.any ? (
              <ul className="m-0 mt-2 grid list-none gap-1 p-0 text-xs text-ink-900" data-legend-thresholds>
                <li className="flex items-center gap-2" data-legend-swatch="close">
                  <span className="inline-block size-3 shrink-0 rounded-sm border border-ink-500" style={{ background: colorAt(0, range.min, range.max, ramp) }} />
                  <span>
                    <strong className="font-semibold">Within cutoff (close match)</strong>
                    <span className="text-ink-500"> {tiers.close.toLocaleString("en-US")} counties, both models</span>
                  </span>
                </li>
                <li className="flex items-center gap-2" data-legend-swatch="above">
                  <span className="inline-block size-3 shrink-0 rounded-sm border border-ink-500" style={{ background: colorAt(1, range.min, range.max, ramp) }} />
                  <span>
                    <strong className="font-semibold">Above cutoff</strong>
                    <span className="text-ink-500"> {tiers.above.toLocaleString("en-US")} counties, both models</span>
                  </span>
                </li>
                <li className="flex items-center gap-2" data-legend-swatch="disagree">
                  <span
                    className="inline-block size-3 shrink-0 rounded-sm border border-ink-500"
                    style={{ background: `repeating-linear-gradient(45deg, ${HATCH_INK} 0 1.5px, ${colorAt(MODEL_DISAGREE, range.min, range.max, ramp)} 1.5px 4px)` }}
                  />
                  <span>
                    <strong className="font-semibold">Models disagree (hatched)</strong>
                    <span className="text-ink-500"> {tiers.disagree.toLocaleString("en-US")} counties, one of two climate models above cutoff</span>
                  </span>
                </li>
              </ul>
            ) : null}
            <div id={legendBodyId} className={legendOpen ? "" : `max-sm:hidden ${compactLegend ? "lg:hidden" : ""}`} data-legend-body>
              {range.any && range.quantile ? (
                <>
                  <div data-legend-bins>
                    <p className="mb-1 mt-3 text-xs text-ink-500">
                      Colours split the counties into {range.quantile.bins.length} groups of about equal size, so differences among most counties stay visible. Where many counties share the lowest value, they form the first group. Bin edges:
                    </p>
                    <ul className={`m-0 grid list-none gap-1 p-0 text-xs tabular-nums text-ink-900 ${stacked ? "md:grid-cols-2" : ""}`}>
                      {range.quantile.bins.map((b, i) => (
                        <li key={i} className="flex items-center gap-2">
                          <span className="inline-block size-3 shrink-0 rounded-sm border border-border" style={{ background: b.color }} />
                          <span data-legend-bin>{b.lo === b.hi ? formatValue(b.lo) : `${formatValue(b.lo)} to ${formatValue(b.hi)}`}</span>
                          <span className="text-ink-500">
                            ({b.count.toLocaleString("en-US")} {b.count === 1 ? "county" : "counties"})
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </>
              ) : null}
            <p className="mb-0 mt-3 flex items-center gap-2 text-xs text-ink-500">
              <span data-legend-swatch="no-value" className="inline-block size-3 shrink-0 rounded-sm border border-border" style={{ background: NO_VALUE }} />
              <span>No published value (analysis county shown in tan, not zero and not outside the analysis)</span>
            </p>
            {bg && mode !== "svg" ? (
              <p className="mb-0 mt-2 flex items-start gap-2 text-xs text-ink-500" data-legend-outside>
                <span
                  data-legend-swatch="no-data"
                  className="mt-0.5 inline-block h-3 w-6 shrink-0 rounded-sm"
                  style={{ background: NODATA_FILL, border: `1px solid ${NODATA_STROKE}` }}
                />
                <span>
                  <strong className="font-semibold text-ink-900">Not in analysis (outside top 95% of production)</strong>
                  <br />
                  White counties have no data here and no value is implied. Thin grey lines are county outlines, heavier dark lines are state borders.
                </span>
              </p>
            ) : null}
            {!categories && (compareActive || props.scaleValues) ? (
              <p className="mb-0 mt-3 text-xs text-ink-500">
                This one scale runs from {formatValue(range.min)} to {formatValue(range.max)} across every scenario, so the same value has the same colour on every map.
              </p>
            ) : null}
            </div>
          </section>

          <section
            className={
              hasProfile
                ? "rounded-lg border border-border bg-surface p-4 focus-visible:outline-3 focus-visible:outline-offset-[-3px] focus-visible:outline-gold-600 lg:min-h-0 lg:flex-1 lg:overflow-y-auto lg:p-3.5 max-lg:fixed max-lg:inset-x-0 max-lg:bottom-0 max-lg:z-[70] max-lg:max-h-[58vh] max-lg:overflow-auto max-lg:rounded-b-none max-lg:border-x-0 max-lg:border-b-0 max-lg:shadow-pop"
                : "min-h-32 rounded-lg border border-border bg-surface p-4 lg:min-h-0 lg:flex-1"
            }
            ref={profileRef}
            tabIndex={hasProfile ? 0 : undefined}
            aria-label="Selected county"
            aria-live="polite"
            data-county-profile
          >
            {sp ? (
              <>
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="m-0 text-xs font-bold uppercase tracking-[0.08em] text-gold-700">County profile</p>
                    <h3 className="m-0 mt-0.5 text-lg font-bold leading-tight text-forest">
                      {String(sp[nameKey] ?? "County")}
                      {stateOf(sp) ? `, ${stateOf(sp)}` : ""}
                    </h3>
                    <p className="m-0 text-xs text-ink-500">FIPS {String(sp[fipsKey] ?? "n/a")}</p>
                  </div>
                  <button type="button" onClick={clearSelection} aria-label="Close county profile" className="inline-flex size-9 shrink-0 items-center justify-center rounded-md border border-border bg-surface text-forest hover:bg-forest-100 lg:hidden">
                    <IconClose />
                  </button>
                </div>
                <p className="mb-1 mt-3 text-sm text-ink-500">{valueLabel}</p>
                <p className="m-0 text-2xl font-bold tabular-nums text-forest">
                  {categories ? (
                    <span className="inline-flex items-center gap-2 text-lg" data-profile-class>
                      <span
                        aria-hidden="true"
                        className="inline-block size-5 shrink-0 rounded-sm border border-ink-700"
                        style={{ background: catOf(sp) ? categoryBackground(catOf(sp)!) : NO_VALUE }}
                      />
                      {catOf(sp)?.label ?? "No model data"}
                    </span>
                  ) : sv === null ? (
                    <span className="text-base font-semibold text-ink-500">No published value</span>
                  ) : (
                    <>
                      {formatValue(sv)} <span className="text-sm font-medium text-ink-500">{unit}</span>
                    </>
                  )}
                </p>
                {!categories && zeroNote && sv === 0 ? <p className="m-0 mt-1 text-sm text-ink-700">{zeroNote.tooltip}</p> : null}
                {compareActive && compareWith && cmpShapes ? (
                  <p className="m-0 mt-1 text-sm text-ink-700">
                    {cmpLabel}:{" "}
                    <strong className="tabular-nums text-forest">
                      {(() => {
                        const cv = numberOf(cmpByFips.get(String(sp[fipsKey]))?.[valueKey]);
                        return cv === null ? "no published value" : formatValue(cv);
                      })()}
                    </strong>
                  </p>
                ) : null}
                <p className="mb-0 mt-2">
                  <EvidenceBadge manifest={{ evidence_type: evidence }} />
                </p>
                {renderDetail ? (
                  <div className="mt-3 text-sm">{renderDetail(sp)}</div>
                ) : (
                  <dl className="m-0 mt-3 grid gap-1.5 border-t border-border-soft pt-3 text-sm" data-profile-fields>
                    {Object.entries(sp)
                      .filter(([k]) => !profileHidden.has(k))
                      .map(([k, v]) => (
                        <div key={k} className="flex items-baseline justify-between gap-3">
                          <dt className="text-ink-500">{prettyKey(k, propLabels)}</dt>
                          <dd className="m-0 text-right font-semibold tabular-nums text-ink-900">
                            {k === valueKey && typeof v === "number" ? formatValue(v) : formatProp(v)}
                          </dd>
                        </div>
                      ))}
                  </dl>
                )}
                {props.profileExtras
                  ? props.profileExtras({
                      fips: String(sp[fipsKey] ?? ""),
                      name: String(sp[nameKey] ?? "County"),
                      state: stateOf(sp),
                      inAnalysis: true,
                      props: sp,
                    })
                  : null}
                <button type="button" onClick={clearSelection} className="mt-3 text-sm font-semibold text-forest-700 underline underline-offset-2 max-lg:hidden">
                  Clear selection
                </button>
              </>
            ) : outsideCounty ? (
              <>
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="m-0 text-xs font-bold uppercase tracking-[0.08em] text-gold-700">County profile</p>
                    <h3 className="m-0 mt-0.5 text-lg font-bold leading-tight text-forest">
                      {outsideCounty.name}, {outsideCounty.stateAbbr}
                    </h3>
                    <p className="m-0 text-xs text-ink-500">FIPS {outsideCounty.fips}</p>
                  </div>
                  <button type="button" onClick={clearSelection} aria-label="Close county profile" className="inline-flex size-9 shrink-0 items-center justify-center rounded-md border border-border bg-surface text-forest hover:bg-forest-100 lg:hidden">
                    <IconClose />
                  </button>
                </div>
                <p className="mb-0 mt-3 inline-flex items-center gap-2 rounded-md border border-border bg-ivory px-2.5 py-1 text-xs font-bold uppercase tracking-wide text-ink-700">
                  <span
                    data-profile-swatch="no-data"
                    className="inline-block h-3 w-6 rounded-sm"
                    style={{ background: NODATA_FILL, border: `1px solid ${NODATA_STROKE}` }}
                  />
                  Not in analysis
                </p>
                <p className="mb-0 mt-3 text-sm leading-relaxed text-ink-700">
                  {OUTSIDE_TEXT}. No value is published for this county, and none is implied.
                </p>
                {props.profileExtras
                  ? props.profileExtras({
                      fips: outsideCounty.fips,
                      name: outsideCounty.name,
                      state: outsideCounty.stateAbbr,
                      inAnalysis: false,
                      props: null,
                    })
                  : null}
                <button type="button" onClick={clearSelection} className="mt-3 text-sm font-semibold text-forest-700 underline underline-offset-2 max-lg:hidden">
                  Clear selection
                </button>
              </>
            ) : (
              <div className="flex h-full min-h-0 flex-col items-start justify-center gap-2 lg:items-center lg:text-center">
                <span aria-hidden="true" className="icon-chip icon-chip-sm hidden lg:inline-flex">
                  <IconMap />
                </span>
                <p className="m-0 text-sm font-semibold text-forest max-lg:hidden">No county selected</p>
                <p className="m-0 max-w-[16rem] text-sm text-ink-500">
                  Click a county on the map, or search for one above, to see its profile here.
                </p>
              </div>
            )}
          </section>
        </aside>
      </div>

      {tableAlt && shapes ? (
        <div className={controlsBelowMapOnMobile && !full ? "max-sm:order-3" : ""}>
          <MapTable categories={categories} shapes={shapes} valueKey={valueKey} fipsKey={fipsKey} nameKey={nameKey} valueLabel={valueLabel} unit={unit} formatValue={formatValue} scenarioLabel={scenarioLabel} />
        </div>
      ) : null}
      <figcaption className={`mt-3 text-xs leading-relaxed text-ink-500 ${controlsBelowMapOnMobile && !full ? "max-sm:order-3" : ""}`}>
        <span className="sm:hidden">On a phone the map opens on the central states: drag to see the rest, or use Reset view and the state selector. </span>
        Drag to pan. Use the + and - buttons or scroll to zoom. With the map focused, arrow keys pan and + and - zoom. The county search and the state selector reach any county by keyboard.
        <br />
        <span data-basemap-attribution>Basemap {BASEMAP_ATTRIBUTION}</span>. County boundaries: {boundarySource}.
      </figcaption>
    </figure>
  );
}
