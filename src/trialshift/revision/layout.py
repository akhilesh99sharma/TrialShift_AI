"""RevisionRun and OriginalsGuard (Requirements 3.1, 3.2, 3.4, 3.5).

Every new result goes to ``outputs/revision/{run_id}/``. The guard hashes every
file under ``outputs/`` except ``outputs/revision/**`` and the append-only
``outputs/decision_log.jsonl`` and refuses writes into that set. The decision
log is checked by prefix: the bytes present at snapshot time must still lead.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Union

from trialshift.run_record import RunRecord, sha256_file

PathLike = Union[str, Path]

REVISION_DIR = "revision"
DECISION_LOG = "decision_log.jsonl"


class OriginalWriteRefused(PermissionError):
    """A write targeted an original file. The message names the file."""


class PlanRefused(ValueError):
    """``RevisionRun.start(plan=...)`` was given a missing or undated analysis plan."""


# A plan is dated when one of its first lines reads like "Date: 2026-12-21" (Markdown emphasis allowed).
_PLAN_DATE = re.compile(r"^\W*date\W*:?\W*(\d{4}-\d{2}-\d{2})\b", re.IGNORECASE)
_PLAN_HEADER_LINES = 20


def plan_date(path: PathLike) -> str:
    """Return the ISO date in the plan header, or raise PlanRefused (missing file or no valid date)."""
    from datetime import datetime
    p = Path(path)
    if not p.is_file():
        raise PlanRefused(f"analysis plan not found: {p}")
    with p.open("r", encoding="utf-8") as fh:
        for _, line in zip(range(_PLAN_HEADER_LINES), fh):
            m = _PLAN_DATE.match(line.strip())
            if m:
                try:
                    datetime.strptime(m.group(1), "%Y-%m-%d")
                except ValueError:
                    break
                return m.group(1)
    raise PlanRefused(f"analysis plan has no ISO date in its first {_PLAN_HEADER_LINES} lines: {p}")


class OriginalsChanged(RuntimeError):
    """Original files differ from the snapshot. The message lists them."""

    def __init__(self, changed: List[str], added: List[str], removed: List[str],
                 decision_log_ok: bool = True):
        self.changed, self.added, self.removed = changed, added, removed
        self.decision_log_ok = decision_log_ok
        parts = [f"changed={changed}", f"added={added}", f"removed={removed}"]
        if not decision_log_ok:
            parts.append(f"{DECISION_LOG}: leading bytes changed")
        super().__init__("originals changed: " + "; ".join(parts))


def _rel(outputs: Path, p: Path) -> Optional[Path]:
    try:
        return p.resolve().relative_to(outputs.resolve())
    except ValueError:
        return None


@dataclass
class OriginalsGuard:
    root: Path
    hashes: Dict[str, str] = field(default_factory=dict)
    log_len: int = 0
    log_sha: Optional[str] = None
    snapshotted: bool = False

    @property
    def outputs(self) -> Path:
        return Path(self.root) / "outputs"

    def _scan(self) -> Dict[str, str]:
        out: Dict[str, str] = {}
        base = self.outputs
        if not base.is_dir():
            return out
        for dirpath, dirnames, filenames in os.walk(base):
            d = Path(dirpath)
            if d == base and REVISION_DIR in dirnames:
                dirnames.remove(REVISION_DIR)
            for name in filenames:
                p = d / name
                rel = p.relative_to(base)
                if rel.as_posix() == DECISION_LOG:
                    continue
                out[rel.as_posix()] = sha256_file(p)
        return out

    def _log_state(self) -> tuple:
        p = self.outputs / DECISION_LOG
        if not p.is_file():
            return 0, None
        import hashlib
        data = p.read_bytes()
        return len(data), hashlib.sha256(data).hexdigest()

    @classmethod
    def snapshot(cls, root: PathLike) -> "OriginalsGuard":
        g = cls(root=Path(root))
        g.hashes = g._scan()
        g.log_len, g.log_sha = g._log_state()
        g.snapshotted = True
        return g

    def assert_writable(self, path: PathLike) -> None:
        """Raise OriginalWriteRefused if ``path`` is an original file.

        Anything under ``outputs/`` outside ``revision/`` is refused (existing
        originals, and new files that ``verify`` would report as added).
        The append-only decision log is allowed.
        """
        rel = _rel(self.outputs, Path(path))
        if rel is None:
            return
        posix = rel.as_posix()
        if posix == DECISION_LOG or (rel.parts and rel.parts[0] == REVISION_DIR):
            return
        raise OriginalWriteRefused(f"refused write to original file: {Path(path)}")

    def verify(self) -> None:
        """Re-hash and compare. Raises OriginalsChanged naming each file."""
        now = self._scan()
        changed = sorted(k for k in now if k in self.hashes and now[k] != self.hashes[k])
        added = sorted(k for k in now if k not in self.hashes)
        removed = sorted(k for k in self.hashes if k not in now)
        log_ok = True
        p = self.outputs / DECISION_LOG
        if self.log_len:
            if not p.is_file():
                log_ok = False
            else:
                import hashlib
                data = p.read_bytes()
                log_ok = len(data) >= self.log_len and \
                    hashlib.sha256(data[: self.log_len]).hexdigest() == self.log_sha
        if changed or added or removed or not log_ok:
            raise OriginalsChanged(changed, added, removed, log_ok)

    def summary(self, verdict: str, error: Optional[str] = None) -> dict:
        d = {
            "verdict": verdict,
            "files_hashed": len(self.hashes),
            "hashes": dict(sorted(self.hashes.items())),
            "decision_log_prefix_bytes": self.log_len,
        }
        if error:
            d["error"] = error
        return d


@dataclass
class RevisionRun:
    root: Path
    record: RunRecord
    guard: OriginalsGuard

    @classmethod
    def start(cls, root: PathLike, task: str, plan: Optional[PathLike] = None) -> "RevisionRun":
        """Start a run. When ``plan`` is given it must exist and carry an ISO date in its header
        (PlanRefused otherwise); its path, date and sha256 go into the run config and inputs."""
        root = Path(root)
        plan_info = None
        if plan is not None:
            plan_info = {"path": str(plan), "date": plan_date(plan), "sha256": sha256_file(plan)}
        guard = OriginalsGuard.snapshot(root)
        rec = RunRecord(config={"task": task} if plan_info is None else {"task": task, "plan": plan_info})
        if plan_info is not None:
            rec.add_input(plan)
        rec.output_dir = str(root / "outputs" / REVISION_DIR / rec.run_id)
        rec.log_path = str(Path(rec.output_dir) / "logs" / f"{rec.run_id}.log")
        run = cls(root=root, record=rec, guard=guard)
        run.out_dir.mkdir(parents=True, exist_ok=True)
        rec.write()
        return run

    @property
    def out_dir(self) -> Path:
        return Path(self.record.output_dir)

    def write_path(self, rel: str) -> Path:
        """The only function that returns a write location; always under out_dir."""
        target = (self.out_dir / rel).resolve()
        self.guard.assert_writable(target)  # names the original file when it is one
        try:
            target.relative_to(self.out_dir.resolve())
        except ValueError:
            raise OriginalWriteRefused(
                f"refused write outside the run folder: {self.out_dir / rel}") from None
        target.parent.mkdir(parents=True, exist_ok=True)
        return target

    def finish(self) -> None:
        """Verify originals, write originals_guard.json, complete the record."""
        gpath = self.write_path("originals_guard.json")
        try:
            self.guard.verify()
        except OriginalsChanged as exc:
            body = self.guard.summary("failed", str(exc))
            body.update(changed=exc.changed, added=exc.added, removed=exc.removed,
                        decision_log_ok=exc.decision_log_ok)
            gpath.write_text(json.dumps(body, indent=2, sort_keys=True), encoding="utf-8")
            self.record.add_output(gpath)
            self.record.fail(exc)
            self.record.close_logger()
            raise
        gpath.write_text(json.dumps(self.guard.summary("ok"), indent=2, sort_keys=True),
                         encoding="utf-8")
        self.record.add_output(gpath)
        self.record.complete()
        self.record.close_logger()
