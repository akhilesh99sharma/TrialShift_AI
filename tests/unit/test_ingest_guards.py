"""Unit tests for raw guard, cache and hidden-label filter (task 4.1). No network."""
import hashlib

import pytest

from trialshift.ingest import cache
from trialshift.ingest.hidden_labels import filter_from_config, filter_hidden_labels, is_hidden_label
from trialshift.ingest.raw_guard import (
    FullArchiveNotAllowedError,
    RawWriteConflictError,
    require_full_archive_override,
    write_raw,
)
from trialshift.run_record import RunRecord


class FakeResp:
    def __init__(self, data):
        self.data = data
        self.closed = False

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size=1):
        for i in range(0, len(self.data), chunk_size):
            yield self.data[i:i + chunk_size]

    def close(self):
        self.closed = True


class FakeSession:
    def __init__(self, data):
        self.data = data
        self.calls = 0

    def get(self, url, stream=False, timeout=None):
        self.calls += 1
        return FakeResp(self.data)


def test_write_raw_creates_then_refuses(tmp_path):
    p = tmp_path / "raw" / "a.csv"
    write_raw(p, "x")
    assert p.read_bytes() == b"x"
    with pytest.raises(RawWriteConflictError) as ei:
        write_raw(p, "y")
    assert str(p) in str(ei.value)
    assert p.read_bytes() == b"x"


def test_full_archive_guard():
    ds = {"sources": {"g2f": {"full_archive_override": False}, "ok": {"full_archive_override": True}}}
    require_full_archive_override("g2f", ds, full_archive=False)
    require_full_archive_override("ok", ds, full_archive=True)
    with pytest.raises(FullArchiveNotAllowedError):
        require_full_archive_override("g2f", ds, full_archive=True)
    with pytest.raises(FullArchiveNotAllowedError):
        require_full_archive_override("missing", ds, full_archive=True)


def test_download_chunked_and_cache_reuse(tmp_path):
    data = b"abcdefghij" * 100
    sha = hashlib.sha256(data).hexdigest()
    dest = tmp_path / "f.bin"
    s = FakeSession(data)
    r = cache.download("http://x/f", dest, expected_sha256=sha, session=s, chunk_size=7)
    assert r["sha256"] == sha and not r["reused"] and dest.read_bytes() == data
    assert not (tmp_path / "f.bin.part").exists()
    r2 = cache.download("http://x/f", dest, expected_sha256=sha, session=s)
    assert r2["reused"] and s.calls == 1


def test_download_existing_mismatch_and_bad_checksum(tmp_path):
    dest = tmp_path / "f.bin"
    dest.write_bytes(b"old")
    with pytest.raises(RawWriteConflictError):
        cache.download("http://x", dest, expected_sha256="0" * 64, session=FakeSession(b"new"))
    assert dest.read_bytes() == b"old"
    d2 = tmp_path / "g.bin"
    with pytest.raises(ValueError):
        cache.download("http://x", d2, expected_sha256="0" * 64, session=FakeSession(b"new"))
    assert not d2.exists() and not (tmp_path / "g.bin.part").exists()


def test_checksum_not_computed_above_1gb(tmp_path, monkeypatch):
    p = tmp_path / "big.bin"
    p.write_bytes(b"12345")
    monkeypatch.setattr(cache, "CHECKSUM_LIMIT_BYTES", 4)
    info = cache.checksum_info(p)
    assert info["sha256"] == "not computed" and "1 GB" in info["reason"]
    assert not cache.cache_valid(p, "abc")
    d = cache.download("http://x", tmp_path / "d.bin", session=FakeSession(b"123456"))
    assert d["sha256"] == "not computed" and d["reason"]


def test_hidden_label_explicit_and_pattern():
    files = ["Testing_data/7_Testing_Observed_Values.csv", "Training_data/1_Training_Trait_Data.csv",
             "Training_data/hidden_x.csv", "Testing_data/1_Submission_Template_2024.csv"]
    hf = ["Testing_data/7_Testing_Observed_Values.csv"]
    # explicit list alone is sufficient
    assert is_hidden_label(files[0], hf, None)[0]
    # pattern alone catches the generic name
    assert is_hidden_label(files[2], [], "(?i)hidden")[0]
    assert not is_hidden_label(files[1], hf, "(?i)hidden")[0]
    # case-insensitive, backslash paths
    assert is_hidden_label("testing_data\\7_testing_observed_values.csv", hf, None)[0]


def test_filter_logs_skips_to_run_record(tmp_path):
    rec = RunRecord(output_dir=str(tmp_path))
    cfg = {"hidden_label_files": ["Testing_data/7_Testing_Observed_Values.csv"],
           "hidden_label_filename_pattern": "(?i)(hidden|withheld)"}
    files = ["Testing_data/7_Testing_Observed_Values.csv", "a/withheld.csv", "Training_data/t.csv"]
    kept = filter_from_config(files, cfg, run_record=rec, source="g2f")
    rec.close_logger()
    assert kept == ["Training_data/t.csv"]
    assert [s["path"] for s in rec.notes["hidden_label_skips"]] == files[:2]
    assert filter_hidden_labels(["ok.csv"], [], None, rec) == ["ok.csv"]
