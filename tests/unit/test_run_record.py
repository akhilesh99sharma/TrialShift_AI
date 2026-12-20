import json
import random

import pytest

from trialshift.cli import run_with_record
from trialshift.run_record import RunRecord, run_record_exists, seed_everything, sha256_file


def test_seed_everything_reproducible():
    seed_everything(7)
    a = (random.random(), __import__("numpy").random.rand())
    seeds = seed_everything(7)
    b = (random.random(), __import__("numpy").random.rand())
    assert a == b
    assert seeds["global"] == 7


def test_record_hashes_and_persist(tmp_path):
    f_in = tmp_path / "in.txt"
    f_in.write_text("a", encoding="utf-8")
    f_out = tmp_path / "out.txt"
    f_out.write_text("b", encoding="utf-8")
    rec = RunRecord(config={"k": 1}, seeds={"global": 1}, output_dir=str(tmp_path / "outputs"))
    rec.add_input(f_in)
    rec.add_output(f_out)
    rec.add_input(f_in)  # no duplicate
    rec.get_logger().info("hi")
    rec.complete()
    rec.close_logger()
    data = json.loads(rec.record_path.read_text(encoding="utf-8"))
    assert data["status"] == "completed"
    assert len(data["hashes"]) == 2
    assert data["hashes"][str(f_in)] == sha256_file(f_in)
    assert rec.run_id in data["log_path"]
    assert data["python_version"] and data["packages"]
    assert run_record_exists(rec.run_id, tmp_path / "outputs")


def test_hash_changes_with_content(tmp_path):
    f = tmp_path / "x"
    f.write_text("1", encoding="utf-8")
    h1 = sha256_file(f)
    f.write_text("2", encoding="utf-8")
    assert sha256_file(f) != h1


def test_cli_failure_writes_failed_record(tmp_path):
    def boom(rec):
        raise ValueError("kaboom")

    out = tmp_path / "outputs"
    code = run_with_record(boom, config={"a": 1}, seed=3, output_dir=out)
    assert code != 0
    recs = list((out / "run_records").glob("*.json"))
    assert len(recs) == 1
    data = json.loads(recs[0].read_text(encoding="utf-8"))
    assert data["status"] == "failed"
    log = (out / "logs" / f"{data['run_id']}.log").read_text(encoding="utf-8")
    assert "Traceback" in log and "kaboom" in log


def test_cli_success(tmp_path):
    out = tmp_path / "outputs"
    code = run_with_record(lambda r: None, config={}, seed=1, output_dir=out)
    assert code == 0
    data = json.loads(next((out / "run_records").glob("*.json")).read_text(encoding="utf-8"))
    assert data["status"] == "completed"
    assert data["seeds"]["global"] == 1
