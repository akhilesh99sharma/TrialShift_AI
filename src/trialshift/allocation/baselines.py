"""Matched-budget baselines (Req 12.8, 12.9, 12.10).

Strategies work against a common objective interface so they do not import the
greedy module: ``coverage(selected_ids) -> float`` plus per-candidate costs.
Every selection passes ``cost_guard.enforce_budget``.
"""
from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence

import numpy as np

from trialshift.allocation.cost_guard import BudgetExceededError, enforce_budget
from trialshift.allocation.validation import InvalidCostOrBudgetError

logger = logging.getLogger(__name__)

CoverageFn = Callable[[Sequence[str]], float]
MIN_RANDOM_SEEDS = 100
SUMMARY_PERCENTILES = (5, 95)  # 5th/95th percentile of the random baseline (Req 12.8)


class BaselineInvalidError(ValueError):
    """A baseline is not applicable or cannot be run under the shared constraints."""


@dataclass(frozen=True)
class BaselineProblem:
    """Shared inputs of one matched-budget comparison."""
    candidate_ids: tuple[str, ...]
    costs: Mapping[str, float]
    budget: float
    coverage: CoverageFn                      # objective used to score every strategy
    raw_coverage: CoverageFn | None = None    # Production_Weight-free objective (coverage-only)
    strata: Mapping[str, str] | None = None   # candidate_id -> stratum label
    constraints: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        ids = tuple(sorted(str(i) for i in self.candidate_ids))
        object.__setattr__(self, "candidate_ids", ids)
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate candidate ids")
        missing = [i for i in ids if i not in self.costs]
        if missing:
            raise InvalidCostOrBudgetError(f"Missing cost for candidates {missing[:5]}")
        for i in ids:
            c = self.costs[i]
            if isinstance(c, bool) or not isinstance(c, (int, float)) or not np.isfinite(c) or c <= 0:
                raise InvalidCostOrBudgetError(f"Invalid cost {c!r} for candidate {i!r}")
        b = self.budget
        if isinstance(b, bool) or not isinstance(b, (int, float)) or not np.isfinite(b) or b <= 0:
            raise InvalidCostOrBudgetError(f"Invalid budget {b!r}")


def _result(problem: BaselineProblem, name: str, selected: Sequence[str]) -> dict[str, Any]:
    sel = list(selected)
    cost = enforce_budget(name, sel, problem.budget, dict(problem.costs))
    return {"strategy": name, "selected": sel, "total_cost": cost, "budget": problem.budget,
            "coverage": float(problem.coverage(sel)), "status": "computed"}


def _fill_round_robin(problem: BaselineProblem, groups: Mapping[str, list[str]]) -> list[str]:
    """Take one affordable candidate (lowest id) from each group in turn until none fits."""
    queues = {g: list(v) for g, v in sorted(groups.items())}
    selected: list[str] = []
    spent = 0.0
    progress = True
    while progress:
        progress = False
        for g in sorted(queues):
            q = queues[g]
            while q and spent + problem.costs[q[0]] > problem.budget:
                q.pop(0)  # cannot afford the cheapest-id remaining; skip it permanently
            if q:
                cid = q.pop(0)
                selected.append(cid)
                spent += problem.costs[cid]
                progress = True
    return selected


def equal_baseline(problem: BaselineProblem) -> dict[str, Any]:
    """Equal allocation: candidates in lexicographic id order until the budget is used."""
    sel = _fill_round_robin(problem, {"all": sorted(problem.candidate_ids)})
    return _result(problem, "equal", sel)


def stratified_baseline(problem: BaselineProblem) -> dict[str, Any]:
    """Stratified: round-robin over strata (configured stratum column), lowest id first."""
    if not problem.strata:
        raise BaselineInvalidError("stratified baseline needs a stratum for every candidate")
    groups: dict[str, list[str]] = {}
    for cid in problem.candidate_ids:
        if cid not in problem.strata:
            raise BaselineInvalidError(f"candidate {cid!r} has no stratum")
        groups.setdefault(str(problem.strata[cid]), []).append(cid)
    return _result(problem, "stratified", _fill_round_robin(problem, groups))


def random_baseline(problem: BaselineProblem, seeds: Sequence[int]) -> dict[str, Any]:
    """Random selection repeated over configured seeds; mean and 5th/95th percentile."""
    seeds = list(seeds)
    if len(set(seeds)) < MIN_RANDOM_SEEDS:
        raise BaselineInvalidError(f"random baseline needs at least {MIN_RANDOM_SEEDS} distinct seeds, got {len(set(seeds))}")
    covs, draws = [], []
    for s in seeds:
        order = list(problem.candidate_ids)
        np.random.default_rng(int(s)).shuffle(order)
        sel, spent = [], 0.0
        for cid in order:
            if spent + problem.costs[cid] <= problem.budget:
                sel.append(cid)
                spent += problem.costs[cid]
        enforce_budget("random", sel, problem.budget, dict(problem.costs))
        covs.append(float(problem.coverage(sel)))
        draws.append(sel)
    arr = np.asarray(covs, dtype=float)
    return {"strategy": "random", "n_seeds": len(seeds), "seeds": [int(s) for s in seeds],
            "coverage_draws": covs, "coverage_mean": float(arr.mean()),
            "coverage_p5": float(np.percentile(arr, SUMMARY_PERCENTILES[0])), "coverage_p95": float(np.percentile(arr, SUMMARY_PERCENTILES[1])),
            "budget": problem.budget, "max_total_cost": max(
                (sum(problem.costs[c] for c in d) for d in draws), default=0.0),
            "status": "computed"}


