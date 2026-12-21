"""Compute ledger and the 4 times gate (Requirement 32.5, task 19.2).

The ledger records the projected and the measured compute of each Phase 3 prediction analysis
against the original prediction run. The baseline comes from the original Run_Record and its
log: Run_Records of the original run carry no ``elapsed_seconds``, so wall time is the span of
the log timestamps (first to last line) and fit time is ``notes.model_seconds``. A run that
does record ``notes.elapsed_seconds`` uses that value for wall time.

``ComputeLedger.project(plan)`` returns ``ratio = projected wall seconds / baseline wall
seconds``. A ratio above ``LIMIT`` (4.0) raises ``GateHalted`` through ``DecisionGate.halt``,
so that analysis stops. A ratio of exactly ``LIMIT`` does not halt. The gate resumes only on an
explicit ``approved`` outcome for the same gate id.
"""
from __future__ import annotations

import json
import re
import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, Iterator, Optional, Union

from trialshift.decision_gate import DecisionGate

PathLike = Union[str, Path]
LIMIT = 4.0
GATE_PREFIX = "revision-phase3-compute"
GATE_OPTIONS = ("approve the higher compute", "decline and stop this analysis", "reduce the analysis plan")
_LOG_TS = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}),(\d{3})\b")


CONFIG_REL = Path("configs") / "revision.yaml"


def phase3_param(*keys: str) -> Any:
    """Read ``phase3.<keys>`` from ``configs/revision.yaml`` (research parameters live in configs)."""
    import yaml
    cfg = yaml.safe_load((Path(__file__).resolve().parents[3] / CONFIG_REL).read_text(encoding="utf-8"))
    node = cfg["phase3"]
    for k in keys:
        node = node[k]
    return node


def configured_limit(root: PathLike) -> float:
    """Ratio limit from ``configs/revision.yaml`` (``phase3_compute_limit``), else ``LIMIT``.

    The file carries the Project_Owner approval date and decision id; a limit without both is refused.
    """
    p = Path(root) / CONFIG_REL
    if not p.is_file():
        return LIMIT
    import yaml
    cfg = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    if "phase3_compute_limit" not in cfg:
        return LIMIT
    if not cfg.get("decision_id") or not cfg.get("effective_date"):
        raise ValueError(f"{p}: phase3_compute_limit needs decision_id and effective_date")
    limit = float(cfg["phase3_compute_limit"])
    if limit <= 0:
        raise ValueError(f"{p}: phase3_compute_limit must be positive")
    return limit


class BaselineUnavailable(RuntimeError):
    """The original run has no usable wall time or fit information."""


@dataclass(frozen=True)
class Baseline:
    run_id: str
    wall_seconds: float
    fit_seconds: float
    n_fits: int
    method: str

    @property
    def seconds_per_fit(self) -> float:
        return self.fit_seconds / self.n_fits


@dataclass(frozen=True)
class ComputePlan:
    """What one analysis intends to run.

    ``fits`` model fits, each costing ``size_factor`` times the baseline mean seconds per fit
    (use a factor above 1 for larger training sets), plus ``overhead_seconds`` for loading and
    splitting. ``seconds_per_fit`` overrides the baseline mean when a measured value exists.
    """
    name: str
    fits: int
    size_factor: float = 1.0
    overhead_seconds: float = 0.0
    seconds_per_fit: Optional[float] = None


@dataclass
class LedgerEntry:
    name: str
    fits_projected: int
    projected_seconds: float
    ratio: float
    halted: bool = False
    fits_measured: Optional[int] = None
    wall_seconds_measured: Optional[float] = None
    ratio_measured: Optional[float] = None


def original_prediction_run_id(root: PathLike) -> str:
    """Run id of the original prediction run, read from its exported manifest."""
    p = Path(root) / "outputs" / "prediction" / "metrics.manifest.json"
    if not p.is_file():
        raise BaselineUnavailable(f"no prediction manifest at {p}")
    return json.loads(p.read_text(encoding="utf-8"))["run_id"]


def _log_span_seconds(log: Path) -> float:
    first = last = None
    with log.open("r", encoding="utf-8") as fh:
        for line in fh:
            m = _LOG_TS.match(line)
            if m:
                t = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S").timestamp() + int(m.group(2)) / 1000.0
                first = t if first is None else first
                last = t
    if first is None or last is None or last <= first:
        raise BaselineUnavailable(f"no usable timestamps in {log}")
    return round(last - first, 3)


