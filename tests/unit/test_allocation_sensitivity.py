import numpy as np
import pytest

from trialshift.allocation.baselines import BaselineProblem, equal_baseline
from trialshift.allocation.sensitivity import (
    build_sensitivity_grid, value_statement, validate_grid_inputs,
)
from trialshift.allocation.validation import InvalidCostOrBudgetError
from trialshift.export.evidence import EvidenceError, EvidenceLabel

IDS = [f"c{i}" for i in range(8)]
VALUE = {c: float(i + 1) for i, c in enumerate(IDS)}


def factory(cname, cval, budget):
    costs = {c: cval * (1 + (i % 3)) for i, c in enumerate(IDS)}
    return BaselineProblem(tuple(IDS), costs, budget, lambda sel: sum(VALUE[c] for c in sel))


def greedy(p):
    sel, spent = [], 0.0
    for c in sorted(IDS, key=lambda c: -VALUE[c] / p.costs[c]):
        if spent + p.costs[c] <= p.budget:
            sel.append(c)
            spent += p.costs[c]
    return {"selected": sel, "coverage": p.coverage(sel)}


STRATS = {"greedy": greedy, "equal": equal_baseline}
COSTS = {"low": 1.0, "high": 3.0}
BUDGETS = [5, 10, 20]


def test_full_grid_and_labels():
    g = build_sensitivity_grid(COSTS, BUDGETS, factory, STRATS, metric="weighted coverage", split="synthetic")
    assert g["n_combinations"] == 6 == len(g["cells"]) and g["completeness"] == 1.0
    assert all(c["cost_label"] == "hypothetical" for c in g["cells"])
    assert all(v["label"] == "hypothetical" for v in g["cost_assumptions"].values())
    for c in g["cells"]:
        assert set(c["strategies"]) == {"greedy", "equal"}
        assert c["strategies"]["greedy"]["n_selected"] is not None


def test_statements_state_metric_baseline_budget_split():
    g = build_sensitivity_grid(COSTS, BUDGETS, factory, STRATS, metric="weighted coverage", split="synthetic")
    assert len(g["value_statements"]) == 6
    s = g["value_statements"][0]
    for part in ("weighted coverage", "equal", "budget 5", "synthetic", "hypothetical"):
        assert part in s


def test_statement_rejects_roi_text():
    with pytest.raises(EvidenceError):
        value_statement("ROI coverage", "s", "low", 5, "greedy", "equal", 2.0, 1.0)
    assert "lower than" in value_statement("coverage", "s", "low", 5, "greedy", "equal", 1.0, 2.0)


@pytest.mark.parametrize("costs,budgets", [
    ({"a": 1.0}, [1, 2, 3]),                       # too few costs
    ({f"c{i}": 1.0 for i in range(6)}, [1, 2, 3]),  # too many costs
    ({"a": 1.0, "b": 0}, [1, 2, 3]),               # non-positive cost
    ({"a": 1.0, "b": None}, [1, 2, 3]),            # missing cost
    ({"a": 1.0, "b": 2.0}, [1, 2]),                # too few budgets
    ({"a": 1.0, "b": 2.0}, [1, 2, -3]),            # non-positive budget
    ({"a": 1.0, "b": 2.0}, list(range(1, 9))),     # too many budgets
])
def test_validation_before_compute(costs, budgets):
    calls = []
    def fac(*a):
        calls.append(a)
        return factory(*a)
    with pytest.raises(InvalidCostOrBudgetError):
        build_sensitivity_grid(costs, budgets, fac, STRATS)
    assert calls == []


def test_requires_primary_and_baseline():
    with pytest.raises(ValueError):
        build_sensitivity_grid(COSTS, BUDGETS, factory, {"equal": equal_baseline})
    with pytest.raises(ValueError):
        build_sensitivity_grid(COSTS, BUDGETS, factory, {"greedy": greedy})
    assert validate_grid_inputs(COSTS, BUDGETS)[1] == [5.0, 10.0, 20.0]


def test_random_style_baseline_uses_coverage_mean():
    def rnd(p):
        return {"coverage_mean": 1.0, "status": "computed"}
    g = build_sensitivity_grid(COSTS, BUDGETS, factory, {"greedy": greedy, "random": rnd})
    assert g["cells"][0]["strategies"]["random"]["coverage"] == 1.0
    assert g["cells"][0]["strategies"]["random"]["n_selected"] is None