def coverage_only_baseline(problem: BaselineProblem) -> dict[str, Any]:
    """Greedy on raw coverage gain per cost, ignoring Production_Weight.

    Ties broken by lexicographic candidate id (same rule as the main greedy).
    Result is scored with the weighted ``coverage`` objective.
    """
    if problem.raw_coverage is None:
        raise BaselineInvalidError("coverage-only baseline not applicable: no raw coverage objective")
    raw = problem.raw_coverage
    sel: list[str] = []
    spent, current = 0.0, float(raw(sel))
    remaining = list(problem.candidate_ids)
    while True:
        best, best_ratio = None, 0.0
        for cid in remaining:  # sorted -> first max wins ties
            if spent + problem.costs[cid] > problem.budget:
                continue
            ratio = (float(raw(sel + [cid])) - current) / problem.costs[cid]
            if ratio > best_ratio + 1e-15:
                best, best_ratio = cid, ratio
        if best is None:
            break
        sel.append(best)
        remaining.remove(best)
        spent += problem.costs[best]
        current = float(raw(sel))
    return _result(problem, "coverage_only", sel)


def resolve_with_replacement(name: str, run: Callable[[], dict[str, Any]],
                             replacement: Callable[[], dict[str, Any]] | None = None) -> dict[str, Any]:
    """Run a baseline; if invalid, record the reason (for the Decision_Log) and use the replacement."""
    try:
        res = run()
        res.setdefault("replacement", None)
        return res
    except (BaselineInvalidError, BudgetExceededError, InvalidCostOrBudgetError) as exc:
        reason = f"{type(exc).__name__}: {exc}"
        logger.warning("Baseline %s invalid, replacing: %s", name, reason)
        entry = {"invalid_baseline": name, "reason": reason}
        if replacement is None:
            return {"strategy": name, "status": "invalid", "replacement": None,
                    "invalid_reason": reason, "decision_log_entry": entry}
        res = replacement()
        res["replacement"] = {"replaces": name, "reason": reason}
        res["decision_log_entry"] = entry
        return res


def _fingerprint(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def fairness_check(problem: BaselineProblem, results: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Verify all strategies share costs, pool, constraints and budget (for the RunRecord)."""
    pool = set(problem.candidate_ids)
    checks = {"same_budget": True, "within_pool": True, "within_budget": True}
    issues: list[str] = []
    for r in results:
        if r.get("status") != "computed":
            continue
        name = r.get("strategy")
        if r.get("budget") != problem.budget:
            checks["same_budget"] = False
            issues.append(f"{name}: budget {r.get('budget')} != {problem.budget}")
        if "selected" in r:
            if not set(r["selected"]) <= pool:
                checks["within_pool"] = False
                issues.append(f"{name}: selects candidates outside the pool")
            if sum(problem.costs[c] for c in r["selected"] if c in problem.costs) > problem.budget:
                checks["within_budget"] = False
                issues.append(f"{name}: total cost exceeds budget")
        if "max_total_cost" in r and r["max_total_cost"] > problem.budget:
            checks["within_budget"] = False
            issues.append(f"{name}: a draw exceeds budget")
    return {
        "passed": all(checks.values()),
        "checks": checks,
        "issues": issues,
        "strategies": [r.get("strategy") for r in results],
        "shared": {
            "budget": problem.budget,
            "n_candidates": len(pool),
            "costs_sha256": _fingerprint({k: problem.costs[k] for k in problem.candidate_ids}),
            "pool_sha256": _fingerprint(list(problem.candidate_ids)),
            "constraints_sha256": _fingerprint(dict(problem.constraints)),
        },
    }


def run_baselines(problem: BaselineProblem, seeds: Sequence[int],
                  replacements: Mapping[str, Callable[[], dict[str, Any]]] | None = None) -> dict[str, Any]:
    """Run equal/stratified, random and coverage-only; return results plus the fairness check."""
    rep = dict(replacements or {})
    first = "stratified" if problem.strata else "equal"
    results = [
        resolve_with_replacement(first, (lambda: stratified_baseline(problem)) if problem.strata
                                 else (lambda: equal_baseline(problem)), rep.get(first)),
        resolve_with_replacement("random", lambda: random_baseline(problem, seeds), rep.get("random")),
        resolve_with_replacement("coverage_only", lambda: coverage_only_baseline(problem), rep.get("coverage_only")),
    ]
    return {"results": results, "fairness": fairness_check(problem, results),
            "decision_log_entries": [r["decision_log_entry"] for r in results if "decision_log_entry" in r]}
