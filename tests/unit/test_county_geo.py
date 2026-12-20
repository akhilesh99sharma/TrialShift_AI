"""Tests for the county-boundary exports (task 16.1, M5b; Requirements 23.6, 23.13, 23.14, 17.1, 17.12, 4.6, 4.7)."""
from __future__ import annotations

import importlib.util
import io
import json
import shutil
import zipfile
from pathlib import Path

import pandas as pd
import pytest
import shapefile

from trialshift.config import load_config
from trialshift.export import county_geo as cg
from trialshift.export.manifest import load_schema, validate_manifest
from trialshift.ingest.raw_guard import RawWriteConflictError
from trialshift.run_record import RunRecord

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("build_showcase_data", REPO / "scripts" / "build_showcase_data.py")
bsd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bsd)

CFG = {"boundary": {"dataset": "cb_2021_us_county_20m", "vintage": "2021", "geoid_field": "GEOID",
                    "url": "https://www2.census.gov/geo/tiger/GENZ2021/shp/cb_2021_us_county_20m.zip",
                    "file_name": "cb_2021_us_county_20m.zip", "raw_subdir": "census"},
       "simplification": {"tolerance_degrees": 0.05, "coordinate_decimals": 2}}


# ---------------------------------------------------------------- simplification
def _wavy_ring(n=40, amp=0.001):
    """Closed square-ish ring with tiny wiggles on every side (all within the tolerance)."""
    pts = []
    for i in range(n):
        pts.append([i / n, amp * (i % 2)])
    pts += [[1.0, 0.0], [1.0, 1.0], [0.0, 1.0]]
    pts.append(list(pts[0]))
    return pts


def test_polyline_simplification_drops_points_within_tolerance_and_keeps_far_ones():
    assert cg.simplify_polyline([[0, 0], [1, 0.001], [2, 0], [4, 0]], 0.01) == [[0, 0], [4, 0]]
    peak = [[0, 0], [2, 0], [2.5, 1], [4, 0]]
    assert cg.simplify_polyline(peak, 0.01) == peak
    assert cg.simplify_polyline(peak, 0) == peak


def test_ring_simplification_reduces_vertices_stays_closed_and_rounds():
    ring = _wavy_ring()
    out = cg.simplify_ring(ring, 0.01, 2)
    assert out[0] == out[-1] and len(out) >= 4
    assert len(out) < len(ring)
    assert all(round(v, 2) == v for p in out for v in p)
    # the four corners survive
    for corner in ([0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]):
        assert corner in out


def test_simplified_vertex_count_shrinks_as_tolerance_grows():
    import math
    n = 360
    circle = [[math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n)] for i in range(n)]
    geom = {"type": "Polygon", "coordinates": [circle + [list(circle[0])]]}
    counts = [cg.count_vertices(cg.simplify_geometry(geom, t, 5)) for t in (0.0, 0.001, 0.05)]
    assert counts[0] == n + 1 and counts[0] > counts[1] > counts[2] >= 4


def test_tiny_part_is_dropped_but_a_county_never_loses_its_shape():
    big = [[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]
    tiny = [[5, 5], [5.001, 5], [5.001, 5.001], [5, 5.001], [5, 5]]
    out = cg.simplify_geometry({"type": "MultiPolygon", "coordinates": [[big], [tiny]]}, 0.01, 3)
    assert out["type"] == "Polygon"
    shapes = {"99001": {"name": "Tiny", "geometry": {"type": "Polygon", "coordinates": [tiny]}}}
    geoms, stats = cg.simplify_boundaries(shapes, 0.5, 3)
    assert geoms["99001"]["type"] == "Polygon" and stats["vertices_after"] >= 4


def test_exterior_counter_clockwise_and_holes_clockwise():
    cw_ext = [[0, 0], [0, 4], [4, 4], [4, 0], [0, 0]]
    ccw_hole = [[1, 1], [2, 1], [2, 2], [1, 2], [1, 1]]
    out = cg.simplify_geometry({"type": "Polygon", "coordinates": [cw_ext, ccw_hole]}, 0.0, 3)
    assert cg._signed_area(out["coordinates"][0]) > 0
    assert cg._signed_area(out["coordinates"][1]) < 0


# ---------------------------------------------------------------- download guard
class _Resp:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size=1):
        for i in range(0, len(self.data), chunk_size):
            yield self.data[i:i + chunk_size]

    def close(self):
        pass


