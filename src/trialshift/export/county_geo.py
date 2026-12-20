"""County-boundary GeoJSON exports for the Showcase maps (task 16.1, M5b; Requirements 23.6, 23.13, 23.14).

Reads the U.S. Census Bureau cartographic boundary file ``cb_2021_us_county_20m`` (shapefile zip,
downloaded once into ``data/raw/census/`` through the ingest cache and raw guard), keeps the analysis
counties only, joins them by 5-digit FIPS to county-level aggregates the pipeline already exported
(gap per scenario, candidate regions, allocation scores and selections), simplifies the shapes for
display and writes GeoJSON FeatureCollections through ``ExportWriter`` with a Manifest each.

Nothing is computed or imputed: values are copied unchanged, a county without a published value keeps
its shape with a null value (never zero), and no G2F record-level field is read or written.
"""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import pandas as pd

from trialshift.export.evidence import EvidenceLabel, combine, enforce_wording
from trialshift.export.manifest import Manifest, utc_now_iso
from trialshift.export.writer import ExportWriter, _is_demo_source

FIPS_WIDTH = 5
BOUNDARY_CITATION = "U.S. Census Bureau cartographic boundary file {dataset} (county, 1:20,000,000, 2021)"
CENTROID_SENTENCE = "County polygons are not available; maps show county centroids as points."
CENTROID_ASSUMPTION = "County centroids as points; per-model and ensemble-mean fields."
CENTROID_ASSUMPTION_NEW = ("Values are computed at the county centroid (Census internal point) and drawn on the county "
                           "shape; the export carries the ensemble-mean fields.")
FORBIDDEN_PROPERTY_NAMES = ("hybrid", "plot", "yield", "replicate", "block", "range", "pass", "env", "env_id",
                            "genotype", "stand_count", "date_planted", "plot_id", "record_id", "row_id",
                            "sample_id", "hybrid_id", "y_true", "y_pred", "field_location_plot")

GAP_DIR = "climate_gap"
ALLOC_DIR = "allocation"
GAP_SCENARIOS = ("observed", "ssp245", "ssp585")
GAP_COLUMNS_OBSERVED = {"coverage_distance": "coverage_distance", "above_threshold": "above_threshold",
                        "gap_weighted": "gap_weighted", "gap_unweighted": "gap_unweighted",
                        "production_weight_normalized": "production_weight_normalized",
                        "threshold": "threshold"}
GAP_COLUMNS_PROJECTED = {"coverage_distance": "cd_ens", "above_threshold": "above_ens",
                         "gap_weighted": "gap_w_ens", "gap_unweighted": "gap_u_ens", "threshold": "threshold"}
CANDIDATE_COLUMNS = {"candidate_rank": "rank", "n_models_above": "n_scenario_models_above",
                     "n_models": "n_scenario_models"}
SCORE_COLUMNS = {"standalone_gain_weighted": "standalone_gain_weighted",
                 "standalone_gain_unweighted": "standalone_gain_unweighted",
                 "rank_weighted": "rank_weighted",
                 "cost_multiplier_hypothetical": "cost_multiplier_hypothetical"}
GAP_UNITS = ("coverage_distance in standardized covariate units; gap scores dimensionless; above_threshold is the "
             "exported flag (1 above Coverage_Threshold; for a projected scenario the fraction of climate models "
             "above it, 0 to 1); candidate_rank and counts dimensionless; "
             "shape coordinates in degrees")
ALLOC_UNITS = ("standalone_gain in standardized covariate-distance units of weighted coverage; step is the "
               "selection order (1 = first county selected); costs and budgets are hypothetical relative units; "
               "shape coordinates in degrees")


class CountyGeoError(ValueError):
    """A county-boundary export cannot be built honestly."""


# --------------------------------------------------------------------------- raw boundary acquisition
def boundary_dest(cfg: Mapping[str, Any], raw_dir: Path) -> Path:
    b = cfg["boundary"]
    return Path(raw_dir) / b["raw_subdir"] / b["file_name"]


def acquire_boundary_zip(cfg: Mapping[str, Any], raw_dir: Path, run_record: Any, session: Any = None,
                         timeout: float = 60.0) -> Dict[str, Any]:
    """Download the boundary zip once into ``data/raw`` (never overwritten; an existing file is reused)."""
    from trialshift.ingest.sources import fetch_to_raw

    dest = boundary_dest(cfg, raw_dir)
    return fetch_to_raw(cfg["boundary"]["url"], dest, session, run_record, timeout)


