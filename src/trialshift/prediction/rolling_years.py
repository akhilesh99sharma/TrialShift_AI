"""Rolling held-out years (task 19.22; Requirement 32.1, 32.6; analysis plan A6).

Design, per test year Y in (2021, 2022, 2023):
  * test        = whole location-years of year Y
  * calibration = whole location-years of year Y-1 (the last earlier year; conformal 80% half-width only)
  * train       = whole location-years of years < Y-1
The plan (A6) says "training on earlier years only, calibration on the last earlier year". Calibration
on Y-1 means Y-1 cannot also be a training year, otherwise the tune partition would share groups with
train. So training stops at Y-2. Both statements hold: every training year and the calibration year are
earlier than Y, and calibration is on the last earlier year.

Models, fixed hyperparameters and the conformal rule are the original run's (configs/prediction.yaml,
ridge alpha 10, genomic ridge alpha 100, HGB max_iter 200, early stopping off, 50 SVD components).
Nothing is tuned. Each year is reported separately and no pooled row across years is made.

Relation to the original future_like holdout: the 2023 rolling fold has the SAME test year (2023) as the
original future_like partition (splits.py, holdout of the most recent year) but DIFFERENT training data.
future_like trains on a random 75% of all location-years of 2014-2022 and tunes on the other 25%. The 2023
rolling fold trains on 2014-2021 only and tunes on 2022. The two results are not merged or averaged and
stay labelled separately (``fold`` = ``rolling_2023`` here, ``future_like`` there).

Leakage: every fold must pass zero shared groups, the duplicate-plot rule, year ordering (train < Y-1,
tune = Y-1, test = Y, no year overlap between partitions) and no year above 2023 (no 2024 label is read).
A failure raises before any metric is produced. Output rows are aggregates (environment level); record-level
predictions are not returned.
"""
from __future__ import annotations

import copy
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

import numpy as np
import pandas as pd

from trialshift.prediction import leakage_checks as lc
from trialshift.prediction import metrics as M
from trialshift.prediction.benchmark import _evaluate
from trialshift.prediction.models import build_models
from trialshift.prediction.splits import (
    PartitionSpec, SplitDefinition, assign_partitions, group_series, utc_now_iso,
)
from trialshift.revision.phase3_common import LAST_TRAIN_YEAR, assert_no_2024

TEST_YEARS = (2021, 2022, 2023)
FOLD_PREFIX = "rolling_"


def _cols(cfg: Mapping[str, Any]) -> Dict[str, str]:
    return dict(cfg["split"]["columns"])


def fold_frame(frame: pd.DataFrame, test_year: int, cfg: Mapping[str, Any]) -> pd.DataFrame:
    """Rows of years <= Y. Later years are dropped so they enter no partition, fit or score."""
    return frame[frame[_cols(cfg)["year"]].astype(int) <= test_year]


def rolling_split(frame: pd.DataFrame, test_year: int, cfg: Mapping[str, Any]) -> SplitDefinition:
    """SplitDefinition (primary partition) for one rolling fold: train < Y-1, tune = Y-1, test = Y."""
    cols = _cols(cfg)
    year = frame[cols["year"]].astype(int)
    assert_no_2024(frame, cols["year"])
    if test_year > LAST_TRAIN_YEAR:
        raise ValueError(f"test year {test_year} is above {LAST_TRAIN_YEAR}; no 2024 label may be used")
    groups = group_series(frame, "location_year", cols)
    parts = {"train": year < test_year - 1, "tune": year == test_year - 1, "test": year == test_year}
    spec_groups: Dict[str, List[str]] = {}
    counts: Dict[str, int] = {}
    for name, mask in parts.items():
        spec_groups[name] = sorted(set(groups[mask]))
        counts[name] = int(mask.sum())
        if counts[name] == 0:
            raise ValueError(f"rolling fold {test_year}: {name} partition is empty")
    spec = PartitionSpec(spec_groups["train"], spec_groups["tune"], spec_groups["test"],
                         counts["train"], counts["tune"], counts["test"], holdout_years=[int(test_year)])
    return SplitDefinition(
        split_id=f"{FOLD_PREFIX}{test_year}", group_key_type="location_year", seed=0,
        created_at=utc_now_iso(), primary=spec, columns=cols,
        fractions={"train": counts["train"], "tune": counts["tune"], "test": counts["test"]})


def check_rolling_fold(frame: pd.DataFrame, sd: SplitDefinition, test_year: int) -> List[lc.CheckResult]:
    """Leakage checks for one fold. Raises LeakageCheckFailed when any fails."""
    cols = sd.columns
    year = frame[cols["year"]].astype(int)
    part = assign_partitions(frame, sd, "primary")
    ys = {k: set(year[part == k]) for k in ("train", "tune", "test")}
    overlap = sorted((ys["train"] & ys["tune"]) | (ys["train"] & ys["test"]) | (ys["tune"] & ys["test"]))
    ok_order = (ys["train"] and max(ys["train"]) < test_year - 1 and ys["tune"] == {test_year - 1}
                and ys["test"] == {test_year})
    above = sorted(y for s in ys.values() for y in s if y > LAST_TRAIN_YEAR)
    year_check = lc.CheckResult(
        "rolling_year_order",
        bool(ok_order) and not overlap and not above,
        f"train years {sorted(ys['train'])}, tune {sorted(ys['tune'])}, test {sorted(ys['test'])}; "
        f"overlap {overlap}; years above {LAST_TRAIN_YEAR}: {above}",
        {"year_overlap": len(overlap), "years_above_2023": len(above)})
    results = [lc.check_zero_shared_groups(sd), lc.check_duplicate_aggregate(frame, sd, "primary"), year_check]
    failed = [r.name for r in results if not r.passed]
    if failed:
        raise lc.LeakageCheckFailed(failed, results)
    return results


