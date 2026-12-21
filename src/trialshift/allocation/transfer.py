"""Shortlist transfer matrix (tasks 19.6 and 19.7; Requirement 28.1 to 28.3; analysis plan A2).
Evidence label: SIMULATED. Greedy plans are heuristics with no proof of global optimality.
A plan is a list of county IDs chosen for one source pathway, cost assumption and budget. The county IDs
are held fixed and scored under a receiving climate (the pathway ensemble or one climate model) with
that climate's own starting distances, trial-network standardization and production weights.
Definitions (fixed here before any real analysis run, as the plan requires)
* ``plan_pct``: percent of the receiving climate's starting production-weighted distance removed by the
  plan, ``100 * PathwayStudy.cov(ids) / baseline_weighted_distance``.
* ``own_plan_pct``: the same value for the receiving pathway's own stored greedy plan at the same cost
  assumption and budget, scored under the same receiving climate.
* ``performance_change_pp``: ``plan_pct - own_plan_pct`` in percentage points (0 for the own plan under
  the ensemble; negative means the transferred plan does worse than the own plan).
* ``jaccard``: ``|A and B| / |A or B|`` of the two plans' county-ID sets (1.0 when both are empty).
* ``region_overlap``: the same ratio on the sets of state labels of the selected counties
  (state is the region label; region_id is a county FIPS code).
* ``climate_similarity``: ``1 - 0.5 * (D(A->B) + D(B->A))``, where A is the source plan's county set
  under the source pathway's ensemble climate, B is the receiving pathway's own plan under the receiving
  climate, both standardized with the trial-network mean and standard deviation, and
  ``D(X->Y) = sum_i w_i * min_j ||x_i - y_j||`` (Euclidean, in standard-deviation units). Weights ``w_i``
  are the counties' production weights normalized to sum to 1 within X (uniform if all are missing or
  zero). It is 1 for identical sets and can be negative for sets more than one unit apart.
The four measures are separate columns. None of them is a measure of yield gain or realized field
performance.
"""
from __future__ import annotations
import dataclasses
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from trialshift.revision.compute_ledger import phase3_param
from trialshift.allocation import forward as fw
from trialshift.allocation.baselines import BaselineProblem, stratified_baseline
from trialshift.allocation.greedy import greedy_select, standardize
EVIDENCE_LABEL = "SIMULATED"
ENSEMBLE = "ensemble"
COST_ORDER = ("low", "medium", "high")
Cell = Tuple[str, float]                   # (cost_assumption, budget)
Key = Tuple[str, str]                      # (pathway, model or "ensemble")
COLUMNS = ["source_pathway", "source_cost_assumption", "source_budget", "equivalent_cells", "n_selected",
           "receiving_pathway", "receiving_model", "is_own_pathway", "plan_pct", "own_plan_pct",
           "performance_change_pp", "jaccard", "shared_counties", "union_counties", "region_overlap",
           "climate_similarity", "label"]
def jaccard(a: Iterable[Any], b: Iterable[Any]) -> float:
    """``|A and B| / |A or B|`` of two ID collections; 1.0 when both are empty."""
    sa, sb = set(map(str, a)), set(map(str, b))
    union = len(sa | sb)
    return (len(sa & sb) / union) if union else 1.0
def region_overlap(a: Iterable[Any], b: Iterable[Any], state_of: Mapping[str, str]) -> float:
    """Jaccard overlap of the state labels of two county-ID collections (unknown state is its own label)."""
    lab = lambda ids: {str(state_of.get(str(i), "unknown")) for i in ids}
    return jaccard(lab(a), lab(b))
@dataclass(frozen=True)
class SimilarityContext:
    """Inputs for the region and climate-similarity columns."""
    trial_points: np.ndarray                 # (n_trials, n_covs) trial-network covariates
    covs: Sequence[str]
    weights: Mapping[str, Optional[float]]   # county production weights, None when missing
    state_of: Mapping[str, str]
def _weights(ids: Sequence[str], weights: Mapping[str, Optional[float]]) -> np.ndarray:
    w = np.array([0.0 if weights.get(i) is None or pd.isna(weights.get(i)) else float(weights[i]) for i in ids])
    s = w.sum()
    return w / s if s > 0 else np.full(len(ids), 1.0 / max(len(ids), 1))
def climate_similarity(ids_a: Sequence[str], climate_a: pd.DataFrame, ids_b: Sequence[str],
                       climate_b: pd.DataFrame, ctx: SimilarityContext) -> float:
    """``1 - 0.5 * (D(A->B) + D(B->A))``; see the module docstring. Climates are tables with ``region_id``
    and the covariates ``ctx.covs``."""
    ids_a, ids_b = [str(i) for i in ids_a], [str(i) for i in ids_b]
    if not ids_a or not ids_b:
        return float("nan")
    covs = list(ctx.covs)
    ca = climate_a.assign(region_id=climate_a["region_id"].astype(str)).set_index("region_id")
    cb = climate_b.assign(region_id=climate_b["region_id"].astype(str)).set_index("region_id")
    _, xa, xb = standardize(ctx.trial_points, ca.loc[ids_a, covs].to_numpy(float), cb.loc[ids_b, covs].to_numpy(float))
    d = cdist(xa, xb)
    d_ab = float(_weights(ids_a, ctx.weights) @ d.min(axis=1))
    d_ba = float(_weights(ids_b, ctx.weights) @ d.min(axis=0))
    return 1.0 - 0.5 * (d_ab + d_ba)