def register_raw_checksum(path: Path, raw_dir: Path, checksum_file: Path) -> Dict[str, Any]:
    """Add the file's sha256, size and mtime to ``outputs/raw_checksums.json`` (other entries are kept)."""
    from trialshift.ingest.cache import checksum_info

    info = checksum_info(path)
    data: Dict[str, Any] = {"schema_version": 1, "files": {}}
    if Path(checksum_file).is_file():
        data = json.loads(Path(checksum_file).read_text(encoding="utf-8"))
    rel = Path(path).resolve().relative_to(Path(raw_dir).resolve()).as_posix()
    entry = {"sha256": info["sha256"], "size_bytes": info["size_bytes"], "mtime_ns": Path(path).stat().st_mtime_ns}
    data.setdefault("files", {})[rel] = entry
    Path(checksum_file).write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return {"path": rel, **entry}


# --------------------------------------------------------------------------- shapefile reading
def read_boundaries(zip_path: Path, geoid_field: str = "GEOID",
                    wanted: Optional[Iterable[str]] = None) -> Dict[str, Dict[str, Any]]:
    """{FIPS: {"name", "geometry"}} read from the shapefile zip with pyshp (pure Python).

    Only FIPS in ``wanted`` are kept when given. Geometries are GeoJSON Polygon or MultiPolygon.
    """
    import shapefile  # pyshp

    keep = None if wanted is None else {str(w).zfill(FIPS_WIDTH) for w in wanted}
    with zipfile.ZipFile(zip_path) as zf:
        names = {Path(n).suffix.lower(): n for n in zf.namelist()}
        missing = [e for e in (".shp", ".shx", ".dbf") if e not in names]
        if missing:
            raise CountyGeoError(f"{zip_path}: shapefile parts missing {missing}")
        reader = shapefile.Reader(shp=io.BytesIO(zf.read(names[".shp"])), shx=io.BytesIO(zf.read(names[".shx"])),
                                  dbf=io.BytesIO(zf.read(names[".dbf"])))
    out: Dict[str, Dict[str, Any]] = {}
    with reader:
        fields = [f[0] for f in reader.fields[1:]]
        if geoid_field not in fields:
            raise CountyGeoError(f"{zip_path}: field {geoid_field!r} not in {fields}")
        for sr in reader.iterShapeRecords():
            rec = sr.record.as_dict() if hasattr(sr.record, "as_dict") else dict(zip(fields, sr.record))
            fips = str(rec[geoid_field]).strip().zfill(FIPS_WIDTH)
            if keep is not None and fips not in keep:
                continue
            geom = sr.shape.__geo_interface__
            if geom.get("type") not in ("Polygon", "MultiPolygon"):
                continue
            out[fips] = {"name": str(rec.get("NAME", "")).strip(), "geometry": _plain(geom)}
    return out


def _plain(geom: Mapping[str, Any]) -> Dict[str, Any]:
    def conv(c: Any) -> Any:
        return [conv(x) for x in c] if isinstance(c, (list, tuple)) and c and isinstance(c[0], (list, tuple)) \
            else [float(v) for v in c]

    return {"type": geom["type"], "coordinates": conv(geom["coordinates"])}


# --------------------------------------------------------------------------- simplification
def _dp_keep(points: Sequence[Sequence[float]], tol: float) -> List[int]:
    """Indices kept by an iterative Douglas-Peucker pass over an open polyline (planar, degrees)."""
    n = len(points)
    if n <= 2 or tol <= 0:
        return list(range(n))
    keep = [False] * n
    keep[0] = keep[-1] = True
    tol2 = tol * tol
    stack = [(0, n - 1)]
    while stack:
        a, b = stack.pop()
        ax, ay = points[a][0], points[a][1]
        dx, dy = points[b][0] - ax, points[b][1] - ay
        seg2 = dx * dx + dy * dy
        best, idx = -1.0, -1
        for i in range(a + 1, b):
            px, py = points[i][0], points[i][1]
            if seg2 == 0:
                d2 = (px - ax) ** 2 + (py - ay) ** 2
            else:
                t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / seg2))
                d2 = (px - (ax + t * dx)) ** 2 + (py - (ay + t * dy)) ** 2
            if d2 > best:
                best, idx = d2, i
        if idx >= 0 and best > tol2:
            keep[idx] = True
            stack.append((a, idx))
            stack.append((idx, b))
    return [i for i, k in enumerate(keep) if k]


def simplify_polyline(points: Sequence[Sequence[float]], tol: float) -> List[List[float]]:
    return [list(points[i]) for i in _dp_keep(points, tol)]


def _signed_area(ring: Sequence[Sequence[float]]) -> float:
    s = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        s += x1 * y2 - x2 * y1
    return s / 2.0