def load_baseline(root: PathLike, run_id: Optional[str] = None) -> Baseline:
    """Baseline from the original prediction Run_Record, its log and ``notes.model_seconds``."""
    root = Path(root)
    run_id = run_id or original_prediction_run_id(root)
    rec_path = root / "outputs" / "run_records" / f"{run_id}.json"
    if not rec_path.is_file():
        raise BaselineUnavailable(f"no Run_Record at {rec_path}")
    notes: Dict[str, Any] = json.loads(rec_path.read_text(encoding="utf-8")).get("notes", {})
    fits = notes.get("model_seconds") or {}
    if not fits:
        raise BaselineUnavailable(f"Run_Record {run_id} has no notes.model_seconds")
    fit_seconds = float(sum(float(v) for v in fits.values()))
    if notes.get("elapsed_seconds") is not None:
        wall, method = float(notes["elapsed_seconds"]), "run_record.notes.elapsed_seconds"
    else:
        log = root / "outputs" / "logs" / f"{run_id}.log"
        if not log.is_file():
            raise BaselineUnavailable(f"no log at {log} and no elapsed_seconds in the Run_Record")
        wall, method = _log_span_seconds(log), "log first-to-last timestamp"
    if wall <= 0 or fit_seconds <= 0:
        raise BaselineUnavailable("baseline times must be positive")
    return Baseline(run_id=run_id, wall_seconds=wall, fit_seconds=round(fit_seconds, 3),
                    n_fits=len(fits), method=method)


class ComputeLedger:
    def __init__(self, baseline: Baseline, gate: Optional[DecisionGate] = None, limit: float = LIMIT,
                 on: Optional[date] = None):
        self.baseline = baseline
        self.gate = gate or DecisionGate()
        self.limit = float(limit)
        self.on = on
        self.entries: Dict[str, LedgerEntry] = {}

    # -- projection ---------------------------------------------------------------------
    def projected_seconds(self, plan: ComputePlan) -> float:
        if plan.fits < 0 or plan.size_factor < 0 or plan.overhead_seconds < 0:
            raise ValueError("fits, size_factor and overhead_seconds must be non-negative")
        per_fit = plan.seconds_per_fit if plan.seconds_per_fit is not None else self.baseline.seconds_per_fit
        return plan.fits * per_fit * plan.size_factor + plan.overhead_seconds

    def project(self, plan: ComputePlan) -> float:
        """Record the projection and return the ratio. Raise GateHalted when it exceeds the limit."""
        secs = self.projected_seconds(plan)
        ratio = secs / self.baseline.wall_seconds
        entry = LedgerEntry(plan.name, plan.fits, round(secs, 3), round(ratio, ndigits=4))
        self.entries[plan.name] = entry
        if ratio > self.limit:
            gate_id = f"{GATE_PREFIX}-{plan.name}"
            prior = self.gate.latest(gate_id)
            if prior is not None and prior.outcome == "approved":
                return ratio
            entry.halted = True
            context = (f"Phase 3 analysis '{plan.name}' projects {secs:.0f} s over {plan.fits} fits, a ratio of "
                       f"{ratio:.2f} against the original prediction run {self.baseline.run_id} "
                       f"({self.baseline.wall_seconds:.0f} s, {self.baseline.n_fits} fits). The limit is "
                       f"{self.limit:g} times (Requirement 32.5). The analysis is halted.")
            self.gate.halt(gate_id, list(GATE_OPTIONS), context, on=self.on)  # always raises
        return ratio

    # -- measurement --------------------------------------------------------------------
    def record(self, name: str, wall_seconds: float, fits: int) -> LedgerEntry:
        """Store the measured wall time and fit count beside the projection (if any)."""
        entry = self.entries.get(name) or LedgerEntry(name, 0, 0.0, 0.0)
        self.entries[name] = entry
        entry.fits_measured = int(fits)
        entry.wall_seconds_measured = round(float(wall_seconds), 3)
        entry.ratio_measured = round(float(wall_seconds) / self.baseline.wall_seconds, ndigits=4)
        return entry

    @contextmanager
    def measure(self, name: str, fits: int) -> Iterator[None]:
        t0 = time.perf_counter()
        try:
            yield
        finally:
            self.record(name, time.perf_counter() - t0, fits)

    # -- export -------------------------------------------------------------------------
    def to_dict(self) -> Dict[str, Any]:
        return {
            "baseline": {**asdict(self.baseline), "seconds_per_fit": round(self.baseline.seconds_per_fit, ndigits=4)},
            "limit_ratio": self.limit,
            "ratio_definition": "projected or measured wall seconds divided by baseline wall seconds",
            "entries": [asdict(e) for e in self.entries.values()],
        }
