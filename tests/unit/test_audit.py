from pathlib import Path

import pytest

from trialshift.audit import (
    AuditModule,
    DataReadinessGate,
    READINESS_GATE_ID,
    candidates_from_config,
)
from trialshift.decision_gate import DecisionGate, GateHalted

SOURCES = {
    "small": {
        "status": "verified", "full_archive_override": False,
        "verification_url": "https://example.org/small", "verification_date": "2024-01-01",
        "download_size_gb": 1.0, "on_disk_size_gb": 2.0, "cpu_hours": 1, "peak_ram_gb": 4,
        "objectives": ["WHERE", "WHAT"], "variables": ["yield"], "missing": [],
    },
    "big": {
        "status": "verified", "full_archive_override": False,
        "download_size_gb": 50.0, "on_disk_size_gb": 500.0, "objectives": ["WHAT_NEXT"],
    },
    "mystery": {"status": "unverified", "full_archive_override": False, "objectives": ["WHAT"]},
}


def make_root(tmp_path: Path) -> Path:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.py").write_text("x", encoding="utf-8")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "notes.md").write_text("n", encoding="utf-8")
    (tmp_path / "data" / "raw").mkdir(parents=True)
    (tmp_path / "data" / "raw" / "d.csv").write_text("a", encoding="utf-8")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "HEAD").write_text("x", encoding="utf-8")
    return tmp_path


def test_report_has_six_sections_and_classification(tmp_path):
    root = make_root(tmp_path)
    mod = AuditModule(root, sources=SOURCES, free_disk_gb=100)
    report = mod.run()
    out = mod.write(report)
    text = out.read_text(encoding="utf-8")
    assert out == root / "docs" / "m0_audit.md"
    assert [l for l in text.splitlines() if l.startswith("## ")].__len__() == 6
    status = dict(report.files)
    assert status["src/a.py"] == "reused"
    assert status["docs/notes.md"] == "not modified"
    assert ".git/HEAD" not in status
    assert "data/raw/d.csv" in report.datasets
    for s in ("CPU cores:", "RAM (GB):", "Free disk (GB): 100", "GPU:"):
        assert s in text


def test_python_not_found(tmp_path):
    mod = AuditModule(make_root(tmp_path), sources=SOURCES, python_executable="", free_disk_gb=1)
    assert "Python environment: not found" in mod.run().to_markdown()


def test_exceeds_storage_and_unknown_sizes(tmp_path):
    report = AuditModule(make_root(tmp_path), sources=SOURCES, free_disk_gb=100).run()
    text = report.to_markdown()
    by = {c.name: c for c in report.candidates}
    assert by["big"].exceeds_storage and not by["small"].exceeds_storage
    assert "exceeds available storage" in text
    assert by["mystery"].size_unknown
    assert "| mystery | unverified | unknown | unknown | unknown | unknown |" in text


def test_gate_halts_for_over_threshold_and_unknown(tmp_path):
    gate = DecisionGate(tmp_path / "log.md", tmp_path / "log.jsonl")
    cands = candidates_from_config(SOURCES, 100)
    with pytest.raises(GateHalted) as ei:
        DataReadinessGate(5.0, gate).evaluate(cands)
    assert set(ei.value.decision.gated_sources) == {"big", "mystery"}
    assert gate.latest(READINESS_GATE_ID).outcome == "pending"
    assert "data_readiness_download" in (tmp_path / "log.md").read_text(encoding="utf-8")


def test_no_halt_when_all_within_threshold(tmp_path):
    gate = DecisionGate(tmp_path / "log.md", tmp_path / "log.jsonl")
    cands = candidates_from_config({"small": SOURCES["small"]}, 100)
    d = DataReadinessGate(5.0, gate).evaluate(cands)
    assert d.gated_sources == []
    assert not (tmp_path / "log.jsonl").exists()


def test_ratings_each_objective_exactly_one(tmp_path):
    gate = DecisionGate(tmp_path / "log.md", tmp_path / "log.jsonl")
    cands = candidates_from_config(SOURCES, 100)
    ratings = DataReadinessGate(5.0, gate).rate(cands)
    assert set(ratings) == {"WHERE", "WHAT", "WHAT_NEXT"}
    assert ratings["WHERE"].rating == "sufficient"
    assert ratings["WHAT"].rating == "partially_sufficient"
    assert ratings["WHAT"].supporting_sources == ["small"]
    assert ratings["WHAT"].variables == ["yield"]
    assert any("mystery" in m for m in ratings["WHAT"].missing)
    assert ratings["WHAT_NEXT"].rating == "insufficient"


def test_approval_and_decline(tmp_path):
    gate = DecisionGate(tmp_path / "log.md", tmp_path / "log.jsonl")
    cands = candidates_from_config(SOURCES, 100)
    with pytest.raises(GateHalted):
        DataReadinessGate(5.0, gate).evaluate(cands)
    import json
    rec = json.loads((tmp_path / "log.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    rec["outcome"] = "declined"
    (tmp_path / "log.jsonl").write_text(json.dumps(rec) + "\n", encoding="utf-8")
    d = DataReadinessGate(5.0, gate).evaluate(cands)  # declined: no halt, still gated
    assert "big" in d.gated_sources
    rec["outcome"] = "approved"
    (tmp_path / "log.jsonl").write_text(json.dumps(rec) + "\n", encoding="utf-8")
    d = DataReadinessGate(5.0, gate).evaluate(cands)
    assert d.gated_sources == []