class _Session:
    def __init__(self, data):
        self.data, self.calls = data, 0

    def get(self, url, stream=False, timeout=None):
        self.calls += 1
        return _Resp(self.data)


def test_boundary_download_goes_to_raw_once_and_is_never_overwritten(tmp_path):
    rec = RunRecord(output_dir=str(tmp_path / "outputs"))
    raw = tmp_path / "data" / "raw"
    first = cg.acquire_boundary_zip(CFG, raw, rec, session=_Session(b"zipbytes"))
    dest = cg.boundary_dest(CFG, raw)
    assert dest == raw / "census" / "cb_2021_us_county_20m.zip" and dest.read_bytes() == b"zipbytes"
    assert first["reused"] is False and first["sha256"]
    other = _Session(b"DIFFERENT")
    second = cg.acquire_boundary_zip(CFG, raw, rec, session=other)
    assert second["reused"] is True and other.calls == 0 and dest.read_bytes() == b"zipbytes"
    # the lower-level cache refuses to replace an existing raw file
    from trialshift.ingest import cache
    with pytest.raises(RawWriteConflictError):
        cache.download(CFG["boundary"]["url"], dest, session=other)
    assert dest.read_bytes() == b"zipbytes"


def test_raw_checksum_registration_keeps_existing_entries(tmp_path):
    raw = tmp_path / "raw"
    f = raw / "census" / "x.zip"
    f.parent.mkdir(parents=True)
    f.write_bytes(b"abc")
    cs = tmp_path / "raw_checksums.json"
    cs.write_text(json.dumps({"schema_version": 1, "files": {"nass/a": {"sha256": "z", "size_bytes": 1,
                                                                        "mtime_ns": 2}}}), encoding="utf-8")
    entry = cg.register_raw_checksum(f, raw, cs)
    data = json.loads(cs.read_text(encoding="utf-8"))
    assert set(data["files"]) == {"nass/a", "census/x.zip"} and entry["size_bytes"] == 3
    assert data["files"]["census/x.zip"]["sha256"] == __import__("hashlib").sha256(b"abc").hexdigest()


# ---------------------------------------------------------------- synthetic world for the join
SQUARES = {"01001": (0, 0), "01003": (2, 0), "01005": (4, 0), "01007": (6, 0), "99999": (8, 0)}  # 99999 not analysed


def _make_zip(path: Path, squares=SQUARES):
    bufs = {k: io.BytesIO() for k in ("shp", "shx", "dbf")}
    with shapefile.Writer(shp=bufs["shp"], shx=bufs["shx"], dbf=bufs["dbf"], shapeType=shapefile.POLYGON) as w:
        w.field("GEOID", "C", 5)
        w.field("NAME", "C", 30)
        for fips, (x, y) in squares.items():
            w.poly([[[x, y], [x, y + 1], [x + 1, y + 1], [x + 1, y], [x, y]]])
            w.record(fips, f"County {fips}")
    with zipfile.ZipFile(path, "w") as zf:
        for ext, key in (("shp", "shp"), ("shx", "shx"), ("dbf", "dbf")):
            zf.writestr(f"cb_test.{ext}", bufs[key].getvalue())
    return path


MF = {"run_id": "src", "generated_at": "2026-12-06T06:58:44Z", "source": "src", "data_version": "dv",
      "evidence_type": "PROJECTED", "units": "u", "scenario": None, "period": "2041-2060", "split": None,
      "sample_size": 4, "assumptions": "County centroids as points; per-model and ensemble-mean fields. a",
      "limitations": "Projections are scenarios. County polygons are not available; maps show county centroids as points.",
      "status": "computed"}


def _mf(path: Path, **kw):
    path.with_name(path.stem + ".manifest.json").write_text(json.dumps({**MF, **kw}), encoding="utf-8")


