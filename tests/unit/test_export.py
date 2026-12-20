"""Unit tests for the export layer (task 1.5)."""
import json
import struct
from dataclasses import replace

import matplotlib.pyplot as plt
import pytest

from trialshift.export.evidence import EvidenceError, EvidenceLabel, combine, enforce_wording
from trialshift.export.figures import FigureError, FigureWriter
from trialshift.export.manifest import Manifest, utc_now_iso, validate_manifest
from trialshift.export.writer import ExportError, ExportWriter
from trialshift.run_record import RunRecord


def make_manifest(run_id, **kw):
    base = dict(
        run_id=run_id, generated_at=utc_now_iso(), source="unit", data_version=None,
        evidence_type="OBSERVED", units=None, scenario=None, period=None, split=None,
        sample_size=3, assumptions=None, limitations="none", status="computed",
    )
    base.update(kw)
    return Manifest(**base)


@pytest.fixture
def env(tmp_path):
    rec = RunRecord(output_dir=str(tmp_path / "outputs"))
    rec.write()
    return tmp_path / "outputs", rec.run_id


# --- evidence ---------------------------------------------------------
def test_combine_rightmost_wins():
    assert combine({"OBSERVED", "PREDICTED"}) is EvidenceLabel.PREDICTED
    assert combine([EvidenceLabel.SIMULATED, EvidenceLabel.OBSERVED]) is EvidenceLabel.SIMULATED
    assert combine(["PROJECTED"]) is EvidenceLabel.PROJECTED
    with pytest.raises(EvidenceError):
        combine([])
    with pytest.raises(EvidenceError):
        combine(["BOGUS"])


@pytest.mark.parametrize("text", ["a forecast of yield", "Prospective test", "the actual yield"])
def test_wording_rejects_for_predicted(text):
    with pytest.raises(EvidenceError):
        enforce_wording(text, EvidenceLabel.PREDICTED)


def test_wording_projected_yield_and_roi():
    with pytest.raises(EvidenceError):
        enforce_wording("observed yield in 2050", "PROJECTED", projected_yield=True)
    for t in ["ROI of 3x", "saves $5 per plot", "dollar savings"]:
        with pytest.raises(EvidenceError):
            enforce_wording(t, "SIMULATED")
    assert enforce_wording("Coverage improves by 4 points", "SIMULATED")


# --- manifest ---------------------------------------------------------
def test_manifest_round_trip_and_schema():
    m = make_manifest("r1")
    assert Manifest.from_json(m.to_json()) == m
    assert validate_manifest(m) == []


def test_manifest_invalid_fields_named():
    d = make_manifest("r1").to_dict()
    del d["units"]
    d["status"] = "done"
    d["evidence_type"] = "FORECAST"
    errs = " | ".join(validate_manifest(d))
    assert "units" in errs and "status" in errs and "evidence_type" in errs
    assert any(e.startswith("generated_at") for e in validate_manifest({**make_manifest("r").to_dict(), "generated_at": "yesterday"}))


# --- writer -----------------------------------------------------------
def test_write_csv_json_geojson(env):
    out, rid = env
    w = ExportWriter(out)
    m = make_manifest(rid)
    dp, mp = w.write([{"a": 1, "b": 2}], m, out / "x" / "t.csv")
    assert dp.read_text(encoding="utf-8").splitlines() == ["a,b", "1,2"]
    assert Manifest.from_json(mp.read_text(encoding="utf-8")) == m
    w.write({"k": 1}, m, out / "x" / "t.json")
    w.write({"type": "FeatureCollection", "features": []}, m, out / "x" / "t.geojson")
    assert not [p for p in (out / "x").iterdir() if p.name.endswith((".tmp", ".bak"))]


def test_refuses_bad_format_and_missing_run_record(env):
    out, rid = env
    w = ExportWriter(out)
    with pytest.raises(ExportError) as e:
        w.write({"a": 1}, make_manifest("nope"), out / "t.parquet")
    assert any("format" in x for x in e.value.errors) and any("Run_Record" in x for x in e.value.errors)
    assert not list(out.glob("t.*"))


def test_validation_failure_preserves_previous(env):
    out, rid = env
    w = ExportWriter(out)
    p = out / "t.json"
    w.write({"v": 1}, make_manifest(rid), p)
    with pytest.raises(ExportError):
        w.write({"v": 2}, make_manifest(rid, status="bogus"), p)
    assert json.loads(p.read_text(encoding="utf-8")) == {"v": 1}


def test_metric_requires_computed(env):
    out, rid = env
    w = ExportWriter(out)
    with pytest.raises(ExportError):
        w.write({"mae": 1.0}, make_manifest(rid, status="not evaluated"), out / "m.json")
    w.write(None, make_manifest(rid, status="not evaluated", sample_size=None), out / "m.json")
    assert json.loads((out / "m.json").read_text(encoding="utf-8")) == {}


def test_demo_forced_illustrative_and_not_in_showcase(env):
    out, rid = env
    w = ExportWriter(out)
    dp, mp = w.write([{"a": 1}], make_manifest(rid), out / "d.csv", is_demo=True)
    assert "DEMO" in dp.name
    m = Manifest.from_json(mp.read_text(encoding="utf-8"))
    assert m.evidence_type == "ILLUSTRATIVE" and "demo" in m.limitations
    with pytest.raises(ExportError):
        w.write([{"a": 1}], make_manifest(rid), out / "showcase" / "d.csv",
                source_path="tests/fixtures/demo/x.csv")
    assert not (out / "showcase").exists()


def test_restricted_excluded(env):
    out, rid = env
    with pytest.raises(ExportError):
        ExportWriter(out).write([{"a": 1}], make_manifest(rid), out / "r.csv", redistribution_restricted=True)
    assert not (out / "r.csv").exists()


def test_bad_data_rejected(env):
    out, rid = env
    w = ExportWriter(out)
    with pytest.raises(ExportError):
        w.write({"x": float("nan")}, make_manifest(rid), out / "n.json")
    with pytest.raises(ExportError):
        w.write({"type": "Nope"}, make_manifest(rid), out / "g.geojson")


# --- figures ----------------------------------------------------------
def _png_dpi(path):
    b = path.read_bytes()
    i = b.index(b"pHYs")
    x, _, unit = struct.unpack(">IIB", b[i + 4 : i + 13])
    assert unit == 1
    return x * 0.0254


def test_figure_writes_vector_and_300dpi_png(tmp_path):
    fig, ax = plt.subplots(figsize=(2, 2))
    ax.plot([0, 1])
    paths = FigureWriter().write(fig, tmp_path / "f" / "fig1")
    plt.close(fig)
    assert paths["svg"].read_text(encoding="utf-8").lstrip().startswith(("<?xml", "<svg"))
    assert _png_dpi(paths["png"]) >= 299.9
    assert sorted(p.name for p in (tmp_path / "f").iterdir()) == ["fig1.png", "fig1.svg"]


def test_figure_low_dpi_rejected(tmp_path):
    fig = plt.figure()
    with pytest.raises(FigureError):
        FigureWriter(dpi=150).write(fig, tmp_path / "f")
    plt.close(fig)
    with pytest.raises(FigureError):
        FigureWriter(vector_format="eps")
