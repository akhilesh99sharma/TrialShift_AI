"""Prediction_Task definitions built from one Split_Definition (Requirements 9.1, 9.6-9.8, 11.10).

* observed-hybrid task: test hybrids all appear in the training set; test location-years
  are absent from it (guaranteed by the grouped split).
* new-hybrid task: test hybrids have no record in the training set. Skipped, with a logged
  reason, when the hybrid-disjoint test set is below the configured minimum.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from trialshift.prediction.splits import (
    DEFAULT_COLUMNS,
    TASKS_FILENAME,
    SplitDefinition,
    assign_partitions,
    utc_now_iso,
)

log = logging.getLogger(__name__)


@dataclass
class PredictionTask:
    name: str
    partition: str  # "primary" or "future_like"
    train_index: list
    tune_index: list
    test_index: list
    n_train: int = 0
    n_tune: int = 0
    n_test: int = 0
    n_test_hybrids: int = 0

    def __post_init__(self) -> None:
        self.n_train, self.n_tune, self.n_test = len(self.train_index), len(self.tune_index), len(self.test_index)

    def definition(self) -> dict[str, Any]:
        d = asdict(self)
        for k in ("train_index", "tune_index", "test_index"):
            d.pop(k)
        return d


def _hybrid_col(split: SplitDefinition) -> str:
    return (split.columns or DEFAULT_COLUMNS)["hybrid"]


def observed_hybrid_task(frame: pd.DataFrame, split: SplitDefinition, partition: str = "primary") -> PredictionTask:
    """Previously observed hybrids in new environments."""
    part = assign_partitions(frame, split, partition)
    h = frame[_hybrid_col(split)]
    train_h = set(h[part == "train"])
    keep_test = (part == "test") & h.isin(train_h)
    task = PredictionTask(
        name="observed_hybrid", partition=partition,
        train_index=list(frame.index[part == "train"]),
        tune_index=list(frame.index[part == "tune"]),
        test_index=list(frame.index[keep_test]),
    )
    task.n_test_hybrids = int(h[keep_test].nunique())
    return task


def new_hybrid_task(
    frame: pd.DataFrame,
    split: SplitDefinition,
    min_hybrids: int,
    min_records: int,
    partition: str = "primary",
    skip_log: list[str] | None = None,
) -> PredictionTask | None:
    """New hybrids; returns None (reason appended to ``skip_log`` and logged) when unsupported."""
    reason = None
    col = _hybrid_col(split)
    if col not in frame.columns or frame[col].isna().all():
        reason = f"genotype information unavailable (column '{col}')"
    else:
        part = assign_partitions(frame, split, partition)
        h = frame[col]
        train_h = set(h[part == "train"])
        test_mask = (part == "test") & ~h.isin(train_h)
        n_h, n_r = int(h[test_mask].nunique()), int(test_mask.sum())
        if n_h < min_hybrids or n_r < min_records:
            reason = (f"hybrid-disjoint test set has {n_h} hybrids / {n_r} records, below configured "
                      f"minimum {min_hybrids} hybrids / {min_records} records")
    if reason:
        log.warning("new_hybrid task skipped: %s", reason)
        if skip_log is not None:
            skip_log.append(reason)
        return None
    task = PredictionTask(
        name="new_hybrid", partition=partition,
        train_index=list(frame.index[part == "train"]),
        tune_index=list(frame.index[part == "tune"]),
        test_index=list(frame.index[test_mask]),
    )
    task.n_test_hybrids = n_h
    return task


def build_tasks(
    frame: pd.DataFrame, split: SplitDefinition, cfg: dict, outputs_dir: Path | str | None = None
) -> tuple[list[PredictionTask], dict[str, Any]]:
    """Build every supported task (primary, plus future_like when the split has one).

    Returns the tasks and the definition document, which is written (timestamped) to
    ``<outputs_dir>/task_definitions.json`` when ``outputs_dir`` is given. Skipped tasks are
    listed with their reason and carry no metrics.
    """
    nh = cfg.get("new_hybrid_task", {})
    min_h, min_r = nh.get("min_hybrids", 1), nh.get("min_records", 1)
    parts = ["primary"] + (["future_like"] if split.future_like is not None else [])
    tasks: list[PredictionTask] = []
    skipped: list[dict[str, str]] = []
    for p in parts:
        tasks.append(observed_hybrid_task(frame, split, p))
        reasons: list[str] = []
        t = new_hybrid_task(frame, split, min_h, min_r, p, reasons)
        if t is not None:
            tasks.append(t)
        else:
            skipped.append({"task": "new_hybrid", "partition": p, "reason": reasons[0], "status": "not evaluated"})
    if split.future_like is None:
        skipped.append({"task": "future_like_holdout", "partition": "future_like",
                        "reason": split.future_like_skipped_reason or "unavailable", "status": "not evaluated"})
    doc = {
        "split_id": split.split_id,
        "created_at": utc_now_iso(),
        "tasks": [t.definition() for t in tasks],
        "skipped": skipped,
    }
    if outputs_dir is not None:
        out = Path(outputs_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / TASKS_FILENAME).write_text(json.dumps(doc, indent=2, sort_keys=True), encoding="utf-8")
    return tasks, doc
