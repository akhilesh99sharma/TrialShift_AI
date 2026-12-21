"""Transfer matrix, overlap and similarity columns (tasks 19.6 and 19.7). Real-data tests are read-only."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
import yaml
from trialshift.allocation import transfer as tr
ROOT = Path(__file__).resolve().parents[2]
needs_data = pytest.mark.skipif(not (ROOT / "outputs/allocation/selected_counties.csv").exists(),
                                reason="stored allocation data not present")
# ---- small known sets -------------------------------------------------------------------------
def test_jaccard_known_sets():
    assert tr.jaccard(["a", "b", "c"], ["b", "c", "d"]) == pytest.approx(0.5)
    assert tr.jaccard(["a"], ["b"]) == 0.0
    assert tr.jaccard([], []) == 1.0
    assert tr.jaccard([1, 2], ["1", "2"]) == 1.0


def test_region_overlap_uses_state_labels():
    st = {"1": "IA", "2": "IA", "3": "NE", "4": "KS"}
    assert tr.region_overlap(["1", "3"], ["2", "4"], st) == pytest.approx(1 / 3)   # {IA,NE} vs {IA,KS}
    assert tr.region_overlap(["1"], ["2"], st) == 1.0                              # different counties, same state
    assert tr.jaccard(["1"], ["2"]) == 0.0


def test_climate_similarity_identical_and_shifted():
    covs = ["x", "y"]
    trial = np.array([[0.0, 0.0], [2.0, 2.0]])           # mean 1, std 1
    ctx = tr.SimilarityContext(trial, covs, {"a": 1.0, "b": 3.0}, {})
    clim = pd.DataFrame({"region_id": ["a", "b"], "x": [0.0, 1.0], "y": [0.0, 1.0]})
    assert tr.climate_similarity(["a", "b"], clim, ["a", "b"], clim, ctx) == pytest.approx(1.0)
    shifted = clim.assign(x=clim.x + 0.5)
    assert tr.climate_similarity(["a"], clim, ["a"], shifted, ctx) == pytest.approx(0.5)


def test_non_redundant_cells_and_columns_small():
    rows = []
    for p, ids in (("p1", {"low": ["1", "2"], "medium": ["1"]}), ("p2", {"low": ["3", "4"], "medium": ["3"]})):
        for cost, lst in ids.items():
            for b in (2.0, 4.0):
                rows += [{"pathway": p, "cost_assumption": cost, "budget": b, "step": k + 1, "region_id": r}
                         for k, r in enumerate(lst if (cost == "low") == (b == 2.0) else lst)]
    plans = pd.DataFrame(rows)
    cells = tr.non_redundant_cells(plans)
    assert [c["cell"] for c in cells] == [("low", 2.0), ("medium", 2.0)] or len(cells) == 2
    assert tr.selection_overlap(plans, "low", 2.0) == {"counts": [2, 2], "shared": 0, "union": 4}


# ---- real data ---------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def real():
    from trialshift.allocation import forward as fw  # noqa: F401
    from trialshift.features.baseline import baseline_spec
    from trialshift.gap import inputs, pipeline
    from trialshift.gap.runner import _clean_weights
    gap = yaml.safe_load((ROOT / "configs/climate_gap.yaml").read_text(encoding="utf-8"))
    sp = baseline_spec(gap)
    inp = inputs.load_real(ROOT, (sp.start_year, sp.end_year))
    tables = pipeline.build_tables(inp, gap)
    covs = json.loads((ROOT / "outputs/climate_gap/summary_metrics.json").read_text(encoding="utf-8-sig"))["covariates"]
    weights = _clean_weights(inp.regions)
    state_of = dict(zip(inp.regions.region_id, inp.regions.state))
    studies = tr.build_receiving_studies(tables, covs, weights, state_of)
    plans = pd.read_csv(ROOT / "outputs/allocation/selected_counties.csv", dtype={"region_id": str})
    ctx = tr.SimilarityContext(tables.trial[covs].to_numpy(float), covs, weights, state_of)
    return {"studies": studies, "plans": plans, "ctx": ctx}


@needs_data
def test_transfer_matrix_2x2_reproduces(real):
    m = tr.transfer_matrix(real["plans"], real["studies"], [("medium", 20.0)])
    g = tr.two_by_two(m, "medium", 20.0)
    got = [g.loc["ssp245", "ssp245"], g.loc["ssp245", "ssp585"], g.loc["ssp585", "ssp245"], g.loc["ssp585", "ssp585"]]
    assert [round(v, 3) for v in got] == pytest.approx([39.600, 38.665, 35.371, 40.124], abs=1e-6)  # published to 3 decimals
    # own-pathway cells equal the stored greedy coverage fraction (stored to 6 decimals) within 1e-6
    stored = pd.read_csv(ROOT / "outputs/allocation/matched_budget_comparison.csv")
    for p in ("ssp245", "ssp585"):
        ref = stored[(stored.strategy == "greedy") & (stored.pathway == p) & (stored.cost_assumption == "medium")
                     & (stored.budget == 20)].coverage_fraction_of_baseline_distance.iloc[0]
        assert abs(g.loc[p, p] / 100 - ref) < 1e-6


@needs_data
def test_transfer_budget10_zero_overlap(real):
    ov = tr.selection_overlap(real["plans"], "low", 10.0)
    assert ov == {"counts": [10, 10], "shared": 0, "union": 20}
    m = tr.transfer_matrix(real["plans"], real["studies"], [("low", 10.0)], context=real["ctx"])
    cross = m[(m.receiving_model == "ensemble") & ~m.is_own_pathway]
    assert (cross.jaccard == 0).all() and (cross.shared_counties == 0).all() and (cross.union_counties == 20).all()
    own = m[m.is_own_pathway]
    assert (own.jaccard == 1).all() and np.allclose(own[own.receiving_model == "ensemble"].performance_change_pp, 0)


@needs_data
def test_default_matrix_covers_non_redundant_budgets_and_models(real):
    m = tr.transfer_matrix(real["plans"], real["studies"], context=real["ctx"])
    assert m.source_budget.notna().all()
    assert m[["source_cost_assumption", "source_budget"]].drop_duplicates().shape[0] == 6
    assert set(m.receiving_model) == {"ensemble", "GFDL-ESM4", "ACCESS-CM2"}
    assert len(m) == 6 * 2 * 6
    for c in ("jaccard", "region_overlap", "climate_similarity", "performance_change_pp"):
        assert m[c].notna().all()
    assert (m.label == "SIMULATED").all()


# ---- task 19.8: robust plan, omitted-model stress test, plan comparison ------------------------------
def _toy(seed=0, n=14):
    """Two pathways x two models over n counties with two covariates; trial network near the origin."""
    from trialshift.allocation import forward as fw
    rng = np.random.default_rng(seed)
    covs = ["x", "y"]
    ids = [f"{i:03d}" for i in range(n)]
    trial = rng.normal(0, 0.3, (6, 2))
    base = rng.normal(1.0, 1.0, (n, 2))
    weights = {i: float(rng.integers(1, 9)) for i in ids}
    state_of = {i: ("A" if k % 3 == 0 else "B" if k % 3 == 1 else "C") for k, i in enumerate(ids)}
    studies = {}
    tables = {}
    for p, shift in (("p1", 0.0), ("p2", 0.6)):
        per = []
        for m, tilt in (("m1", 0.0), ("m2", 0.5)):
            arr = base + shift + tilt * rng.normal(0, 1, (n, 2))
            df = pd.DataFrame({"region_id": ids, "x": arr[:, 0], "y": arr[:, 1]})
            tables[(p, m)] = df
            per.append(df.set_index("region_id")[covs])
            studies[(p, m)] = fw.build_pathway(p, df, trial, covs, weights, state_of)
        ens = pd.concat(per).groupby(level=0).mean().reset_index()
        studies[(p, "ensemble")] = fw.build_pathway(p, ens, trial, covs, weights, state_of)
    ctx = tr.SimilarityContext(trial, covs, weights, state_of)
    costs = {i: 1.0 + (k % 2) for k, i in enumerate(ids)}
    return studies, tables, ctx, costs, ids


def _cost_of(costs):
    return lambda cell: costs


def test_robust_plan_single_scenario_equals_greedy():
    studies, _t, _c, costs, _ids = _toy()
    st = studies[("p1", "m1")]
    assert tr.robust_plan([st], costs, 6.0) == tr.specific_greedy_plan(st, costs, 6.0)


def test_robust_plan_respects_budget_and_beats_random_on_mean_gain():
    studies, _t, _c, costs, _ids = _toy()
    scen = [studies[k] for k in tr.scenario_keys(studies)]
    assert len(scen) == 4
    plan = tr.robust_plan(scen, costs, 7.0)
    assert 0 < sum(costs[i] for i in plan) <= 7.0 and len(set(plan)) == len(plan)
    mean_pct = lambda ids: np.mean([tr.pct(s, ids) for s in scen])
    draws = tr.random_plans(studies[("p1", "ensemble")], costs, 7.0, range(50))
    assert mean_pct(plan) > np.mean([mean_pct(d) for d in draws])
    # the first pick maximizes the mean per-cost gain over the scenarios
    first = tr.robust_plan(scen, costs, min(costs.values()))
    single = {i: np.mean([tr.pct(s, [i]) for s in scen]) / costs[i] for i in costs}
    afford = {i: v for i, v in single.items() if costs[i] <= min(costs.values())}
    assert first == [max(sorted(afford), key=lambda i: afford[i])]


def test_comparison_fixed_costs_and_columns():
    studies, _t, _c, costs, _ids = _toy()
    cells = [("low", 6.0), ("low", 10.0)]
    df, robust = tr.robust_plan_comparison(studies, cells, _cost_of(costs), range(20))
    assert list(df.columns) == tr.COMPARISON_COLUMNS
    assert set(df.plan_type) == set(tr.PLAN_TYPES)
    scen_rows = df[df.receiving_model != "mean_over_scenarios"]
    assert (scen_rows.total_cost <= scen_rows.budget + 1e-9).all()      # every plan within the same budget
    assert (df.label == "SIMULATED").all()
    assert (df[df.plan_type.isin(["robust_fixed", "pathway_greedy"])].note != "").all()
    mean = df[(df.receiving_model == "mean_over_scenarios") & (df.source_budget == 6.0)].set_index("plan_type")
    rob_rows = df[(df.plan_type == "robust_fixed") & (df.source_budget == 6.0) & (df.receiving_model != "mean_over_scenarios")]
    assert mean.loc["robust_fixed", "plan_pct"] == pytest.approx(rob_rows.plan_pct.mean())
    assert robust[("low", 6.0)] == tr.robust_plan([studies[k] for k in tr.scenario_keys(studies)], costs, 6.0)


def test_omitted_model_plans_do_not_use_the_omitted_model():
    from trialshift.allocation import forward as fw
    studies, tables, ctx, costs, ids = _toy()
    cell = ("low", 6.0)
    before = tr.omitted_model_plans(studies, cell, _cost_of(costs), range(10), "m2", ctx)
    # replace model m2 by something very different: plans built without m2 must not change
    rng = np.random.default_rng(99)
    changed = dict(studies)
    for p in ("p1", "p2"):
        df = tables[(p, "m2")].copy()
        df[["x", "y"]] = rng.normal(5, 2, (len(df), 2))
        changed[(p, "m2")] = fw.build_pathway(p, df, ctx.trial_points, ctx.covs, ctx.weights, ctx.state_of)
    after = tr.omitted_model_plans(changed, cell, _cost_of(costs), range(10), "m2", ctx)
    assert before["robust"] == after["robust"]
    for p in ("p1", "p2"):
        assert before[p] == after[p]
    # omitting m1 instead does react to the change in m2
    other = tr.omitted_model_plans(changed, cell, _cost_of(costs), range(10), "m1", ctx)
    assert other["robust"] != before["robust"]


def test_omitted_model_stress_scores_on_the_omitted_model():
    studies, _t, ctx, costs, _ids = _toy()
    cell = ("low", 6.0)
    df = tr.omitted_model_stress(studies, [cell], _cost_of(costs), range(20), ctx)
    assert list(df.columns) == tr.STRESS_COLUMNS
    assert set(df.omitted_model) == {"m1", "m2"} and len(df) == 2 * 2 * 4
    plans = tr.omitted_model_plans(studies, cell, _cost_of(costs), range(20), "m1", ctx)
    row = df[(df.omitted_model == "m1") & (df.receiving_pathway == "p2") & (df.plan_type == "robust_fixed")].iloc[0]
    assert row.plan_pct == pytest.approx(tr.pct(studies[("p2", "m1")], plans["robust"]))
    spec = df[(df.omitted_model == "m1") & (df.receiving_pathway == "p2") & (df.plan_type == "pathway_greedy")].iloc[0]
    assert row.robust_minus_specific_pp == pytest.approx(row.plan_pct - spec.plan_pct)
    assert (df.total_cost <= df.budget + 1e-9).all()


def _stress(rob, spe):
    rows = [{"plan_type": "robust_fixed", "plan_pct": r, "robust_minus_specific_pp": r - s} for r, s in zip(rob, spe)]
    rows += [{"plan_type": "pathway_greedy", "plan_pct": s, "robust_minus_specific_pp": float("nan")} for s in spe]
    return pd.DataFrame(rows)


def test_robust_verdict_better_tie_loss():
    assert tr.robust_verdict(_stress([30, 31], [29, 30]))["verdict"] == "better"
    assert tr.robust_verdict(_stress([30, 31], [30, 31]))["verdict"] == "tie"
    v = tr.robust_verdict(_stress([28, 31], [29, 30]))      # mean 29.5 vs 29.5 -> tie even with a split
    assert v["verdict"] == "tie" and v["robust_wins"] == 1 and v["robust_losses"] == 1
    assert tr.robust_verdict(_stress([27, 30], [29, 31]))["verdict"] == "loss"


def test_transfer_verdict_threshold():
    def mat(changes):
        return pd.DataFrame({"receiving_model": "ensemble", "is_own_pathway": False, "performance_change_pp": changes})
    assert tr.transfer_verdict(mat([-1.0, -2.0, -0.5, -9.0]))["verdict"] == "transfers well"      # 3 of 4
    r = tr.transfer_verdict(mat([-1.0, -2.5, -0.5, -9.0]))                                          # 2 of 4
    assert r["verdict"] == "pathway-specific" and r["cells_within_tolerance"] == 2
    own = pd.DataFrame({"receiving_model": ["ensemble"], "is_own_pathway": [True], "performance_change_pp": [0.0]})
    with pytest.raises(ValueError):
        tr.transfer_verdict(own)


def test_grid_summary_counts_distinct_combinations():
    rows = []
    for p in ("a", "b"):
        for cost, cv in (("low", 1.0), ("medium", 2.0)):
            for b in (5.0, 10.0, 20.0):
                g = 0.1 * p.__len__() + (0.01 if p == "b" else 0) + b / cv / 100
                rows += [{"pathway": p, "cost_assumption": cost, "cost_value": cv, "budget": b, "strategy": "greedy",
                          "coverage": g, "greedy_minus_strategy": 0.0},
                         {"pathway": p, "cost_assumption": cost, "cost_value": cv, "budget": b, "strategy": "stratified",
                          "coverage": g - 0.01, "greedy_minus_strategy": 0.01},
                         {"pathway": p, "cost_assumption": cost, "cost_value": cv, "budget": b, "strategy": "random",
                          "coverage": g - 0.02, "greedy_minus_strategy": 0.02}]
    s = tr.grid_summary(pd.DataFrame(rows))
    assert s["grid_rows"] == 12 and s["grid_rows_greedy_beats_stratified_and_random"] == 12
    assert s["n_distinct_combinations"] == 8 and s["n_unique_greedy_scores"] == 8
    assert "not independent replications" in s["statement"] and "heuristics" in s["greedy_note"]
