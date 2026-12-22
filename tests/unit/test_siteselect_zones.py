"""Tasks 21.1 to 21.3: siteselect horizon entry point, zones (Property 31) and labels."""
import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings, strategies as st
from shapely.geometry import box

from trialshift.siteselect import horizon as sh
from trialshift.siteselect.labels import NO_PLACE, compass, label_zone
from trialshift.siteselect.zones import ZoneSettings, assert_zone_identity, build_zones

CRS = "EPSG:5070"
S = ZoneSettings(min_corn_years=4, adjacency_gap_m=100, min_zone_area_ha=2, climate_tolerance_sd=0.5,
                 aws_bins_cm=[0, 15, 22, 1000],
                 drainage_groups={"well": ["Well drained"], "poor": ["Poorly drained"]},
                 excluded_soil_names=["water", "urban land"])


def test_horizon_reexport_is_the_phase3_function():
    from trialshift.allocation import horizon as ah
    assert sh.reproduce_horizon_table is ah.reproduce_horizon_table
    assert len(sh.WINDOWS) * 2 == 8


def _fields(spec):
    """spec rows: (field_id, fips, x0, y0, size_m, corn_years, aws, drainage, soil_name)."""
    rows = [dict(field_id=f, fips=c, corn_years=k, aws_cm=a, drainage=d, soil_name=n,
                 geometry=box(x, y, x + s, y + s)) for f, c, x, y, s, k, a, d, n in spec]
    return gpd.GeoDataFrame(rows, geometry="geometry", crs=CRS)


CLIM = pd.DataFrame({"gdd": [1500.0, 1505.0, 1900.0], "pr": [400.0, 401.0, 300.0]},
                    index=["36001", "36003", "36005"])
REF = pd.DataFrame({"gdd": np.linspace(1200, 2200, 50), "pr": np.linspace(250, 500, 50)})


def test_adjoining_fields_join_and_screens_apply():
    f = _fields([
        ("a", "36001", 0, 0, 200, 6, 18, "Well drained", "Ontario loam"),
        ("b", "36001", 250, 0, 200, 5, 18, "Well drained", "Ontario loam"),      # 50 m gap: adjoining
        ("c", "36001", 5000, 0, 200, 6, 18, "Well drained", "Ontario loam"),     # separate component
        ("d", "36001", 0, 5000, 200, 6, None, None, "Water"),                    # screened: water
        ("e", "36001", 9000, 0, 100, 6, 18, "Well drained", "Ontario loam"),     # 1 ha < 2 ha: too small
        ("f", "36001", 0, 9000, 200, 2, 18, "Well drained", "Ontario loam"),     # corn 2 of 8: not eligible
    ])
    r = build_zones(f, CLIM, {"36001": 1.0, "36003": 1.0, "36005": 1.0}, S, climate_reference=REF)
    assert r.field_zone["a"] == r.field_zone["b"]
    assert r.field_zone["c"] != r.field_zone["a"]
    assert "d" not in r.field_zone and "e" not in r.field_zone and "f" not in r.field_zone
    assert r.report["fields_excluded_water_urban_nonsoil"] == 1
    assert r.report["fields_in_small_components"] == 1
    assert set(r.zones["climate_tie_size"]) == {2}  # same county climate: a tie, not two climates


def test_zone_crosses_county_line_when_climates_match_and_not_otherwise():
    f = _fields([
        ("a", "36001", 0, 0, 200, 6, 18, "Well drained", "x"),
        ("b", "36003", 250, 0, 200, 6, 18, "Well drained", "x"),     # similar climate county
        ("c", "36005", 500, 0, 200, 6, 18, "Well drained", "x"),     # different climate county
    ])
    r = build_zones(f, CLIM, {"36001": 1.0, "36003": 2.0, "36005": 1.0}, S, climate_reference=REF)
    assert r.field_zone["a"] == r.field_zone["b"]
    assert r.field_zone["c"] != r.field_zone["a"]


def test_adjacent_fields_same_climate_signal_soil_still_visible():
    f = _fields([("a", "36001", 0, 0, 200, 6, 10, "Well drained", "x"),
                 ("b", "36001", 250, 0, 200, 6, 25, "Poorly drained", "y")])
    r = build_zones(f, CLIM, {"36001": 1.0}, S, climate_reference=REF)
    z = r.zones.set_index("zone_id")
    za, zb = z.loc[r.field_zone["a"]], z.loc[r.field_zone["b"]]
    assert za.climate_class == zb.climate_class and za.soil_class != zb.soil_class


@settings(max_examples=40, deadline=None)
@given(st.lists(st.tuples(st.integers(0, 2), st.integers(0, 30), st.integers(0, 30), st.integers(3, 8),
                          st.sampled_from([10.0, 18.0, 30.0, None]),
                          st.sampled_from(["Well drained", "Poorly drained", None])),
                min_size=1, max_size=40),
       st.lists(st.floats(0.1, 100.0), min_size=3, max_size=3))
def test_property_31_zones_keep_their_own_identity(spec, wts):
    fips = ["36001", "36003", "36005"]
    rows = [(f"f{i}", fips[c], gx * 300, gy * 300, 250, k, a, d, "loam")
            for i, (c, gx, gy, k, a, d) in enumerate(spec)]
    f = _fields(rows)
    weight = dict(zip(fips, wts))
    r = build_zones(f, CLIM, weight, S, climate_reference=REF)
    assert_zone_identity(r, fips, weight)
    assert not r.zones["zone_id"].astype(str).str.fullmatch(r"\d{5}").any()
    for c in fips:
        parts = r.zone_county[r.zone_county.fips == c]
        assert parts["w"].sum() <= weight[c] + 1e-9


def test_property_31_detects_copied_weight():
    f = _fields([("a", "36001", 0, 0, 200, 6, 18, "Well drained", "x"),
                 ("b", "36001", 5000, 0, 200, 6, 18, "Well drained", "x")])
    r = build_zones(f, CLIM, {"36001": 1.0}, S, climate_reference=REF)
    r.zone_county["w"] = 1.0  # whole county weight on each zone
    with pytest.raises(AssertionError):
        assert_zone_identity(r, ["36001"], {"36001": 1.0})


def _places():
    g = gpd.GeoDataFrame({"NAME": ["Alpha", "Beta"]},
                         geometry=[box(0, 0, 1000, 1000), box(50_000, 50_000, 51_000, 51_000)], crs=CRS)
    return g


def test_label_nearest_place_direction_and_boundary_distance():
    out = label_zone(box(3000, 400, 3200, 600), _places(), reference="boundary", max_km=15)
    assert out["place"] == "Alpha" and out["direction"] == "E"
    assert out["distance_km"] == 2.0  # boundary at x=1000, zone point near x=3100
    assert "km E of Alpha" in out["label"] and "boundary" in out["reference_text"]
    assert not any(k in out for k in ("lat", "lon", "x", "y", "geometry"))


def test_label_point_reference_and_no_useful_place():
    out = label_zone(box(3000, 400, 3200, 600), _places(), reference="point", max_km=15)
    assert out["distance_km"] == 2.5  # to the representative point near (500, 500)
    far = label_zone(box(200_000, 0, 200_100, 100), _places(), reference="boundary", max_km=15)
    assert far["place"] is None and far["label"] == NO_PLACE


def test_compass_points():
    assert [compass(0, 1), compass(1, 0), compass(0, -1), compass(-1, 0), compass(1, 1)] == ["N", "E", "S", "W", "NE"]
