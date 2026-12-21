"""Unit tests for scripts/build_revision_index.py (task 4.9) on a synthetic tmp tree."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "build_revision_index.py"
spec = importlib.util.spec_from_file_location("build_revision_index", SCRIPT)
bri = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bri)


def make_run(root: Path, run_id: str, generated_at: str, status="completed", verdict="ok",
             skip_file=None) -> None:
    d = root / "outputs" / "revision" / run_id
    (d / "run_records").mkdir(parents=True)
    (d / "run_records" / f"{run_id}.json").write_text(json.dumps({"run_id": run_id, "status": status}))
    (d / "originals_guard.json").write_text(json.dumps({"verdict": verdict}))
    for slug in bri.PUBLISHED:
        if slug == skip_file:
            continue
        p = d / slug
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("a,b\n1,2\n")
        p.with_name(p.stem + ".manifest.json").write_text(json.dumps(
            {"run_id": run_id, "generated_at": generated_at, "evidence_type": "SIMULATED",
             "status": "computed"}))


def test_completed_run_indexed_with_slugs(tmp_path):
    make_run(tmp_path, "r1", "2026-01-01T00:00:00Z")
    idx = bri.build_index(tmp_path)
    assert [e["publish_as"] for e in idx["entries"]] == list(bri.PUBLISHED)
    e = idx["entries"][0]
    assert set(e) == {"path", "files", "manifest", "publish_as", "evidence_type", "status",
                      "run_id", "generated_at"}
    assert e["path"] == "outputs/revision/r1/allocation/equal_cost_comparison.csv"
    assert e["manifest"].endswith("equal_cost_comparison.manifest.json")
    assert e["run_id"] == "r1" and e["evidence_type"] == "SIMULATED"


def test_failed_run_skipped(tmp_path):
    make_run(tmp_path, "bad", "2026-02-01T00:00:00Z", status="failed")
    make_run(tmp_path, "run", "2026-01-01T00:00:00Z", status="running")
    idx = bri.build_index(tmp_path)
    assert idx["entries"] == [] and idx["selection"]["chosen_run_id"] is None
    assert set(idx["selection"]["skipped"]) == {"bad", "run"}


def test_guard_not_ok_skipped(tmp_path):
    make_run(tmp_path, "g", "2026-02-01T00:00:00Z", verdict="failed")
    make_run(tmp_path, "ok", "2026-01-01T00:00:00Z")
    idx = bri.build_index(tmp_path)
    assert idx["selection"]["chosen_run_id"] == "ok"
    assert "g" in idx["selection"]["skipped"]


def test_missing_file_is_left_out_not_the_whole_run(tmp_path):
    make_run(tmp_path, "m", "2026-01-01T00:00:00Z", skip_file=bri.PUBLISHED[1])
    idx = bri.build_index(tmp_path)
    assert [e["publish_as"] for e in idx["entries"]] == [s for s in bri.PUBLISHED if s != bri.PUBLISHED[1]]
    assert "m" not in idx["selection"]["skipped"]


def test_each_file_comes_from_its_own_latest_run(tmp_path):
    make_run(tmp_path, "old", "2026-01-01T00:00:00Z")
    make_run(tmp_path, "new", "2026-02-01T00:00:00Z", skip_file=bri.PUBLISHED[0])
    idx = bri.build_index(tmp_path)
    by = {e["publish_as"]: e["run_id"] for e in idx["entries"]}
    assert by[bri.PUBLISHED[0]] == "old" and by[bri.PUBLISHED[1]] == "new"
    assert idx["selection"]["chosen_by_file"] == by

def test_latest_run_chosen_and_recorded(tmp_path):
    make_run(tmp_path, "a", "2026-01-01T00:00:00Z")
    make_run(tmp_path, "c", "2026-03-01T00:00:00Z")
    make_run(tmp_path, "b", "2026-02-01T00:00:00Z")
    idx = bri.build_index(tmp_path)
    assert {e["run_id"] for e in idx["entries"]} == {"c"}
    sel = idx["selection"]
    assert sel["chosen_run_id"] == "c"
    assert [c["run_id"] for c in sel["candidates"]] == ["a", "b", "c"]


def test_tie_broken_by_run_id(tmp_path):
    make_run(tmp_path, "x1", "2026-01-01T00:00:00Z")
    make_run(tmp_path, "x2", "2026-01-01T00:00:00Z")
    assert bri.build_index(tmp_path)["selection"]["chosen_run_id"] == "x2"


def test_stable_schema_and_bytes(tmp_path):
    make_run(tmp_path, "r1", "2026-01-01T00:00:00Z")
    out = bri.write_index(tmp_path)
    first = out.read_bytes()
    assert not first.startswith(b"\xef\xbb\xbf")
    assert bri.write_index(tmp_path).read_bytes() == first
    d = json.loads(first)
    assert set(d) == {"entries", "selection"}
    assert set(d["selection"]) == {"rule", "chosen_run_id", "chosen_by_file", "candidates", "skipped"}


def test_no_revision_dir(tmp_path):
    idx = bri.build_index(tmp_path)
    assert idx["entries"] == [] and idx["selection"]["chosen_run_id"] is None