def projected_fits(n_models: int, test_years: Sequence[int] = TEST_YEARS) -> int:
    """Model fits for the compute ledger: one fit per model per test year."""
    return int(n_models) * len(tuple(test_years))


def run_rolling_years(
    frame: pd.DataFrame,
    genotype: Optional[pd.DataFrame],
    env_cols: List[str],
    cfg: Mapping[str, Any],
    *,
    test_years: Sequence[int] = TEST_YEARS,
    models: Optional[list] = None,
    collect: Optional[Callable[..., None]] = None,
    say: Optional[Callable[[str], None]] = None,
) -> Dict[str, Any]:
    """Fit, calibrate and test every model for each rolling year. Returns aggregates only.

    ``metrics``: one row per (test_year, model) with plot-pooled MAE/RMSE, equal-weight per-environment MAE,
    per-environment wins against the baseline (ridge), within-environment Spearman, 80% interval coverage
    and mean width. ``environments``: one row per (test_year, model, environment). ``leakage``: check
    results per year. Years are never pooled.
    """
    cols = _cols(cfg)
    target, hy, ly = cfg["target"], cols["hybrid"], cols["location_year"]
    if models is None:
        models, _skipped = build_models(cfg, frame, env_cols, genotype, target)
    base_name = next((m.name for m in models if m.role == "baseline"), None)
    metrics: List[Dict[str, Any]] = []
    env_rows: List[Dict[str, Any]] = []
    leakage: Dict[str, Any] = {}
    for y in test_years:
        fr = fold_frame(frame, int(y), cfg)
        sd = rolling_split(fr, int(y), cfg)
        results = check_rolling_fold(fr, sd, int(y))
        leakage[str(y)] = [r.to_dict() for r in results]
        part = assign_partitions(fr, sd, "primary")
        tr, tu, te = (fr.index[part == k] for k in ("train", "tune", "test"))
        per_model: Dict[str, Dict[str, Any]] = {}
        for model in models:
            guard = lc.TestPartitionGuard(f"{FOLD_PREFIX}{y}:{model.name}")
            m = copy.deepcopy(model).fit(frame, genotype, tr)
            half = M.fit_conformal_halfwidth(frame.loc[tu, target].to_numpy(), m.predict(frame, genotype, tu))
            guard.freeze_tuning()
            y_test = frame.loc[te, target]
            pred = guard.read_test(lambda: pd.Series(m.predict(frame, genotype, te), index=te))
            if collect is not None:
                collect(f"{FOLD_PREFIX}{y}", sd, te, model.name, pred, float(half))
            ev, rows, _df = _evaluate(frame, te, pred, y_test, half, ly)
            per_model[model.name] = {"ev": ev, "rows": rows, "role": model.role, "label": model.feature_information_label}
        base_env = ({r["env"]: r["mae"] for r in per_model[base_name]["rows"]} if base_name else {})
        for name, d in per_model.items():
            ev = d["ev"]
            diffs = [(r["mae"], base_env[r["env"]]) for r in d["rows"] if r["env"] in base_env]
            wins = int(sum(a < b for a, b in diffs)) if name != base_name else None
            metrics.append({
                "fold": f"{FOLD_PREFIX}{y}", "test_year": int(y), "model": name, "role": d["role"],
                "feature_information_label": d["label"],
                "n_train": int(len(tr)), "n_tune": int(len(tu)), "n_test": ev["n_test"],
                "n_test_envs": ev["n_test_envs"],
                "mae_plot_weighted": ev["mae"], "rmse_plot_weighted": ev["rmse"],
                "mae_equal_environment": ev["mae_per_env_mean"],
                "wins_vs_baseline": wins, "n_envs_compared": len(diffs) if name != base_name else None,
                "spearman_within_env_mean": ev["spearman_within_env_mean"],
                "topk_precision_mean": ev["topk_precision_mean"],
                "interval_empirical_coverage": ev["interval_empirical_coverage"],
                "mean_interval_width": ev["mean_interval_width"],
                "leakage_checks_passed": True})
            for r in d["rows"]:
                env_rows.append({"fold": f"{FOLD_PREFIX}{y}", "test_year": int(y), "model": name,
                                 "environment": r["env"], "n_records": r["n"], "mae": r["mae"]})
        if say:
            say(f"rolling year {y} done")
    return {"metrics": metrics, "environments": env_rows, "leakage": leakage,
            "projected_fits": projected_fits(len(models), test_years), "n_models": len(models)}


__all__ = ["TEST_YEARS", "fold_frame", "rolling_split", "check_rolling_fold", "projected_fits", "run_rolling_years"]
