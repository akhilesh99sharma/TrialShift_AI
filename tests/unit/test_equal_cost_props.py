"""Property tests for the equal-cost study (task 4.6, W1.21; Req 6.1, 6.2, 6.3, 6.4, 6.6).
Synthetic problems built with ``forward.build_pathway`` plus the DEMO fixture."""
import dataclasses

import numpy as np
import pandas as pd
import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from trialshift.allocation import forward as fw
from trialshift.allocation.baselines import MIN_RANDOM_SEEDS
from trialshift.allocation.greedy import greedy_select

SEEDS = list(range(MIN_RANDOM_SEEDS))
COVS = ["a", "b"]
SET = settings(max_examples=12, deadline=None, suppress_health_check=list(HealthCheck))


@st.composite
def pathways(draw):
    n = draw(st.integers(3, 8))
    coord = st.floats(-3, 3, allow_nan=False, allow_infinity=False)
    pts = draw(st.lists(st.tuples(coord, coord), min_size=n, max_size=n, unique=True))
    ntrial = draw(st.integers(2, 5))
    trial = np.array(draw(st.lists(st.tuples(coord, coord), min_size=ntrial, max_size=ntrial)), dtype=float)
    ids = [f"C{i:02d}" for i in range(n)]
    ens = pd.DataFrame({"region_id": ids, "a": [p[0] for p in pts], "b": [p[1] for p in pts]})
    w = draw(st.lists(st.floats(0.1, 10), min_size=n, max_size=n))
    raw = {i: v for i, v in zip(ids, w)}
    state = {i: ("S1" if j % 2 else "S2") for j, i in enumerate(ids)}
    return fw.build_pathway("p", ens, trial, COVS, raw, state)


def _demo_pathway():
    from trialshift.config import load_config
    from trialshift.features import covariates as cov
    from trialshift.gap import inputs as gi, pipeline as pl
    from trialshift.gap.runner import _clean_weights
    cfg = load_config("climate_gap")
    covs = cov.covariate_settings(cfg)["covariates"]
    inp = gi.load_demo()
    tables = pl.build_tables(inp, cfg)
    state_of = dict(zip(inp.regions["region_id"], inp.regions["state"]))
    studies = fw.build_studies(tables, covs, _clean_weights(inp.regions), state_of)
    return studies[sorted(studies)[0]]


@pytest.fixture(scope="module")
def demo_pw():
    return _demo_pathway()


def _check_p5(pw, ks):
    cells = fw.run_equal_cost(pw, ks, SEEDS)
    n_pool = len(pw.ids)
    for r in fw.equal_cost_rows(pw, cells, "r"):
        c = cells[r["k"]]
        if r["strategy"] == "greedy":
            sel = c.greedy.selected
        elif r["strategy"] == "random":
            sel = None
            assert c.by_name["random"]["max_total_cost"] <= r["k"]  # every draw within k unit-cost sites
        else:
            sel = c.by_name[r["strategy"]]["selected"]
        if sel is not None:
            assert len(set(sel)) == len(sel) and set(sel) <= set(pw.ids)
        if r["meets_k"]:
            assert r["n_selected"] == r["k"] and r["shortfall_reason"] == ""
        else:
            assert r["shortfall_reason"]
        if r["k"] <= n_pool and r["strategy"] == "random":
            assert r["meets_k"]


def _check_p6(pw, ks):
    cells = fw.run_equal_cost(pw, ks, SEEDS)
    unit = dataclasses.replace(pw.problem, costs=np.ones(len(pw.ids)))
    for k, c in cells.items():
        direct = greedy_select(unit, float(k))
        assert c.greedy.selected == direct.selected
        assert c.greedy.coverage == pytest.approx(direct.coverage)
        assert c.problem.candidate_ids == pw.problem.candidate_ids
        assert np.array_equal(c.problem.weights, pw.problem.weights)
        assert np.array_equal(c.problem.base_distance, pw.problem.base_distance)


def _check_p7(pw, ks):
    cells = fw.run_equal_cost(pw, ks, SEEDS)
    ks = sorted(cells)
    # Hypothesis generates distances up to ~9e15 (> 2**52) where one float64 ulp is >= 0.5, so a fixed
    # 1e-12 absolute slack is below rounding noise (the mean of draws can land 1 ulp outside p5/p95).
    # Scale-aware tolerance: 1e-12 relative to the largest distance (min 1.0). Allocation code unchanged.
    scale = max(1.0, float(np.max(pw.problem.cand_distance)), float(np.max(pw.problem.base_distance)))
    tol = 1e-12 * scale
    for c in cells.values():
        gains = [s.gain for s in c.greedy.trace]
        assert all(x >= y - tol for x, y in zip(gains, gains[1:]))
        r = c.by_name["random"]
        assert r["n_seeds"] >= 100
        assert r["coverage_p5"] <= r["coverage_mean"] + tol <= r["coverage_p95"] + 2 * tol
    for a, b in zip(ks, ks[1:]):
        sa, sb = cells[a].greedy.selected, cells[b].greedy.selected
        assert sb[:len(sa)] == sa
        assert cells[a].greedy.coverage <= cells[b].greedy.coverage + tol


@SET
@given(pathways(), st.data())
def test_property5_distinct_k_or_shortfall(pw, data):
    # Property 5: Every comparator has exactly k distinct sites or a recorded shortfall
    ks = data.draw(st.lists(st.integers(1, len(pw.ids) + 2), min_size=1, max_size=3, unique=True))
    _check_p5(pw, ks)


@SET
@given(pathways(), st.data())
def test_property6_unit_cost_cell_equals_direct_greedy(pw, data):
    # Property 6: A unit-cost cell equals direct greedy selection
    ks = data.draw(st.lists(st.integers(1, len(pw.ids)), min_size=1, max_size=3, unique=True))
    _check_p6(pw, ks)


@SET
@given(pathways())
def test_property7_greedy_consistent_in_k(pw):
    # Property 7: Equal-cost greedy results are consistent in k
    _check_p7(pw, list(range(1, min(len(pw.ids), 5) + 1)))


def test_property5_demo(demo_pw):
    # Property 5 (DEMO fixture)
    _check_p5(demo_pw, [1, 2, 3, len(demo_pw.ids) + 1])


def test_property6_demo(demo_pw):
    # Property 6 (DEMO fixture)
    _check_p6(demo_pw, [1, 2, 3])


def test_property7_demo(demo_pw):
    # Property 7 (DEMO fixture)
    _check_p7(demo_pw, [1, 2, 3, 4])
