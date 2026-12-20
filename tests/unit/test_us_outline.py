"""Tests for the full-US county outline and state-border exports (task 20.1, M5d; Requirements 25.7, 25.13, 23.12, 23.14)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

from trialshift.config import load_config
from trialshift.export import county_geo as cg
from trialshift.export.manifest import load_schema, validate_manifest
from trialshift.run_record import RunRecord

REPO = Path(__file__).resolve().parents[2]
ZIP = REPO / "data" / "raw" / "census" / "cb_2021_us_county_20m.zip"
GAP = REPO / "outputs" / "climate_gap" / "gap_map_observed.geojson"
N_ANALYSIS = 997

pytestmark = pytest.mark.skipif(not (ZIP.is_file() and GAP.is_file()), reason="boundary zip or gap export not present")

_spec = importlib.util.spec_from_file_location("build_showcase_data", REPO / "scripts" / "build_showcase_data.py")
bsd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bsd)


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


@pytest.fixture(scope="module")
def cfg():
    return load_config("county_boundaries")


@pytest.fixture(scope="module")
def built(tmp_path_factory, cfg):
    work = tmp_path_factory.mktemp("outline")
    out = work / "outputs"
    out.mkdir()
    zip_copy = work / "cb.zip"
    shutil.copyfile(ZIP, zip_copy)
    before = _sha(zip_copy)
    analysis = set(cg.read_geojson_properties(GAP))
    rec = RunRecord(output_dir=str(out))
    rec.write()
    summary = cg.build_us_outline_exports(out, zip_copy, cfg, rec, analysis_ids=analysis)
    rec.complete()
    d = out / cfg["outline"]["export_subdir"]
    return {"out": out, "dir": d, "summary": summary, "analysis": analysis, "zip": zip_copy, "sha_before": before,
            "counties": json.loads((d / "us_counties.json").read_text(encoding="utf-8")),
            "states": json.loads((d / "us_states.json").read_text(encoding="utf-8"))}


def test_feature_count_equals_source_and_fips_unique(built):
    n_source = len(cg.read_all_counties(ZIP))
    feats = built["counties"]["features"]
    assert len(feats) == n_source
    ids = [f["properties"]["fips"] for f in feats]
    assert len(set(ids)) == len(ids) and all(len(i) == 5 and i.isdigit() for i in ids)
    assert all(f["properties"]["region_id"] == f["properties"]["fips"] == f["id"] for f in feats)


def test_analysis_counties_flagged_and_no_data_fields(built):
    feats = built["counties"]["features"]
    flagged = {f["properties"]["fips"] for f in feats if f["properties"]["in_analysis"]}
    assert len(built["analysis"]) == N_ANALYSIS
    assert flagged == built["analysis"]
    assert all(set(f["properties"]) == set(cg.OUTLINE_COUNTY_PROPS) for f in feats)
    assert all(isinstance(f["properties"]["in_analysis"], bool) for f in feats)
    # no record-level G2F field name anywhere
    names = {k.lower() for f in feats + built["states"]["features"] for k in f["properties"]}
    assert not names & set(cg.FORBIDDEN_PROPERTY_NAMES)


def test_size_and_vertex_limits(built, cfg):
    total = sum((built["dir"] / n).stat().st_size for n in ("us_counties.json", "us_states.json"))
    assert total <= cfg["outline"]["max_combined_bytes"]
    assert built["summary"]["vertex_counts"]["vertices_after"] < built["summary"]["vertex_counts"]["vertices_before"]
    assert built["summary"]["vertex_counts"]["vertices_after"] <= 60_000
    for f in built["counties"]["features"]:
        assert f["geometry"]["type"] in ("Polygon", "MultiPolygon")


def test_state_borders_one_feature_per_state_with_lines(built):
    states = built["states"]["features"]
    county_states = {f["properties"]["state_fips"] for f in built["counties"]["features"]}
    assert {s["properties"]["state_fips"] for s in states} == county_states
    assert all(s["geometry"]["type"] == "MultiLineString" and s["geometry"]["coordinates"] for s in states)
    assert all(set(s["properties"]) == set(cg.OUTLINE_STATE_PROPS) for s in states)


def test_manifests_valid_and_cite_source_and_checksum(built):
    schema = load_schema()
    for name, n in (("us_counties", len(built["counties"]["features"])), ("us_states", len(built["states"]["features"]))):
        m = json.loads((built["dir"] / f"{name}.manifest.json").read_text(encoding="utf-8"))
        assert validate_manifest(m, schema) == []
        assert m["evidence_type"] == "OBSERVED" and m["status"] == "computed" and m["sample_size"] == n
        assert "cb_2021_us_county_20m" in m["source"]
        assert built["summary"]["boundary_sha256"] in m["assumptions"] and "Licence" in m["assumptions"]
        assert m["run_id"]


def test_source_file_not_overwritten_and_second_run_is_stable(built, cfg):
    assert _sha(built["zip"]) == built["sha_before"] == _sha(ZIP)
    out = built["out"]
    first = _sha(built["dir"] / "us_counties.json")
    rec = RunRecord(output_dir=str(out))
    rec.write()
    cg.build_us_outline_exports(out, built["zip"], cfg, rec, analysis_ids=built["analysis"])
    assert _sha(built["dir"] / "us_counties.json") == first
    assert _sha(built["zip"]) == built["sha_before"]


def test_showcase_validator_accepts_outputs_and_rejects_data_fields(built, tmp_path):
    root = tmp_path / "root"
    dst = root / "outputs" / "exports"
    dst.mkdir(parents=True)
    for n in ("us_counties", "us_states"):
        for suffix in (".json", ".manifest.json"):
            shutil.copyfile(built["dir"] / f"{n}{suffix}", dst / f"{n}{suffix}")
    m = json.loads((dst / "us_counties.manifest.json").read_text(encoding="utf-8"))
    assert bsd._outline_violations(root, "k", "outputs/exports/us_counties.json", m) == []
    data = json.loads((dst / "us_counties.json").read_text(encoding="utf-8"))
    data["features"][0]["properties"]["gap_weighted"] = 0.5
    (dst / "us_counties.json").write_text(json.dumps(data), encoding="utf-8")
    problems = bsd._outline_violations(root, "k", "outputs/exports/us_counties.json", m)
    assert any("gap_weighted" in p for p in problems)
    meta = bsd._outline_meta(root, ["outputs/exports/us_counties.json"])
    assert meta["files"]["outputs/exports/us_counties.json"]["feature_count"] == len(data["features"])


def _sq(x0, y0, fips, state, abbr):
    ring = [[x0, y0], [x0 + 1, y0], [x0 + 1, y0 + 1], [x0, y0 + 1], [x0, y0]]
    return {"fips": fips, "name": fips, "state_fips": state, "state_abbr": abbr, "state_name": abbr,
            "geometry": {"type": "Polygon", "coordinates": [ring]}}


def test_state_border_derivation_on_synthetic_counties():
    # A and B share a state line (x = 1); B and C are the same state (internal edge dropped).
    counties = [_sq(0, 0, "01001", "01", "AA"), _sq(1, 0, "02001", "02", "BB"), _sq(2, 0, "02002", "02", "BB")]
    chains = cg.border_chains(counties)
    assert set(chains) == {("01",), ("01", "02"), ("02",)}
    assert chains[("01", "02")] == [[(1.0, 0.0), (1.0, 1.0)]] or chains[("01", "02")] == [[(1.0, 1.0), (1.0, 0.0)]]
    feats = {f["properties"]["state_fips"]: f for f in cg.build_state_features(counties, 0.0, 3)}
    shared = [1.0, 0.0], [1.0, 1.0]
    for s in ("01", "02"):
        lines = feats[s]["geometry"]["coordinates"]
        assert any(sorted(line) == sorted(map(list, shared)) for line in lines)
    # the internal edge x = 2 between B and C is not a border of state 02
    assert not any(sorted(line) == [[2.0, 0.0], [2.0, 1.0]] for line in feats["02"]["geometry"]["coordinates"])
