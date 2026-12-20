"""Budget guard every strategy output passes through (Req 12.11, 12.12)."""
from __future__ import annotations
import logging
import math
from typing import Iterable, Mapping

from trialshift.allocation.validation import InvalidCostOrBudgetError

logger = logging.getLogger(__name__)


class BudgetExceededError(ValueError):
    """Raised when an allocation costs more than its Budget_Level."""

    def __init__(self, strategy: str, budget: float, amount: float):
        self.strategy, self.budget, self.amount = strategy, budget, amount
        super().__init__(f"Strategy {strategy!r} exceeds Budget_Level {budget}: total cost {amount}")


def total_cost(selected: Iterable, unit_cost: float | Mapping | None = None) -> float:
    """Sum costs. Items are numbers, or ids looked up in a ``unit_cost`` mapping,
    or a uniform ``unit_cost`` number applied per item."""
    total = 0.0
    for item in selected:
        if isinstance(unit_cost, Mapping):
            c = unit_cost[item]
        elif unit_cost is not None:
            c = unit_cost
        else:
            c = item
        if isinstance(c, bool) or not isinstance(c, (int, float)) or not math.isfinite(c) or c < 0:
            raise InvalidCostOrBudgetError(f"Invalid cost {c!r} for selected item {item!r}")
        total += c
    return total


def within_budget(selected: Iterable, budget: float, unit_cost: float | Mapping | None = None) -> bool:
    """True iff total cost <= budget (exact equality allowed)."""
    return total_cost(selected, unit_cost) <= budget


def enforce_budget(strategy: str, selected: Iterable, budget: float, unit_cost: float | Mapping | None = None) -> float:
    """Return the total cost, or log and raise BudgetExceededError naming strategy and budget."""
    amount = total_cost(list(selected), unit_cost)
    if amount > budget:
        logger.error("Discarding allocation: strategy=%s budget=%s cost=%s", strategy, budget, amount)
        raise BudgetExceededError(strategy, budget, amount)
    return amount