def simplify_ring(ring: Sequence[Sequence[float]], tol: float, decimals: int) -> Optional[List[List[float]]]:
    """Simplify one closed ring, round coordinates and re-close. None when fewer than 3 distinct vertices remain."""
    pts = [list(p[:2]) for p in ring]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    if len(pts) < 3:  # noqa: param (a ring needs three distinct vertices)
        return None
    if tol > 0 and len(pts) > 3:  # noqa: param
        far = max(range(1, len(pts)), key=lambda i: (pts[i][0] - pts[0][0]) ** 2 + (pts[i][1] - pts[0][1]) ** 2)
        first = simplify_polyline(pts[: far + 1], tol)
        second = simplify_polyline(pts[far:] + [pts[0]], tol)
        pts = first[:-1] + second[:-1]
    rounded: List[List[float]] = []
    for x, y in pts:
        q = [round(x, decimals), round(y, decimals)]
        if not rounded or q != rounded[-1]:
            rounded.append(q)
    if len(rounded) > 1 and rounded[0] == rounded[-1]:
        rounded.pop()
    if len(rounded) < 3:  # noqa: param
        return None
    rounded.append(list(rounded[0]))
    return rounded


def _orient(ring: List[List[float]], exterior: bool) -> List[List[float]]:
    """RFC 7946: exterior rings counter-clockwise, holes clockwise."""
    ccw = _signed_area(ring) > 0
    return ring if ccw == exterior else ring[::-1]


def count_vertices(geom: Mapping[str, Any]) -> int:
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    return sum(len(r) for poly in polys for r in poly)


def simplify_geometry(geom: Mapping[str, Any], tol: float, decimals: int) -> Optional[Dict[str, Any]]:
    """Simplified Polygon or MultiPolygon, or None when every part collapses (tiny islands only)."""
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    kept: List[List[List[List[float]]]] = []
    for poly in polys:
        ext = simplify_ring(poly[0], tol, decimals)
        if ext is None:
            continue
        holes = [h for h in (simplify_ring(r, tol, decimals) for r in poly[1:]) if h is not None]
        kept.append([_orient(ext, True)] + [_orient(h, False) for h in holes])
    if not kept:
        return None
    if len(kept) == 1:
        return {"type": "Polygon", "coordinates": kept[0]}
    return {"type": "MultiPolygon", "coordinates": kept}


def _largest_part(geom: Mapping[str, Any]) -> Dict[str, Any]:
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    best = max(polys, key=lambda p: abs(_signed_area(p[0])))
    return {"type": "Polygon", "coordinates": [best[0]]}


def simplify_boundaries(shapes: Mapping[str, Mapping[str, Any]], tol: float, decimals: int
                        ) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, int]]:
    """Simplify every county shape. Returns ({FIPS: simplified geometry}, vertex counts)."""
    before = after = 0
    out: Dict[str, Dict[str, Any]] = {}
    for fips, s in shapes.items():
        before += count_vertices(s["geometry"])
        g = simplify_geometry(s["geometry"], tol, decimals)
        if g is None:  # every part is smaller than the tolerance: keep the largest part, rounded only
            g = simplify_geometry(_largest_part(s["geometry"]), 0.0, decimals)
        if g is None:
            raise CountyGeoError(f"{fips}: geometry collapses after rounding")
        after += count_vertices(g)
        out[fips] = g
    return out, {"vertices_before": before, "vertices_after": after}


# --------------------------------------------------------------------------- value tables
def _py(v: Any) -> Any:
    """JSON-safe copy of a value: NaN and missing become None, numpy scalars become Python numbers."""
    if v is None:
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(v, "item"):
        v = v.item()
    return v


def _fips(v: Any) -> str:
    return str(v).strip().zfill(FIPS_WIDTH)


def read_geojson_properties(path: Path) -> Dict[str, Dict[str, Any]]:
    """{FIPS: properties} of a point GeoJSON export keyed by ``region_id``."""
    feats = json.loads(Path(path).read_text(encoding="utf-8"))["features"]
    return {_fips(f["properties"]["region_id"]): f["properties"] for f in feats}


def read_table(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype={"region_id": str})


def _manifest_of(path: Path) -> Dict[str, Any]:
    mp = Path(path).with_name(Path(path).stem + ".manifest.json")
    return json.loads(mp.read_text(encoding="utf-8"))


def step_key(cost: str, budget: float) -> str:
    """Property name for the selection step under a cost assumption and budget, e.g. ``step_medium_b20``."""
    return f"step_{cost}_b{float(budget):g}"


def selection_table(selected: pd.DataFrame, pathway: str) -> Tuple[Dict[str, Dict[str, Any]], List[str]]:
    """{FIPS: {step_<cost>_b<budget>: step}} for one pathway and the property names (by cost name, then budget)."""
    d = selected[selected["pathway"] == pathway]
    pairs = sorted({(r.cost_assumption, float(r.budget)) for r in d.itertuples()}, key=lambda p: (p[0], p[1]))
    keys = [step_key(c, b) for c, b in pairs]
    out: Dict[str, Dict[str, Any]] = {}
    for r in d.itertuples():
        out.setdefault(_fips(r.region_id), {})[step_key(r.cost_assumption, r.budget)] = int(r.step)
    return out, keys


