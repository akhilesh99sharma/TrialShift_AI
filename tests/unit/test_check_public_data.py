"""Property 15: Public data never carries private fields (Requirement 3.7)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from hypothesis import given, settings, strategies as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import check_public_data as cpd  # noqa: E402

BAD_WORDS = ["partner", "host", "farm", "grower", "cooperator", "contact", "email",
             "phone", "owner", "parcel", "address", "field_boundary"]
SAFE = st.sampled_from(["fips", "county", "value", "year", "share", "name_label"])


def test_current_public_data_passes():
    assert cpd.check_public_data() == []


@settings(max_examples=40, deadline=None)
@given(word=st.sampled_from(BAD_WORDS), pre=st.sampled_from(["", "x_", "Trial"]),
       upper=st.booleans(), kind=st.sampled_from(["csv", "geojson", "json"]))
def test_denylisted_field_reported_with_file_and_name(tmp_path_factory, word, pre, upper, kind):
    tmp = tmp_path_factory.mktemp("pub")
    field = pre + (word.upper() if upper else word)
    if kind == "csv":
        (tmp / "a.csv").write_text(f"fips,{field}\n1,2\n", encoding="utf-8")
        fname = "a.csv"
    elif kind == "geojson":
        gj = {"type": "FeatureCollection", "features": [
            {"type": "Feature", "geometry": None, "properties": {"fips": "1", field: 2}}]}
        (tmp / "a.geojson").write_text(json.dumps(gj), encoding="utf-8")
        fname = "a.geojson"
    else:
        (tmp / "a.json").write_text(json.dumps({"rows": [{field: 1}]}), encoding="utf-8")
        fname = "a.json"
    out = cpd.check_public_data(tmp, tmp / "nofixture")
    assert any(fname in v and field in v for v in out)


@settings(max_examples=30, deadline=None)
@given(cols=st.lists(SAFE, min_size=1, max_size=4, unique=True))
def test_clean_files_pass(tmp_path_factory, cols):
    tmp = tmp_path_factory.mktemp("pub")
    (tmp / "a.csv").write_text(",".join(cols) + "\n", encoding="utf-8")
    (tmp / "b.json").write_text(json.dumps({c: 1 for c in cols}), encoding="utf-8")
    assert cpd.check_public_data(tmp, tmp / "nofixture") == []


def test_private_true_manifest_reported(tmp_path):
    (tmp_path / "m.manifest.json").write_text(json.dumps({"id": "x", "private": True}), encoding="utf-8")
    (tmp_path / "ok.manifest.json").write_text(json.dumps({"id": "y", "private": False}), encoding="utf-8")
    out = cpd.check_public_data(tmp_path, tmp_path / "nofixture")
    assert len(out) == 1 and "m.manifest.json" in out[0] and "private" in out[0]


@settings(max_examples=30, deadline=None)
@given(lat=st.floats(25, 49), lon=st.floats(-124, -67),
       dlat=st.floats(-9e-5, 9e-5), far=st.floats(0.01, 1.0))
def test_fixture_coordinate_reported_only_when_near(tmp_path_factory, lat, lon, dlat, far):
    tmp = tmp_path_factory.mktemp("pub")
    fix = tmp / "fix"
    fix.mkdir()
    (fix / "sites.json").write_text(json.dumps([{"lat": lat, "lon": lon}]), encoding="utf-8")
    pub = tmp / "pub"
    pub.mkdir()

    def gj(la, lo):
        return json.dumps({"type": "FeatureCollection", "features": [
            {"type": "Feature", "properties": {"fips": "1"},
             "geometry": {"type": "Point", "coordinates": [lo, la]}}]})

    (pub / "near.geojson").write_text(gj(lat + dlat, lon), encoding="utf-8")
    (pub / "far.geojson").write_text(gj(lat + far, lon), encoding="utf-8")
    out = cpd.check_public_data(pub, fix)
    assert any("near.geojson" in v and "Fictional_Fixture" in v for v in out)
    assert not any("far.geojson" in v for v in out)


def test_no_fixture_folder_skips_coordinate_check(tmp_path):
    (tmp_path / "a.geojson").write_text(json.dumps({"type": "Point", "coordinates": [-76.5, 42.4]}),
                                        encoding="utf-8")
    assert cpd.check_public_data(tmp_path, tmp_path / "missing") == []
