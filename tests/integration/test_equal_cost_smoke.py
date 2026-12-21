"""Integration smoke test of the equal-cost revision runner on the DEMO fixture (task 4.5)."""
import csv
import json
from pathlib import Path

import pytest

from trialshift.allocation.revision_runner import run
from trialshift.export.manifest import Manifest, validate_manifest

pytestmark = pytest.mark.smoke


@pytest.fixture(scope="module")
def smoke_run(tmp_path_factory):
    root = tmp_path_factory.mktemp("root")
    res = run(root, True)
    return root, Path(res["out_dir"]), res


def test_written_under_smoke_revision_with_illustrative_manifests(smoke_run):
    root, out, _ = smoke_run
    assert out.parent == root / "outputs" / "smoke" / "revision"
    alloc = out / "allocation"
    for stem in ("equal_cost_comparison.csv", "equal_cost_selection.csv", "first_pick_beneficiaries.csv",
                 "equal_cost_checks.json"):
        assert (alloc / f"DEMO_{stem}").is_file()
        m = Manifest.from_json((alloc / f"DEMO_{stem.rsplit('.', 1)[0]}.manifest.json").read_text(encoding="utf-8"))
        assert validate_manifest(m) == []
        assert m.evidence_type == "ILLUSTRATIVE" and m.status == "computed"
        assert m.scenario == "ssp245,ssp585" and m.period == "2041-2060"
        assert "unit cost" in m.assumptions and "equal cost" in m.assumptions
    assert json.loads((out / "originals_guard.json").read_text(encoding="utf-8"))["verdict"] == "ok"


def test_comparison_rows_and_checks(smoke_run):
    _, out, res = smoke_run
    with open(out / "allocation" / "DEMO_equal_cost_comparison.csv", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert {r["strategy"] for r in rows} == {"greedy", "stratified", "random", "coverage_only"}
    assert {r["pathway"] for r in rows} == {"ssp245", "ssp585"}
    assert {r["run_id"] for r in rows} == {res["run_id"]}
    assert all(r["meets_k"] == "True" or r["shortfall_reason"] for r in rows)
    checks = json.loads((out / "allocation" / "DEMO_equal_cost_checks.json").read_text(encoding="utf-8"))
    assert all(c["result"] == "pass" for c in checks["invariants"])
    assert checks["overlap_with_displayed_low_cost_set"]["reported_only"] is True
    assert "shortfalls" in checks