# --------------------------------------------------------------------------- assembly
def assemble(analysis: Mapping[str, Mapping[str, Any]], geoms: Mapping[str, Mapping[str, Any]],
             names: Mapping[str, str], columns: Sequence[str], extra: Mapping[str, Mapping[str, Any]]) -> Dict[str, Any]:
    """FeatureCollection with one feature per analysis county; values missing from ``analysis`` and ``extra`` are null."""
    missing = sorted(set(analysis) - set(geoms))
    if missing:
        raise CountyGeoError(f"no boundary shape for {len(missing)} analysis counties, e.g. {missing[:5]}")
    feats = []
    for fips in sorted(analysis):
        base = analysis[fips]
        props: Dict[str, Any] = {"region_id": fips,
                                 "region_name": _py(base.get("region_name")) or names.get(fips),
                                 "state": _py(base.get("state"))}
        for c in columns:
            v = extra.get(fips, {}).get(c, base.get(c))
            props[c] = _py(v)
        feats.append({"type": "Feature", "id": fips, "geometry": geoms[fips], "properties": props})
    return {"type": "FeatureCollection", "features": feats}


def check_no_record_level(columns: Iterable[str], name: str) -> None:
    bad = [c for c in columns if c.lower() in FORBIDDEN_PROPERTY_NAMES]
    if bad:
        raise CountyGeoError(f"{name}: record-level G2F fields {bad} must not be exported")


def _limitations(parent: str, extra: str) -> str:
    text = (parent or "").replace(CENTROID_SENTENCE, "").strip()
    return " ".join(x for x in (text, extra) if x)


def _boundary_assumptions(cfg: Mapping[str, Any], stats: Mapping[str, int], n_features: int, joined: str,
                          null_note: str) -> str:
    s = cfg["simplification"]
    b = cfg["boundary"]
    return (f"County shapes: {BOUNDARY_CITATION.format(dataset=b['dataset'])}, {b['url']}, joined by 5-digit FIPS "
            f"(GEOID) to {joined}. Analysis counties only ({n_features}). {null_note} "
            f"Simplified for display: Douglas-Peucker tolerance {s['tolerance_degrees']:g} degrees "
            f"(planar, configs/county_boundaries.yaml), coordinates rounded to {s['coordinate_decimals']} decimals; "
            f"vertices {stats['vertices_before']} before and {stats['vertices_after']} after (all {n_features} counties, "
            f"each file carries the same shapes). Census NAD83 coordinates are used as WGS84 (difference below the "
            f"rounding). Values are copied unchanged from the listed exports; no G2F record-level field is joined.")


def _shape_limitation(cfg: Mapping[str, Any]) -> str:
    s = cfg["simplification"]
    return (f"County shapes are the Census 1:20,000,000 cartographic boundary file simplified to "
            f"{s['tolerance_degrees']:g} degrees for display; they are not survey-grade and say nothing about "
            f"cropland inside a county.")


def _combine_labels(manifests: Sequence[Mapping[str, Any]]) -> str:
    return combine([m["evidence_type"] for m in manifests]).value


def _is_demo_manifest(m: Mapping[str, Any]) -> bool:
    return m.get("evidence_type") == EvidenceLabel.ILLUSTRATIVE.value or "demo" in (m.get("limitations") or "").lower()


def _write(writer: ExportWriter, data: Dict[str, Any], manifest: Manifest, path: Path, sources: Sequence[Path],
           demo: bool) -> Tuple[Path, Path]:
    enforce_wording(f"{manifest.assumptions} {manifest.limitations}", manifest.evidence_type)
    return writer.write(data, manifest, path, is_metric=True, source_path=sources[0], is_demo=demo, compact=True)