def plan_ids(plans: pd.DataFrame, pathway: str, cost: str, budget: float) -> List[str]:
    """County IDs of one stored plan in step order."""
    sub = plans[(plans["pathway"] == pathway) & (plans["cost_assumption"] == cost) & (plans["budget"] == float(budget))]
    if sub.empty:
        raise KeyError(f"no plan for {pathway}/{cost}/{budget}")
    return [str(r) for r in sub.sort_values("step")["region_id"]]
def non_redundant_cells(plans: pd.DataFrame) -> List[Dict[str, Any]]:
    """One cell per distinct pair of plans. Cells whose selected county sequences are identical in every
    pathway (a uniform cost scale, e.g. low/10 and medium/20) are redundant; the first cell in the order
    low, medium, high (then by budget) is kept and the others are listed in ``equivalent``."""
    pathways = sorted(plans["pathway"].unique())
    def rank(c: str) -> int:
        return COST_ORDER.index(c) if c in COST_ORDER else len(COST_ORDER)
    cells = sorted({(c, float(b)) for c, b in zip(plans["cost_assumption"], plans["budget"])},
                   key=lambda t: (rank(t[0]), t[1]))
    groups: Dict[tuple, List[Cell]] = {}
    for cell in cells:
        sig = tuple(tuple(plan_ids(plans, p, *cell)) for p in pathways)
        groups.setdefault(sig, []).append(cell)
    out = [{"cell": g[0], "equivalent": g} for g in groups.values()]
    return sorted(out, key=lambda d: (len(plan_ids(plans, pathways[0], *d["cell"])), d["cell"][1]))
def build_receiving_studies(tables, covs: Sequence[str], raw_weights: Mapping[str, Optional[float]],
                            state_of: Mapping[str, str]) -> Dict[Key, "fw.PathwayStudy"]:
    """Ensemble and individual-model studies per pathway, keyed ``(pathway, model | "ensemble")``."""
    trial_pts = tables.trial[list(covs)].to_numpy(dtype=float)
    out: Dict[Key, fw.PathwayStudy] = {}
    for pth in sorted({k[0] for k in tables.scenarios}):
        out[(pth, ENSEMBLE)] = fw.build_pathway(pth, fw.ensemble_table(tables.scenarios, pth, covs),
                                                trial_pts, covs, raw_weights, state_of)
    for (pth, model), df in sorted(tables.scenarios.items()):
        ens = df[["region_id", *covs]].dropna().sort_values("region_id").reset_index(drop=True)
        ens["region_id"] = ens["region_id"].astype(str)
        out[(pth, str(model))] = fw.build_pathway(pth, ens, trial_pts, covs, raw_weights, state_of)
    return out
def transfer_matrix(plans: pd.DataFrame, receiving_studies: Mapping[Key, "fw.PathwayStudy"],
                    budgets: Optional[Sequence[Cell]] = None, *, context: Optional[SimilarityContext] = None,
                    equivalents: Optional[Mapping[Cell, Sequence[Cell]]] = None) -> pd.DataFrame:
    """Score every plan under every receiving climate with the county IDs held fixed.
    ``plans``: stored plans (``selected_counties.csv`` columns pathway, cost_assumption, budget, step,
    region_id). ``receiving_studies``: ``{(pathway, model or "ensemble"): PathwayStudy}``. ``budgets``:
    ``(cost_assumption, budget)`` cells; default is every non-redundant cell. One row per source plan
    (pathway, cell) and receiving climate. Without ``context`` the region and climate-similarity
    columns are NaN. Own plan = the receiving pathway's stored plan in the same cell.
    """
    pathways = sorted({k[0] for k in receiving_studies})
    if budgets is None:
        nr = non_redundant_cells(plans)
        budgets = [d["cell"] for d in nr]
        equivalents = {d["cell"]: d["equivalent"] for d in nr}
    equivalents = equivalents or {}
    ens = {p: receiving_studies[(p, ENSEMBLE)] for p in pathways if (p, ENSEMBLE) in receiving_studies}
    rows: List[dict] = []
    for cell in budgets:
        cost, budget = cell[0], float(cell[1])
        eq = ";".join(f"{c}/{b:g}" for c, b in equivalents.get(cell, [cell]))
        stored = {p: plan_ids(plans, p, cost, budget) for p in pathways}
        for src in pathways:
            ids = stored[src]
            for (rp, model), study in sorted(receiving_studies.items()):
                own = stored[rp]
                plan_pct = 100.0 * study.cov(ids) / study.baseline_weighted_distance
                own_pct = 100.0 * study.cov(own) / study.baseline_weighted_distance
                row = {"source_pathway": src, "source_cost_assumption": cost, "source_budget": budget,
                       "equivalent_cells": eq, "n_selected": len(ids), "receiving_pathway": rp,
                       "receiving_model": model, "is_own_pathway": src == rp, "plan_pct": plan_pct,
                       "own_plan_pct": own_pct, "performance_change_pp": plan_pct - own_pct,
                       "jaccard": jaccard(ids, own),
                       "shared_counties": len(set(ids) & set(own)), "union_counties": len(set(ids) | set(own)),
                       "region_overlap": float("nan"), "climate_similarity": float("nan"), "label": EVIDENCE_LABEL}
                if context is not None:
                    row["region_overlap"] = region_overlap(ids, own, context.state_of)
                    row["climate_similarity"] = climate_similarity(ids, ens[src].ens, own, study.ens, context)
                rows.append(row)
    return pd.DataFrame(rows, columns=COLUMNS)
