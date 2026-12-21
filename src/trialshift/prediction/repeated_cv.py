"""Repeated grouped folds (task 19.20; Requirement 32.1, 32.2; analysis plan A6).

Ten repetitions (seeds 301 to 310) of the original 60/20/20 split by whole location-year. The splits
come from the original ``make_grouped_split`` with only ``seeds.split`` changed (and the future-like
partition switched off, which is not used here). Models, fixed hyperparameters, calibration (tune
partition, split-conformal 80%) and metric code are the existing benchmark paths: ``build_models``,
``observed_hybrid_task``, ``fit_conformal_halfwidth`` and ``benchmark._evaluate``. Nothing is tuned.

Every split must pass the leakage checks (zero shared groups, no duplicate-aggregate link) before any
model is fitted, and a row after 2023 raises. Only environment-level aggregates are returned.
"""
from __future__ import annotations

import copy
import math
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

from trialshift.prediction import leakage_checks as lc
from trialshift.prediction import metrics as M
from trialshift.prediction.benchmark import _evaluate
from trialshift.prediction.climate_distance_error import hybrid_rho
from trialshift.prediction.models import build_models
from trialshift.prediction.splits import SplitDefinition, assign_partitions, make_grouped_split
from trialshift.prediction.tasks import observed_hybrid_task
from trialshift.revision.phase3_common import assert_no_2024

N_REPETITIONS = 10
SEEDS = tuple(range(301, 311))
#: Fixed timestamp so a split definition is a pure function of (frame, config, seed).
_FIXED_NOW = datetime(2026, 12, 21, tzinfo=timezone.utc)

METRIC_COLUMNS = [
    "repetition", "seed", "model", "role", "n_test", "n_test_envs",
    "mae_plot_pooled", "rmse_plot_pooled", "mae_equal_env",
    "wins_vs_ridge", "n_envs_compared", "hybrid_spearman",
    "coverage_80", "interval_width_mean",
]


def repetition_config(cfg: dict, seed: int) -> dict:
    """Copy of ``cfg`` with the split seed replaced; the original split method is unchanged."""
    out = copy.deepcopy(dict(cfg))
    out["seeds"] = {**cfg["seeds"], "split": int(seed)}
    split = copy.deepcopy(dict(out["split"]))
    fl = dict(split.get("future_like_holdout") or {})
    fl["enabled"] = False
    split["future_like_holdout"] = fl
    out["split"] = split
    return out


def build_repeated_splits(frame: pd.DataFrame, cfg: dict, seeds: Sequence[int] = SEEDS) -> List[SplitDefinition]:
    """One grouped split per seed, each checked for leakage. Raises on a 2024 row or a failed check."""
    assert_no_2024(frame, cfg["split"]["columns"]["year"])
    out: List[SplitDefinition] = []
    for seed in seeds:
        sd = make_grouped_split(frame, cfg["split"]["group_key"], repetition_config(cfg, seed), None, _FIXED_NOW)
        check_repetition_split(frame, sd)
        out.append(sd)
    return out


def check_repetition_split(frame: pd.DataFrame, sd: SplitDefinition) -> List[lc.CheckResult]:
    results = [lc.check_zero_shared_groups(sd), lc.check_duplicate_aggregate(frame, sd, "primary")]
    failed = [r.name for r in results if not r.passed]
    if failed:
        raise lc.LeakageCheckFailed(failed, results)
    return results


