"""Unit tests for forward.run_equal_cost and the equal-cost row builders (task 4.3, Req 6.2-6.6), DEMO fixture."""
import pytest
from trialshift.allocation import forward as fw
from trialshift.allocation.baselines import MIN_RANDOM_SEEDS
from trialshift.config import load_config
from trialshift.features import baseline as bl
from trialshift.features import covariates as cov
from trialshift.gap import inputs as gi
from trialshift.gap import pipeline as pl
from trialshift.gap.runner import _clean_weights

SEEDS = list(range(MIN_RANDOM_SEEDS))
COMPARISON_COLS = ["run_id", "mode", "pathway", "cost_assumption", "cost_value", "cost_label", "k", "strategy",
                   "n_selected", "meets_k", "shortfall_reason", "coverage", "coverage_p5", "coverage_p95",
                   "n_seeds", "baseline_weighted_distance", "coverage_fraction_of_baseline_distance",
                   "greedy_minus_strategy", "fairness_passed", "status"]
SELECTION_COLS = ["run_id", "mode", "pathway", "cost_assumption", "k", "step", "region_id", "region_name", "state",
                  "lat", "lon", "marginal_gain", "cumulative_coverage", "label", "operational_status"]


@pytest.fixture(scope="module")
def demo():
    gap_cfg = load_config("climate_gap")
    covs = cov.covariate_settings(gap_cfg)["covariates"]
    inp = gi.load_demo()
    tables = pl.build_tables(inp, gap_cfg)
    regions = inp.regions
    state_of = dict(zip(regions["region_id"], regions["state"]))
    studies = fw.build_studies(tables, covs, _clean_weights(regions), state_of)
    pw = studies[sorted(studies)[0]]
    return pw, regions


def test_cells_are_unit_cost_with_budget_k(demo):
    pw, _ = demo
    cells = fw.run_equal_cost(pw, [1, 2, 5], SEEDS)
    assert sorted(cells) == [1, 2, 5]
    for k, c in cells.items():
        assert (c.cname, c.cval, c.budget) == ("unit", 1.0, float(k))
        assert set(c.costs.values()) == {1.0}


def test_comparison_rows_schema_and_exact_k(demo):
    pw, _ = demo
    ks = [1, 2, 5]
    rows = fw.equal_cost_rows(pw, fw.run_equal_cost(pw, ks, SEEDS), "run-x")
    assert len(rows) == len(ks) * 4
    assert {tuple(r) for r in rows} == {tuple(COMPARISON_COLS)}
    assert {r["strategy"] for r in rows} == {"greedy", "stratified", "random", "coverage_only"}
    for r in rows:
        assert r["run_id"] == "run-x" and r["cost_assumption"] == "unit" and r["cost_value"] == 1.0
        assert r["meets_k"] == (r["n_selected"] == r["k"])
        if r["meets_k"]:
            assert r["shortfall_reason"] == ""
        else:
            assert r["shortfall_reason"]
        if r["strategy"] == "random":
            assert r["n_selected"] == r["k"] and r["n_seeds"] == len(SEEDS)
            assert r["coverage_p5"] <= r["coverage"] <= r["coverage_p95"]
        else:
            assert r["coverage_p5"] is None and r["n_seeds"] is None


def test_stratified_and_random_select_exactly_k_distinct(demo):
    pw, _ = demo
    cells = fw.run_equal_cost(pw, [3], SEEDS)
    c = cells[3]
    sel = c.by_name["stratified"]["selected"]
    assert len(sel) == 3 == len(set(sel))


def test_shortfall_recorded_when_greedy_stops_early(demo):
    pw, _ = demo
    k = len(pw.ids)
    cells = fw.run_equal_cost(pw, [k], SEEDS)
    rows = {r["strategy"]: r for r in fw.equal_cost_rows(pw, cells, "r")}
    g = rows["greedy"]
    assert g["meets_k"] == (len(cells[k].greedy.selected) == k)
    if not g["meets_k"]:
        assert g["shortfall_reason"] == "no_affordable_gain"
    assert rows["stratified"]["meets_k"] and rows["random"]["meets_k"]


def test_selection_rows_order_and_gain(demo):
    pw, regions = demo
    cells = fw.run_equal_cost(pw, [1, 5], SEEDS)
    rows = fw.equal_cost_selection_rows(pw, cells, regions, "run-x", "SIMULATED", "hypothetical")
    assert rows and {tuple(r) for r in rows} == {tuple(SELECTION_COLS)}
    for k, c in cells.items():
        mine = [r for r in rows if r["k"] == k]
        assert [r["step"] for r in mine] == list(range(1, len(mine) + 1))
        assert [r["region_id"] for r in mine] == list(c.greedy.selected)
        assert len(mine) <= k
        assert all(r["marginal_gain"] > 0 for r in mine)
        assert all(r["label"] == "SIMULATED" and r["operational_status"] == "hypothetical" for r in mine)
    # greedy order is prefix-stable across k under unit costs
    k1 = [r["region_id"] for r in rows if r["k"] == 1]
    k5 = [r["region_id"] for r in rows if r["k"] == 5]
    assert k5[:len(k1)] == k1


