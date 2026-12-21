"""Shared Phase 3 run harness (task 19.3; Requirements 32.2, 32.6, 33.7).

One ``Phase3Run`` per analysis:

* starts a Revision_Run from a dated ``analysis_plan.md`` (``RevisionRun.start(..., plan=...)``),
* loads project inputs the way the existing runners do and refuses any row after 2023,
* writes aggregate CSV and JSON only, through ``ExportWriter`` with a Manifest that carries one
  evidence label, and rejects record-level columns,
* checks every new split with the leakage checks,
* records projected and measured compute in the ``ComputeLedger``,
* calls ``finish()`` so the OriginalsGuard verdict is written.

No whole-file writes happen here outside ``ExportWriter`` and the Run_Record.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Dict, Iterable, Mapping, Optional, Sequence, Tuple, Union

import pandas as pd

from trialshift.config import load_config
from trialshift.decision_gate import DecisionGate, GateHalted
from trialshift.export.evidence import EvidenceError, EvidenceLabel, combine, enforce_wording, parse_label
from trialshift.export.manifest import Manifest, utc_now_iso
from trialshift.export.writer import ExportWriter
from trialshift.gap import outputs as gout
from trialshift.gap.runner import DATA_VERSION_DEMO, DATA_VERSION_REAL
from trialshift.prediction import data as D
from trialshift.prediction import leakage_checks as lc
from trialshift.revision.compute_ledger import Baseline, ComputeLedger, ComputePlan, configured_limit, load_baseline
from trialshift.revision.layout import RevisionRun

PathLike = Union[str, Path]
LAST_TRAIN_YEAR = D.LAST_TRAIN_YEAR  # 2023: no 2024 label is ever read
#: Column names that mark one row per plot, hybrid-plot or record. Matched exactly, ignoring case.
#: Environment-level and hybrid-count columns are aggregates and are allowed.
RECORD_LEVEL_COLUMNS = frozenset(
    {c.lower() for c in gout.FORBIDDEN_RECORD_FIELDS if c.lower() not in ("env", "env_id")}
    | {"record_id", "source_record_id", "plot_id", "hybrid_id", "row_id", "y_true", "y_pred", "prediction",
       "predicted_yield", "observed_yield"}
)
SOURCE = "TrialShift AI Phase 3 revision analysis (aggregates only)"
LEDGER_FILE = "compute_ledger.json"


class Label2024Error(RuntimeError):
    """A row dated after 2023 reached an analysis. 2024 labels must stay excluded."""


class RecordLevelExportError(ValueError):
    """An export would carry record-level columns or keys."""


class MissingEvidenceLabel(ValueError):
    """An export was written without a valid evidence label."""


def assert_no_2024(frame: pd.DataFrame, year_col: str) -> None:
    """Raise Label2024Error when ``frame`` holds a row after 2023."""
    if year_col not in frame.columns:
        raise KeyError(f"year column {year_col!r} not in frame")
    years = pd.to_numeric(frame[year_col], errors="coerce")
    bad = years[years > LAST_TRAIN_YEAR]
    if len(bad):
        raise Label2024Error(
            f"{len(bad)} row(s) with year above {LAST_TRAIN_YEAR} (max {int(bad.max())}); "
            "the 2024 labels must not be read")


def _json_keys(obj: Any) -> Iterable[str]:
    if isinstance(obj, Mapping):
        for k, v in obj.items():
            yield str(k)
            yield from _json_keys(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _json_keys(v)


def reject_record_level(data: Any, name: str) -> None:
    """Raise RecordLevelExportError for a table with a record-level column or a JSON with such a key."""
    if isinstance(data, pd.DataFrame):
        cols: Iterable[str] = [str(c) for c in data.columns]
    elif isinstance(data, list) and data and all(isinstance(r, Mapping) for r in data):
        cols = [str(k) for k in data[0].keys()]
    else:
        cols = list(_json_keys(data))
    bad = sorted({c for c in cols if c.lower() in RECORD_LEVEL_COLUMNS})
    if bad:
        raise RecordLevelExportError(f"{name}: record-level fields {bad} must not be exported")


def parse_labels(labels: Optional[Sequence[Union[str, EvidenceLabel]]]) -> EvidenceLabel:
    if not labels:
        raise MissingEvidenceLabel("an export needs at least one evidence label")
    try:
        return combine([parse_label(x) for x in labels])
    except EvidenceError as exc:
        raise MissingEvidenceLabel(str(exc)) from None


class Phase3Run:
    def __init__(self, run: RevisionRun, ledger: ComputeLedger, *, demo: bool, config_dir: Optional[Path]):
        self.run = run
        self.ledger = ledger
        self.demo = demo
        self.config_dir = config_dir
        self.written: list[Path] = []
        self.t0 = time.perf_counter()
        self.halted_gate: Optional[str] = None

    # -- start ---------------------------------------------------------------------------
    @classmethod
    def start(cls, root: PathLike, task: str, plan: PathLike, *, demo: bool = False,
              baseline: Optional[Baseline] = None, gate: Optional[DecisionGate] = None,
              config_dir: Optional[PathLike] = None) -> "Phase3Run":
        """Start a Revision_Run from ``plan``. A missing or undated plan raises PlanRefused."""
        root = Path(root)
        run = RevisionRun.start(root, task, plan=plan)
        try:
            baseline = baseline or load_baseline(root)
            gate = gate or DecisionGate(root / "docs" / "decision_log.md", root / "outputs" / "decision_log.jsonl")
            ledger = ComputeLedger(baseline, gate, limit=configured_limit(root))
        except BaseException as exc:
            run.record.fail(exc)
            run.record.close_logger()
            raise
        run.record.config = {**run.record.config, "demo": demo, "phase": 3}
        run.record.notes.update({"baseline_run_id": baseline.run_id})
        run.record.write()
        return cls(run, ledger, demo=demo, config_dir=Path(config_dir) if config_dir else None)

    @property
    def root(self) -> Path:
        return self.run.root

    @property
    def run_id(self) -> str:
        return self.run.record.run_id

    @property
    def out_dir(self) -> Path:
        return self.run.out_dir

    @property
    def data_version(self) -> str:
        return DATA_VERSION_DEMO if self.demo else DATA_VERSION_REAL

    # -- inputs --------------------------------------------------------------------------
    def load_prediction_inputs(self) -> Tuple[pd.DataFrame, pd.DataFrame, list, Dict[str, Any], Dict[str, Any]]:
        """Training frame, genotype table, environment columns, info and the prediction config.

        Real runs call ``build_real_dataset``, which reads only the train-only files. DEMO runs use the
        fixture. Both go through ``assert_no_2024``.
        """
        pred_cfg = load_config("prediction", self.config_dir)
        clim_cfg = load_config("climate_gap", self.config_dir)
        if self.demo:
            pred_cfg = D.demo_config(pred_cfg)
            frame, geno, env_cols, info = D.build_demo_dataset(pred_cfg, clim_cfg)
        else:
            for p in D.input_paths(self.root).values():
                if p.is_file():
                    self.run.record.add_input(p)
            frame, geno, env_cols, info = D.build_real_dataset(self.root, pred_cfg, clim_cfg)
        assert_no_2024(frame, pred_cfg["split"]["columns"]["year"])
        return frame, geno, env_cols, info, pred_cfg

    # -- leakage -------------------------------------------------------------------------
    def check_split(self, sd: Any, frame: pd.DataFrame, partition: str = "primary", label: str = "split") -> None:
        """Run the split-level leakage checks. Raises LeakageCheckFailed; results go in the Run_Record."""
        results = [lc.check_zero_shared_groups(sd), lc.check_duplicate_aggregate(frame, sd, partition)]
        store = self.run.record.notes.setdefault("phase3_split_checks", {})
        store[label] = [r.to_dict() for r in results]
        failed = [r.name for r in results if not r.passed]
        if failed:
            raise lc.LeakageCheckFailed(failed, results)

    # -- compute -------------------------------------------------------------------------
    def project(self, plan: ComputePlan) -> float:
        """Project compute before the analysis. A ratio above 4 raises GateHalted."""
        try:
            return self.ledger.project(plan)
        except GateHalted as exc:
            self.halted_gate = exc.gate_id
            raise

    def measure(self, name: str, fits: int):
        return self.ledger.measure(name, fits)

    # -- exports -------------------------------------------------------------------------
    def manifest(self, labels: Sequence[Union[str, EvidenceLabel]], *, units: Optional[str] = None,
                 scenario: Optional[str] = None, period: Optional[str] = None, split: Optional[str] = None,
                 sample_size: Optional[int] = None, assumptions: str = "", limitations: str = "",
                 status: str = "computed", source: str = SOURCE) -> Manifest:
        label = parse_labels(labels)
        enforce_wording(assumptions, label)
        enforce_wording(limitations, label)
        return Manifest(
            run_id=self.run_id, generated_at=utc_now_iso(), source=source, data_version=self.data_version,
            evidence_type=label.value, units=units, scenario=scenario, period=period, split=split,
            sample_size=sample_size, assumptions=assumptions or None, limitations=limitations or None,
            status=status)

    def write(self, data: Any, name: str, labels: Optional[Sequence[Union[str, EvidenceLabel]]], *,
              units: Optional[str] = None, scenario: Optional[str] = None, period: Optional[str] = None,
              split: Optional[str] = None, assumptions: str = "", limitations: str = "",
              sample_size: Optional[int] = None) -> Path:
        """Write an aggregate CSV or JSON with its Manifest. Returns the data path."""
        label = parse_labels(labels)          # missing label raises before anything is written
        reject_record_level(data, name)
        if isinstance(data, pd.DataFrame):
            n = int(len(data))
            payload: Any = gout.records(data)
        else:
            n = sample_size
            payload = gout.clean(data)
        man = self.manifest([label], units=units, scenario=scenario, period=period, split=split,
                            sample_size=sample_size if sample_size is not None else n,
                            assumptions=assumptions, limitations=limitations)
        target = self.run.write_path(name)
        path, mpath = ExportWriter(self.run.record.output_dir).write(payload, man, target, is_demo=self.demo)
        for p in (path, mpath):
            self.run.record.add_output(p)
            self.written.append(p)
        return path

    # -- finish --------------------------------------------------------------------------
    def finish(self) -> Dict[str, Any]:
        """Write the compute ledger, record elapsed time and call RevisionRun.finish()."""
        ledger = self.ledger.to_dict()
        self.write(ledger, LEDGER_FILE, [EvidenceLabel.OBSERVED],
                   units="seconds of wall time; ratio against the original prediction run",
                   assumptions="Wall time measured with time.perf_counter around each analysis; the baseline is "
                               "the original prediction run (log first-to-last timestamp).",
                   limitations="Run time of this machine on this day. It describes compute, not a research result.",
                   sample_size=len(ledger["entries"]))
        self.run.record.notes.update({"elapsed_seconds": round(time.perf_counter() - self.t0, 1),
                                      "compute_ledger": ledger})
        self.run.finish()
        return ledger

    def fail(self, exc: BaseException) -> None:
        if self.halted_gate:
            self.run.record.notes["halted_by_gate"] = self.halted_gate
        if self.run.record.status == "running":
            self.run.record.fail(exc)
            self.run.record.close_logger()

    def __enter__(self) -> "Phase3Run":
        return self

    def __exit__(self, et, ev, tb) -> bool:
        if ev is not None:
            self.fail(ev)
        return False
