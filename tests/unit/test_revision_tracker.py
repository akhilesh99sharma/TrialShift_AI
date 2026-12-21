"""Hypothesis tests for scripts/revision_tracker.py (W1.02). Temp copies only."""
from __future__ import annotations

import importlib.util
import re
import sys
import tempfile
from pathlib import Path

from hypothesis import HealthCheck, given, settings, strategies as st

_SPEC = importlib.util.spec_from_file_location(
    "revision_tracker", Path(__file__).resolve().parents[2] / "scripts" / "revision_tracker.py")
rt = importlib.util.module_from_spec(_SPEC)
sys.modules["revision_tracker"] = rt
_SPEC.loader.exec_module(rt)

SETTINGS = settings(max_examples=60, deadline=None,
                    suppress_health_check=[HealthCheck.function_scoped_fixture])

_word = st.text(alphabet=st.characters(blacklist_categories=("Cs", "Cc", "Zl", "Zp")),
                max_size=20)
_prose = st.text(alphabet="abc XYZ.,-#:0123456789\u00e9", max_size=40)  # no '|' in base text
_eol = st.sampled_from(["\n", "\r\n"])
_cls = st.sampled_from(["REQUIRED", "OPTIONAL", "DEFERRED"])
_phase = st.sampled_from(["P1", "P2", "P3", "P4", "P5"])
_hours = st.integers(min_value=0, max_value=400).map(lambda n: n / 2)


def _tmp(name: str, text: str, eol: str, final_eol: bool = True) -> Path:
    d = Path(tempfile.mkdtemp(prefix="revtracker_"))
    body = eol.join(text.splitlines()) + (eol if final_eol else "")
    p = d / name
    p.write_bytes(body.encode("utf-8"))
    return p


def _tracker(lines: list[str], eol: str, final_eol: bool = True) -> Path:
    p = _tmp("TASK_TRACKER.md", "\n".join(lines), eol, final_eol)
    rt.ensure_section(p)
    return p


def _ids(p: Path) -> list[str]:
    return rt._ids(p.read_bytes())


@SETTINGS
@given(lines=st.lists(_prose, max_size=6), eol=_eol, final_eol=st.booleans(),
       item=_word, cls=_cls, status=_word, rows=st.integers(1, 3))
def test_property_12_tracker_append_preserves_file_and_adds_one_row(
        lines, eol, final_eol, item, cls, status, rows):
    """Property 12: Tracker appends preserve the file and add one row (Req 2.1, 2.2, 2.3)."""
    p = _tracker(lines, eol, final_eol)
    for _ in range(rows):
        before = p.read_bytes()
        count = rt._tracker_rows(before)
        rid = rt.append_tracker_row(p, item=item + "a|b", classification=cls,
                                    phase="P1", status=status)
        after = p.read_bytes()
        assert after.startswith(before)
        assert rt._tracker_rows(after) == count + 1
        ids = rt._ids(after)
        assert len(ids) == len(set(ids)) and rid in ids
        added = after[len(before):].decode("utf-8")
        assert "a\\|b" in added
        orig = eol.join("\n".join(lines).splitlines()) + (eol if final_eol else "")
        want = eol if "\n" in orig else "\n"  # a file with no newline has no style yet
        assert added.endswith(want) and added.count("\n") == 1 and (want == "\n" or added.count("\r\n") == 1)


@SETTINGS
@given(eol=_eol, hours=_hours)
def test_property_12_effort_append_preserves_prefix(eol, hours):
    """Property 12: effort rows also preserve old bytes and add one row (Req 2.2)."""
    p = _tracker(["intro"], eol)
    before = p.read_bytes()
    rt.append_effort_row(p, "P1", hours, "note|x")
    after = p.read_bytes()
    assert after.startswith(before)
    assert rt._tracker_rows(after) == rt._tracker_rows(before) + 1


@SETTINGS
@given(n=st.integers(0, 120), eol=_eol, extra=st.integers(1, 3), final_eol=st.booleans(),
       date=st.dates().map(lambda d: d.isoformat()), text=_word)
def test_property_13_decision_ids_continue_the_sequence(n, eol, extra, final_eol, date, text):
    """Property 13: Decision IDs continue the sequence (Req 2.5)."""
    header = ["| id | date | decision | alternatives | rationale | status |",
              "|----|------|----------|--------------|-----------|--------|"]
    rows = [f"| D-{i:03d} | 2026-01-01 | d | a | r | s |" for i in range(1, n + 1)]
    p = _tmp("decision_log.md", "\n".join(["# Log", ""] + header + rows), eol, final_eol)
    for k in range(extra):
        before = p.read_bytes()
        did = rt.append_decision_row(p, date=date, decision=text, alternatives="x|y",
                                     rationale=text, status="approved")
        assert did == f"D-{n + k + 1:03d}"
        assert p.read_bytes().startswith(before)
    ids = [i for i in _ids(p) if i.startswith("D-")]
    assert len(ids) == n + extra and len(ids) == len(set(ids))


@SETTINGS
@given(entries=st.lists(st.tuples(_cls, _phase, _word), min_size=1, max_size=8),
       hours=st.lists(_hours, max_size=8), eol=_eol)
def test_property_14_rows_classified_once_and_overrun_reported(entries, hours, eol):
    """Property 14: Revision rows are classified once and effort overrun is reported (Req 2.7, 2.8)."""
    p = _tracker([], eol)
    for cls, phase, status in entries:
        rt.append_tracker_row(p, item="work", classification=cls, phase=phase, status=status)
    total = 0.0
    for i, h in enumerate(hours):
        rt.append_effort_row(p, "P1", h, f"n{i}")
        total += h
        stmt = rt.overrun_statement(p)
        assert (stmt is not None) == (total >= 84.0)
        assert rt.cumulative_hours(p) == total
    text = p.read_text(encoding="utf-8")
    rows = [l for l in text.splitlines() if re.match(r"^\|\s*R-\d+\s*\|", l)]
    assert len(rows) == len(entries)
    for line, (cls, phase, _s) in zip(rows, entries):
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line)[1:-1]]
        assert cells[2] in ("REQUIRED", "OPTIONAL", "DEFERRED") and cells[2] == cls
        assert cells[3] == phase
        assert (rt.DEFERRED_STATUS in cells[4]) == (phase in ("P3", "P4", "P5"))
        assert len(re.findall("REQUIRED|OPTIONAL|DEFERRED", line.split("|", 4)[3])) == 1


def test_property_14_overrun_boundary():
    """Property 14: the statement appears exactly at 84 hours (Req 2.8)."""
    p = _tracker([], "\n")
    rt.append_effort_row(p, "P1", 83.5, "a")
    assert rt.overrun_statement(p) is None
    rt.append_effort_row(p, "P1", 0.5, "b")
    assert rt.overrun_statement(p) is not None