def _world(tmp_path: Path, root_name="outputs"):
    out = tmp_path / root_name
    gap, alloc = out / "climate_gap", out / "allocation"
    gap.mkdir(parents=True)
    alloc.mkdir()
    ids = ["01001", "01003", "01005", "01007"]
    for scn, ev, sname in (("observed", "OBSERVED", "baseline"), ("ssp245", "PROJECTED", "ssp245"),
                           ("ssp585", "PROJECTED", "ssp585")):
        feats = []
        for i, f in enumerate(ids):
            props = {"region_id": f, "region_name": f"C{f}", "state": "AL", "threshold": 0.5}
            if scn == "observed":
                props.update(coverage_distance=0.1 * i, above_threshold=0.0, gap_unweighted=0.0, gap_weighted=0.0,
                             production_weight_normalized=0.25)
            else:
                props.update({"cd_ens": 0.2 * i, "above_ens": 0.5, "gap_w_ens": None if i == 3 else 0.01,
                              "gap_u_ens": 0.02, "cd_GFDL-ESM4": 9.9})
            feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [0, 0]},
                          "properties": props})
        p = gap / f"gap_map_{scn}.geojson"
        p.write_text(json.dumps({"type": "FeatureCollection", "features": feats}), encoding="utf-8")
        _mf(p, evidence_type=ev, scenario=sname)
    cand = gap / "candidate_regions.csv"
    pd.DataFrame({"rank": [1, 2], "region_id": ["01001", "01003"], "n_scenario_models_above": [4, 2],
                  "n_scenario_models": [4, 4]}).to_csv(cand, index=False)
    _mf(cand)
    rows = [(p_, f, 0.1 * i, 0.2 * i, i + 1, 1.0) for p_ in ("ssp245", "ssp585") for i, f in enumerate(ids[:3])]
    scores = alloc / "candidate_scores.csv"
    pd.DataFrame(rows, columns=["pathway", "region_id", "standalone_gain_weighted", "standalone_gain_unweighted",
                                "rank_weighted", "cost_multiplier_hypothetical"]).to_csv(scores, index=False)
    _mf(scores, evidence_type="SIMULATED")
    sel = alloc / "selected_counties.csv"
    pd.DataFrame({"pathway": ["ssp245", "ssp245", "ssp585"], "cost_assumption": ["medium", "low", "medium"],
                  "budget": [20.0, 5.0, 20.0], "step": [1, 2, 1], "region_id": ["01001", "01003", "01005"]}
                 ).to_csv(sel, index=False)
    _mf(sel, evidence_type="SIMULATED")
    rec = RunRecord(output_dir=str(out))
    rec.write()
    return out, rec


@pytest.fixture()
def built(tmp_path):
    out, rec = _world(tmp_path)
    zp = _make_zip(tmp_path / "b.zip")
    summary = cg.build_county_exports(out, zp, CFG, rec)
    rec.complete()
    return out, rec, summary


