"""RevisionRun.start refuses a missing or undated analysis plan (task 19.1)."""
import json
from pathlib import Path

import pytest

from trialshift.revision import PlanRefused, RevisionRun, plan_date

ROOT = Path(__file__).resolve().parents[2]


def _root(tmp_path):
    (tmp_path / "outputs").mkdir()
    return tmp_path


def test_missing_plan_refused(tmp_path):
    root = _root(tmp_path)
    with pytest.raises(PlanRefused, match="not found"):
        RevisionRun.start(root, "x", plan=root / "nope.md")
    assert not (root / "outputs" / "revision").exists()


@pytest.mark.parametrize("text", ["# Plan\n\nNo date here.\n", "# Plan\nDate: 2026-13-45\n", "# Plan\nDate: soon\n", ""])
def test_undated_plan_refused(tmp_path, text):
    root = _root(tmp_path)
    plan = root / "analysis_plan.md"
    plan.write_text(text, encoding="utf-8")
    with pytest.raises(PlanRefused):
        RevisionRun.start(root, "x", plan=plan)
    assert not (root / "outputs" / "revision").exists()


def test_date_beyond_header_is_not_a_header_date(tmp_path):
    plan = tmp_path / "p.md"
    plan.write_text("# Plan\n" + "line\n" * 30 + "Date: 2026-12-21\n", encoding="utf-8")
    with pytest.raises(PlanRefused):
        plan_date(plan)


def test_dated_plan_starts_and_is_recorded(tmp_path):
    root = _root(tmp_path)
    plan = root / "analysis_plan.md"
    plan.write_text("# Plan\n\nDate: 2026-12-21\n", encoding="utf-8")
    run = RevisionRun.start(root, "x", plan=plan)
    assert run.record.config["plan"]["date"] == "2026-12-21"
    assert str(plan) in run.record.inputs
    run.finish()
    rec = json.loads(run.record.record_path.read_text(encoding="utf-8"))
    assert rec["config"]["plan"]["sha256"] in rec["hashes"].values()


def test_plan_is_optional_for_the_plan_run_itself(tmp_path):
    run = RevisionRun.start(_root(tmp_path), "phase3-plan")
    assert "plan" not in run.record.config
    run.finish()


def test_recorded_phase3_plan_is_dated_2026_12_21():
    plans = sorted((ROOT / "outputs" / "revision").glob("*/analysis_plan.md"))
    if not plans:
        pytest.skip("no recorded analysis plan in this checkout")
    text = plans[-1].read_text(encoding="utf-8")
    assert plan_date(plans[-1]) == "2026-12-21"
    for target in ("792, 39, 29, 34, 53", "4, 7, 9, 5, 25", "39.60", "38.67", "35.37", "40.12",
                   "no_affordable_gain", "24,042", "11,538", "7.56%", "9.41%"):
        assert target in text
