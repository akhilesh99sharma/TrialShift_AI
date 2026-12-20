import numpy as np
import pytest

from trialshift.allocation.cost_guard import BudgetExceededError
from trialshift.allocation.greedy import (
    MissingJustificationError, build_problem, coverage, greedy_select)
from trialshift.allocation.validation import InvalidCostOrBudgetError


def _problem(objective="distance_reduction", n_c=30, n_t=60, seed=0, thr=1.0):
    rng = np.random.default_rng(seed)
    trial = rng.normal(0, 1, (10, 3))
    cand = rng.normal(0, 3, (n_c, 3))
    targ = rng.normal(0, 3, (n_t, 3))
    w = rng.random(n_t) + 0.1
    ids = [f"c{i:03d}" for i in range(n_c)]
    costs = rng.integers(1, 5, n_c).astype(float)
    return build_problem(trial, cand, targ, w, ids, costs, objective, thr)


@pytest.mark.parametrize("objective", ["distance_reduction", "threshold_share"])
def test_monotone_in_budget_and_deterministic(objective):
    p = _problem(objective)
    covs = []
    for b in [1, 3, 6, 10, 20, 40, 200]:
        r = greedy_select(p, b)
        assert r.total_cost <= b
        assert greedy_select(p, b).selected == r.selected
        covs.append(r.coverage)
    assert all(a <= b + 1e-12 for a, b in zip(covs, covs[1:]))
    assert covs[-1] > 0


def test_trace_and_gain_per_cost_nonincreasing():
    p = _problem()
    r = greedy_select(p, 30)
    assert len(r.trace) == len(r.selected)
    ratios = [s.gain_per_cost for s in r.trace]
    assert all(a >= b - 1e-12 for a, b in zip(ratios, ratios[1:]))  # diminishing returns
    assert r.trace[-1].cumulative_coverage == pytest.approx(r.coverage)


def test_tie_break_by_candidate_id():
    trial = np.array([[0.0], [10.0]])
    cand = np.array([[5.0], [5.0]])
    targ = np.array([[5.0]])
    p = build_problem(trial, cand, targ, [1.0], ["b", "a"], [1.0, 1.0])
    assert greedy_select(p, 1).selected == ["a"]


def test_stops_when_no_gain_and_budget_never_exceeded():
    trial = np.array([[0.0], [1.0]])
    p = build_problem(trial, [[0.5]], [[0.0], [1.0]], [1, 1], ["x"], [1.0])
    r = greedy_select(p, 100)
    assert r.selected == [] and r.stop_reason == "no_affordable_gain"


def test_skips_unaffordable_picks_cheaper():
    trial = np.array([[0.0], [1.0]])
    p = build_problem(trial, [[10.0], [5.0]], [[10.0], [5.0]], [1, 1], ["big", "small"], [5.0, 1.0])
    r = greedy_select(p, 2)
    assert r.selected == ["small"]


def test_invalid_costs_and_budget():
    with pytest.raises(InvalidCostOrBudgetError):
        _ = build_problem([[0.0], [1.0]], [[2.0]], [[2.0]], [1], ["a"], [0.0])
    p = _problem()
    with pytest.raises(InvalidCostOrBudgetError):
        greedy_select(p, -1)


def test_integer_optimizer_hook_gated_and_budget_enforced():
    p = _problem()
    with pytest.raises(MissingJustificationError):
        greedy_select(p, 10, integer_optimizer=lambda pr, b: [0])
    with pytest.raises(BudgetExceededError):
        greedy_select(p, 1, integer_optimizer=lambda pr, b: list(range(len(pr.costs))),
                      decision_log_justification="DL-7")
    r = greedy_select(p, 10, integer_optimizer=lambda pr, b: [int(np.argmin(pr.costs))],
                      decision_log_justification="DL-7")
    assert r.stop_reason == "integer_optimizer"
    assert r.coverage == pytest.approx(coverage(p, [int(np.argmin(p.costs))]))


def test_scales_to_thousands():
    p = _problem(n_c=2000, n_t=3000)
    r = greedy_select(p, 15)
    assert r.total_cost <= 15