def two_by_two(matrix: pd.DataFrame, cost: str = "medium", budget: float = 20.0) -> pd.DataFrame:
    """The ensemble 2-by-2 (source rows, receiving columns) of ``plan_pct`` for one cell."""
    m = matrix[(matrix.receiving_model == ENSEMBLE) & (matrix.source_cost_assumption == cost)
               & (matrix.source_budget == float(budget))]
    return m.pivot(index="source_pathway", columns="receiving_pathway", values="plan_pct")
def selection_overlap(plans: pd.DataFrame, cost: str, budget: float) -> Dict[str, Any]:
    """Shared and union county counts between the pathways' plans in one cell (two pathways)."""
    sets = [set(plan_ids(plans, p, cost, budget)) for p in sorted(plans["pathway"].unique())]
    return {"counts": [len(s) for s in sets], "shared": len(set.intersection(*sets)),
            "union": len(set.union(*sets))}

# ---------------------------------------------------------------------------------------------------
# Task 19.8: fixed robust plan, omitted-model stress test, comparison with other plan types (Req 28.4-28.7)
#
# Definitions (fixed here before the real run, analysis plan A2)
# * A model scenario is one (pathway, climate model) study. Its gain for a plan is ``plan_pct`` under it.
# * Fixed robust plan: one county list for all pathways. Greedy on the mean over the model scenarios of
#   ``100 * gain / baseline_weighted_distance`` per unit cost, with the same per-county costs and budget
#   as the pathway-specific plans (equal total cost). It is a heuristic with no proof of global optimality,
#   like every greedy plan here.
# * Omitted-model test: for each model m, every plan is built without m (robust plan from the remaining
#   models' scenarios; pathway-specific greedy, stratified and random plans from the pathway ensemble of the
#   remaining models) and scored on the scenario (pathway, m).
# * "Better" (``robust_verdict``): the robust plan's mean omitted-model gain exceeds the pathway-specific
#   greedy plans' mean omitted-model gain by more than ``tol``. Within ``tol`` is a tie; below is a loss.
# * "Transfers well" (``transfer_verdict``): cross-pathway loss within 2 pp of the own-pathway plan under
#   the ensemble climate in at least 3 of 4 (75 percent) of the distinct source-pathway and budget cells.
# ---------------------------------------------------------------------------------------------------
ROBUST, SPECIFIC, STRATIFIED, RANDOM = "robust_fixed", "pathway_greedy", "stratified", "random"
PLAN_TYPES = (ROBUST, SPECIFIC, STRATIFIED, RANDOM)
HEURISTIC_NOTE = "greedy plans are heuristics with no proof of global optimality"
TRANSFER_TOLERANCE_PP = 2.0
TRANSFER_MIN_SHARE = 0.75
Costs = Mapping[str, float]


def pct(study: "fw.PathwayStudy", ids: Sequence[str]) -> float:
    """Percent of the study's starting weighted distance removed by ``ids``."""
    return 100.0 * study.cov(list(ids)) / study.baseline_weighted_distance


def model_names(studies: Mapping[Key, "fw.PathwayStudy"]) -> List[str]:
    return sorted({m for (_p, m) in studies if m != ENSEMBLE})


def pathway_names(studies: Mapping[Key, "fw.PathwayStudy"]) -> List[str]:
    return sorted({p for (p, _m) in studies})


def scenario_keys(studies: Mapping[Key, "fw.PathwayStudy"], models: Optional[Sequence[str]] = None) -> List[Key]:
    keep = set(models) if models is not None else None
    return sorted(k for k in studies if k[1] != ENSEMBLE and (keep is None or k[1] in keep))


def robust_plan(scenarios: Sequence["fw.PathwayStudy"], costs: Costs, budget: float,
                tol: float = 1e-12) -> List[str]:
    """Greedy plan maximizing the mean over ``scenarios`` of percent distance removed, per unit cost.
    Candidates are the counties present in every scenario. Ties go to the lowest county ID. Stops when the
    budget is used or no affordable county adds gain. Heuristic, no optimality guarantee."""
    if not scenarios:
        raise ValueError("robust plan needs at least one scenario")
    ids = sorted(set.intersection(*[set(s.problem.candidate_ids) for s in scenarios]))
    if not ids:
        raise ValueError("no county is a candidate in every scenario")
    cost = np.array([float(costs[i]) for i in ids])
    if not np.all(np.isfinite(cost)) or np.any(cost <= 0):
        raise ValueError("candidate costs must be positive finite numbers")
    dist = [s.problem.cand_distance[[s.index[i] for i in ids]] for s in scenarios]
    cur = [s.problem.base_distance.copy() for s in scenarios]
    scale = [100.0 / s.baseline_weighted_distance for s in scenarios]
    avail = np.ones(len(ids), bool)
    chosen: List[int] = []
    spent = 0.0
    while True:
        afford = avail & (cost <= budget - spent + 1e-12)
        if not afford.any():
            break
        gain = np.zeros(len(ids))
        for s, d, c, k in zip(scenarios, dist, cur, scale):
            gain += k * (np.maximum(c[None, :] - d, 0.0) @ s.problem.weights)
        gain /= len(scenarios)
        ratio = np.where(afford, gain / cost, -np.inf)
        best = ratio.max()
        if not best > tol / max(cost.max(), 1.0):
            break
        ties = np.flatnonzero(ratio >= best - 1e-12 * max(1.0, abs(best)))
        i = int(min(ties, key=lambda j: ids[j]))
        chosen.append(i)
        avail[i] = False
        spent += float(cost[i])
        cur = [np.minimum(c, d[i]) for c, d in zip(cur, dist)]
    return [ids[i] for i in chosen]