def _fc(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def test_join_keeps_analysis_counties_only_and_nulls(built):
    out, _, summary = built
    assert summary["n_counties"] == 4 and len(summary["files"]) == 5
    fc = _fc(out / "climate_gap" / "county_gap_ssp245.geojson")
    props = {f["id"]: f["properties"] for f in fc["features"]}
    assert sorted(props) == ["01001", "01003", "01005", "01007"]  # 99999 has a shape but is not analysed
    assert props["01007"]["gap_weighted"] is None  # published null stays null, never 0
    assert props["01005"]["candidate_rank"] is None and props["01001"]["candidate_rank"] == 1
    assert props["01003"]["coverage_distance"] == pytest.approx(0.2) and "cd_GFDL-ESM4" not in props["01003"]
    assert all(f["geometry"]["type"] == "Polygon" for f in fc["features"])
    obs = _fc(out / "climate_gap" / "county_gap_observed.geojson")
    assert "candidate_rank" not in obs["features"][0]["properties"]
    assert obs["features"][0]["properties"]["production_weight_normalized"] == 0.25


def test_selection_steps_are_null_when_not_selected_and_missing_scores_are_null(built):
    out, _, _ = built
    fc = _fc(out / "allocation" / "county_selection_ssp245.geojson")
    props = {f["id"]: f["properties"] for f in fc["features"]}
    assert props["01001"]["step_medium_b20"] == 1 and props["01003"]["step_low_b5"] == 2
    assert props["01005"]["step_medium_b20"] is None
    assert props["01007"]["rank_weighted"] is None and props["01007"]["standalone_gain_weighted"] is None
    assert list(props["01001"]).index("step_low_b5") < list(props["01001"]).index("step_medium_b20")


def test_manifests_are_valid_and_carry_evidence_source_tolerance_and_vertex_counts(built):
    out, rec, summary = built
    schema = load_schema(REPO / "configs" / "schema" / "manifest_schema.json")
    expect = {"county_gap_observed": "OBSERVED", "county_gap_ssp245": "PROJECTED",
              "county_gap_ssp585": "PROJECTED", "county_selection_ssp245": "SIMULATED",
              "county_selection_ssp585": "SIMULATED"}
    for stem, ev in expect.items():
        d = out / ("allocation" if "selection" in stem else "climate_gap")
        m = json.loads((d / f"{stem}.manifest.json").read_text(encoding="utf-8"))
        assert validate_manifest(m, schema) == [] and m["evidence_type"] == ev and m["run_id"] == rec.run_id
        assert "cb_2021_us_county_20m" in m["source"] and m["sample_size"] == 4
        v = summary["vertex_counts"]
        assert "tolerance 0.05 degrees" in m["assumptions"]
        assert f"vertices {v['vertices_before']} before and {v['vertices_after']} after" in m["assumptions"]
        assert "centroids as points" not in m["assumptions"] + m["limitations"]
        assert "no G2F record-level field" in m["assumptions"]
    assert all(str(Path(p)) in rec.outputs for p in summary["written"])


def test_no_record_level_property_and_no_roi_text(built):
    out, _, _ = built
    for p in list((out / "climate_gap").glob("county_*.geojson")) + list((out / "allocation").glob("county_*.geojson")):
        names = {k.lower() for f in _fc(p)["features"] for k in f["properties"]}
        assert not names & set(cg.FORBIDDEN_PROPERTY_NAMES)
    with pytest.raises(cg.CountyGeoError):
        cg.check_no_record_level(["region_id", "Hybrid"], "x")


def test_missing_boundary_shape_for_an_analysis_county_fails_without_writing(tmp_path):
    out, rec = _world(tmp_path)
    zp = _make_zip(tmp_path / "b.zip", {k: v for k, v in SQUARES.items() if k != "01007"})
    with pytest.raises(cg.CountyGeoError, match="01007"):
        cg.build_county_exports(out, zp, CFG, rec)
    assert not list(out.rglob("county_*.geojson"))


def test_demo_inputs_become_illustrative_and_are_marked_demo(tmp_path):
    out, rec = _world(tmp_path / "fixtures" / "demo")
    cg.build_county_exports(out, _make_zip(tmp_path / "b.zip"), CFG, rec)
    files = sorted((out / "climate_gap").glob("*county_gap_*.geojson"))
    assert files and all(f.name.startswith("DEMO_") for f in files)
    for f in files:
        m = json.loads(f.with_name(f.stem + ".manifest.json").read_text(encoding="utf-8"))
        assert m["evidence_type"] == "ILLUSTRATIVE" and "demo" in m["limitations"].lower()


def test_reader_rejects_zip_without_shapefile_parts(tmp_path):
    zp = tmp_path / "bad.zip"
    with zipfile.ZipFile(zp, "w") as zf:
        zf.writestr("readme.txt", "x")
    with pytest.raises(cg.CountyGeoError):
        cg.read_boundaries(zp)


# ---------------------------------------------------------------- showcase data contract
SCHEMA_MF = {**MF, "source": "TrialShift AI county-boundary export, boundaries from cb_2021_us_county_20m",
             "sample_size": 2, "evidence_type": "PROJECTED", "scenario": "ssp245", "assumptions": "a",
             "limitations": "l"}


def _county_repo(tmp_path, features=None, manifest=None, name="county_gap_ssp245.geojson", approved=True):
    root = tmp_path / "repo"
    (root / "configs" / "schema").mkdir(parents=True)
    shutil.copyfile(REPO / "configs" / "schema" / "manifest_schema.json",
                    root / "configs" / "schema" / "manifest_schema.json")
    log = [{"gate_id": bsd.G2F_GATE_ID, "outcome": "approved"}]
    if approved:
        log.append({"gate_id": bsd.COUNTY_GATE_IDS[0], "outcome": "approved"})
    (root / "outputs").mkdir()
    (root / "outputs" / "decision_log.jsonl").write_text("\n".join(json.dumps(r) for r in log) + "\n", encoding="utf-8")
    sq = {"type": "Polygon", "coordinates": [[[0, 0], [0, 1], [1, 1], [1, 0], [0, 0]]]}
    feats = features if features is not None else [
        {"type": "Feature", "id": f, "geometry": sq, "properties": {"region_id": f, "gap_weighted": None}}
        for f in ("01001", "01003")]
    rel = f"outputs/climate_gap/{name}"
    p = root / rel
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps({"type": "FeatureCollection", "features": feats}), encoding="utf-8")
    m = {**SCHEMA_MF, **(manifest or {})}
    mrel = rel.rsplit(".", 1)[0] + ".manifest.json"
    (root / mrel).write_text(json.dumps(m), encoding="utf-8")
    (root / "outputs" / "exports_index.json").write_text(json.dumps({"entries": [
        {"path": rel, "files": [rel], "manifest": mrel, "evidence_type": m["evidence_type"],
         "status": m["status"] if "status" in m else "computed", "run_id": m["run_id"]}]}), encoding="utf-8")
    return root