def run_repetition(frame: pd.DataFrame, genotype: Optional[pd.DataFrame], env_cols: List[str], cfg: dict,
                   sd: SplitDefinition, models: Sequence[Any], rep: int,
                   collect: Optional[Callable[..., None]] = None) -> List[Dict[str, Any]]:
    """Fit every model on train, calibrate on tune, read test once. Returns one aggregate row per model.

    ``collect(tag, sd, test_idx, model_name, pred, halfwidth)`` is an optional in-memory hook for the
    out-of-fold predictions (task 19.27); nothing is written by it."""
    cols = cfg["split"]["columns"]
    target, hy, ly = cfg["target"], cols["hybrid"], cols["location_year"]
    check_repetition_split(frame, sd)
    task = observed_hybrid_task(frame, sd, "primary")
    part = assign_partitions(frame, sd, "primary")
    train_idx, tune_idx = frame.index[part == "train"], frame.index[part == "tune"]
    test_idx = pd.Index(task.test_index)
    y = frame[target]
    per_model: Dict[str, Dict[str, Any]] = {}
    for model in models:
        m = copy.deepcopy(model).fit(frame, genotype, train_idx)
        half = M.fit_conformal_halfwidth(y.loc[tune_idx].to_numpy(), m.predict(frame, genotype, tune_idx))
        pred = pd.Series(m.predict(frame, genotype, test_idx), index=test_idx)
        if collect is not None:
            collect(f"rep{rep:02d}", sd, test_idx, model.name, pred, float(half))
        ev, env_rows, _ = _evaluate(frame, test_idx, pred, y, half, ly)
        recs = pd.DataFrame({"Env": frame.loc[test_idx, ly].to_numpy(), "Hybrid": frame.loc[test_idx, hy].to_numpy(),
                             "y_true": y.loc[test_idx].to_numpy(), f"pred_{model.name}": pred.to_numpy()})
        rho = hybrid_rho(recs, [model.name])[f"rho_{model.name}"]
        per_model[model.name] = {
            "model": model, "ev": ev, "env_mae": {r["env"]: r["mae"] for r in env_rows},
            "rho": float(rho.mean()) if rho.notna().any() else float("nan")}
    base = next((n for n, v in per_model.items() if v["model"].role == "baseline"), None)
    rows: List[Dict[str, Any]] = []
    for name, v in per_model.items():
        ev = v["ev"]
        wins = n_cmp = None
        if base is not None and name != base:
            b = per_model[base]["env_mae"]
            common = [e for e in v["env_mae"] if e in b]
            n_cmp = len(common)
            wins = int(sum(v["env_mae"][e] < b[e] for e in common))
        rows.append({
            "repetition": rep, "seed": int(sd.seed), "model": name, "role": v["model"].role,
            "n_test": ev["n_test"], "n_test_envs": ev["n_test_envs"],
            "mae_plot_pooled": ev["mae"], "rmse_plot_pooled": ev["rmse"],
            "mae_equal_env": ev["mae_per_env_mean"],
            "wins_vs_ridge": wins, "n_envs_compared": n_cmp, "hybrid_spearman": v["rho"],
            "coverage_80": ev["interval_empirical_coverage"], "interval_width_mean": ev["mean_interval_width"]})
    return rows


def run_repeated_cv(frame: pd.DataFrame, genotype: Optional[pd.DataFrame], env_cols: List[str], cfg: dict,
                    seeds: Sequence[int] = SEEDS, collect: Optional[Callable[..., None]] = None,
                    say: Optional[Callable[[str], None]] = None) -> pd.DataFrame:
    """All repetitions. Returns per-repetition, per-model environment-aggregate metrics (no plot rows)."""
    splits = build_repeated_splits(frame, cfg, seeds)  # every split passes the leakage check first
    models, _skipped = build_models(cfg, frame, env_cols, genotype, cfg["target"])
    rows: List[Dict[str, Any]] = []
    for i, sd in enumerate(splits, start=1):
        rows.extend(run_repetition(frame, genotype, env_cols, cfg, sd, models, i, collect))
        if say:
            say(f"repetition {i} of {len(splits)} done")
    return pd.DataFrame(rows, columns=METRIC_COLUMNS)


def projected_fits(n_models: int, n_repetitions: int = N_REPETITIONS) -> int:
    """Model fits for the compute ledger: one fit per model per repetition."""
    return int(n_models) * int(n_repetitions)


__all__ = ["N_REPETITIONS", "SEEDS", "METRIC_COLUMNS", "repetition_config", "build_repeated_splits",
           "check_repetition_split", "run_repetition", "run_repeated_cv", "projected_fits"]