def specific_greedy_plan(study: "fw.PathwayStudy", costs: Costs, budget: float) -> List[str]:
    """Pathway-specific greedy plan under per-county ``costs`` (same rule as the stored plans)."""
    arr = np.array([float(costs[i]) for i in study.problem.candidate_ids])
    return list(greedy_select(dataclasses.replace(study.problem, costs=arr), float(budget)).selected)


def stratified_plan(study: "fw.PathwayStudy", costs: Costs, budget: float) -> List[str]:
    """Stratified baseline plan (round robin over state labels) at the same costs and budget."""
    sub = {i: float(costs[i]) for i in study.ids}
    bp = BaselineProblem(study.ids, sub, float(budget), study.cov, None, study.strata, {})
    return list(stratified_baseline(bp)["selected"])


def random_plans(study: "fw.PathwayStudy", costs: Costs, budget: float, seeds: Sequence[int]) -> List[List[str]]:
    """One random plan per seed, drawn like ``baselines.random_baseline`` (shuffle, take what fits)."""
    out: List[List[str]] = []
    for sd in seeds:
        order = sorted(study.ids)
        np.random.default_rng(int(sd)).shuffle(order)
        sel, spent = [], 0.0
        for cid in order:
            if spent + float(costs[cid]) <= budget:
                sel.append(cid)
                spent += float(costs[cid])
        out.append(sel)
    return out


def _total(ids: Sequence[str], costs: Costs) -> float:
    return float(sum(float(costs[i]) for i in ids))


def _eq_label(cell: Cell, equivalents: Optional[Mapping[Cell, Sequence[Cell]]]) -> str:
    return ";".join(f"{c}/{b:g}" for c, b in (equivalents or {}).get(cell, [cell]))


def _random_stats(study: "fw.PathwayStudy", plans: Sequence[Sequence[str]]) -> Dict[str, float]:
    v = np.array([pct(study, p) for p in plans])
    return {"plan_pct": float(v.mean()), "plan_pct_p5": float(np.percentile(v, phase3_param("random_plan_percentiles")[0])),
            "plan_pct_p95": float(np.percentile(v, phase3_param("random_plan_percentiles")[1])), "n_selected": float(np.mean([len(p) for p in plans]))}


COMPARISON_COLUMNS = ["source_cost_assumption", "source_budget", "equivalent_cells", "plan_type", "plan_pathway",
                      "receiving_pathway", "receiving_model", "n_selected", "total_cost", "budget", "plan_pct",
                      "plan_pct_p5", "plan_pct_p95", "n_random_draws", "note", "label"]


def robust_plan_comparison(studies: Mapping[Key, "fw.PathwayStudy"], cells: Sequence[Cell], cost_of,
                           seeds: Sequence[int],
                           equivalents: Optional[Mapping[Cell, Sequence[Cell]]] = None):
    """Fixed robust plan against pathway-specific greedy, stratified and random plans at fixed costs.
    ``cost_of(cell)`` returns the per-county cost mapping of the cell. Pathway-specific plans are built from
    the pathway ensemble and scored on that pathway's model scenarios; the robust plan is one list scored on
    every scenario. ``mean_over_scenarios`` rows average the scenario values of each plan type.
    Returns ``(DataFrame, {cell: robust plan ids})``."""
    paths, scen = pathway_names(studies), scenario_keys(studies)
    rows: List[dict] = []
    robust_by_cell: Dict[Cell, List[str]] = {}
    for cell in cells:
        cost, budget = cell[0], float(cell[1])
        costs = cost_of(cell)
        base = {"source_cost_assumption": cost, "source_budget": budget,
                "equivalent_cells": _eq_label(cell, equivalents), "budget": budget,
                "plan_pct_p5": float("nan"), "plan_pct_p95": float("nan"), "n_random_draws": 0,
                "label": EVIDENCE_LABEL}
        rob = robust_plan([studies[k] for k in scen], costs, budget)
        robust_by_cell[cell] = rob
        plans = {p: {SPECIFIC: specific_greedy_plan(studies[(p, ENSEMBLE)], costs, budget),
                     STRATIFIED: stratified_plan(studies[(p, ENSEMBLE)], costs, budget),
                     RANDOM: random_plans(studies[(p, ENSEMBLE)], costs, budget, seeds)} for p in paths}
        scen_vals: Dict[str, List[float]] = {t: [] for t in PLAN_TYPES}
        for (rp, rm) in scen:
            st = studies[(rp, rm)]
            v = pct(st, rob)
            scen_vals[ROBUST].append(v)
            rows.append({**base, "plan_type": ROBUST, "plan_pathway": "all", "receiving_pathway": rp,
                         "receiving_model": rm, "n_selected": len(rob), "total_cost": _total(rob, costs),
                         "plan_pct": v, "note": HEURISTIC_NOTE})
            for t in (SPECIFIC, STRATIFIED):
                ids = plans[rp][t]
                v = pct(st, ids)
                scen_vals[t].append(v)
                rows.append({**base, "plan_type": t, "plan_pathway": rp, "receiving_pathway": rp,
                             "receiving_model": rm, "n_selected": len(ids), "total_cost": _total(ids, costs),
                             "plan_pct": v, "note": HEURISTIC_NOTE if t == SPECIFIC else ""})
            rs = _random_stats(st, plans[rp][RANDOM])
            scen_vals[RANDOM].append(rs["plan_pct"])
            rows.append({**base, "plan_type": RANDOM, "plan_pathway": rp, "receiving_pathway": rp,
                         "receiving_model": rm, "n_random_draws": len(plans[rp][RANDOM]),
                         "n_selected": rs["n_selected"],
                         "total_cost": float(np.mean([_total(x, costs) for x in plans[rp][RANDOM]])),
                         "plan_pct": rs["plan_pct"], "plan_pct_p5": rs["plan_pct_p5"],
                         "plan_pct_p95": rs["plan_pct_p95"], "note": "mean of random draws"})
        for t in PLAN_TYPES:
            rows.append({**base, "plan_type": t, "plan_pathway": "all" if t == ROBUST else "own",
                         "receiving_pathway": "all", "receiving_model": "mean_over_scenarios",
                         "n_selected": float("nan"), "total_cost": float("nan"),
                         "plan_pct": float(np.mean(scen_vals[t])), "note": "mean over model scenarios"})
    return pd.DataFrame(rows, columns=COMPARISON_COLUMNS), robust_by_cell


