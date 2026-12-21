"""Phase 3 run harness on the DEMO fixture (task 19.3)."""
import json

import pandas as pd
import pytest

from trialshift.decision_gate import DecisionGate, GateHalted
from trialshift.export.writer import ExportError
from trialshift.prediction import leakage_checks as lc
from trialshift.prediction.splits import make_grouped_split
from trialshift.revision import PlanRefused
from trialshift.revision.compute_ledger import Baseline, ComputePlan
from trialshift.revision.phase3_common import (
    Label2024Error, MissingEvidenceLabel, Phase3Run, RecordLevelExportError, assert_no_2024, parse_labels)

BASE = Baseline(run_id="orig", wall_seconds=100.0, fit_seconds=80.0, n_fits=8, method="test")


@pytest.fixture()
def root(tmp_path):
    (tmp_path / "outputs" / "allocation").mkdir(parents=True)
    (tmp_path / "outputs" / "allocation" / "a.csv").write_text("x\n1\n", encoding="utf-8")
    (tmp_path / "analysis_plan.md").write_text("# Plan\n\nDate: 2026-12-21\n", encoding="utf-8")
    return tmp_path


def _start(root, **kw):
    return Phase3Run.start(root, "demo-task", root / "analysis_plan.md", demo=True, baseline=BASE, **kw)


def test_start_refuses_missing_or_undated_plan(root):
    with pytest.raises(PlanRefused):
        Phase3Run.start(root, "t", root / "nope.md", demo=True, baseline=BASE)
    (root / "undated.md").write_text("# Plan\n", encoding="utf-8")
    with pytest.raises(PlanRefused):
        Phase3Run.start(root, "t", root / "undated.md", demo=True, baseline=BASE)


def test_2024_row_raises():
    ok = pd.DataFrame({"year": [2021, 2023]})
    assert_no_2024(ok, "year")
    with pytest.raises(Label2024Error, match="2024"):
        assert_no_2024(pd.DataFrame({"year": [2023, 2024]}), "year")
    with pytest.raises(Label2024Error):
        assert_no_2024(pd.DataFrame({"year": ["2025", "2020"]}), "year")


def test_record_level_column_raises(root):
    p3 = _start(root)
    bad = pd.DataFrame({"environment": ["E1"], "hybrid": ["H1"], "mae": [1.0]})
    with pytest.raises(RecordLevelExportError, match="hybrid"):
        p3.write(bad, "bad.csv", ["PREDICTED"])
    with pytest.raises(RecordLevelExportError, match="Plot"):
        p3.write({"summary": {"Plot": 1}}, "bad.json", ["PREDICTED"])
    assert not list(p3.out_dir.glob("*bad*"))
    p3.fail(RuntimeError("test"))


@pytest.mark.parametrize("labels", [None, [], ["NOT_A_LABEL"]])
def test_missing_or_invalid_evidence_label_raises(root, labels):
    p3 = _start(root)
    with pytest.raises(MissingEvidenceLabel):
        p3.write(pd.DataFrame({"environment": ["E1"], "mae": [1.0]}), "t.csv", labels)
    assert not list(p3.out_dir.glob("t*"))
    p3.fail(RuntimeError("test"))


def test_parse_labels_combines_by_precedence():
    assert parse_labels(["OBSERVED", "PROJECTED"]).value == "PROJECTED"


def test_demo_run_end_to_end(root):
    before = (root / "outputs" / "allocation" / "a.csv").read_bytes()
    with _start(root) as p3:
        frame, geno, env_cols, info, cfg = p3.load_prediction_inputs()
        assert len(frame) > 0 and env_cols
        assert frame[cfg["split"]["columns"]["year"]].max() <= 2023
        assert p3.project(ComputePlan("demo", fits=2)) == pytest.approx(0.2)
        with p3.measure("demo", fits=2):
            agg = (frame.groupby(cfg["split"]["columns"]["location_year"])[cfg["target"]]
                   .agg(n_records="size", mean_yield="mean").reset_index())
        csv_path = p3.write(agg, "env_means.csv", ["PREDICTED"], units="Mg/ha", period="demo",
                            assumptions="Environment means of the DEMO fixture.",
                            limitations="DEMO fixture, no research result.")
        json_path = p3.write({"n_envs": int(len(agg)), "note": "aggregate"}, "summary.json", ["OBSERVED"])
        ledger = p3.finish()
    assert csv_path.name == "DEMO_env_means.csv" and json_path.name == "DEMO_summary.json"
    man = json.loads(csv_path.with_name("DEMO_env_means.manifest.json").read_text(encoding="utf-8"))
    assert man["evidence_type"] == "ILLUSTRATIVE" and man["run_id"] == p3.run_id
    assert man["sample_size"] == len(agg)
    assert "env_means" in csv_path.read_text(encoding="utf-8") or "n_records" in csv_path.read_text(encoding="utf-8")
    ledger_file = p3.out_dir / "DEMO_compute_ledger.json"
    assert ledger_file.is_file() and ledger_file.with_name("DEMO_compute_ledger.manifest.json").is_file()
    e = {x["name"]: x for x in ledger["entries"]}["demo"]
    assert e["fits_projected"] == 2 and e["fits_measured"] == 2 and e["wall_seconds_measured"] >= 0
    g = json.loads((p3.out_dir / "originals_guard.json").read_text(encoding="utf-8"))
    assert g["verdict"] == "ok"
    rec = json.loads(p3.run.record.record_path.read_text(encoding="utf-8"))
    assert rec["status"] == "completed" and "elapsed_seconds" in rec["notes"]
    assert (root / "outputs" / "allocation" / "a.csv").read_bytes() == before
    # nothing outside the run folder was written
    assert not list((root / "outputs").glob("*.csv"))


def test_new_split_is_checked_by_the_leakage_checks(root):
    with _start(root) as p3:
        frame, geno, env_cols, info, cfg = p3.load_prediction_inputs()
        sd = make_grouped_split(frame, "location_year", cfg)
        p3.check_split(sd, frame, "primary", label="demo_split")
        assert all(r["passed"] for r in p3.run.record.notes["phase3_split_checks"]["demo_split"])
        sd.primary.test_groups.append(sd.primary.train_groups[0])  # leak one group
        with pytest.raises(lc.LeakageCheckFailed):
            p3.check_split(sd, frame, "primary", label="leaky")


def test_gate_halt_marks_the_run(root):
    gate = DecisionGate(root / "docs" / "decision_log.md", root / "outputs" / "decision_log.jsonl")
    p3 = _start(root, gate=gate)
    with pytest.raises(GateHalted):
        with p3:
            p3.project(ComputePlan("huge", fits=100))
    rec = json.loads(p3.run.record.record_path.read_text(encoding="utf-8"))
    assert rec["status"] == "failed" and rec["notes"]["halted_by_gate"] == "revision-phase3-compute-huge"
    assert gate.latest("revision-phase3-compute-huge").outcome == "pending"
