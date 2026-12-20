import json
from datetime import date

import pytest

from trialshift.decision_gate import DecisionGate, GateHalted, download_allowed

OPTS = ["approve", "decline"]


@pytest.fixture
def gate(tmp_path):
    return DecisionGate(tmp_path / "decision_log.md", tmp_path / "out" / "decision_log.jsonl")


def test_halt_creates_section_and_jsonl(gate):
    with pytest.raises(GateHalted):
        gate.halt("g1", OPTS, "big download", on=date(2025, 1, 2))
    md = gate.md_path.read_text(encoding="utf-8")
    assert "## Decision Gates" in md and "| 2025-01-02 | g1 | pending |" in md
    rec = json.loads(gate.jsonl_path.read_text(encoding="utf-8").splitlines()[0])
    assert rec["outcome"] == "pending" and rec["date"] == "2025-01-02"


def test_existing_content_preserved_and_rows_appended(gate):
    gate.md_path.write_text("# Log\n\nkeep me\n", encoding="utf-8")
    for gid in ("a", "b"):
        with pytest.raises(GateHalted):
            gate.halt(gid, OPTS, "x")
    md = gate.md_path.read_text(encoding="utf-8")
    assert md.startswith("# Log\n\nkeep me\n")
    assert md.count("## Decision Gates") == 1
    assert md.index("| a |") < md.index("| b |")


def test_row_inserted_into_existing_table_before_later_content(gate):
    with pytest.raises(GateHalted):
        gate.halt("a", OPTS, "x")
    gate.md_path.write_text(gate.md_path.read_text(encoding="utf-8") + "\n## Other\ntext\n", encoding="utf-8")
    with pytest.raises(GateHalted):
        gate.halt("b", OPTS, "y")
    md = gate.md_path.read_text(encoding="utf-8")
    assert md.index("| b |") < md.index("## Other") and "text" in md


def test_option_and_question_validation(gate):
    with pytest.raises(ValueError):
        gate.halt("g", ["approve"], "c")
    with pytest.raises(ValueError):
        gate.halt("g", ["approve", "modify"], "c")
    with pytest.raises(ValueError):
        gate.halt("g", OPTS, "c", questions=["1", "2", "3", "4"])
    assert not gate.jsonl_path.exists()


def test_resume_requires_explicit_outcome(gate):
    with pytest.raises(GateHalted):
        gate.resume("g1")
    with pytest.raises(GateHalted):
        gate.halt("g1", OPTS, "c")
    with pytest.raises(GateHalted):
        gate.resume("g1")
    with pytest.raises(GateHalted):  # repeated halt does not duplicate
        gate.halt("g1", OPTS, "c")
    assert len(gate.jsonl_path.read_text(encoding="utf-8").splitlines()) == 1
    for outcome in ("approved", "declined", "modified"):
        rec = json.loads(gate.jsonl_path.read_text(encoding="utf-8").splitlines()[0])
        rec["outcome"] = outcome
        gate.jsonl_path.write_text(json.dumps(rec) + "\n", encoding="utf-8")
        assert gate.resume("g1").outcome == outcome


def test_unrecognised_outcome_does_not_resume(gate):
    with pytest.raises(GateHalted):
        gate.halt("g1", OPTS, "c")
    rec = json.loads(gate.jsonl_path.read_text(encoding="utf-8"))
    rec["outcome"] = "maybe"
    gate.jsonl_path.write_text(json.dumps(rec) + "\n", encoding="utf-8")
    with pytest.raises(GateHalted):
        gate.resume("g1")


@pytest.mark.parametrize(
    "size,thr,ok,expected",
    [(1.0, 5.0, False, True), (5.0, 5.0, False, True), (6.0, 5.0, False, False),
     (6.0, 5.0, True, True), (None, 5.0, False, False), (None, 5.0, True, True)],
)
def test_download_allowed(size, thr, ok, expected):
    assert download_allowed(size, thr, ok) is expected
