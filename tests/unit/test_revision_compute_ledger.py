"""Compute ledger and the 4 times gate (task 19.2; Property 29, compute side)."""
import json
from datetime import date
from pathlib import Path

import pytest
from hypothesis import given, settings, strategies as st

from trialshift.decision_gate import DecisionGate, GateHalted
from trialshift.revision.compute_ledger import (
    Baseline, BaselineUnavailable, ComputeLedger, ComputePlan, load_baseline, original_prediction_run_id)

ROOT = Path(__file__).resolve().parents[2]
BASE = Baseline(run_id="orig", wall_seconds=100.0, fit_seconds=80.0, n_fits=8, method="test")  # 10 s per fit


def _ledger(tmp_path):
    gate = DecisionGate(tmp_path / "docs" / "decision_log.md", tmp_path / "outputs" / "decision_log.jsonl")
    return ComputeLedger(BASE, gate, on=date(2026, 12, 21)), gate


def test_ratio_is_projected_over_baseline_wall(tmp_path):
    led, _ = _ledger(tmp_path)
    assert led.project(ComputePlan("a", fits=14)) == pytest.approx(1.4)
    assert led.project(ComputePlan("b", fits=10, size_factor=2.0, overhead_seconds=20)) == pytest.approx(2.2)
    assert led.project(ComputePlan("c", fits=10, seconds_per_fit=5.0)) == pytest.approx(0.5)
    assert led.entries["a"].projected_seconds == pytest.approx(140.0)


def test_exactly_four_times_does_not_halt(tmp_path):
    led, gate = _ledger(tmp_path)
    assert led.project(ComputePlan("edge", fits=40)) == pytest.approx(4.0)
    assert gate.records() == []


def test_above_four_halts_through_the_gate_and_writes_it(tmp_path):
    led, gate = _ledger(tmp_path)
    with pytest.raises(GateHalted) as ei:
        led.project(ComputePlan("big", fits=41))
    assert ei.value.gate_id == "revision-phase3-compute-big"
    rec = gate.latest("revision-phase3-compute-big")
    assert rec.outcome == "pending" and rec.date == "2026-12-21"
    assert any("declin" in o.lower() for o in rec.options)
    assert "4.10" in rec.context and "orig" in rec.context
    assert led.entries["big"].halted is True
    assert "revision-phase3-compute-big" in (tmp_path / "docs" / "decision_log.md").read_text(encoding="utf-8")


def test_pending_gate_keeps_halting_and_explicit_approval_resumes(tmp_path):
    led, gate = _ledger(tmp_path)
    plan = ComputePlan("big", fits=50)
    with pytest.raises(GateHalted):
        led.project(plan)
    with pytest.raises(GateHalted):  # silence is not approval
        led.project(plan)
    gate.record_outcome("revision-phase3-compute-big", "approved", date(2026, 12, 22))
    assert led.project(plan) == pytest.approx(5.0)
    assert led.entries["big"].halted is False


def test_declined_gate_still_halts(tmp_path):
    led, gate = _ledger(tmp_path)
    plan = ComputePlan("big", fits=50)
    with pytest.raises(GateHalted):
        led.project(plan)
    gate.record_outcome("revision-phase3-compute-big", "declined", date(2026, 12, 22))
    with pytest.raises(GateHalted):
        led.project(plan)


def test_measured_compute_sits_beside_projection(tmp_path):
    led, _ = _ledger(tmp_path)
    led.project(ComputePlan("a", fits=10))
    with led.measure("a", fits=10):
        pass
    e = led.entries["a"]
    assert e.fits_measured == 10 and e.wall_seconds_measured >= 0 and e.ratio_measured >= 0
    led.record("never_projected", 50.0, 3)
    assert led.entries["never_projected"].ratio_measured == pytest.approx(0.5)
    d = led.to_dict()
    json.dumps(d)
    assert d["limit_ratio"] == 4.0 and d["baseline"]["seconds_per_fit"] == pytest.approx(10.0)
    assert {x["name"] for x in d["entries"]} == {"a", "never_projected"}


def test_negative_plan_values_rejected(tmp_path):
    led, _ = _ledger(tmp_path)
    with pytest.raises(ValueError):
        led.project(ComputePlan("x", fits=-1))


@settings(max_examples=60, deadline=None)
@given(fits=st.integers(0, 500), factor=st.floats(0.0, 5.0, allow_nan=False), overhead=st.floats(0.0, 500.0))
def test_property_halts_iff_ratio_above_four(tmp_path_factory, fits, factor, overhead):
    tmp = tmp_path_factory.mktemp("g")
    led, _ = _ledger(tmp)
    plan = ComputePlan("p", fits=fits, size_factor=factor, overhead_seconds=overhead)
    expected = (fits * 10.0 * factor + overhead) / 100.0
    if expected > 4.0:
        with pytest.raises(GateHalted):
            led.project(plan)
    else:
        assert led.project(plan) == pytest.approx(expected)


# ------------------------------------------------------------------------------ baseline reading
def _fake_run(tmp_path, with_elapsed=False):
    rid = "r1"
    (tmp_path / "outputs" / "run_records").mkdir(parents=True)
    (tmp_path / "outputs" / "logs").mkdir()
    notes = {"model_seconds": {"primary:a": 10.0, "primary:b": 5.5, "future_like:a": 4.5}}
    if with_elapsed:
        notes["elapsed_seconds"] = 77.0
    (tmp_path / "outputs" / "run_records" / f"{rid}.json").write_text(json.dumps({"notes": notes}), encoding="utf-8")
    (tmp_path / "outputs" / "logs" / f"{rid}.log").write_text(
        "2026-12-05 10:00:00,500 INFO started\nwrapped continuation line\n2026-12-05 10:02:30,750 INFO done\n",
        encoding="utf-8")
    return rid


def test_baseline_from_log_timestamps_and_model_seconds(tmp_path):
    b = load_baseline(tmp_path, _fake_run(tmp_path))
    assert b.wall_seconds == pytest.approx(150.25) and b.fit_seconds == pytest.approx(20.0)
    assert b.n_fits == 3 and b.seconds_per_fit == pytest.approx(20.0 / 3)


def test_baseline_prefers_recorded_elapsed_seconds(tmp_path):
    b = load_baseline(tmp_path, _fake_run(tmp_path, with_elapsed=True))
    assert b.wall_seconds == 77.0 and "elapsed_seconds" in b.method


def test_baseline_unavailable_raises(tmp_path):
    with pytest.raises(BaselineUnavailable):
        load_baseline(tmp_path, "missing")
    with pytest.raises(BaselineUnavailable):
        original_prediction_run_id(tmp_path)


def test_baseline_of_the_original_prediction_run():
    if not (ROOT / "outputs" / "prediction" / "metrics.manifest.json").is_file():
        pytest.skip("original outputs not present")
    b = load_baseline(ROOT)
    assert b.run_id == "c571455a-f914-417c-9e20-2c5f2f140df3"
    assert b.n_fits == 14
    assert b.fit_seconds == pytest.approx(212.0, abs=0.01)
    assert b.wall_seconds == pytest.approx(251.135, abs=0.01)
