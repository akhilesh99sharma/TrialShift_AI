"""Append-only helper for docs/TASK_TRACKER.md and docs/decision_log.md (C1, W1.01).

No function here writes a whole file. Appends open the file in "ab" mode and are
verified afterwards (prefix bytes unchanged, appended bytes equal the row); on
failure the file is truncated back to its previous length. A status change
rewrites only the tail of the file from the changed line onward, in place, and
is verified the same way.
"""
from __future__ import annotations

import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

SECTION_TITLE = "trialshift-revision"
TABLE_HEADER = "| id | work item | classification | phase | status |"
TABLE_RULE = "|----|-----------|----------------|-------|--------|"
DEFERRED_STATUS = "authorized, execution deferred until owner review after Phase 2"
_HOURS = re.compile(r"hours=([0-9]+(?:\.[0-9]+)?)")
_ROW_ID = re.compile(r"^\|\s*([A-Za-z]+-\d+)\s*\|", re.M)


class AppendVerificationError(RuntimeError):
    pass


def _eol(data: bytes) -> bytes:
    crlf = data.count(b"\r\n")
    lf = data.count(b"\n") - crlf
    return b"\r\n" if crlf > lf else b"\n"


def _cell(text: str) -> str:
    if "\n" in text or "\r" in text:
        raise ValueError("a newline is not allowed in a table cell")
    return text.replace("|", "\\|").strip()


def _ids(data: bytes) -> list[str]:
    return _ROW_ID.findall(data.decode("utf-8"))


def _tracker_rows(data: bytes) -> int:
    return sum(1 for i in _ids(data) if i[:2] in ("R-", "H-"))


def _append(path: Path, lines: list[str], tracker: bool = False) -> None:
    before = path.read_bytes()
    eol = _eol(before)
    payload = b"".join(l.encode("utf-8") + eol for l in lines)
    if before and not before.endswith(b"\n"):
        payload = eol + payload
    n = len(before)
    try:
        with open(path, "ab") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        after = path.read_bytes()
        if after[:n] != before:
            raise AppendVerificationError("prefix bytes changed")
        if after[n:] != payload:
            raise AppendVerificationError("appended bytes differ from the row")
        if tracker:
            added = sum(1 for l in lines if re.match(r"^\|\s*[RH]-\d+\s*\|", l))
            if _tracker_rows(after) != _tracker_rows(before) + added:
                raise AppendVerificationError("row count did not rise as expected")
            ids = _ids(after)
            if len(ids) != len(set(ids)):
                raise AppendVerificationError("duplicate row IDs")
    except BaseException as exc:
        with open(path, "r+b") as fh:
            fh.truncate(n)
        if isinstance(exc, AppendVerificationError):
            raise
        raise AppendVerificationError(f"append failed and was rolled back: {exc}") from exc


def backup_docs(repo: Path, dest_root: Path | None = None) -> Path:
    repo = Path(repo).resolve()
    root = Path(dest_root) if dest_root else repo.parent / "TrialShift_AI_backups"
    root = root.resolve()
    if root == repo or repo in root.parents:
        raise ValueError("backup folder must be outside the repository")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    dest = root / f"revision-{stamp}"
    dest.mkdir(parents=True, exist_ok=False)
    for name in ("TASK_TRACKER.md", "decision_log.md"):
        src = repo / "docs" / name
        shutil.copy2(src, dest / name)
        if (dest / name).read_bytes() != src.read_bytes():
            raise AppendVerificationError(f"backup of {name} differs from source")
    return dest


def ensure_section(tracker: Path, title: str = SECTION_TITLE) -> bool:
    data = Path(tracker).read_bytes()
    if re.search(rb"^## " + re.escape(title.encode()) + rb"\s*$", data, re.M):
        return False
    _append(Path(tracker), ["", f"## {title}", "", TABLE_HEADER, TABLE_RULE])
    return True


def _next_id(data: bytes, prefix: str) -> str:
    nums = [int(i.split("-")[1]) for i in _ids(data) if i.startswith(prefix)]
    return f"{prefix}{max(nums, default=0) + 1:03d}"


