"""Contract tests for scripts/build_showcase_data.py (task 14.1; Requirements 17.1, 17.13, 15.9, 18.11)."""
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("build_showcase_data", REPO / "scripts" / "build_showcase_data.py")
bsd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bsd)

MANIFEST = {
    "run_id": "r1", "generated_at": "2026-12-06T06:58:44Z", "source": "s", "data_version": "v",
    "evidence_type": "SIMULATED", "units": None, "scenario": None, "period": None, "split": None,
    "sample_size": None, "assumptions": "a", "limitations": "l", "status": "computed",
}


def _add(root, rel, text="a,b\n1,2\n", **mf):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    m = {**MANIFEST, **mf}
    mrel = rel.rsplit(".", 1)[0] + ".manifest.json"
    (root / mrel).write_text(json.dumps(m), encoding="utf-8")
    return {"path": rel, "files": [rel], "manifest": mrel, "evidence_type": m["evidence_type"],
            "status": m["status"], "run_id": m["run_id"]}


@pytest.fixture()
def repo(tmp_path):
    (tmp_path / "configs" / "schema").mkdir(parents=True)
    shutil.copyfile(REPO / "configs" / "schema" / "manifest_schema.json",
                    tmp_path / "configs" / "schema" / "manifest_schema.json")
    (tmp_path / "outputs").mkdir()
    (tmp_path / "outputs" / "decision_log.jsonl").write_text(
        json.dumps({"gate_id": bsd.G2F_GATE_ID, "outcome": "approved"}) + "\n", encoding="utf-8")
    return tmp_path


def _write_index(root, entries):
    (root / "outputs" / "exports_index.json").write_text(json.dumps({"entries": entries}), encoding="utf-8")


def _run(root):
    return bsd.main(["--root", str(root), "--out", str(root / "web" / "public" / "data")])


def test_clean_export_is_copied_with_manifest(repo):
    _write_index(repo, [_add(repo, "outputs/allocation/x.csv")])
    assert _run(repo) == 0
    data = repo / "web" / "public" / "data"
    assert (data / "allocation" / "x.csv").is_file() and (data / "allocation" / "x.manifest.json").is_file()
    assert json.loads((data / "showcase_index.json").read_text())["entries"][0]["files"] == ["allocation/x.csv"]


def test_schema_violation_fails_and_copies_nothing(repo):
    good = _add(repo, "outputs/a/good.csv")
    bad = _add(repo, "outputs/a/bad.csv", evidence_type="MAYBE")
    _write_index(repo, [good, bad])
    assert _run(repo) == 1
    assert not (repo / "web" / "public" / "data").exists()


def test_restricted_path_in_index_fails(repo):
    _write_index(repo, [_add(repo, "outputs/prediction/restricted/held_out_record_level.csv")])
    assert _run(repo) == 1
    assert not (repo / "web").exists()


def test_record_level_columns_fail(repo):
    _write_index(repo, [_add(repo, "outputs/p/t.csv", text="plot,hybrid,y_true\n1,h,2\n")])
    assert _run(repo) == 1


def test_missing_file_and_missing_gate_fail(repo):
    e = _add(repo, "outputs/a/x.csv")
    (repo / "outputs" / "a" / "x.csv").unlink()
    _write_index(repo, [e])
    assert _run(repo) == 1
    (repo / "outputs" / "decision_log.jsonl").unlink()
    _write_index(repo, [_add(repo, "outputs/a/y.csv")])
    assert _run(repo) == 1


@pytest.mark.parametrize("kw,rel", [({}, "outputs/a/DEMO_table.csv"),
                                    ({"evidence_type": "ILLUSTRATIVE"}, "outputs/a/t.csv"),
                                    ({"limitations": "This artifact is a demo."}, "outputs/a/u.csv")])