def omitted_study(studies: Mapping[Key, "fw.PathwayStudy"], pathway: str, omit: str,
                  ctx: SimilarityContext) -> "fw.PathwayStudy":
    """Pathway ensemble of the models other than ``omit`` (mean of their county covariates)."""
    keep = [m for m in model_names(studies) if m != omit and (pathway, m) in studies]
    if not keep:
        raise ValueError(f"no model left after omitting {omit!r} for {pathway}")
    frames = [studies[(pathway, m)].ens.set_index("region_id")[list(ctx.covs)] for m in keep]
    ens = pd.concat(frames).groupby(level=0).mean().dropna().reset_index().sort_values("region_id")
    ens["region_id"] = ens["region_id"].astype(str)
    return fw.build_pathway(pathway, ens.reset_index(drop=True), ctx.trial_points, ctx.covs, ctx.weights,
                            ctx.state_of)


def omitted_model_plans(studies: Mapping[Key, "fw.PathwayStudy"], cell: Cell, cost_of, seeds: Sequence[int],
                        omit: str, ctx: SimilarityContext) -> Dict[str, Any]:
    """Every plan of one cell built without model ``omit``. Keys: ``robust`` (ids) and, per pathway, a dict
    with ``specific`` and ``stratified`` (ids) and ``random`` (list of ids)."""
    costs, budget = cost_of(cell), float(cell[1])
    keep = [m for m in model_names(studies) if m != omit]
    out: Dict[str, Any] = {"robust": robust_plan([studies[k] for k in scenario_keys(studies, keep)], costs, budget)}
    for p in pathway_names(studies):
        st = omitted_study(studies, p, omit, ctx)
        out[p] = {"specific": specific_greedy_plan(st, costs, budget),
                  "stratified": stratified_plan(st, costs, budget),
                  "random": random_plans(st, costs, budget, seeds)}
    return out


STRESS_COLUMNS = ["source_cost_assumption", "source_budget", "equivalent_cells", "omitted_model",
                  "receiving_pathway", "plan_type", "n_selected", "total_cost", "budget", "plan_pct",
                  "plan_pct_p5", "plan_pct_p95", "robust_minus_specific_pp", "note", "label"]


def omitted_model_stress(studies: Mapping[Key, "fw.PathwayStudy"], cells: Sequence[Cell], cost_of,
                         seeds: Sequence[int], ctx: SimilarityContext,
                         equivalents: Optional[Mapping[Cell, Sequence[Cell]]] = None) -> pd.DataFrame:
    """Build every plan without model m, score it on the scenario (pathway, m), for each m and cell."""
    rows: List[dict] = []
    nan = float("nan")
    for cell in cells:
        costs, budget, eq = cost_of(cell), float(cell[1]), _eq_label(cell, equivalents)
        for m in model_names(studies):
            built = omitted_model_plans(studies, cell, cost_of, seeds, m, ctx)
            for p in pathway_names(studies):
                target = studies[(p, m)]
                spec = pct(target, built[p]["specific"])
                items = [(ROBUST, built["robust"]), (SPECIFIC, built[p]["specific"]),
                         (STRATIFIED, built[p]["stratified"])]
                for t, ids in items:
                    v = pct(target, ids)
                    rows.append({"source_cost_assumption": cell[0], "source_budget": budget, "equivalent_cells": eq,
                                 "omitted_model": m, "receiving_pathway": p, "plan_type": t,
                                 "n_selected": len(ids), "total_cost": _total(ids, costs), "budget": budget,
                                 "plan_pct": v, "plan_pct_p5": nan, "plan_pct_p95": nan,
                                 "robust_minus_specific_pp": v - spec if t == ROBUST else nan,
                                 "note": HEURISTIC_NOTE if t in (ROBUST, SPECIFIC) else "", "label": EVIDENCE_LABEL})
                rs = _random_stats(target, built[p]["random"])
                rows.append({"source_cost_assumption": cell[0], "source_budget": budget, "equivalent_cells": eq,
                             "omitted_model": m, "receiving_pathway": p, "plan_type": RANDOM,
                             "n_selected": rs["n_selected"],
                             "total_cost": float(np.mean([_total(x, costs) for x in built[p]["random"]])),
                             "budget": budget, "plan_pct": rs["plan_pct"], "plan_pct_p5": rs["plan_pct_p5"],
                             "plan_pct_p95": rs["plan_pct_p95"], "robust_minus_specific_pp": nan,
                             "note": f"mean of {len(built[p]['random'])} draws", "label": EVIDENCE_LABEL})
    return pd.DataFrame(rows, columns=STRESS_COLUMNS)


