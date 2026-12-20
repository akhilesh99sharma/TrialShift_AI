"""Cost and budget sensitivity grid (Req 14.1-14.6, 14.8).

Builds the full Cost_Assumption x Budget_Level grid. Every cost assumption is
hypothetical (no industry cost data). Value statements are only measured
coverage differences versus a matched baseline; no ROI or dollar-savings text.
"""
from __future__ import annotations

from typing import Any, Callable, Mapping, Sequence

from trialshift.allocation.validation import (
    InvalidCostOrBudgetError, validate_budgets, validate_costs,
)
from trialshift.export.evidence import EvidenceLabel, enforce_wording

MIN_COST_ASSUMPTIONS, MAX_COST_ASSUMPTIONS = 2, 5
MIN_BUDGET_LEVELS, MAX_BUDGET_LEVELS = 3, 7
COST_LABEL = "hypothetical"

# problem_factory(cost_name, cost_value, budget) -> problem passed to every strategy
ProblemFactory = Callable[[str, float, float], Any]
# strategy(problem) -> dict with "selected" (ids) and "coverage" (or "coverage_mean")
Strategy = Callable[[Any], Mapping[str, Any]]


class IncompleteGridError(ValueError):
    """The computed grid does not contain every cost x budget combination."""


def validate_grid_inputs(cost_assumptions: Any, budget_levels: Any) -> tuple[dict[str, float], list[float]]:
    """Validate before any computation: positive entries, 2-5 costs, 3-7 budgets."""
    costs = validate_costs(cost_assumptions)
    budgets = validate_budgets(budget_levels, MIN_BUDGET_LEVELS)
    if not MIN_COST_ASSUMPTIONS <= len(costs) <= MAX_COST_ASSUMPTIONS:
        raise InvalidCostOrBudgetError(
            f"{len(costs)} cost assumptions configured; {MIN_COST_ASSUMPTIONS} to {MAX_COST_ASSUMPTIONS} required")
    if len(budgets) > MAX_BUDGET_LEVELS:
        raise InvalidCostOrBudgetError(
            f"{len(budgets)} budget levels configured; {MIN_BUDGET_LEVELS} to {MAX_BUDGET_LEVELS} required")
    if len(set(budgets)) != len(budgets):
        raise InvalidCostOrBudgetError("budget_levels contains duplicates")
    return costs, budgets


def _cov(res: Mapping[str, Any]) -> float | None:
    for key in ("coverage", "coverage_mean"):
        if res.get(key) is not None:
            return float(res[key])
    return None


def value_statement(metric: str, split: str, cost_name: str, budget: float,
                    strategy: str, baseline: str, strategy_cov: float, baseline_cov: float,
                    evidence_label: EvidenceLabel = EvidenceLabel.SIMULATED) -> str:
    """Measured coverage difference vs a matched baseline; passes enforce_wording."""
    diff = strategy_cov - baseline_cov
    direction = "higher than" if diff > 0 else "lower than" if diff < 0 else "equal to"
    magnitude = "" if diff == 0 else f" by {abs(diff):.4g}"
    text = (f"Under the {COST_LABEL} cost assumption '{cost_name}' at budget {budget:g} "
            f"(split: {split}), {strategy} {metric} was {direction} the matched baseline "
            f"'{baseline}'{magnitude} ({strategy_cov:.4g} vs {baseline_cov:.4g}).")
    return enforce_wording(text, evidence_label, retrospective=True)


def build_sensitivity_grid(cost_assumptions: Mapping[str, float], budget_levels: Sequence[float],
                           problem_factory: ProblemFactory, strategies: Mapping[str, Strategy],
                           primary: str = "greedy", metric: str = "coverage",
                           split: str = "full_pool") -> dict[str, Any]:
    """Run every strategy on every (cost assumption, budget level) combination."""
    costs, budgets = validate_grid_inputs(cost_assumptions, budget_levels)
    if not strategies or primary not in strategies:
        raise ValueError(f"strategies must include the primary strategy {primary!r}")
    if len(strategies) < 2:
        raise ValueError("at least one matched baseline strategy is required besides the primary")
    if not metric or not split:
        raise ValueError("metric and split names are required for value statements")

    cells: list[dict[str, Any]] = []
    statements: list[str] = []
    for cname, cval in costs.items():
        for budget in budgets:
            problem = problem_factory(cname, cval, budget)
            per: dict[str, dict[str, Any]] = {}
            for sname, fn in strategies.items():
                res = fn(problem)
                sel = res.get("selected")
                per[sname] = {
                    "n_selected": len(sel) if sel is not None else res.get("n_selected"),
                    "coverage": _cov(res),
                    "status": res.get("status", "computed"),
                }
            cell_statements = []
            p_cov = per[primary]["coverage"]
            for sname, info in per.items():
                if sname == primary or info["status"] != "computed" or info["coverage"] is None \
                        or p_cov is None:
                    continue
                cell_statements.append(value_statement(metric, split, cname, budget, primary, sname,
                                                       p_cov, info["coverage"]))
            statements.extend(cell_statements)
            cells.append({"cost_assumption": cname, "cost_value": cval, "cost_label": COST_LABEL,
                          "budget": budget, "strategies": per, "value_statements": cell_statements})

    expected = {(c, b) for c in costs for b in budgets}
    present = {(x["cost_assumption"], x["budget"]) for x in cells}
    if present != expected or len(cells) != len(expected):
        raise IncompleteGridError(f"grid has {len(present)} of {len(expected)} combinations")
    return {
        "cost_assumptions": {k: {"value": v, "label": COST_LABEL} for k, v in costs.items()},
        "budget_levels": budgets, "primary_strategy": primary, "metric": metric, "split": split,
        "matched_baselines": [s for s in strategies if s != primary],
        "n_combinations": len(cells), "expected_combinations": len(expected),
        "completeness": 1.0, "cells": cells, "value_statements": statements,
        "evidence_label": EvidenceLabel.SIMULATED.value,
        "cost_note": "All costs are hypothetical relative units; no industry cost data is used.",
    }