def test_demo_artifacts_are_excluded_not_copied(repo, kw, rel):
    _write_index(repo, [_add(repo, rel, **kw), _add(repo, "outputs/a/keep.csv")])
    assert _run(repo) == 0
    data = repo / "web" / "public" / "data" / "a"
    assert (data / "keep.csv").is_file()
    assert not (data / Path(rel).name).exists()


def test_location_year_tables_excluded_by_policy(repo):
    rel = "outputs/prediction/env_level_predictions.csv"
    _write_index(repo, [_add(repo, rel, text="environment,mae\nARH2_2018,2.4\n"), _add(repo, "outputs/a/keep.csv")])
    assert _run(repo) == 0
    idx = json.loads((repo / "web" / "public" / "data" / "showcase_index.json").read_text())
    assert [x["path"] for x in idx["excluded"]] == [rel]
    assert not (repo / "web" / "public" / "data" / "prediction").exists()


def test_real_index_is_clean_and_restricted_never_exported(tmp_path):
    cleared, excluded, violations = bsd.plan(REPO)
    assert violations == []
    assert not any("restricted" in f.lower() for e in cleared for f in e["files"] + [e["manifest"]])
    assert {x["path"] for x in excluded} >= set(bsd.EXCLUDED_BY_POLICY)


# --- revision path (task 4.10, W1.25; design C14) ---------------------------------------------------------

RUN = "rev-run-1"
CMP_TEXT = ("run_id,mode,pathway,cost_assumption,k,strategy\n"
            f"{RUN},count,ssp245,unit,1,greedy\n{RUN},count,ssp245,unit,1,random\n")


def _revision_entry(root, text=CMP_TEXT, publish_as="allocation/equal_cost_comparison.csv", **mf):
    mf = {"run_id": RUN, "scenario": "ssp245", **mf}
    e = _add(root, f"outputs/revision/{RUN}/{publish_as}", text=text, **mf)
    return {**e, "publish_as": publish_as}


def _write_revision_index(root, entries):
    p = root / "outputs" / "revision" / "revision_index.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"entries": entries}), encoding="utf-8")


def test_missing_revision_index_is_ok(repo):
    _write_index(repo, [_add(repo, "outputs/allocation/x.csv")])
    assert _run(repo) == 0
    assert bsd.plan(repo)[2] == []


def test_valid_revision_entry_is_published_and_indexed(repo):
    _write_index(repo, [_add(repo, "outputs/allocation/x.csv")])
    _write_revision_index(repo, [_revision_entry(repo)])
    assert _run(repo) == 0
    data = repo / "web" / "public" / "data"
    assert (data / "allocation" / "equal_cost_comparison.csv").is_file()
    assert (data / "allocation" / "equal_cost_comparison.manifest.json").is_file()
    listed = json.loads((data / "showcase_index.json").read_text())["entries"][-1]
    assert listed["files"] == ["allocation/equal_cost_comparison.csv"]
    assert listed["manifest"] == "allocation/equal_cost_comparison.manifest.json"
    # stale cleanup: a rebuild without the revision index removes the revision files
    (repo / "outputs" / "revision" / "revision_index.json").unlink()
    assert _run(repo) == 0
    assert not (data / "allocation" / "equal_cost_comparison.csv").exists()
    assert (data / "allocation" / "x.csv").is_file()


def test_publish_as_collision_with_original_fails(repo):
    _write_index(repo, [_add(repo, "outputs/allocation/equal_cost_comparison.csv")])
    _write_revision_index(repo, [_revision_entry(repo)])
    _, _, violations = bsd.plan(repo)
    assert any("collides" in v for v in violations)
    assert _run(repo) == 1
    assert not (repo / "web").exists()


def test_contract_violation_fails(repo):
    _write_index(repo, [_add(repo, "outputs/allocation/x.csv")])
    bad = CMP_TEXT.replace("count", "budget")
    _write_revision_index(repo, [_revision_entry(repo, text=bad)])
    _, _, violations = bsd.plan(repo)
    assert any("mode differs" in v for v in violations)
    assert _run(repo) == 1
    assert not (repo / "web").exists()