"""Prediction metrics, rank/top-k, fold summaries, conformal intervals, failures."""
from __future__ import annotations

import math
from typing import Literal

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

UNDEFINED: Literal["undefined"] = "undefined"
MIN_GROUP_RECORDS = 10
TOP_K_FRACTION = 0.1  # top-k overlap uses the top 10 percent of an environment (Req 11.6)
TARGET_COVERAGE = 0.80
CALIBRATION_TOLERANCE = 0.05
MAX_FAILURES = 10


def mae(y_true, y_pred) -> float:
    yt, yp = np.asarray(y_true, float), np.asarray(y_pred, float)
    return float(np.mean(np.abs(yt - yp)))


def rmse(y_true, y_pred) -> float:
    yt, yp = np.asarray(y_true, float), np.asarray(y_pred, float)
    return float(np.sqrt(np.mean((yt - yp) ** 2)))


def r2_or_undefined(y_true, y_pred) -> float | Literal["undefined"]:
    """R2, or "undefined" iff fewer than 2 records or zero variance (Req 11.5)."""
    yt, yp = np.asarray(y_true, float), np.asarray(y_pred, float)
    if len(yt) < 2:
        return UNDEFINED
    ss_tot = float(np.sum((yt - yt.mean()) ** 2))
    if float(np.var(yt)) == 0.0 or ss_tot == 0.0:
        return UNDEFINED
    return float(1.0 - np.sum((yt - yp) ** 2) / ss_tot)


def rank_and_topk(group: pd.DataFrame, y_true_col: str = "y_true",
                  y_pred_col: str = "y_pred") -> dict | None:
    """Spearman and top-k overlap for one environment; None if < 10 records (Req 11.6)."""
    n = len(group)
    if n < MIN_GROUP_RECORDS:
        return None
    yt = group[y_true_col].to_numpy(float)
    yp = group[y_pred_col].to_numpy(float)
    if np.ptp(yt) == 0 or np.ptp(yp) == 0:
        rho = float("nan")
    else:
        rho = float(spearmanr(yt, yp)[0])
    k = math.ceil(TOP_K_FRACTION * n)
    true_top = set(np.argsort(-yt, kind="stable")[:k].tolist())
    pred_top = set(np.argsort(-yp, kind="stable")[:k].tolist())
    overlap = len(true_top & pred_top)
    return {"n": n, "k": k, "spearman": rho, "topk_overlap": overlap,
            "topk_precision": overlap / k}


def summarize_folds(fold_values: list[float], fold_sizes: list[int]) -> dict:
    """Mean and std across folds, with sample sizes."""
    vals = np.asarray(fold_values, float)
    return {
        "mean": float(vals.mean()) if len(vals) else float("nan"),
        "std": float(vals.std(ddof=1)) if len(vals) > 1 else 0.0,
        "n_folds": int(len(vals)),
        "fold_sizes": [int(s) for s in fold_sizes],
        "n_total": int(sum(fold_sizes)),
    }


def fit_conformal_halfwidth(y_true_tune, y_pred_tune,
                            coverage: float = TARGET_COVERAGE) -> float:
    """Split-conformal absolute-residual quantile fitted on the tuning partition."""
    res = np.abs(np.asarray(y_true_tune, float) - np.asarray(y_pred_tune, float))
    n = len(res)
    if n == 0:
        raise ValueError("tuning partition is empty")
    level = min(1.0, math.ceil((n + 1) * coverage) / n)
    return float(np.quantile(res, level, method="higher"))


def conformal_intervals(y_pred, halfwidth: float) -> tuple[np.ndarray, np.ndarray]:
    yp = np.asarray(y_pred, float)
    return yp - halfwidth, yp + halfwidth


def prediction_interval_coverage(y_true, lower, upper) -> float:
    yt = np.asarray(y_true, float)
    if len(yt) == 0:
        return float("nan")
    inside = (yt >= np.asarray(lower, float)) & (yt <= np.asarray(upper, float))
    return float(inside.mean())


def is_calibrated(coverage: float) -> bool:
    if coverage is None or math.isnan(coverage):
        return False
    return abs(coverage - TARGET_COVERAGE) <= CALIBRATION_TOLERANCE + 1e-12


def top_failures(residuals: pd.DataFrame, n: int = MAX_FAILURES,
                 error_col: str | None = None) -> pd.DataFrame:
    """Return min(n, len, 10) rows with the largest absolute error (Req 11.12)."""
    n = min(n, MAX_FAILURES, len(residuals))
    if error_col is None:
        if "residual" in residuals.columns:
            err = residuals["residual"].abs()
        else:
            err = (residuals["y_true"] - residuals["y_pred"]).abs()
    else:
        err = residuals[error_col].abs()
    order = err.sort_values(ascending=False, kind="stable").index[:n]
    out = residuals.loc[order].copy()
    out["abs_error"] = err.loc[order]
    return out
