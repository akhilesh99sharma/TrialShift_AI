"""Minimal sanity test for RevisionRun and OriginalsGuard (task 1.4).

Task 1.5 adds the full property tests. Uses a synthetic tmp tree only.
"""
import json

import pytest

from trialshift.revision import OriginalsChanged, OriginalWriteRefused, RevisionRun


def _tree(tmp_path):
    out = tmp_path / "outputs"
    (out / "allocation").mkdir(parents=True)
    (out / "allocation" / "a.csv").write_text("x\n1\n")
    (out / "decision_log.jsonl").write_text('{"n":1}\n')
    return out


def test_run_leaves_originals_and_refuses_writes(tmp_path):
    out = _tree(tmp_path)
    run = RevisionRun.start(tmp_path, "sanity")
    run.write_path("allocation/new.csv").write_text("ok")
    with pytest.raises(OriginalWriteRefused, match="a.csv"):
        run.guard.assert_writable(out / "allocation" / "a.csv")
    with pytest.raises(OriginalWriteRefused):
        run.write_path("../../../allocation/a.csv")
    with (out / "decision_log.jsonl").open("a") as fh:
        fh.write('{"n":2}\n')
    run.finish()
    g = json.loads((run.out_dir / "originals_guard.json").read_text())
    assert g["verdict"] == "ok"
    assert (out / "allocation" / "a.csv").read_text() == "x\n1\n"


def test_change_is_detected(tmp_path):
    out = _tree(tmp_path)
    run = RevisionRun.start(tmp_path, "sanity")
    (out / "allocation" / "a.csv").write_text("tampered")
    with pytest.raises(OriginalsChanged, match="allocation/a.csv"):
        run.finish()
    assert run.record.status == "failed"


# ---------------------------------------------------------------------------
# Task 1.5: property tests on a generated synthetic outputs tree.
# ---------------------------------------------------------------------------
import hashlib
import tempfile
from pathlib import Path

from hypothesis import HealthCheck, given, settings, strategies as st

_PROP = settings(max_examples=40, deadline=None,
                 suppress_health_check=[HealthCheck.too_slow])

_seg = st.text(alphabet="abcdefgh", min_size=1, max_size=4)
_rel = st.lists(_seg, min_size=1, max_size=3).map(
    lambda parts: "/".join(parts[:-1] + [parts[-1] + ".dat"]))
_files = st.dictionaries(_rel, st.binary(max_size=64), min_size=1, max_size=6)


def _make(root, files, log=b""):
    out = Path(root) / "outputs"
    out.mkdir(parents=True, exist_ok=True)
    kept = {}
    for rel, data in files.items():
        p = out / rel
        # skip names that collide with a file used as a directory
        if any((out / Path(*Path(rel).parts[:i])).is_file()
               for i in range(1, len(Path(rel).parts))) or p.is_dir():
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        kept[rel] = data
    (out / "decision_log.jsonl").write_bytes(log)
    return out, kept


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


@_PROP
@given(files=_files, log=st.binary(max_size=40), extra=st.binary(max_size=40),
       writes=st.lists(_rel, max_size=4))
def test_property_10_run_leaves_originals_byte_identical(files, log, extra, writes):
    """Property 10: a revision run leaves original files byte-identical.
    Validates: Requirements 3.1, 6.7, 12.4, 13.3."""
    with tempfile.TemporaryDirectory() as td:
        out, kept = _make(td, files, log)
        before = {r: _sha(out / r) for r in kept}
        run = RevisionRun.start(td, "prop10")
        for w in writes:
            run.write_path(w).write_bytes(b"new")
        with (out / "decision_log.jsonl").open("ab") as fh:
            fh.write(extra)
        run.finish()
        assert {r: _sha(out / r) for r in kept} == before
        assert {r: (out / r).read_bytes() for r in kept} == kept
        assert (out / "decision_log.jsonl").read_bytes() == log + extra
        g = json.loads((run.out_dir / "originals_guard.json").read_text())
        assert g["verdict"] == "ok"
        assert g["hashes"] == before


@_PROP
@given(files=_files, log=st.binary(min_size=1, max_size=40),
       how=st.sampled_from(["modify", "delete", "add", "truncate_log"]))
def test_property_10_any_original_change_is_caught(files, log, how):
    """Property 10 (converse): any change to an original fails the run.
    Validates: Requirements 3.1, 12.4."""
    with tempfile.TemporaryDirectory() as td:
        out, kept = _make(td, files, log)
        run = RevisionRun.start(td, "prop10b")
        victim = out / sorted(kept)[0] if kept else None
        if how == "modify" and victim:
            victim.write_bytes(kept[sorted(kept)[0]] + b"!")
        elif how == "delete" and victim:
            victim.unlink()
        elif how == "add":
            (out / "zz_added.dat").write_bytes(b"x")
        else:
            (out / "decision_log.jsonl").write_bytes(log[:-1])
        with pytest.raises(OriginalsChanged):
            run.finish()
        assert run.record.status == "failed"


@_PROP
@given(files=_files, mode=st.sampled_from(["absolute", "traversal"]), data=st.data())
def test_property_11_writes_into_originals_refused_and_name_file(files, mode, data):
    """Property 11: writes into originals are refused and name the file.
    Validates: Requirements 3.2, 12.4."""
    with tempfile.TemporaryDirectory() as td:
        out, kept = _make(td, files)
        run = RevisionRun.start(td, "prop11")
        rel = data.draw(st.sampled_from(sorted(kept)))
        target = out / rel
        before = target.read_bytes()
        with pytest.raises(OriginalWriteRefused) as ei:
            run.guard.assert_writable(target)
        assert str(target) in str(ei.value)
        if mode == "absolute":
            arg = str(target)
        else:
            up = "../" * (len(run.out_dir.relative_to(out).parts))
            arg = up + rel
        with pytest.raises(OriginalWriteRefused) as ei:
            run.write_path(arg)
        assert str(target.resolve()) in str(ei.value)
        assert target.read_bytes() == before
        run.finish()


@_PROP
@given(rel=_rel)
def test_property_11_new_file_in_originals_area_refused(rel):
    """Property 11: a new path under outputs/ outside revision/ is refused too.
    Validates: Requirements 3.2."""
    with tempfile.TemporaryDirectory() as td:
        out, _ = _make(td, {"base.dat": b"b"})
        run = RevisionRun.start(td, "prop11b")
        with pytest.raises(OriginalWriteRefused, match="new_"):
            run.guard.assert_writable(out / ("new_" + rel))
        run.guard.assert_writable(out / "decision_log.jsonl")
        run.guard.assert_writable(run.out_dir / rel)