def build_county_exports(out_dir: Path, zip_path: Path, cfg: Mapping[str, Any], run_record: Any) -> Dict[str, Any]:
    """Write the county gap and selection GeoJSON exports under ``out_dir`` and return a summary.

    ``out_dir`` is the outputs root. Every export gets a Manifest through ``ExportWriter`` under ``run_record``.
    """
    out_dir = Path(out_dir)
    gap_dir, alloc_dir = out_dir / GAP_DIR, out_dir / ALLOC_DIR
    tol = float(cfg["simplification"]["tolerance_degrees"])
    dec = int(cfg["simplification"]["coordinate_decimals"])
    writer = ExportWriter(out_dir)

    gap_inputs = {s: gap_dir / f"gap_map_{s}.geojson" for s in GAP_SCENARIOS}
    cand_path = gap_dir / "candidate_regions.csv"
    score_path = alloc_dir / "candidate_scores.csv"
    sel_path = alloc_dir / "selected_counties.csv"
    gap_props = {s: read_geojson_properties(p) for s, p in gap_inputs.items()}
    county_sets = {s: set(p) for s, p in gap_props.items()}
    analysis_ids = county_sets["observed"]
    if any(v != analysis_ids for v in county_sets.values()):
        raise CountyGeoError("gap exports disagree on the analysis county set")

    shapes = read_boundaries(zip_path, cfg["boundary"]["geoid_field"], wanted=analysis_ids)
    geoms, stats = simplify_boundaries(shapes, tol, dec)
    names = {k: v["name"] for k, v in shapes.items()}
    inputs = [zip_path, *gap_inputs.values(), cand_path, score_path, sel_path]
    for p in inputs:
        run_record.add_input(p)

    written: List[Path] = []
    files: List[Dict[str, Any]] = []
    cand_df = read_table(cand_path)
    cand = cand_df.set_index(cand_df["region_id"].map(_fips))
    cand_mf = _manifest_of(cand_path)

    for scn in GAP_SCENARIOS:
        mapping = GAP_COLUMNS_OBSERVED if scn == "observed" else GAP_COLUMNS_PROJECTED
        analysis = {f: {**{new: p.get(old) for new, old in mapping.items()}, "region_name": p.get("region_name"),
                        "state": p.get("state")} for f, p in gap_props[scn].items()}
        columns = list(mapping)
        extra: Dict[str, Dict[str, Any]] = {}
        mfs = [_manifest_of(gap_inputs[scn])]
        joined = f"outputs/{GAP_DIR}/gap_map_{scn}.geojson"
        null_note = "A county without a published value keeps its shape with a null value."
        if scn != "observed":
            cols = list(CANDIDATE_COLUMNS)
            columns += cols
            for f in analysis:
                row = cand.loc[f] if f in cand.index else None
                extra[f] = {new: (None if row is None else _py(row[old])) for new, old in CANDIDATE_COLUMNS.items()}
            mfs.append(cand_mf)
            joined += (f" and outputs/{GAP_DIR}/candidate_regions.csv (candidate_rank and model counts are pooled over "
                       "both pathways and models; null when the county is not a candidate region)")
        check_no_record_level(columns, f"county_gap_{scn}")
        fc = assemble(analysis, geoms, names, columns, extra)
        evidence = _combine_labels(mfs)
        demo = any(_is_demo_manifest(m) for m in mfs) or _is_demo_source(gap_inputs[scn])
        parent = mfs[0]
        m = Manifest(run_id=run_record.run_id, generated_at=utc_now_iso(),
                     source=f"TrialShift AI county-boundary export of the climate-gap results, boundaries from "
                            f"{BOUNDARY_CITATION.format(dataset=cfg['boundary']['dataset'])}",
                     data_version=f"{parent['data_version']}; Census {cfg['boundary']['dataset']} "
                                  f"({cfg['boundary']['vintage']} vintage)",
                     evidence_type=evidence, units=GAP_UNITS, scenario=parent["scenario"], period=parent["period"],
                     split=None, sample_size=len(fc["features"]),
                     assumptions=_boundary_assumptions(cfg, stats, len(fc["features"]), joined, null_note) + " "
                                 + (parent.get("assumptions") or "").replace(CENTROID_ASSUMPTION,
                                                                             CENTROID_ASSUMPTION_NEW),
                     limitations=_limitations(parent.get("limitations") or "", _shape_limitation(cfg)),
                     status="computed")
        path = gap_dir / f"county_gap_{scn}.geojson"
        paths = _write(writer, fc, m, path, [gap_inputs[scn]], demo)
        written += list(paths)
        files.append({"path": str(paths[0]), "features": len(fc["features"]), "evidence_type": evidence,
                      "scenario": parent["scenario"], "bytes": paths[0].stat().st_size})

    scores = read_table(score_path)
    selected = read_table(sel_path)
    score_mf, sel_mf = _manifest_of(score_path), _manifest_of(sel_path)
    for pathway in sorted(scores["pathway"].unique()):
        sc = scores[scores["pathway"] == pathway]
        sc = sc.set_index(sc["region_id"].map(_fips))
        sel, step_cols = selection_table(selected, pathway)
        analysis = {}
        for f in analysis_ids:
            row = sc.loc[f] if f in sc.index else None
            base = {new: (None if row is None else _py(row[old])) for new, old in SCORE_COLUMNS.items()}
            base["region_name"] = gap_props["observed"][f].get("region_name")
            base["state"] = gap_props["observed"][f].get("state")
            analysis[f] = base
        columns = list(SCORE_COLUMNS) + step_cols
        extra = {f: {c: sel.get(f, {}).get(c) for c in step_cols} for f in analysis}
        check_no_record_level(columns, f"county_selection_{pathway}")
        fc = assemble(analysis, geoms, names, columns, extra)
        mfs = [score_mf, sel_mf]
        evidence = _combine_labels(mfs)
        demo = any(_is_demo_manifest(m_) for m_ in mfs) or _is_demo_source(score_path)
        null_note = ("step_<cost>_b<budget> is the greedy selection step under that hypothetical cost assumption and "
                     "budget level and is null for a county that was not selected there; a county without a published "
                     "score keeps its shape with null values.")
        joined = (f"outputs/{ALLOC_DIR}/candidate_scores.csv and outputs/{ALLOC_DIR}/selected_counties.csv "
                  f"(pathway {pathway})")
        m = Manifest(run_id=run_record.run_id, generated_at=utc_now_iso(),
                     source=f"TrialShift AI county-boundary export of the allocation study, boundaries from "
                            f"{BOUNDARY_CITATION.format(dataset=cfg['boundary']['dataset'])}",
                     data_version=f"{score_mf['data_version']}; Census {cfg['boundary']['dataset']} "
                                  f"({cfg['boundary']['vintage']} vintage)",
                     evidence_type=evidence, units=ALLOC_UNITS, scenario=str(pathway), period=score_mf["period"],
                     split=None, sample_size=len(fc["features"]),
                     assumptions=_boundary_assumptions(cfg, stats, len(fc["features"]), joined, null_note) + " "
                                 + (score_mf.get("assumptions") or "").replace(CENTROID_ASSUMPTION,
                                                                              CENTROID_ASSUMPTION_NEW),
                     limitations=_limitations(score_mf.get("limitations") or "", _shape_limitation(cfg)),
                     status="computed")
        path = alloc_dir / f"county_selection_{pathway}.geojson"
        paths = _write(writer, fc, m, path, [score_path], demo)
        written += list(paths)
        files.append({"path": str(paths[0]), "features": len(fc["features"]), "evidence_type": evidence,
                      "scenario": str(pathway), "bytes": paths[0].stat().st_size})

    for p in written:
        run_record.add_output(p)
    return {"files": files, "written": [str(p) for p in written], "vertex_counts": stats,
            "n_counties": len(analysis_ids), "total_bytes": sum(f["bytes"] for f in files)}


