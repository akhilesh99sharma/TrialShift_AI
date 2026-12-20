"""Decision_Gate helper: halt, log and resume only on explicit human outcome.

``DecisionGate.halt`` appends a ``pending`` row to the gate table in
``docs/decision_log.md`` and a JSON line to ``outputs/decision_log.jsonl``,
then raises :class:`GateHalted`. A gate resumes only when the latest JSONL
record for its id has outcome ``approved``, ``declined`` or ``modified``.
Silence is never approval.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from typing import Sequence

DEFAULT_MD_PATH = Path("docs") / "decision_log.md"
DEFAULT_JSONL_PATH = Path("outputs") / "decision_log.jsonl"

SECTION_HEADING = "## Decision Gates"
TABLE_HEADER = "| Date | Gate ID | Status | Options | Context |"
TABLE_SEPARATOR = "| --- | --- | --- | --- | --- |"

PENDING = "pending"
RESOLVED_OUTCOMES = frozenset({"approved", "declined", "modified"})
MAX_QUESTIONS = 3


class GateHalted(Exception):
    """Raised when a Decision_Gate needs a human outcome before continuing."""

    def __init__(self, gate_id: str, options: Sequence[str], message: str | None = None):
        self.gate_id = gate_id
        self.options = list(options)
        super().__init__(
            message
            or f"Decision gate '{gate_id}' is pending. Options: {', '.join(self.options)}. "
            "Edit the outcome in outputs/decision_log.jsonl and rerun."
        )


@dataclass
class GateRecord:
    gate_id: str
    date: str
    options: list[str]
    context: str
    outcome: str = PENDING
    questions: list[str] = field(default_factory=list)
    response_date: str | None = None


def _cell(text: str) -> str:
    return " ".join(str(text).split()).replace("|", "\\|")


def _has_decline(options: Sequence[str]) -> bool:
    return any("declin" in o.lower() for o in options)


def download_allowed(
    estimated_size_gb: float | None, threshold_gb: float, approved: bool
) -> bool:
    """Allow a download when the size is known and within the threshold, or approved.

    An unknown size counts as over the threshold.
    """
    if approved:
        return True
    if estimated_size_gb is None or estimated_size_gb != estimated_size_gb:
        return False
    return estimated_size_gb <= threshold_gb


class DecisionGate:
    def __init__(
        self,
        md_path: str | Path = DEFAULT_MD_PATH,
        jsonl_path: str | Path = DEFAULT_JSONL_PATH,
    ):
        self.md_path = Path(md_path)
        self.jsonl_path = Path(jsonl_path)

    # -- reading ---------------------------------------------------------
    def records(self) -> list[GateRecord]:
        if not self.jsonl_path.exists():
            return []
        out: list[GateRecord] = []
        with self.jsonl_path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    out.append(GateRecord(**json.loads(line)))
        return out

    def latest(self, gate_id: str) -> GateRecord | None:
        found = [r for r in self.records() if r.gate_id == gate_id]
        return found[-1] if found else None

    def resume(self, gate_id: str) -> GateRecord:
        """Return the resolved record, or raise GateHalted if not resolved."""
        rec = self.latest(gate_id)
        if rec is None or rec.outcome not in RESOLVED_OUTCOMES:
            raise GateHalted(gate_id, rec.options if rec else [])
        return rec

    # -- halting ---------------------------------------------------------
    def halt(
        self,
        gate_id: str,
        options: Sequence[str],
        context: str,
        questions: Sequence[str] | None = None,
        on: date | None = None,
    ) -> GateRecord:
        options = [str(o) for o in options]
        questions = [str(q) for q in (questions or [])]
        if not gate_id or not gate_id.strip():
            raise ValueError("gate_id must be non-empty")
        if len(options) < 2 or not _has_decline(options):
            raise ValueError("a gate needs at least two options, including a decline option")
        if len(questions) > MAX_QUESTIONS:
            raise ValueError(f"at most {MAX_QUESTIONS} questions per gate prompt")

        existing = self.latest(gate_id)
        if existing is not None and existing.outcome == PENDING:
            raise GateHalted(gate_id, existing.options)

        record = GateRecord(
            gate_id=gate_id,
            date=(on or date.today()).isoformat(),
            options=options,
            context=context,
            outcome=PENDING,
            questions=questions,
        )
        self._append_jsonl(record)
        self._append_md(record)
        raise GateHalted(gate_id, options)

    # -- recording a human outcome ---------------------------------------
    def record_outcome(
        self,
        gate_id: str,
        outcome: str,
        response_date: date | str,
        note: str = "",
        options: Sequence[str] | None = None,
        context: str | None = None,
    ) -> GateRecord:
        """Append the Project_Owner's outcome for a gate (JSONL line and table row).

        Only an explicit approved, declined or modified outcome is accepted. The
        earlier pending record is kept; the latest record for the id wins.
        """
        if outcome not in RESOLVED_OUTCOMES:
            raise ValueError(f"outcome must be one of {sorted(RESOLVED_OUTCOMES)}")
        prior = self.latest(gate_id)
        rdate = response_date.isoformat() if isinstance(response_date, date) else str(response_date)
        opts = list(options) if options else (prior.options if prior else ["approve", "decline", "modify"])
        ctx = context if context is not None else (prior.context if prior else "")
        if note:
            ctx = f"{ctx} | outcome note: {note}" if ctx else note
        record = GateRecord(
            gate_id=gate_id,
            date=prior.date if prior else rdate,
            options=opts,
            context=ctx,
            outcome=outcome,
            questions=list(prior.questions) if prior else [],
            response_date=rdate,
        )
        self._append_jsonl(record)
        self._append_md(record)
        return record

    # -- writers ---------------------------------------------------------
    def _append_jsonl(self, record: GateRecord) -> None:
        self.jsonl_path.parent.mkdir(parents=True, exist_ok=True)
        with self.jsonl_path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(asdict(record), ensure_ascii=False) + "\n")

    def _append_md(self, record: GateRecord) -> None:
        row = (
            f"| {record.response_date or record.date} | {_cell(record.gate_id)} | {record.outcome} | "
            f"{_cell('; '.join(record.options))} | {_cell(record.context)} |"
        )
        self.md_path.parent.mkdir(parents=True, exist_ok=True)
        text = self.md_path.read_text(encoding="utf-8") if self.md_path.exists() else ""
        lines = text.split("\n")

        header_idx = next((i for i, l in enumerate(lines) if l.strip() == TABLE_HEADER), None)
        if header_idx is None:
            if text and not text.endswith("\n"):
                text += "\n"
            if text and not text.endswith("\n\n"):
                text += "\n"
            text += f"{SECTION_HEADING}\n\n{TABLE_HEADER}\n{TABLE_SEPARATOR}\n{row}\n"
        else:
            end = header_idx
            while end + 1 < len(lines) and lines[end + 1].lstrip().startswith("|"):
                end += 1
            lines.insert(end + 1, row)
            text = "\n".join(lines)
            if not text.endswith("\n"):
                text += "\n"
        with self.md_path.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