# ---- task 4.4: overlap and first-pick beneficiaries (Properties 8 and 9, Req 5.6, 6.8) ----
import numpy as np
import pandas as pd
from hypothesis import given, settings, strategies as st


@settings(max_examples=100, deadline=None)
@given(st.data())
def test_property_8_overlap_bounded(data):
    n = data.draw(st.integers(1, 30))
    k = data.draw(st.integers(1, n))
    pool = [f"c{i}" for i in range(n)]
    a = data.draw(st.lists(st.sampled_from(pool), min_size=k, max_size=k, unique=True))
    b = data.draw(st.lists(st.sampled_from(pool), min_size=k, max_size=k, unique=True))
    o = fw.overlap(a, b)
    assert 0 <= o["shared"] <= k and o["k"] == k and 0.0 <= o["jaccard"] <= 1.0
    assert o == fw.overlap(b, a)
    assert fw.overlap(a, a)["shared"] == k and fw.overlap(a, a)["jaccard"] == 1.0


def test_displayed_low_cost_set_rule():
    rows = []
    for cname, budget, ids in [("high", 3.0, ["a", "b"]), ("low", 5.0, ["c", "d"]), ("low", 2.0, ["e", "f"]),
                               ("low", 9.0, ["g", "h", "i"])]:
        rows += [{"pathway": "p", "cost_assumption": cname, "budget": budget, "step": s + 1, "region_id": i}
                 for s, i in enumerate(ids)]
    df = pd.DataFrame(rows)
    assert fw.displayed_low_cost_set(df, "p", 2, ["low", "high"]) == ["e", "f"]
    assert fw.displayed_low_cost_set(df, "p", 2, ["high", "low"]) == ["a", "b"]
    assert fw.displayed_low_cost_set(df, "p", 3, []) == ["g", "h", "i"]
    assert fw.displayed_low_cost_set(df, "p", 4, ["low"]) is None
    assert fw.displayed_low_cost_set(df, "q", 2, ["low"]) is None


def _synthetic_study(rng, n_cand, n_targ):
    from trialshift.allocation.greedy import CoverageProblem
    ids = tuple(f"c{i}" for i in range(n_cand))
    base = rng.uniform(0.5, 3.0, n_targ)
    w = rng.uniform(0.1, 1.0, n_targ)
    w = w / w.sum()
    p = CoverageProblem(ids, np.ones(n_cand), w, base, rng.uniform(0.0, 3.5, (n_cand, n_targ)))
    pw = fw.PathwayStudy("p", ids, pd.DataFrame({"region_id": ids}), p, p, {i: "S" for i in ids},
                         float(w @ base), {i: j for j, i in enumerate(ids)}, n_targ)
    regions = pd.DataFrame({"region_id": ids, "region_name": ids, "state": "S",
                            "production_mg": [1.0] * n_targ + [np.nan] * (n_cand - n_targ)})
    return pw, regions


@settings(max_examples=100, deadline=None)
@given(seed=st.integers(0, 10_000), n_targ=st.integers(1, 12), extra=st.integers(0, 5), top_n=st.integers(0, 15))
def test_property_9_beneficiaries_sum_to_marginal_gain(seed, n_targ, extra, top_n):
    from trialshift.allocation.greedy import greedy_select
    pw, regions = _synthetic_study(np.random.default_rng(seed), n_targ + extra + 1, n_targ)
    res = greedy_select(pw.problem, 1.0)
    if not res.trace:
        return
    s1 = res.trace[0]
    full = fw.first_pick_beneficiaries(pw, s1.candidate_id, regions, n_targ)
    assert abs(sum(r["weighted_reduction"] for r in full) - s1.gain) <= 1e-9
    top = fw.first_pick_beneficiaries(pw, s1.candidate_id, regions, top_n)
    vals = [r["weighted_reduction"] for r in top]
    assert len(top) == min(top_n, n_targ) and vals == sorted(vals, reverse=True)
    assert all(r["n_targets_improved"] == full[0]["n_targets_improved"] for r in top)


def test_first_pick_beneficiaries_demo_matches_step1(demo):
    pw, regions = demo
    c = fw.run_equal_cost(pw, [2], SEEDS)[2]
    s1 = c.greedy.trace[0]
    rows = fw.first_pick_beneficiaries(pw, s1.candidate_id, regions, pw.n_targets)
    assert sum(r["weighted_reduction"] for r in rows) == pytest.approx(s1.gain, abs=1e-9)
