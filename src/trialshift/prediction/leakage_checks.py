"""Leakage checks (Requirements 9.5, 10.3, 10.4, 10.6, 10.7, 10.8).

Model-agnostic checks that return ``CheckResult`` (pass/fail plus detail). ``run_all`` runs
them, records the outcomes in ``RunRecord.notes['leakage_checks']`` and raises
``LeakageCheckFailed`` (naming the failing checks) so no metric is written. ``TestPartitionGuard``
enforces that the test partition is read exactly once per model, after tuning is frozen.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Iterable, Sequence

import numpy as np
import pandas as pd

from trialshift.prediction.splits import (
    SplitDefinition,
    assert_zero_shared_groups,
    duplicate_aggregate_violations,
)

NOTES_KEY = "leakage_checks"


class LeakageCheckFailed(Exception):
    """Raised when any leakage check fails; ``failed`` lists the failing check names."""

    def __init__(self, failed: Sequence[str], results: Sequence["CheckResult"] = ()) -> None:
        self.failed = list(failed)
        self.results = list(results)
        super().__init__(f"leakage check(s) failed: {', '.join(self.failed)}; no metrics written")


class TestPartitionAccessError(Exception):
    """Raised on a test-partition read before tuning is frozen or a second read."""

    __test__ = False


@dataclass
class CheckResult:
    name: str
    passed: bool
    detail: str = ""
    counts: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# --------------------------------------------------------------------------- individual checks

def check_zero_shared_groups(sd: SplitDefinition) -> CheckResult:
    name = "zero_shared_groups"
    try:
        assert_zero_shared_groups(sd)
    except AssertionError as exc:
        return CheckResult(name, False, str(exc))
    return CheckResult(name, True, "no group shared between partitions")


def _row_keys(X: pd.DataFrame) -> pd.Series:
    return pd.Series(pd.util.hash_pandas_object(X.reset_index(drop=True), index=False).values)


def check_no_test_derived_in_train(
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
    train_ids: Iterable[Any] | None = None,
    test_ids: Iterable[Any] | None = None,
    check_value_overlap: bool = True,
) -> CheckResult:
    """No test record (by id) and no test feature row (by exact values) in the training matrix."""
    name = "no_test_derived_in_train"
    problems: list[str] = []
    counts: dict[str, Any] = {}
    ids_shared = 0
    if train_ids is not None and test_ids is not None:
        ids_shared = len(set(train_ids) & set(test_ids))
    else:
        ids_shared = len(set(X_train.index) & set(X_test.index))
    counts["shared_ids"] = ids_shared
    if ids_shared:
        problems.append(f"{ids_shared} test record id(s) present in training matrix")
    shared_rows = 0
    if check_value_overlap and len(X_train) and len(X_test):
        if list(X_train.columns) != list(X_test.columns):
            problems.append("train/test feature columns differ")
        else:
            shared_rows = int(len(set(_row_keys(X_train)) & set(_row_keys(X_test))))
    counts["shared_feature_rows"] = shared_rows
    if shared_rows:
        problems.append(f"{shared_rows} test feature row(s) identical to training rows")
    return CheckResult(name, not problems, "; ".join(problems) or "training matrix holds no test-derived values", counts)


def _flatten_params(obj: Any, prefix: str = "") -> dict[str, np.ndarray]:
    """Collect fitted numeric attributes (names ending in '_') recursively from an estimator."""
    out: dict[str, np.ndarray] = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(_flatten_params(v, f"{prefix}{k}."))
        return out
    steps = getattr(obj, "steps", None)
    if steps:
        for sname, step in steps:
            out.update(_flatten_params(step, f"{prefix}{sname}."))
        return out
    attrs = getattr(obj, "__dict__", None)
    if attrs is None:
        try:
            out[prefix.rstrip(".")] = np.asarray(obj, dtype=float)
        except (TypeError, ValueError):
            pass
        return out
    for k, v in attrs.items():
        if not k.endswith("_") or k.startswith("__"):
            continue
        try:
            out[f"{prefix}{k}"] = np.asarray(v, dtype=float)
        except (TypeError, ValueError):
            continue
    return out


def check_fitted_parameter_invariance(
    fit_fn: Callable[[pd.DataFrame, pd.Series, pd.DataFrame, pd.Series], Any],
    X_train: pd.DataFrame,
    y_train: pd.Series,
    X_test: pd.DataFrame,
    y_test: pd.Series,
    params_fn: Callable[[Any], dict[str, np.ndarray]] = _flatten_params,
    shift: float = 1000.0,
    rtol: float = 1e-9,
) -> CheckResult:
    """Fitted parameters must not change when the test records are altered.

    ``fit_fn(X_train, y_train, X_test, y_test)`` runs the full fitting procedure (including
    preprocessing) and returns the fitted object. It is run on the original test records and on
    perturbed ones; any difference in the fitted parameters means test information was used.
    """
    name = "fitted_parameter_invariance"
    base = params_fn(fit_fn(X_train, y_train, X_test, y_test))
    num_cols = X_test.select_dtypes("number").columns
    Xp = X_test.copy()
    Xp[num_cols] = Xp[num_cols] + shift
    yp = y_test.iloc[::-1].reset_index(drop=True) + shift
    yp.index = y_test.index
    alt = params_fn(fit_fn(X_train, y_train, Xp, yp))
    if not base:
        return CheckResult(name, False, "no fitted numeric parameters found to compare")
    changed = sorted(
        k for k in set(base) | set(alt)
        if k not in base or k not in alt or base[k].shape != alt[k].shape
        or not np.allclose(base[k], alt[k], rtol=rtol, atol=1e-12, equal_nan=True)
    )
    return CheckResult(
        name, not changed,
        f"parameters changed with test records: {changed[:5]}" if changed else "fitted parameters invariant to test records",
        {"n_params_compared": len(base), "n_changed": len(changed)},
    )


def factory_fit_fn(factory: Callable[[], Any]) -> Callable[[pd.DataFrame, pd.Series, pd.DataFrame, pd.Series], Any]:
    """Adapter: a pipeline factory whose ``fit(X, y)`` sees training data only."""
    def _fit(X_train, y_train, X_test, y_test):  # noqa: ARG001 - test deliberately unused
        est = factory()
        est.fit(X_train, y_train)
        return est
    return _fit


def check_duplicate_aggregate(frame: pd.DataFrame, sd: SplitDefinition, partition: str = "primary") -> CheckResult:
    name = "duplicate_aggregate_rule"
    n = duplicate_aggregate_violations(frame, sd, partition)
    return CheckResult(name, n == 0, f"{n} duplicate/aggregate link(s) cross partitions", {"violations": n})


# --------------------------------------------------------------------------- orchestration

def run_all(
    record: Any,
    sd: SplitDefinition,
    frame: pd.DataFrame,
    X_train: pd.DataFrame,
    y_train: pd.Series,
    X_test: pd.DataFrame,
    y_test: pd.Series,
    fit_fn: Callable[..., Any] | None = None,
    pipeline_factory: Callable[[], Any] | None = None,
    partition: str = "primary",
    model_id: str | None = None,
) -> list[CheckResult]:
    """Run every check, record results in ``record.notes['leakage_checks']`` and raise on failure.

    Supply either ``fit_fn`` (full procedure, sees test records) or ``pipeline_factory``.
    Results (pass or fail) are recorded before raising so the record shows what failed.
    """
    if fit_fn is None:
        if pipeline_factory is None:
            raise ValueError("run_all needs fit_fn or pipeline_factory")
        fit_fn = factory_fit_fn(pipeline_factory)
    results = [
        check_zero_shared_groups(sd),
        check_no_test_derived_in_train(X_train, X_test),
        check_fitted_parameter_invariance(fit_fn, X_train, y_train, X_test, y_test),
        check_duplicate_aggregate(frame, sd, partition),
    ]
    failed = [r.name for r in results if not r.passed]
    store = record.notes.setdefault(NOTES_KEY, {})
    store[model_id or "default"] = {
        "passed": not failed,
        "failed": failed,
        "results": [r.to_dict() for r in results],
    }
    if failed:
        raise LeakageCheckFailed(failed, results)
    return results


class TestPartitionGuard:
    """Hands out the test partition once per model, and only after tuning is frozen."""

    __test__ = False

    def __init__(self, model_id: str) -> None:
        self.model_id = model_id
        self._frozen = False
        self._read = False

    @property
    def frozen(self) -> bool:
        return self._frozen

    @property
    def read(self) -> bool:
        return self._read

    def freeze_tuning(self) -> None:
        self._frozen = True

    def read_test(self, loader: Callable[[], Any]) -> Any:
        if not self._frozen:
            raise TestPartitionAccessError(f"{self.model_id}: test partition read before tuning was frozen")
        if self._read:
            raise TestPartitionAccessError(f"{self.model_id}: test partition already read once")
        self._read = True
        return loader()


__all__ = [
    "LeakageCheckFailed", "TestPartitionAccessError", "CheckResult", "TestPartitionGuard",
    "check_zero_shared_groups", "check_no_test_derived_in_train", "check_fitted_parameter_invariance",
    "check_duplicate_aggregate", "factory_fit_fn", "run_all", "NOTES_KEY",
]