def robust_verdict(stress: pd.DataFrame, tol: float = 1e-9) -> Dict[str, Any]:
    """Pre-registered rule: the robust plan is "better" only when its mean omitted-model gain exceeds the
    pathway-specific greedy plans' mean omitted-model gain. A tie or loss is reported as such."""
    rob = stress[stress.plan_type == ROBUST]
    spe = stress[stress.plan_type == SPECIFIC]
    rm, sm = float(rob.plan_pct.mean()), float(spe.plan_pct.mean())
    diff = rm - sm
    verdict = "better" if diff > tol else ("tie" if abs(diff) <= tol else "loss")
    d = rob["robust_minus_specific_pp"].to_numpy(float)
    return {"verdict": verdict, "robust_mean_pct": rm, "pathway_specific_mean_pct": sm, "difference_pp": diff,
            "tolerance_pp": tol, "n_comparisons": int(len(d)), "robust_wins": int((d > tol).sum()),
            "ties": int((np.abs(d) <= tol).sum()), "robust_losses": int((d < -tol).sum()),
            "rule": "better only if the mean omitted-model gain of the robust plan exceeds that of the "
                    "pathway-specific greedy plans; a tie or loss is reported as such"}


def transfer_verdict(matrix: pd.DataFrame, tolerance_pp: float = TRANSFER_TOLERANCE_PP,
                     min_share: float = TRANSFER_MIN_SHARE) -> Dict[str, Any]:
    """Pre-registered rule: "transfers well" when the cross-pathway loss (own plan minus transferred plan,
    ensemble climate) is within ``tolerance_pp`` in at least ``min_share`` of the distinct source-pathway and
    budget cells (3 of 4); otherwise the plans are "pathway-specific"."""
    cross = matrix[(matrix.receiving_model == ENSEMBLE) & ~matrix.is_own_pathway]
    if cross.empty:
        raise ValueError("no cross-pathway ensemble rows")
    loss = -cross.performance_change_pp.to_numpy(float)
    ok = loss <= tolerance_pp + 1e-12
    share = float(ok.mean())
    return {"verdict": "transfers well" if share >= min_share - 1e-12 else "pathway-specific",
            "cells_within_tolerance": int(ok.sum()), "n_cells": int(len(ok)), "share": share,
            "tolerance_pp": tolerance_pp, "required_share": min_share, "max_loss_pp": float(loss.max()),
            "median_loss_pp": float(np.median(loss)),
            "rule": "cross-pathway loss within 2 pp of the own-pathway plan in at least 3 of 4 cells"}


def grid_summary(comparison: pd.DataFrame) -> Dict[str, Any]:
    """Describe the stored matched-budget grid (pathway x cost assumption x budget). "24 of 24" counts grid
    rows where greedy beats both the stratified and the random plan. It is one grid summary: rows with the
    same pathway and budget-to-cost ratio hold identical plans, so the grid has ``n_distinct_combinations``
    distinct pathway and budget combinations with that many unique greedy scores, not independent
    replications."""
    g = comparison[comparison.strategy == "greedy"].copy()
    g["ratio"] = (g.budget / g.cost_value).round(decimals=9)
    distinct = int(g[["pathway", "ratio"]].drop_duplicates().shape[0])
    uniq = int(g.coverage.round(decimals=9).nunique())
    wins = 0
    for _, r in g.iterrows():
        sub = comparison[(comparison.pathway == r.pathway) & (comparison.cost_assumption == r.cost_assumption)
                         & (comparison.budget == r.budget) & comparison.strategy.isin(["stratified", "random"])]
        wins += int(len(sub) == 2 and (sub.greedy_minus_strategy > 0).all())
    return {"grid_rows": int(len(g)), "grid_rows_greedy_beats_stratified_and_random": wins,
            "n_distinct_combinations": distinct, "n_unique_greedy_scores": uniq,
            "statement": (f"{wins} of {len(g)} grid rows, a grid summary of {distinct} distinct pathway and "
                          f"budget combinations with {uniq} unique greedy scores, not independent replications"),
            "greedy_note": HEURISTIC_NOTE}