def _manifest_ok():
    return {**SCHEMA_MF, "run_id": "r1", "generated_at": "2026-12-08T10:00:00Z", "data_version": "v",
            "units": "u", "period": "2041-2060", "split": None, "status": "computed"}


def _run(root):
    return bsd.main(["--root", str(root), "--out", str(root / "web" / "public" / "data")])


def test_showcase_copies_a_valid_county_export(tmp_path):
    root = _county_repo(tmp_path, manifest=_manifest_ok())
    assert _run(root) == 0
    data = root / "web" / "public" / "data" / "climate_gap"
    assert (data / "county_gap_ssp245.geojson").is_file() and (data / "county_gap_ssp245.manifest.json").is_file()


@pytest.mark.parametrize("case", ["record_level", "point_geometry", "wrong_size", "no_boundary_source",
                                  "wrong_evidence", "no_gate", "bad_fips"])
def test_showcase_rejects_county_export_violations(tmp_path, case):
    sq = {"type": "Polygon", "coordinates": [[[0, 0], [0, 1], [1, 1], [1, 0], [0, 0]]]}

    def feats(props_extra=None, geom=sq, fips=("01001", "01003")):
        return [{"type": "Feature", "geometry": geom, "properties": {"region_id": f, **(props_extra or {})}}
                for f in fips]

    mf, kw = _manifest_ok(), {}
    if case == "record_level":
        kw["features"] = feats({"hybrid": "x"})
    elif case == "point_geometry":
        kw["features"] = feats(geom={"type": "Point", "coordinates": [0, 0]})
    elif case == "wrong_size":
        mf["sample_size"] = 5
    elif case == "no_boundary_source":
        mf["source"] = "something else"
    elif case == "wrong_evidence":
        mf["evidence_type"] = "SIMULATED"
    elif case == "no_gate":
        kw["approved"] = False
    elif case == "bad_fips":
        kw["features"] = feats(fips=("1", "01003"))
    root = _county_repo(tmp_path, manifest=mf, **kw)
    assert _run(root) == 1
    assert not (root / "web").exists()


def test_showcase_excludes_demo_county_export_without_copying(tmp_path):
    root = _county_repo(tmp_path, manifest={**_manifest_ok(), "evidence_type": "ILLUSTRATIVE"},
                        name="DEMO_county_gap_ssp245.geojson")
    assert _run(root) == 0
    assert not list((root / "web" / "public" / "data").rglob("*county_gap*"))


# ---------------------------------------------------------------- shipped config and real exports
def test_shipped_config_loads_with_tolerance_from_config():
    cfg = load_config("county_boundaries")
    assert cfg["simplification"]["tolerance_degrees"] > 0
    assert cfg["boundary"]["url"].startswith("https://www2.census.gov/") and cfg["boundary"]["dataset"] in cfg["boundary"]["url"]


REAL = [REPO / "outputs" / "climate_gap" / f"county_gap_{s}.geojson" for s in cg.GAP_SCENARIOS] + \
       [REPO / "outputs" / "allocation" / f"county_selection_{p}.geojson" for p in ("ssp245", "ssp585")]


@pytest.mark.skipif(not all(p.is_file() for p in REAL), reason="county exports not built")
def test_real_exports_cover_997_counties_stay_small_and_are_indexed():
    total = sum(p.stat().st_size for p in REAL)
    assert total < bsd.COUNTY_SIZE_WARN_BYTES
    for p in REAL:
        assert len(_fc(p)["features"]) == 997
    cleared, _, violations = bsd.plan(REPO)
    assert violations == []
    got = {Path(e["path"]).name for e in cleared}
    assert {p.name for p in REAL} <= got
