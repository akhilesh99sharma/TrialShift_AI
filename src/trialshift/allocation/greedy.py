"""Budget-aware greedy selection on a coverage objective (Req 12.3-12.5).

Coverage of a selection S is measured against Production_Weight-weighted targets:
  * ``distance_reduction`` (default): sum_t w_t * (d0_t - min(d0_t, min_{c in S} D[c,t]))
  * ``threshold_share``: weighted share of targets brought under the Coverage_Threshold
    (relative to the share already covered by existing trials).
Both are monotone and submodular, so greedy has diminishing returns.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence

import numpy as np
from scipy.spatial.distance import cdist

from trialshift.allocation.cost_guard import enforce_budget
from trialshift.allocation.validation import InvalidCostOrBudgetError

OBJECTIVES = ("distance_reduction", "threshold_share")


class MissingJustificationError(ValueError):
    """Integer optimization requested without a Decision_Log justification."""


@dataclass(frozen=True)
class CoverageProblem:
    candidate_ids: tuple[str, ...]
    costs: np.ndarray            # (C,)
    weights: np.ndarray          # (T,) normalized to sum 1
    base_distance: np.ndarray    # (T,) existing-trial Coverage_Distance
    cand_distance: np.ndarray    # (C, T) candidate-to-target distance
    objective: str = "distance_reduction"
    threshold: float | None = None


@dataclass
class GreedyStep:
    step: int
    candidate_id: str
    cost: float
    gain: float
    gain_per_cost: float
    cumulative_cost: float
    cumulative_coverage: float


@dataclass
class GreedyResult:
    strategy: str
    budget: float
    selected: list[str]
    total_cost: float
    coverage: float
    objective: str
    trace: list[GreedyStep] = field(default_factory=list)
    stop_reason: str = ""
    seed: int | None = None


def standardize(trial_points, *others):
    """Standardize arrays with the trial-network mean/std (zero std -> 1)."""
    trial = np.asarray(trial_points, dtype=float)
    mean = trial.mean(axis=0)
    std = trial.std(axis=0)
    std = np.where(std > 0, std, 1.0)
    return tuple((np.asarray(a, dtype=float) - mean) / std for a in (trial, *others))


def build_problem(trial_points, candidate_points, target_points, weights,
                  candidate_ids: Sequence[Any], costs: Sequence[float] | Mapping[Any, float],
                  objective: str = "distance_reduction", threshold: float | None = None,
                  metric: str = "euclidean") -> CoverageProblem:
    """Standardize on the trial network, precompute distances (numpy/scipy)."""
    if objective not in OBJECTIVES:
        raise ValueError(f"objective must be one of {OBJECTIVES}")
    if objective == "threshold_share" and threshold is None:
        raise ValueError("threshold_share objective requires a threshold")
    ids = tuple(str(i) for i in candidate_ids)
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate candidate ids")
    if isinstance(costs, Mapping):
        smap = {str(k): v for k, v in costs.items()}
        cost_arr = np.array([smap[i] for i in ids], dtype=float)
    else:
        cost_arr = np.asarray(costs, dtype=float)
        if cost_arr.shape != (len(ids),):
            raise ValueError("costs length mismatch")
    if not np.all(np.isfinite(cost_arr)) or np.any(cost_arr <= 0):
        raise InvalidCostOrBudgetError("candidate costs must be positive finite numbers")
    w = np.asarray(weights, dtype=float)
    if np.any(w < 0) or not np.isfinite(w).all() or w.sum() <= 0:
        raise ValueError("weights must be non-negative with positive sum")
    w = w / w.sum()
    trial, cand, targ = standardize(trial_points, candidate_points, target_points)
    if trial.shape[0] == 0:
        raise ValueError("no trial points")
    if len(w) != targ.shape[0] or len(ids) != cand.shape[0]:
        raise ValueError("weights/candidates length mismatch")
    base = cdist(targ, trial, metric=metric).min(axis=1)
    dist = cdist(cand, targ, metric=metric)
    return CoverageProblem(ids, cost_arr, w, base, dist, objective, threshold)


def _gains(p: CoverageProblem, current: np.ndarray) -> np.ndarray:
    if p.objective == "distance_reduction":
        return np.maximum(current[None, :] - p.cand_distance, 0.0) @ p.weights
    newly = (p.cand_distance <= p.threshold) & (current > p.threshold)[None, :]
    return newly.astype(float) @ p.weights


def coverage(p: CoverageProblem, selected_idx: Sequence[int]) -> float:
    """Objective value of a selection (indices into the pool)."""
    cur = p.base_distance
    if len(selected_idx):
        cur = np.minimum(cur, p.cand_distance[list(selected_idx)].min(axis=0))
    if p.objective == "distance_reduction":
        return float(p.weights @ (p.base_distance - cur))
    return float(p.weights @ ((cur <= p.threshold).astype(float) - (p.base_distance <= p.threshold)))


def greedy_select(p: CoverageProblem, budget: float, strategy: str = "greedy",
                  seed: int | None = None, integer_optimizer: Callable[[CoverageProblem, float], Sequence[int]] | None = None,
                  decision_log_justification: str | None = None, tol: float = 1e-12) -> GreedyResult:
    """Greedy argmax of marginal gain per cost; ties broken by candidate id.

    Stops when no affordable candidate adds gain (> tol) or budget is exhausted.
    ``integer_optimizer`` (off by default) replaces greedy only when a non-empty
    Decision_Log justification is supplied; its output still passes the budget guard.
    """
    if isinstance(budget, bool) or not isinstance(budget, (int, float)) or not math.isfinite(budget) or budget <= 0:
        raise InvalidCostOrBudgetError(f"budget must be a positive number, got {budget!r}")
    order = sorted(range(len(p.candidate_ids)), key=lambda i: p.candidate_ids[i])
    cost_map = {p.candidate_ids[i]: float(p.costs[i]) for i in range(len(order))}
    chosen: list[int] = []
    trace: list[GreedyStep] = []

    if integer_optimizer is not None:
        if not (decision_log_justification and decision_log_justification.strip()):
            raise MissingJustificationError("integer optimization requires a Decision_Log justification")
        chosen = [int(i) for i in integer_optimizer(p, float(budget))]
        stop = "integer_optimizer"
    else:
        cur = p.base_distance.copy()
        spent = 0.0
        available = np.zeros(len(p.candidate_ids), bool)
        available[:] = True
        stop = "budget_exhausted"
        while True:
            afford = available & (p.costs <= budget - spent + 1e-12)
            if not afford.any():
                stop = "budget_exhausted"
                break
            ratio = np.where(afford, _gains(p, cur) / p.costs, -np.inf)
            best = ratio.max()
            gains_ok = best > tol / max(p.costs.max(), 1.0)
            if not gains_ok:
                stop = "no_affordable_gain"
                break
            ties = np.flatnonzero(ratio >= best - 1e-12 * max(1.0, abs(best)))
            i = min(ties, key=lambda k: p.candidate_ids[k])
            gain = float(ratio[i] * p.costs[i])
            spent += float(p.costs[i])
            cur = np.minimum(cur, p.cand_distance[i])
            available[i] = False
            chosen.append(int(i))
            trace.append(GreedyStep(len(trace) + 1, p.candidate_ids[i], float(p.costs[i]), gain,
                                    float(ratio[i]), spent, coverage(p, chosen)))
    ids = [p.candidate_ids[i] for i in chosen]
    total = enforce_budget(strategy, ids, budget, cost_map)
    return GreedyResult(strategy, float(budget), ids, total, coverage(p, chosen), p.objective, trace, stop, seed)
