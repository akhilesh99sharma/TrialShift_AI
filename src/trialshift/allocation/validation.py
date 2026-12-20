"""Validation of Decision_Unit, costs and budget levels (Req 12.1, 12.2, 12.6, 12.7, 14.7)."""
from __future__ import annotations
import math
from typing import Any, Mapping, Sequence

ALLOWED_DECISION_UNITS = ("site", "site_year", "variety_site_test")
MIN_BUDGET_LEVELS = 3


class InvalidDecisionUnitError(ValueError):
    """Raised before any allocation when the Decision_Unit is missing, unknown or not unique."""


class InvalidCostOrBudgetError(ValueError):
    """Raised before any allocation when a cost or budget entry is invalid."""


def _positive_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(value) and value > 0


def validate_decision_unit(decision_unit: Any, allowed: Sequence[str] = ALLOWED_DECISION_UNITS) -> str:
    """Return the single configured Decision_Unit or raise InvalidDecisionUnitError."""
    if isinstance(decision_unit, (list, tuple, set, frozenset)):
        units = list(decision_unit)
        if len(units) > 1:
            raise InvalidDecisionUnitError(
                f"Exactly one Decision_Unit is required; conflicting units configured: {sorted(map(str, units))}"
            )
        if not units:
            raise InvalidDecisionUnitError("No Decision_Unit configured")
        decision_unit = units[0]
    if not isinstance(decision_unit, str) or not decision_unit:
        raise InvalidDecisionUnitError(f"Decision_Unit missing or not a string: {decision_unit!r}")
    if decision_unit not in allowed:
        raise InvalidDecisionUnitError(f"Unknown Decision_Unit {decision_unit!r}; allowed: {list(allowed)}")
    return decision_unit


def validate_costs(cost_assumptions: Any) -> dict[str, float]:
    if not isinstance(cost_assumptions, Mapping) or not cost_assumptions:
        raise InvalidCostOrBudgetError("cost_assumptions is missing or empty")
    for name, value in cost_assumptions.items():
        if not _positive_number(value):
            raise InvalidCostOrBudgetError(f"Invalid cost_assumptions entry {name!r}: {value!r} (must be a number > 0)")
    return {str(k): float(v) for k, v in cost_assumptions.items()}


def validate_budgets(budget_levels: Any, min_levels: int = MIN_BUDGET_LEVELS) -> list[float]:
    if not isinstance(budget_levels, (list, tuple)) or not budget_levels:
        raise InvalidCostOrBudgetError("budget_levels is missing or empty")
    for i, value in enumerate(budget_levels):
        if not _positive_number(value):
            raise InvalidCostOrBudgetError(f"Invalid budget_levels[{i}]: {value!r} (must be a number > 0)")
    if len(budget_levels) < min_levels:
        raise InvalidCostOrBudgetError(
            f"budget_levels has {len(budget_levels)} entries; at least {min_levels} required"
        )
    return [float(v) for v in budget_levels]


def validate_costs_and_budgets(cfg: Mapping[str, Any]) -> tuple[dict[str, float], list[float]]:
    return validate_costs(cfg.get("cost_assumptions")), validate_budgets(cfg.get("budget_levels"))
