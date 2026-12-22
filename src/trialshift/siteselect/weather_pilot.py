"""Phase 5 limited weather pilot (analysis plan A12, addendum 2026-12-21).
One representative point per zone, mapped to a Daymet 1 km cell; a flag for zones that one cell cannot
stand for. Pure geometry and arithmetic: no download and no model fit here. Thresholds and the grid offset
come from ``configs/revision.yaml`` (``phase5.weather_pilot``). Field coordinates are never exported.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Dict, List, Sequence, Tuple
import numpy as np
import pandas as pd
from scipy.spatial.distance import pdist

CRS = "EPSG:5070"
M_PER_KM = 1000.0
CELL_M = 1000.0           # Daymet grid spacing in metres


@dataclass
class PilotSettings:
    max_cells_per_zone: int
    max_extent_km: float
    rep_field_min_share: float
    grid_offset_m: Tuple[float, float]
    lcc: str

    @classmethod
    def from_config(cls) -> "PilotSettings":
        from trialshift.siteselect.params import phase5_param
        w = phase5_param("weather_pilot")
        return cls(int(w["max_cells_per_zone"]), float(w["max_extent_km"]), float(w["rep_field_min_share"]),
                   (float(w["grid_offset_m"][0]), float(w["grid_offset_m"][1])), str(w["daymet_lcc"]))


def cell_index(x: Any, y: Any, offset: Sequence[float]) -> Tuple[Any, Any]:
    """Daymet cell index of LCC metre coordinates (cell edges at offset + CELL_M * i)."""
    return (np.floor((np.asarray(x, float) - offset[0]) / CELL_M).astype(int),
            np.floor((np.asarray(y, float) - offset[1]) / CELL_M).astype(int))


def cell_centre_xy(ix: Any, iy: Any, offset: Sequence[float]) -> Tuple[Any, Any]:
    return (offset[0] + (np.asarray(ix, float) + 0.5) * CELL_M, offset[1] + (np.asarray(iy, float) + 0.5) * CELL_M)


def cell_id(ix: int, iy: int) -> str:
    return f"D_{int(ix)}_{int(iy)}"


def to_lcc(xs: Any, ys: Any, lcc: str, src_crs: str = CRS) -> Tuple[np.ndarray, np.ndarray]:
    from pyproj import CRS as PCRS, Transformer
    t = Transformer.from_crs(src_crs, PCRS.from_proj4(lcc), always_xy=True)
    x, y = t.transform(np.asarray(xs, float), np.asarray(ys, float))
    return np.asarray(x), np.asarray(y)


def lcc_to_lonlat(xs: Any, ys: Any, lcc: str) -> Tuple[np.ndarray, np.ndarray]:
    from pyproj import CRS as PCRS, Transformer
    t = Transformer.from_crs(PCRS.from_proj4(lcc), "EPSG:4326", always_xy=True)
    lon, lat = t.transform(np.asarray(xs, float), np.asarray(ys, float))
    return np.asarray(lon), np.asarray(lat)


def zone_fields(zones: Any, fields: Any, min_overlap: float) -> pd.DataFrame:
    """Assign each field to the zone holding at least ``min_overlap`` of its area (largest overlap wins).
    ``zones``: GeoDataFrame with ``zone_id``; ``fields``: GeoDataFrame with ``field_id`` (both EPSG:5070).
    Returns ``field_id, zone_id, area_m2``.
    """
    import shapely
    zg = zones.reset_index(drop=True)
    tree = shapely.STRtree(zg.geometry.values)
    fl = fields.reset_index(drop=True)
    fi, zi = tree.query(fl.geometry.values, predicate="intersects")
    inter = shapely.area(shapely.intersection(fl.geometry.values[fi], zg.geometry.values[zi]))
    area = fl.geometry.area.values
    df = pd.DataFrame({"fi": fi, "zi": zi, "share": inter / area[fi]})
    df = df[df["share"] >= min_overlap].sort_values(["fi", "share"], ascending=[True, False]).drop_duplicates("fi")
    return pd.DataFrame({"field_id": fl["field_id"].values[df["fi"]], "zone_id": zg["zone_id"].values[df["zi"]],
                         "area_m2": area[df["fi"]]})


def representative_point(fields: Any, min_share: float) -> Tuple[Any, Any]:
    """Plan A12 rule. ``fields``: GeoDataFrame of one zone's fields (metric CRS) with ``field_id``.
    Keep fields with area >= ``min_share`` x the largest; take the one whose representative point is nearest
    the area-weighted centroid of all the zone's fields; return (field_id, its representative_point).
    The point lies inside that field. Ties go to the lower field ID.
    """
    if len(fields) == 0:
        raise ValueError("zone has no fields")
    f = fields.assign(_a=fields.geometry.area.values)
    cen = f.geometry.centroid
    w = f["_a"].to_numpy(float)
    cx, cy = float(np.average(cen.x, weights=w)), float(np.average(cen.y, weights=w))
    big = f[f["_a"] >= min_share * f["_a"].max()].copy()
    rp = big.geometry.representative_point()
    big["_d"] = np.hypot(rp.x.values - cx, rp.y.values - cy)
    big["_p"] = rp.values
    big = big.sort_values(["_d", "field_id"], kind="mergesort")
    top = big.iloc[0]
    return top["field_id"], top["_p"]


def heterogeneity(points_xy: np.ndarray, lcc_xy: np.ndarray, s: PilotSettings) -> Dict[str, Any]:
    """Flag a zone whose fields span more than ``max_cells_per_zone`` cells or ``max_extent_km``.
    ``points_xy`` (n, 2): field representative points in the metric CRS; ``lcc_xy`` (n, 2): the same points in
    Daymet LCC metres. Extent = the largest distance between two points (0 for one point).
    """
    ix, iy = cell_index(lcc_xy[:, 0], lcc_xy[:, 1], s.grid_offset_m)
    n_cells = len({(int(a), int(b)) for a, b in zip(ix, iy)})
    extent = float(pdist(np.asarray(points_xy, float)).max() / M_PER_KM) if len(points_xy) > 1 else 0.0
    flag = bool(n_cells > s.max_cells_per_zone or extent > s.max_extent_km)
    return {"n_cells": int(n_cells), "extent_km": extent, "flag": flag}


def plan_files(cell_ids: Sequence[str], cached: Dict[str, str], est_bytes: int) -> Dict[str, Any]:
    missing = [c for c in cell_ids if c not in cached]
    return {"unique_cells": len(cell_ids), "cached": len(cell_ids) - len(missing), "to_download": missing,
            "planned_bytes": int(len(missing) * est_bytes)}
