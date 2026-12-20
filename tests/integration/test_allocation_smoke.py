"""Integration smoke test of the allocation run on the DEMO fixture (task 10.6)."""
import csv
import json
import re
from pathlib import Path

import pytest

from trialshift.allocation.runner import run as run_allocation
from trialshift.cli import run_with_record
from trialshift.export.manifest import Manifest, validate_manifest

pytestmark = pytest.mark.smoke
ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def smoke_out(tmp_path_factory):
    base = tmp_path_factory.mktemp("outputs")
    out = base / "smoke" / "allocation"
    code = run_with_record(lambda rec: run_allocation(rec, root=ROOT, out_dir=out, smoke=True),
                           config={"seeds": {"global": 1}}, output_dir=base)
    assert code == 0
    rec = json.loads(next((base / "run_records").glob("*.json")).read_text(encoding="utf-8"))
    return out, rec


def test_manifests_are_illustrative_demo_and_valid(smoke_out):
    out, _ = smoke_out
    manifests = list(out.rglob("*.manifest.json"))
    assert len(manifests) >= 10
    for m in manifests:
        man = Manifest.from_json(m.read_text(encoding="utf-8"))
        assert validate_manifest(man) == []
        assert man.evidence_type == "ILLUSTRATIVE" and man.status == "computed"
        assert m.name.startswith("DEMO_")
        assert "hypothetical" in (man.assumptions or "") + (man.limitations or "") or "figure" in str(m)
    assert "showcase" not in {p.lower() for p in out.parts}


def test_figures_svg_and_300dpi_png(smoke_out):
    out, _ = smoke_out
    for stem in ("DEMO_coverage_vs_budget", "DEMO_selected_counties_map"):
        assert (out / "figures" / f"{stem}.svg").is_file()
        raw = (out / "figures" / f"{stem}.png").read_bytes()
        i = raw.index(b"pHYs")
        assert abs(int.from_bytes(raw[i + 4:i + 8], "big") - 11811) <= 1


def test_comparison_covers_every_budget_strategy_and_is_fair(smoke_out):
    out, rec = smoke_out
    with open(out / "DEMO_matched_budget_comparison.csv", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert {r["strategy"] for r in rows} == {"greedy", "stratified", "random", "coverage_only"}
    assert {float(r["budget"]) for r in rows} == {5.0, 10.0, 20.0, 40.0}
    assert {r["cost_label"] for r in rows} == {"hypothetical"}
    assert all(r["fairness_passed"] == "True" for r in rows)
    random_rows = [r for r in rows if r["strategy"] == "random"]
    assert all(int(float(r["n_seeds"])) >= 100 for r in random_rows)
    notes = rec["notes"]
    assert notes["allocation_fairness"]["all_passed"] is True
    assert notes["budget_checks"]["max_cost_to_budget_ratio"] <= 1.0
    assert notes["retrospective_panels"]["benefit"] == "identifiable"
    assert notes["decision_unit"] == "site_year"


def test_selected_counties_are_labeled_and_no_record_level_fields(smoke_out):
    out, _ = smoke_out
    with open(out / "DEMO_selected_counties.csv", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert rows and all(r["label"] == "climate_suitability" and r["operational_status"] == "not assessed" for r in rows)
    for f in ("DEMO_selected_counties.csv", "DEMO_candidate_scores.csv", "DEMO_matched_budget_comparison.csv"):
        header = (out / f).read_text(encoding="utf-8").splitlines()[0].split(",")
        assert not {"hybrid", "plot", "yield", "genotype", "env", "env_id"} & {h.lower() for h in header}
    checks = json.loads((out / "DEMO_checks.json").read_text(encoding="utf-8"))["checks"]
    assert all(c["result"] == "pass" for c in checks)


def test_grid_complete_and_no_monetary_wording(smoke_out):
    out, _ = smoke_out
    grid = json.loads((out / "DEMO_sensitivity_grid.json").read_text(encoding="utf-8"))
    for g in grid["grids"].values():
        assert g["n_combinations"] == g["expected_combinations"] == 12
        assert g["completeness"] == 1.0
    text = " ".join(p.read_text(encoding="utf-8") for p in out.glob("*.json")).lower()
    assert not re.search(r"\broi\b|dollar|savings|\$", text)
    retro = json.loads((out / "DEMO_retrospective_metrics.json").read_text(encoding="utf-8"))
    assert retro["evidence_combination"].endswith("SIMULATED")
    assert len(retro["per_budget"]) == 4 and retro["n_random_seeds"] >= 100
