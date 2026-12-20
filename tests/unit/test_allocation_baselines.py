import numpy as np
import pytest

from trialshift.allocation.baselines import (
    BaselineInvalidError, BaselineProblem, coverage_only_baseline, equal_baseline,
    fairness_check, random_baseline, resolve_with_replacement, run_baselines, stratified_baseline,
)
from trialshift.allocation.validation import InvalidCostOrBudgetError

IDS = [f"c{i}" for i in range(8)]
COSTS = {i: 1.0 + (n % 3) for n, i in enumerate(IDS)}
WEIGHT = {i: 1.0 + n for n, i in enumerate(IDS)}
REGION = {i: ("N" if n < 4 else "S") for n, i in enumerate(IDS)}


def cov(sel):
    return float(sum(WEIGHT[i] for i in set(sel)))


def raw(sel):
    return float(len(set(sel)))


def problem(budget=6.0, **kw):
    d = dict(candidate_ids=IDS, costs=COSTS, budget=budget, coverage=cov, raw_coverage=raw, strata=REGION)
    d.update(kw)
    return BaselineProblem(**d)


def test_equal_and_stratified_within_budget():
    p = problem()
    e, s = equal_baseline(p), stratified_baseline(p)
    assert e["selected"][:2] == ["c0", "c1"]
    assert e["total_cost"] <= 6 and s["total_cost"] <= 6
    regions = {REGION[c] for c in s["selected"]}
    assert regions == {"N", "S"}


def test_random_stats_and_seed_minimum():
    p = problem()
    r = random_baseline(p, range(100))
    arr = np.array(r["coverage_draws"])
    assert r["coverage_mean"] == pytest.approx(arr.mean())
    assert r["coverage_p5"] <= r["coverage_mean"] <= r["coverage_p95"]
    assert random_baseline(p, range(100)) == r
    with pytest.raises(BaselineInvalidError):
        random_baseline(p, range(99))


def test_coverage_only_prefers_cheap_and_is_deterministic():
    p = problem()
    a = coverage_only_baseline(p)
    assert a == coverage_only_baseline(p)
    assert a["selected"][0] == "c0"  # all raw gains equal; cheapest, lowest id first
    assert a["total_cost"] <= 6


def test_coverage_only_not_applicable_and_replacement_records_reason():
    p = problem(raw_coverage=None)
    out = run_baselines(p, range(100), replacements={"coverage_only": lambda: equal_baseline(p)})
    co = out["results"][2]
    assert co["replacement"]["replaces"] == "coverage_only"
    assert "no raw coverage" in co["replacement"]["reason"]
    assert out["decision_log_entries"][0]["invalid_baseline"] == "coverage_only"
    assert out["fairness"]["passed"]


def test_invalid_without_replacement():
    r = resolve_with_replacement("x", lambda: (_ for _ in ()).throw(BaselineInvalidError("nope")))
    assert r["status"] == "invalid" and "nope" in r["invalid_reason"]


def test_stratified_missing_strata_invalid():
    with pytest.raises(BaselineInvalidError):
        stratified_baseline(problem(strata=None))


def test_fairness_detects_violation():
    p = problem()
    bad = {"strategy": "bad", "status": "computed", "budget": 99.0, "selected": ["zzz"]}
    f = fairness_check(p, [equal_baseline(p), bad])
    assert not f["passed"] and len(f["issues"]) == 2


def test_run_baselines_shared_fingerprint_and_bad_inputs():
    out = run_baselines(problem(), range(100))
    assert out["fairness"]["passed"] and out["fairness"]["strategies"] == ["stratified", "random", "coverage_only"]
    with pytest.raises(InvalidCostOrBudgetError):
        problem(budget=0)
    with pytest.raises(InvalidCostOrBudgetError):
        problem(costs={**COSTS, "c0": -1})
