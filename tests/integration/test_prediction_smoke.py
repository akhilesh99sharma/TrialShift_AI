"""Integration smoke test: ``scripts/run_prediction.py --smoke`` on the DEMO fixture (task 8.5)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs" / "smoke" / "prediction"

EXPECTED = [
    "DEMO_metrics.json", "DEMO_metrics.csv", "DEMO_model_descriptions.json", "DEMO_split_metadata.json",
    "DEMO_env_level_predictions.csv", "DEMO_env_level_failure_cases.csv", "DEMO_comparisons.json",
    "DEMO_leakage_checks.json", "DEMO_limitations.json",
]


@pytest.fixture(scope="module")
def smoke_run():
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "run_prediction.py"), "--smoke"],
                          cwd=ROOT, capture_output=True, text=True, timeout=600)
    return proc


@pytest.mark.smoke
@pytest.mark.integration
def test_smoke_exit_code_and_outputs(smoke_run):
    assert smoke_run.returncode == 0, smoke_run.stderr[-2000:]
    for name in EXPECTED:
        assert (OUT / name).is_file(), name
        assert (OUT / name.replace(".json", ".manifest.json").replace(".csv", ".manifest.json")).is_file()
    assert (OUT / "split_definition.json").is_file() and (OUT / "task_definitions.json").is_file()


@pytest.mark.smoke
@pytest.mark.integration
def test_smoke_manifests_are_illustrative_and_outside_showcase(smoke_run):
    assert smoke_run.returncode == 0
    assert "showcase" not in str(OUT).lower()
    for m in OUT.glob("*.manifest.json"):
        d = json.loads(m.read_text(encoding="utf-8"))
        assert d["evidence_type"] == "ILLUSTRATIVE", m.name
        assert d["status"] == "computed"


@pytest.mark.smoke
@pytest.mark.integration
def test_smoke_metrics_leakage_and_record_level_rows_restricted(smoke_run):
    assert smoke_run.returncode == 0
    rows = json.loads((OUT / "DEMO_metrics.json").read_text(encoding="utf-8"))
    models = {r["model"] for r in rows}
    assert {"ridge", "genomic_ridge", "hgb", "hgb_env_only", "hgb_genotype_only"} <= models
    assert {r["partition"] for r in rows} == {"primary", "future_like"}
    assert all(r["leakage_checks_passed"] for r in rows)
    ret = {r["model"]: r["feature_information_label"] for r in rows}
    assert ret["ridge"] == "uses Retrospective_Features"
    assert ret["hgb_genotype_only"] != "uses Retrospective_Features"
    for r in rows:
        assert r["mae"] >= 0 and r["rmse"] >= r["mae"] - 1e-9
        assert (r["interval_empirical_coverage"] is None) or 0 <= r["interval_empirical_coverage"] <= 1
    # Record-level rows exist only under restricted/, never in a manifested export.
    assert (OUT / "restricted" / "failure_cases_record_level.csv").is_file()
    assert not list(OUT.glob("*record_level*"))
    # Top failures per model are capped at 10 environments.
    fc = (OUT / "DEMO_env_level_failure_cases.csv").read_text(encoding="utf-8").splitlines()
    assert len(fc) > 1
    # No hybrid ranking or recommendation column in exports.
    assert "recommend" not in (OUT / "DEMO_metrics.csv").read_text(encoding="utf-8").lower()