# ---------------------------------------------------------------------------------------------------
# Task 19.9: the real-data run (Phase3Run into a new Revision_Run). Allocation arithmetic, no model fits,
# so the compute ledger records wall time only (fits = 0).
# ---------------------------------------------------------------------------------------------------
OVERLAP_COLUMNS = ["source_pathway", "receiving_pathway", "source_cost_assumption", "source_budget",
                   "equivalent_cells", "n_selected", "shared_counties", "union_counties", "jaccard",
                   "region_overlap", "climate_similarity", "performance_change_pp", "label"]
TARGET_2X2 = {("ssp245", "ssp245"): 39.600, ("ssp245", "ssp585"): 38.665,
              ("ssp585", "ssp245"): 35.371, ("ssp585", "ssp585"): 40.124}


def overlap_table(matrix: pd.DataFrame) -> pd.DataFrame:
    """Cross-pathway overlap measures per cell under the receiving ensemble climate (separate columns)."""
    m = matrix[(matrix.receiving_model == ENSEMBLE) & ~matrix.is_own_pathway]
    out = m.rename(columns={"receiving_pathway": "receiving_pathway"})[OVERLAP_COLUMNS]
    return out.sort_values(["source_budget", "source_cost_assumption", "source_pathway"]).reset_index(drop=True)