# --------------------------------------------------------------------------- full-US outlines (task 20.1, M5d)
OUTLINE_COUNTY_PROPS = ("region_id", "fips", "name", "state_fips", "state_abbr", "in_analysis")
OUTLINE_STATE_PROPS = ("state_fips", "state_abbr", "name")
_NODE_DECIMALS = 6


def read_all_counties(zip_path: Path, geoid_field: str = "GEOID") -> List[Dict[str, Any]]:
    """Every county feature of the boundary zip (all states, DC and territories in the file), sorted by FIPS."""
    import shapefile  # pyshp

    with zipfile.ZipFile(zip_path) as zf:
        names = {Path(n).suffix.lower(): n for n in zf.namelist()}
        missing = [e for e in (".shp", ".shx", ".dbf") if e not in names]
        if missing:
            raise CountyGeoError(f"{zip_path}: shapefile parts missing {missing}")
        reader = shapefile.Reader(shp=io.BytesIO(zf.read(names[".shp"])), shx=io.BytesIO(zf.read(names[".shx"])),
                                  dbf=io.BytesIO(zf.read(names[".dbf"])))
    out: List[Dict[str, Any]] = []
    with reader:
        fields = [f[0] for f in reader.fields[1:]]
        need = {geoid_field, "NAME", "STATEFP", "STUSPS", "STATE_NAME"}
        if not need <= set(fields):
            raise CountyGeoError(f"{zip_path}: fields {sorted(need - set(fields))} not in {fields}")
        for sr in reader.iterShapeRecords():
            rec = sr.record.as_dict() if hasattr(sr.record, "as_dict") else dict(zip(fields, sr.record))
            geom = sr.shape.__geo_interface__
            fips = str(rec[geoid_field]).strip().zfill(FIPS_WIDTH)
            if geom.get("type") not in ("Polygon", "MultiPolygon"):
                raise CountyGeoError(f"{fips}: geometry type {geom.get('type')!r} is not a polygon")
            out.append({"fips": fips, "name": str(rec["NAME"]).strip(), "state_fips": str(rec["STATEFP"]).strip(),
                        "state_abbr": str(rec["STUSPS"]).strip(), "state_name": str(rec["STATE_NAME"]).strip(),
                        "geometry": _plain(geom)})
    out.sort(key=lambda r: r["fips"])
    if len({r["fips"] for r in out}) != len(out):
        raise CountyGeoError(f"{zip_path}: duplicate county FIPS in the source")
    return out


def _pkey(p: Sequence[float]) -> Tuple[float, float]:
    return (round(p[0], _NODE_DECIMALS), round(p[1], _NODE_DECIMALS))


