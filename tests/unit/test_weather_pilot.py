"""Phase 5 weather pilot (plan A12): representative point lies inside a field; heterogeneity flag; cell index."""
from __future__ import annotations
import geopandas as gpd
import numpy as np
from shapely.geometry import Polygon, box

from trialshift.siteselect import weather_pilot as wp

LCC = "+proj=lcc +lat_1=25 +lat_2=60 +lat_0=42.5 +lon_0=-100 +ellps=WGS84 +units=m +no_defs"
S = wp.PilotSettings(max_cells_per_zone=4, max_extent_km=5.0, rep_field_min_share=0.5,
                     grid_offset_m=(250.0, 500.0), lcc=LCC)
X0, Y0 = 1_500_000.0, 2_300_000.0   # a point in EPSG:5070 over New York


def _fields():
    # a big U-shaped field (its centroid lies in the gap, outside the field), a similar-size box, a tiny box
    u = Polygon([(0, 0), (900, 0), (900, 900), (600, 900), (600, 300), (300, 300), (300, 900), (0, 900)])
    b = box(1000, 0, 1900, 300)
    t = box(0, 1000, 50, 1050)
    from shapely import affinity
    g = [affinity.translate(x, X0, Y0) for x in (u, b, t)]
    return gpd.GeoDataFrame({"field_id": ["F1", "F2", "F3"]}, geometry=g, crs=wp.CRS)


def test_representative_point_is_inside_a_field():
    f = _fields()
    fid, pt = wp.representative_point(f, S.rep_field_min_share)
    assert fid in {"F1", "F2"}                                   # F3 is below half of the largest field
    assert f.loc[f["field_id"] == fid, "geometry"].iloc[0].covers(pt)
    # the U-shaped field's centroid is outside it, so a plain centroid would fail this property
    u = f.geometry.iloc[0]
    assert not u.covers(u.centroid) and u.covers(u.representative_point())


def test_heterogeneity_flag_cells_and_extent():
    def lcc(p):
        x, y = wp.to_lcc(p[:, 0], p[:, 1], LCC)
        return np.c_[x, y]
    compact = np.array([[X0 + 100.0 * i, Y0 + 100.0 * i] for i in range(4)])
    h = wp.heterogeneity(compact, lcc(compact), S)
    assert h["flag"] is False and h["n_cells"] <= S.max_cells_per_zone and h["extent_km"] < S.max_extent_km
    wide = np.array([[X0, Y0], [X0 + 6000.0, Y0]])                # 6 km apart: extent above 5 km
    h = wp.heterogeneity(wide, lcc(wide), S)
    assert h["flag"] is True and h["extent_km"] > S.max_extent_km
    many = np.array([[X0 + 1500.0 * i, Y0] for i in range(5)])    # 5 distinct cells but only 6 km extent -> both
    hm = wp.heterogeneity(many, lcc(many), S)
    assert hm["n_cells"] > S.max_cells_per_zone and hm["flag"] is True
    one = np.array([[X0, Y0]])
    h1 = wp.heterogeneity(one, lcc(one), S)
    assert h1 == {"n_cells": 1, "extent_km": 0.0, "flag": False}


def test_cell_index_matches_grid_offset():
    ix, iy = wp.cell_index([250.0, 1249.9, 1250.0], [500.0, 1499.9, 1500.0], S.grid_offset_m)
    assert list(ix) == [0, 0, 1] and list(iy) == [0, 0, 1]
    cx, cy = wp.cell_centre_xy(0, 0, S.grid_offset_m)
    assert (float(cx), float(cy)) == (750.0, 1000.0)
