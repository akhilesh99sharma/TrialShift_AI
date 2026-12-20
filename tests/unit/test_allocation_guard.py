import re
import pytest
from hypothesis import given, strategies as st
from trialshift.allocation import candidate_pool
from trialshift.allocation.cost_guard import BudgetExceededError, enforce_budget, within_budget
from trialshift.allocation.validation import (
    InvalidCostOrBudgetError, InvalidDecisionUnitError, validate_budgets, validate_costs_and_budgets)


def test_single_unit_ok_and_recorded():
    cands = [{"candidate_id": "b", "x": 1}, {"candidate_id": "a", "x": None}, {"candidate_id": "c", "x": 2}]
    pool = candidate_pool.build("site_year", {"rule": "has_x", "required_fields": ["x"]}, cands)
    assert pool.ids == ["b", "c"] and pool.excluded_ids == ("a",)
    assert pool.record()["decision_unit"] == "site_year" and pool.record()["feasibility_rule"] == "has_x"


@pytest.mark.parametrize("bad", [["site", "site_year"], [], None, "farm", ""])
def test_bad_decision_unit(bad):
    with pytest.raises(InvalidDecisionUnitError):
        candidate_pool.build(bad)


def test_conflict_names_units():
    with pytest.raises(InvalidDecisionUnitError, match="site_year"):
        candidate_pool.build(["site", "site_year"])


@pytest.mark.parametrize("cfg,name", [
    ({"cost_assumptions": {"low": 0}, "budget_levels": [1, 2, 3]}, "low"),
    ({"cost_assumptions": {"low": "x"}, "budget_levels": [1, 2, 3]}, "low"),
    ({"cost_assumptions": {"low": 1}, "budget_levels": [1, -2, 3]}, "budget_levels[1]"),
    ({"cost_assumptions": {"low": 1}, "budget_levels": [1, 2]}, "at least 3"),
    ({"budget_levels": [1, 2, 3]}, "cost_assumptions"),
    ({"cost_assumptions": {"low": 1}}, "budget_levels"),
])
def test_invalid_cost_or_budget(cfg, name):
    with pytest.raises(InvalidCostOrBudgetError, match=re.escape(name)):
        validate_costs_and_budgets(cfg)


def test_valid_config():
    costs, budgets = validate_costs_and_budgets({"cost_assumptions": {"low": 1.0}, "budget_levels": [5, 10, 20, 40]})
    assert costs == {"low": 1.0} and budgets == [5.0, 10.0, 20.0, 40.0]


def test_budget_guard():
    assert within_budget([1, 2], 3)
    assert not within_budget([1, 2.5], 3)
    assert within_budget(["a", "b"], 4, 2.0)
    with pytest.raises(BudgetExceededError, match="greedy"):
        enforce_budget("greedy", [2, 2], 3)
    assert enforce_budget("greedy", [1, 2], 3) == 3


@given(st.lists(st.integers(0, 50), max_size=15), st.integers(1, 300))
def test_within_budget_iff_sum(costs, budget):
    assert within_budget(costs, budget) == (sum(costs) <= budget)