def run_transfer_analysis(root, plan, task: str = "transfer_stability") -> Dict[str, Any]:
    """Run 19.6 to 19.8 on the stored allocation plans and write the five aggregate files."""
    import time
    from pathlib import Path
    from trialshift.config import load_config
    from trialshift.export.evidence import EvidenceLabel
    from trialshift.features import baseline as bl
    from trialshift.features import covariates as cov
    from trialshift.gap import inputs as gi
    from trialshift.gap import outputs as gout
    from trialshift.gap import pipeline as pl
    from trialshift.gap.runner import _clean_weights
    from trialshift.prediction import data as D
    from trialshift.revision.phase3_common import Phase3Run
    root = Path(root)
    t0 = time.perf_counter()
    pr = Phase3Run.start(root, task, plan)
    try:
        alloc, gap_cfg = load_config("allocation"), load_config("climate_gap")
        seeds = [int(alloc["seeds"]["allocation"]) + i for i in range(int(alloc["random_baseline_seeds"]))]
        cvals = {k: float(v) for k, v in alloc["cost_assumptions"].items()}
        mult_value = float(alloc["cost_structure"]["new_state_multiplier"])
        spec = bl.baseline_spec(gap_cfg)
        covs = cov.covariate_settings(gap_cfg)["covariates"]
        inp = gi.load_real(root, (spec.start_year, spec.end_year))
        for p in list(gi.real_input_paths(root).values()) + list(D.input_paths(root).values()):
            if p.is_file():
                pr.run.record.add_input(p)
        plans_path = root / "outputs" / "allocation" / "selected_counties.csv"
        stored_cmp_path = root / "outputs" / "allocation" / "matched_budget_comparison.csv"
        for p in (plans_path, stored_cmp_path):
            pr.run.record.add_input(p)
        plans = pd.read_csv(plans_path, dtype={"region_id": str})
        stored_cmp = pd.read_csv(stored_cmp_path)
        with pr.measure("transfer_allocation", 0):
            tables = pl.build_tables(inp, gap_cfg)
            regions = inp.regions
            raw_weights = _clean_weights(regions)
            state_of = dict(zip(regions["region_id"], regions["state"]))
            studies = build_receiving_studies(tables, covs, raw_weights, state_of)
            ctx = SimilarityContext(tables.trial[covs].to_numpy(float), covs, raw_weights, state_of)
            trials = gout.trial_locations(tables, inp)
            cent = root / "data" / "processed" / "county_centroids.parquet"
            trial_states = None
            if cent.is_file():
                pr.run.record.add_input(cent)
                trial_states = fw.nearest_centroid_states(trials, pd.read_parquet(cent))
            all_ids = sorted({i for s in studies.values() for i in s.ids})
            mult = fw.cost_multipliers(all_ids, state_of, trial_states, mult_value)
            cost_of = lambda cell: {i: cvals[cell[0]] * mult[i] for i in all_ids}
            nr = non_redundant_cells(plans)
            cells = [d["cell"] for d in nr]
            equivalents = {d["cell"]: d["equivalent"] for d in nr}
            matrix = transfer_matrix(plans, studies, cells, context=ctx, equivalents=equivalents)
            overlap = overlap_table(matrix)
            comparison, _robust = robust_plan_comparison(studies, cells, cost_of, seeds, equivalents)
            stress = omitted_model_stress(studies, cells, cost_of, seeds, ctx, equivalents)
            # reconstruct check: rebuilt costs reproduce each stored greedy plan
            rebuilt = []
            for cell in cells:
                for p in pathway_names(studies):
                    ids = specific_greedy_plan(studies[(p, ENSEMBLE)], cost_of(cell), float(cell[1]))
                    rebuilt.append({"pathway": p, "cell": f"{cell[0]}/{cell[1]:g}",
                                    "matches_stored_plan": ids == plan_ids(plans, p, cell[0], float(cell[1]))})
        # ---- verdicts and checks -----------------------------------------------------------
        t_verdict = transfer_verdict(matrix)
        r_verdict = robust_verdict(stress)
        low10 = tuple(phase3_param("budget10_cell"))
        g22 = two_by_two(matrix, *low10)
        got = {(a, b): float(g22.loc[a, b]) for a in g22.index for b in g22.columns}
        diffs = {f"{a}->{b}": abs(round(got[(a, b)], 3) - TARGET_2X2[(a, b)]) for (a, b) in TARGET_2X2}
        own_diffs = {}
        for p in pathway_names(studies):
            ref = stored_cmp[(stored_cmp.strategy == "greedy") & (stored_cmp.pathway == p)
                             & (stored_cmp.cost_assumption == low10[0]) & (stored_cmp.budget == low10[1])]
            own_diffs[p] = abs(got[(p, p)] / 100 - float(ref.coverage_fraction_of_baseline_distance.iloc[0]))
        repro_ok = all(v <= 1e-6 for v in diffs.values()) and all(v <= 1e-6 for v in own_diffs.values())
        rob_mean = comparison[comparison.receiving_model == "mean_over_scenarios"].groupby("plan_type").plan_pct.mean()
        by_cell = (stress[stress.plan_type.isin([ROBUST, SPECIFIC])]
                   .pivot_table(index=["source_cost_assumption", "source_budget"], columns="plan_type",
                                values="plan_pct", aggfunc="mean"))
        checks = {
            "run_id": pr.run_id, "task": "19.9", "evidence_label": EVIDENCE_LABEL,
            "analysis_plan": str(plan), "analysis_plan_section": "A2",
            "decision_rule_transfer": t_verdict, "decision_rule_robust_plan": r_verdict,
            "two_by_two_low_cost_budget_10": {
                "note": "the original 2-by-2 (plan selected under row, evaluated under column, percent of starting "
                        "weighted distance removed); equivalent to medium cost and budget 20; also rows of "
                        "transfer_matrix.csv",
                "values": {f"{a}->{b}": v for (a, b), v in got.items()},
                "targets": {f"{a}->{b}": v for (a, b), v in TARGET_2X2.items()},
                "abs_difference_after_rounding_to_3_decimals": diffs,
                "own_cell_abs_difference_to_stored_fraction": own_diffs, "reproduced_within_1e-6": bool(repro_ok)},
            "cost_reconstruction": {"all_rebuilt_plans_match_stored": all(r["matches_stored_plan"] for r in rebuilt),
                                    "n_checked": len(rebuilt), "rows": rebuilt},
            "grid_summary": grid_summary(stored_cmp),
            "cells": [{"cell": f"{c[0]}/{c[1]:g}", "equivalent": _eq_label(c, equivalents)} for c in cells],
            "models": model_names(studies), "pathways": pathway_names(studies),
            "model_scenarios": [f"{p}/{m}" for p, m in scenario_keys(studies)],
            "mean_gain_across_model_scenarios_pct": {k: float(v) for k, v in rob_mean.items()},
            "omitted_model_mean_pct_by_cell": [
                {"cell": f"{i[0]}/{i[1]:g}", "robust_fixed": float(r[ROBUST]), "pathway_greedy": float(r[SPECIFIC])}
                for i, r in by_cell.iterrows()],
            "cell_interpretation": "3 of 4 applied as a 75 percent share of the distinct source-pathway and budget "
                                   "cells (non-redundant budgets x source pathways), cross-pathway rows, ensemble "
                                   "climate",
            "random_draws": len(seeds), "greedy_note": HEURISTIC_NOTE,
            "compute": "allocation computation, no model fits; the ledger records wall time only",
            "labels": "SIMULATED; hypothetical costs; no measure here is a yield gain",
            "2024_labels": "not read; the analysis uses climate and stored plans only",
            "elapsed_seconds": round(time.perf_counter() - t0, 1)}
        # ---- exports -----------------------------------------------------------------------
        sim = [EvidenceLabel.SIMULATED]
        base_assume = ("Hypothetical costs (cost assumption x state multiplier) and county-level climate covariates; "
                       "plans are county IDs held fixed and scored under each receiving climate. Greedy plans are "
                       "heuristics with no proof of global optimality.")
        base_limit = "Simulated allocation arithmetic. It does not measure yield gain or field performance."
        units = "percent of the receiving climate's starting production-weighted distance removed"
        common = dict(scenario=",".join(pathway_names(studies)), period="2041-2060")
        pr.write(matrix, "transfer_matrix.csv", sim, units=units, assumptions=base_assume,
                 limitations=base_limit, **common)
        pr.write(overlap, "transfer_overlap.csv", sim, units="Jaccard and region overlap are shares; climate "
                 "similarity is 1 minus a standardized distance", assumptions=base_assume, limitations=base_limit,
                 **common)
        pr.write(comparison, "robust_plan_comparison.csv", sim, units=units, assumptions=base_assume,
                 limitations=base_limit, **common)
        pr.write(stress, "omitted_model_stress.csv", sim, units=units, assumptions=base_assume,
                 limitations=base_limit, **common)
        pr.write(checks, "transfer_checks.json", sim, units=units, assumptions=base_assume,
                 limitations=base_limit, sample_size=int(len(matrix)), **common)
        bad = gout.scan_exports_for_record_fields(pr.written)
        if bad:
            raise RuntimeError(f"record-level fields in exports: {bad}")
        pr.finish()
    except BaseException as exc:
        pr.fail(exc)
        raise
    return {"run_id": pr.run_id, "out_dir": str(pr.out_dir), "checks": checks, "matrix_rows": len(matrix),
            "comparison_rows": len(comparison), "stress_rows": len(stress), "overlap_rows": len(overlap)}
