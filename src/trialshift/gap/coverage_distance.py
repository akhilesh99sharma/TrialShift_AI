"""Standardized nearest-neighbour coverage distance (Req 8.1-8.3)."""
from __future__ import annotations

import logging
from typing import Any, Mapping

import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.distance import cdist

logger = logging.getLogger(__name__)


class NoTrialDataError(ValueError):
    """Raised when no usable trial points remain; no output must be written."""


def _metric_name(metric_cfg: Any) -> str:
    if metric_cfg is None:
        return "euclidean"
    if isinstance(metric_cfg, str):
        return metric_cfg
    if isinstance(metric_cfg, Mapping):
        return str(metric_cfg.get("distance_metric", metric_cfg.get("metric", "euclidean")))
    raise TypeError("metric_cfg must be None, a string or a mapping")


def _as_2d(a: Any, name: str) -> np.ndarray:
    arr = np.asarray(a, dtype=float)
    if arr.ndim == 1:
        arr = arr.reshape(-1, 1) if arr.size else arr.reshape(0, 0)
    if arr.ndim != 2:
        raise ValueError(f"{name} must be 2-D")
    return arr


def nearest_neighbour(target_points, trial_points, metric_cfg=None) -> np.ndarray:
    """Minimum standardized distance from each target to any trial point.

    Both sets are standardized with the trial-point mean and std (zero std
    columns get scale 1). Rows with missing values are excluded from the
    computation and logged; the returned array has one entry per target row,
    NaN for excluded target rows. Raises NoTrialDataError if no trial rows
    remain.
    """
    trial = _as_2d(trial_points, "trial_points")
    target = _as_2d(target_points, "target_points")
    trial_ok = ~np.isnan(trial).any(axis=1) if trial.size else np.zeros(len(trial), bool)
    n_trial_dropped = int((~trial_ok).sum())
    if n_trial_dropped:
        logger.warning("Excluded %d trial rows with missing covariates", n_trial_dropped)
    trial = trial[trial_ok]
    if trial.shape[0] == 0:
        raise NoTrialDataError("No trial points with complete covariates; coverage distance undefined")
    if target.shape[1] != trial.shape[1]:
        raise ValueError("target and trial points must have the same number of covariates")

    mean = trial.mean(axis=0)
    std = trial.std(axis=0)
    std = np.where(std > 0, std, 1.0)

    out = np.full(target.shape[0], np.nan)
    tgt_ok = ~np.isnan(target).any(axis=1)
    n_tgt_dropped = int((~tgt_ok).sum())
    if n_tgt_dropped:
        logger.warning("Excluded %d target rows with missing covariates", n_tgt_dropped)
    if tgt_ok.any():
        t_std = (trial - mean) / std
        g_std = (target[tgt_ok] - mean) / std
        metric = _metric_name(metric_cfg)
        if metric == "euclidean":
            d, _ = cKDTree(t_std).query(g_std, k=1)
        else:
            d = cdist(g_std, t_std, metric=metric).min(axis=1)
        out[tgt_ok] = d
    return out