def _rings(geom: Mapping[str, Any]) -> Iterable[Sequence[Sequence[float]]]:
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    for poly in polys:
        for ring in poly:
            yield ring


def border_chains(counties: Sequence[Mapping[str, Any]]) -> Dict[Tuple[str, ...], List[List[Tuple[float, float]]]]:
    """State-border polylines from the county rings, keyed by the sorted tuple of states they separate.

    An edge shared by counties of two different states is a state border; an edge used by one county only
    is a state outline (coast, lake shore or national border), keyed by that state alone. Edges inside one state
    are dropped. Chains break at junctions, so a line shared by two states is one polyline, simplified once.
    """
    uses: Dict[Tuple[Tuple[float, float], Tuple[float, float]], List[str]] = {}
    for c in counties:
        for ring in _rings(c["geometry"]):
            for a, b in zip(ring, ring[1:]):
                ka, kb = _pkey(a), _pkey(b)
                if ka == kb:
                    continue
                uses.setdefault((ka, kb) if ka < kb else (kb, ka), []).append(c["state_fips"])
    groups: Dict[Tuple[str, ...], List[Tuple[Tuple[float, float], Tuple[float, float]]]] = {}
    for edge, states in uses.items():
        label = tuple(sorted(set(states)))
        if len(label) == 1 and len(states) > 1:
            continue  # shared only by counties of the same state
        groups.setdefault(label, []).append(edge)
    return {label: _chain_edges(sorted(edges)) for label, edges in sorted(groups.items())}


def _chain_edges(edges: Sequence[Tuple[Tuple[float, float], Tuple[float, float]]]) -> List[List[Tuple[float, float]]]:
    adj: Dict[Tuple[float, float], List[Tuple[float, float]]] = {}
    for a, b in edges:
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    seen: set = set()

    def mark(a, b) -> bool:
        k = (a, b) if a < b else (b, a)
        if k in seen:
            return False
        seen.add(k)
        return True

    def walk(start, nxt) -> List[Tuple[float, float]]:
        path = [start, nxt]
        prev, cur = start, nxt
        while len(adj[cur]) == 2 and cur != start:
            step = [n for n in adj[cur] if n != prev]
            if not step or not mark(cur, step[0]):
                break
            prev, cur = cur, step[0]
            path.append(cur)
        return path

    chains: List[List[Tuple[float, float]]] = []
    for node in sorted(adj):
        if len(adj[node]) == 2:
            continue
        for nb in sorted(adj[node]):
            if mark(node, nb):
                chains.append(walk(node, nb))
    for node in sorted(adj):  # closed loops with no junction
        for nb in sorted(adj[node]):
            if mark(node, nb):
                chains.append(walk(node, nb))
    return chains


def build_state_features(counties: Sequence[Mapping[str, Any]], tol: float, decimals: int) -> List[Dict[str, Any]]:
    """One MultiLineString feature per state: its simplified border and outline lines."""
    info = {c["state_fips"]: (c["state_abbr"], c["state_name"]) for c in counties}
    lines: Dict[str, List[List[List[float]]]] = {s: [] for s in info}
    for label, chains in border_chains(counties).items():
        for chain in chains:
            simp = simplify_polyline([list(p) for p in chain], tol)
            rounded: List[List[float]] = []
            for x, y in simp:
                q = [round(x, decimals), round(y, decimals)]
                if not rounded or q != rounded[-1]:
                    rounded.append(q)
            if len(rounded) < 2:
                continue
            for s in label:
                lines[s].append(rounded)
    feats = []
    for s in sorted(info):
        if not lines[s]:
            continue
        feats.append({"type": "Feature", "id": s,
                      "geometry": {"type": "MultiLineString", "coordinates": lines[s]},
                      "properties": {"state_fips": s, "state_abbr": info[s][0], "name": info[s][1]}})
    return feats


def build_county_outline_features(counties: Sequence[Mapping[str, Any]], analysis_ids: Iterable[str], tol: float,
                                  decimals: int) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    analysis = {str(a).zfill(FIPS_WIDTH) for a in analysis_ids}
    absent = sorted(analysis - {c["fips"] for c in counties})
    if absent:
        raise CountyGeoError(f"{len(absent)} analysis counties are not in the boundary file, e.g. {absent[:5]}")
    geoms, stats = simplify_boundaries({c["fips"]: c for c in counties}, tol, decimals)
    feats = [{"type": "Feature", "id": c["fips"], "geometry": geoms[c["fips"]],
              "properties": {"region_id": c["fips"], "fips": c["fips"], "name": c["name"],
                             "state_fips": c["state_fips"], "state_abbr": c["state_abbr"],
                             "in_analysis": c["fips"] in analysis}} for c in counties]
    return feats, stats