def append_tracker_row(tracker: Path, *, item: str,
                       classification: Literal["REQUIRED", "OPTIONAL", "DEFERRED"],
                       phase: Literal["P1", "P2", "P3", "P4", "P5"], status: str) -> str:
    if classification not in ("REQUIRED", "OPTIONAL", "DEFERRED"):
        raise ValueError("classification must be REQUIRED, OPTIONAL or DEFERRED")
    if phase not in ("P1", "P2", "P3", "P4", "P5"):
        raise ValueError("phase must be P1 to P5")
    tracker = Path(tracker)
    data = tracker.read_bytes()
    if not re.search(rb"^## " + re.escape(SECTION_TITLE.encode()) + rb"\s*$", data, re.M):
        raise ValueError("call ensure_section first")
    rid = _next_id(data, "R-")
    if phase in ("P3", "P4", "P5") and DEFERRED_STATUS not in status:
        status = f"{DEFERRED_STATUS}; {status}" if status.strip() else DEFERRED_STATUS
    row = f"| {rid} | {_cell(item)} | {classification} | {phase} | {_cell(status)} |"
    _append(tracker, [row], tracker=True)
    return rid


def update_tracker_status(tracker: Path, row_id: str, status: str) -> None:
    """Replace the status cell of one row (single-line replacement)."""
    tracker = Path(tracker)
    before = tracker.read_bytes()
    eol = _eol(before)
    pat = re.compile(rb"^\|\s*" + re.escape(row_id.encode()) + rb"\s*\|[^\r\n]*", re.M)
    matches = list(pat.finditer(before))
    if len(matches) != 1:
        raise ValueError(f"row {row_id} found {len(matches)} times")
    m = matches[0]
    line = m.group(0).decode("utf-8")
    cells = re.split(r"(?<!\\)\|", line)
    # cells: ['', id, item, class, phase, status, '']
    if len(cells) < 7:
        raise ValueError(f"row {row_id} has an unexpected shape")
    cells[-2] = f" {_cell(status)} "
    new = "|".join(cells).encode("utf-8")
    start = m.start()
    tail_old = before[start:]
    tail_new = new + before[m.end():]
    try:
        with open(tracker, "r+b") as fh:
            fh.seek(start)
            fh.write(tail_new)
            fh.truncate(start + len(tail_new))
            fh.flush()
            os.fsync(fh.fileno())
        after = tracker.read_bytes()
        if after[:start] != before[:start] or after[start:] != tail_new:
            raise AppendVerificationError("replacement bytes differ")
        if before[m.end():] != after[start + len(new):]:
            raise AppendVerificationError("bytes after the row changed")
        if _ids(after) != _ids(before):
            raise AppendVerificationError("row IDs changed")
        if eol not in (b"\n", b"\r\n"):
            raise AppendVerificationError("line ending lost")
    except BaseException as exc:
        with open(tracker, "r+b") as fh:
            fh.seek(start)
            fh.write(tail_old)
            fh.truncate(start + len(tail_old))
        if isinstance(exc, AppendVerificationError):
            raise
        raise AppendVerificationError(f"update failed and was rolled back: {exc}") from exc


def append_effort_row(tracker: Path, phase: str, hours: float, note: str) -> str:
    if hours < 0:
        raise ValueError("hours must be non-negative")
    tracker = Path(tracker)
    data = tracker.read_bytes()
    rid = _next_id(data, "H-")
    row = f"| {rid} | Effort {_cell(phase)}: {_cell(note)} | EFFORT | {_cell(phase)} | hours={hours:g} |"
    _append(tracker, [row], tracker=True)
    return rid


def cumulative_hours(tracker: Path) -> float:
    total = 0.0
    for line in Path(tracker).read_text(encoding="utf-8").splitlines():
        if re.match(r"^\|\s*H-\d+\s*\|", line):
            m = _HOURS.search(line)
            if m:
                total += float(m.group(1))
    return total


def overrun_statement(tracker: Path, limit_hours: float = 84.0) -> str | None:
    total = cumulative_hours(tracker)
    if total >= limit_hours:
        return (f"Overrun risk: cumulative effort is {total:g} hours, which has reached "
                f"the {limit_hours:g}-hour limit.")
    return None


def append_decision_row(log: Path, *, date: str, decision: str, alternatives: str,
                        rationale: str, status: str) -> str:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise ValueError("date must be ISO 8601 (YYYY-MM-DD)")
    datetime.strptime(date, "%Y-%m-%d")
    log = Path(log)
    data = log.read_bytes()
    nums = [int(i.split("-")[1]) for i in _ids(data) if i.startswith("D-")]
    did = f"D-{max(nums, default=0) + 1:03d}"
    row = (f"| {did} | {date} | {_cell(decision)} | {_cell(alternatives)} | "
           f"{_cell(rationale)} | {_cell(status)} |")
    before_ids = _ids(data)
    _append(log, [row])
    after = log.read_bytes()
    if len(_ids(after)) != len(before_ids) + 1:
        with open(log, "r+b") as fh:
            fh.truncate(len(data))
        raise AppendVerificationError("decision row count did not rise by one")
    return did