def build_us_outline_exports(out_dir: Path, zip_path: Path, cfg: Mapping[str, Any], run_record: Any,
                             analysis_ids: Optional[Iterable[str]] = None) -> Dict[str, Any]:
    """Write ``us_counties.json`` and ``us_states.json`` (GeoJSON) under ``out_dir/<export_subdir>`` with manifests."""
    from trialshift.ingest.cache import checksum_info

    out_dir = Path(out_dir)
    oc = cfg["outline"]
    tol, dec = float(oc["tolerance_degrees"]), int(oc["coordinate_decimals"])
    target = out_dir / oc["export_subdir"]
    gap_input = out_dir / GAP_DIR / "gap_map_observed.geojson"
    if analysis_ids is None:
        analysis_ids = read_geojson_properties(gap_input)
        run_record.add_input(gap_input)
    analysis_ids = sorted(analysis_ids)
    counties = read_all_counties(zip_path, cfg["boundary"]["geoid_field"])
    feats, stats = build_county_outline_features(counties, analysis_ids, tol, dec)
    state_feats = build_state_features(counties, tol, dec)
    n_in = sum(1 for f in feats if f["properties"]["in_analysis"])
    sha = checksum_info(zip_path)["sha256"]
    b = cfg["boundary"]
    cite = BOUNDARY_CITATION.format(dataset=b["dataset"])
    run_record.add_input(zip_path)
    common = (f"Boundaries: {cite}, {b['url']} (file sha256 {sha}), read from the file already stored under data/raw "
              f"with no new download. Simplified for display: Douglas-Peucker tolerance {tol:g} degrees (planar, "
              f"configs/county_boundaries.yaml), coordinates rounded to {dec} decimals. Census NAD83 coordinates are "
              f"used as WGS84. Licence: {oc['licence']}")
    limits = ("Outlines are a 1:20,000,000 cartographic boundary file simplified for display; they are not "
              "survey-grade, are not for measuring area or perimeter, and say nothing about cropland inside a county. "
              "A county outside the analysis carries no data and no value is implied for it.")
    writer = ExportWriter(out_dir)
    files: List[Dict[str, Any]] = []
    written: List[Path] = []
    specs = [
        (oc["counties_file"], {"type": "FeatureCollection", "features": feats}, len(feats),
         f"Every county in the boundary file ({len(feats)}) as a polygon outline with region_id and fips (5-digit "
         f"FIPS), name, state_fips, state_abbr and in_analysis (true for the {n_in} analysis counties, the counties "
         f"covering the top 95 percent of published corn-for-grain production; false otherwise). No data field is "
         f"attached to any county; analysis values are joined by FIPS in the browser from the county exports. "
         f"Vertices {stats['vertices_before']} before and {stats['vertices_after']} after simplification. " + common,
         "county outlines in degrees (longitude, latitude); in_analysis is a flag"),
        (oc["states_file"], {"type": "FeatureCollection", "features": state_feats}, len(state_feats),
         "State border and outline lines derived from the same county rings (edges between counties of different "
         "states, and edges at the coast, lake shore or national border), chained, simplified once and written for "
         "each state they belong to, so they match the county layer. A line shared by two states appears in both "
         "features. " + common,
         "state border lines in degrees (longitude, latitude)"),
    ]
    for name, data, n, assumptions, units in specs:
        enforce_wording(f"{assumptions} {limits}", EvidenceLabel.OBSERVED.value)
        m = Manifest(run_id=run_record.run_id, generated_at=utc_now_iso(),
                     source=f"{cite} (cb_2021_us_county_20m), U.S. Census Bureau", data_version=f"Census {b['dataset']} "
                     f"({b['vintage']} vintage)", evidence_type=EvidenceLabel.OBSERVED.value, units=units,
                     scenario=None, period=None, split=None, sample_size=n, assumptions=assumptions,
                     limitations=limits, status="computed")
        paths = writer.write(data, m, target / name, is_metric=True, source_path=zip_path, compact=True)
        written += list(paths)
        files.append({"path": str(paths[0]), "features": n, "bytes": paths[0].stat().st_size})
    for p in written:
        run_record.add_output(p)
    return {"files": files, "written": [str(p) for p in written], "vertex_counts": stats, "n_counties": len(feats),
            "n_in_analysis": n_in, "n_states": len(state_feats), "boundary_sha256": sha,
            "total_bytes": sum(f["bytes"] for f in files)}


__all__ = ["CountyGeoError", "read_all_counties", "border_chains", "build_state_features",
           "build_county_outline_features", "build_us_outline_exports", "acquire_boundary_zip", "register_raw_checksum", "read_boundaries",
           "simplify_polyline", "simplify_ring", "simplify_geometry", "simplify_boundaries", "assemble",
           "selection_table", "step_key", "build_county_exports", "count_vertices"]
