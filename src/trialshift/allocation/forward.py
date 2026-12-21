"""Forward allocation study (SIMULATED), Decision_Unit site_year.

Candidate site-years are county centroids (one season of the projected 2041-2060 ensemble
climate). Existing trials are the G2F trial location-years. Targets are the projected county
climates weighted by NASS production. The objective is the Production_Weight-weighted
Coverage_Distance reduction (``greedy.build_problem``, trial-network standardization as in
Objective 1). Costs are hypothetical.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

import numpy as np
import pandas as pd

from trialshift.allocation import candidate_pool
from trialshift.allocation.baselines import BaselineProblem, fairness_check, run_baselines
from trialshift.allocation.greedy import CoverageProblem, build_problem, coverage, greedy_select
from trialshift.allocation.sensitivity import build_sensitivity_grid

METRIC = "weighted Coverage_Distance reduction"
SPLIT = "full candidate pool vs projected ensemble targets"


def ensemble_table(scenarios: Mapping[tuple, pd.DataFrame], pathway: str, covs: Sequence[str]) -> pd.DataFrame:
    """Mean over climate models of the projected county covariates for one pathway."""
    frames = [df.set_index("region_id")[list(covs)] for (p, _m), df in sorted(scenarios.items()) if p == pathway]
    if not frames:
        return pd.DataFrame(columns=["region_id", *covs])
    ens = pd.concat(frames).groupby(level=0).mean().dropna().reset_index()
    return ens.sort_values("region_id").reset_index(drop=True)


def nearest_centroid_states(points: pd.DataFrame, centroids: pd.DataFrame) -> set[str]:
    """State of the nearest county centroid for each (lat, lon) point (approximate, flat metric)."""
    clat, clon = centroids["lat"].to_numpy(), centroids["lon"].to_numpy()
    states = centroids["state"].to_numpy()
    found: set[str] = set()
    for lat, lon in zip(points["lat"], points["lon"]):
        d = (clat - lat) ** 2 + ((clon - lon) * np.cos(np.radians(lat))) ** 2
        found.add(str(states[int(np.argmin(d))]))
    return found


def cost_multipliers(ids: Sequence[str], state_of: Mapping[str, str], trial_states: Optional[set],
                     new_state_multiplier: float) -> Dict[str, float]:
    """Hypothetical stratum multiplier. ``trial_states`` None means no lookup: uniform costs."""
    if trial_states is None:
        return {i: 1.0 for i in ids}
    return {i: (1.0 if str(state_of.get(i)) in trial_states else float(new_state_multiplier)) for i in ids}


@dataclass
class PathwayStudy:
    name: str
    ids: tuple[str, ...]
    ens: pd.DataFrame
    problem: CoverageProblem          # weighted, unit costs
    raw_problem: CoverageProblem      # same distances, equal target weights
    strata: Dict[str, str]
    baseline_weighted_distance: float
    index: Dict[str, int]
    n_targets: int

    def cov(self, ids: Sequence[str]) -> float:
        return coverage(self.problem, [self.index[i] for i in ids])

    def raw_cov(self, ids: Sequence[str]) -> float:
        return coverage(self.raw_problem, [self.index[i] for i in ids])


def build_pathway(name: str, ens: pd.DataFrame, trial_points: np.ndarray, covs: Sequence[str],
                  raw_weights: Mapping[str, Optional[float]], state_of: Mapping[str, str]) -> PathwayStudy:
    ids = [str(r) for r in ens["region_id"]]
    w = np.array([raw_weights.get(r) if raw_weights.get(r) is not None else np.nan for r in ids], dtype=float)
    tmask = ~np.isnan(w)
    if not tmask.any():
        raise ValueError("no county has a production weight; weighted targets are empty")
    x = ens[list(covs)].to_numpy(dtype=float)
    p = build_problem(trial_points, x, x[tmask], w[tmask], ids, np.ones(len(ids)))
    raw = dataclasses.replace(p, weights=np.full(p.weights.shape, 1.0 / len(p.weights)))
    return PathwayStudy(name, tuple(ids), ens, p, raw, {i: str(state_of.get(i, "unknown")) for i in ids},
                        float(p.weights @ p.base_distance), {i: k for k, i in enumerate(p.candidate_ids)},
                        int(tmask.sum()))


def build_studies(tables, covs: Sequence[str], raw_weights: Mapping[str, Optional[float]],
                  state_of: Mapping[str, str]) -> Dict[str, PathwayStudy]:
    """One PathwayStudy per pathway, as ``runner.run`` builds them (ensemble_table + build_pathway)."""
    trial_pts = tables.trial[list(covs)].to_numpy(dtype=float)
    out: Dict[str, PathwayStudy] = {}
    for pth in sorted({k[0] for k in tables.scenarios}):
        ens = ensemble_table(tables.scenarios, pth, covs)
        out[pth] = build_pathway(pth, ens, trial_pts, covs, raw_weights, state_of)
    return out


class Cell:
    """All strategies for one (pathway, cost assumption, budget) on a shared problem."""

    def __init__(self, pw: PathwayStudy, cname: str, cval: float, budget: float,
                 mult: Mapping[str, float], seeds: Sequence[int], cost_note: str):
        self.pw, self.cname, self.cval, self.budget = pw, cname, cval, float(budget)
        self.costs = {i: float(cval) * float(mult[i]) for i in pw.ids}
        cost_arr = np.array([self.costs[i] for i in pw.problem.candidate_ids], dtype=float)
        self.problem = dataclasses.replace(pw.problem, costs=cost_arr)
        self.bp = BaselineProblem(pw.ids, self.costs, self.budget, pw.cov, pw.raw_cov, pw.strata,
                                  {"pathway": pw.name, "objective": METRIC, "cost_structure": cost_note})
        self.greedy = greedy_select(self.problem, self.budget)
        self.greedy_dict = {"strategy": "greedy", "selected": list(self.greedy.selected),
                            "total_cost": self.greedy.total_cost, "budget": self.budget,
                            "coverage": self.greedy.coverage, "status": "computed"}
        self.base = run_baselines(self.bp, seeds)
        self.by_name = {r["strategy"]: r for r in self.base["results"]}
        self.fairness = fairness_check(self.bp, [self.greedy_dict, *self.base["results"]])


def run_pathway(pw: PathwayStudy, cost_assumptions: Mapping[str, float], budgets: Sequence[float],
                mult: Mapping[str, float], seeds: Sequence[int], cost_note: str) -> Dict[str, Any]:
    cells: Dict[tuple, Cell] = {}

    def factory(cname: str, cval: float, budget: float) -> Cell:
        c = Cell(pw, cname, cval, budget, mult, seeds, cost_note)
        cells[(cname, float(budget))] = c
        return c

    def named(name: str) -> Callable[[Cell], Mapping[str, Any]]:
        return lambda c: c.by_name[name]

    strategies = {"greedy": lambda c: c.greedy_dict, "stratified": named("stratified"),
                  "random": named("random"), "coverage_only": named("coverage_only")}
    grid = build_sensitivity_grid(cost_assumptions, budgets, factory, strategies, primary="greedy",
                                  metric=METRIC, split=SPLIT)
    return {"grid": grid, "cells": cells}


def comparison_rows(pw: PathwayStudy, cells: Mapping[tuple, Cell]) -> List[dict]:
    rows: List[dict] = []
    for (cname, budget), c in sorted(cells.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        g_cov = c.greedy.coverage
        entries = [("greedy", c.greedy_dict)] + [(n, c.by_name[n]) for n in ("stratified", "random", "coverage_only")]
        for name, r in entries:
            ok = r.get("status") == "computed"
            cov_v = r.get("coverage", r.get("coverage_mean")) if ok else None
            rows.append({
                "pathway": pw.name, "cost_assumption": cname, "cost_value": c.cval, "cost_label": "hypothetical",
                "budget": budget, "strategy": name,
                "n_selected": len(r["selected"]) if ok and "selected" in r else None,
                "total_cost": r.get("total_cost") if ok else None,
                "coverage": cov_v,
                "coverage_p5": r.get("coverage_p5"), "coverage_p95": r.get("coverage_p95"),
                "n_seeds": r.get("n_seeds"),
                "baseline_weighted_distance": pw.baseline_weighted_distance,
                "coverage_fraction_of_baseline_distance": (cov_v / pw.baseline_weighted_distance
                                                           if cov_v is not None else None),
                "greedy_minus_strategy": (g_cov - cov_v) if cov_v is not None else None,
                "fairness_passed": c.fairness["passed"], "status": r.get("status", "computed")})
    return rows


def selected_rows(pw: PathwayStudy, cells: Mapping[tuple, Cell], regions: pd.DataFrame,
                  label: str, status: str) -> List[dict]:
    meta = regions.set_index("region_id")
    rows: List[dict] = []
    for (cname, budget), c in sorted(cells.items()):
        for s in c.greedy.trace:
            r = meta.loc[s.candidate_id] if s.candidate_id in meta.index else None
            rows.append({
                "pathway": pw.name, "cost_assumption": cname, "cost_label": "hypothetical", "budget": budget,
                "step": s.step, "region_id": s.candidate_id,
                "region_name": None if r is None else r["region_name"],
                "state": None if r is None else r["state"],
                "lat": None if r is None else float(r["lat"]), "lon": None if r is None else float(r["lon"]),
                "candidate_cost": s.cost, "marginal_gain": s.gain, "cumulative_coverage": s.cumulative_coverage,
                "label": label, "operational_status": status})
    return rows


def candidate_score_rows(pw: PathwayStudy, regions: pd.DataFrame, mult: Mapping[str, float],
                         weights_norm: Mapping[str, float], label: str, status: str) -> List[dict]:
    p = pw.problem
    red = np.maximum(p.base_distance[None, :] - p.cand_distance, 0.0)
    gw, gu = red @ p.weights, red @ pw.raw_problem.weights
    meta = regions.set_index("region_id")
    order = pd.Series(gw, index=p.candidate_ids).rank(ascending=False, method="first").astype(int)
    rows = []
    for k, cid in enumerate(p.candidate_ids):
        r = meta.loc[cid] if cid in meta.index else None
        rows.append({
            "pathway": pw.name, "region_id": cid,
            "region_name": None if r is None else r["region_name"], "state": None if r is None else r["state"],
            "lat": None if r is None else float(r["lat"]), "lon": None if r is None else float(r["lon"]),
            "standalone_gain_weighted": float(gw[k]), "standalone_gain_unweighted": float(gu[k]),
            "rank_weighted": int(order[cid]), "cost_multiplier_hypothetical": float(mult[cid]),
            "label": label, "operational_status": status})
    return rows


def pool_record(unit: str, ids: Sequence[str], cov_cols: Sequence[str], ens: pd.DataFrame) -> Dict[str, Any]:
    cands = [{"candidate_id": r, **{c: v for c, v in zip(cov_cols, row)}}
             for r, row in zip(ens["region_id"], ens[list(cov_cols)].to_numpy())]
    pool = candidate_pool.build(unit, {"rule": "county_has_complete_projected_covariates",
                                       "required_fields": list(cov_cols)}, cands)
    return pool.record()


def validate_equal_cost_config(cfg: Mapping, n_candidates: int) -> tuple:
    """Return the sorted unique k values of ``cfg["equal_cost"]["k_values"]`` (Req 6.2, 6.4).

    Every k must be a positive int (bool and non-integral floats are rejected) and no larger than
    ``n_candidates``. Raises ``ValueError`` on a missing block, an empty list or an invalid value.
    """
    block = cfg.get("equal_cost") if isinstance(cfg, Mapping) else None
    if not isinstance(block, Mapping) or "k_values" not in block:
        raise ValueError("config is missing equal_cost.k_values")
    raw = block["k_values"]
    if isinstance(raw, (str, bytes)) or not isinstance(raw, Sequence) or len(raw) == 0:
        raise ValueError("equal_cost.k_values must be a non-empty list of positive integers")
    ks = set()
    for v in raw:
        if isinstance(v, bool) or not isinstance(v, (int, np.integer)):
            raise ValueError(f"equal_cost.k_values entry {v!r} is not an integer")
        if v < 1:
            raise ValueError(f"equal_cost.k_values entry {v} must be positive")
        if v > n_candidates:
            raise ValueError(f"equal_cost.k_values entry {v} exceeds the pool size {n_candidates}")
        ks.add(int(v))
    return tuple(sorted(ks))


EQUAL_COST_LABEL = "equal cost, unit cost per site"
EQUAL_COST_STRATEGIES = ("greedy", "stratified", "random", "coverage_only")


def run_equal_cost(pw: PathwayStudy, k_values: Sequence[int], seeds: Sequence[int]) -> Dict[int, Cell]:
    """One unit-cost Cell per k: cost assumption "unit", cval 1.0, multiplier 1.0, budget float(k) (Req 6.1-6.5).
    Independent of the budget grid; ``build_sensitivity_grid`` is not called."""
    mult = {i: 1.0 for i in pw.ids}
    return {int(k): Cell(pw, "unit", 1.0, float(k), mult, seeds, "unit cost per site, equal cost")
            for k in k_values}


def _equal_cost_entry(c: Cell, k: int, name: str) -> tuple:
    """(result dict, n_selected, shortfall_reason) for one strategy in one unit-cost cell."""
    n_pool = len(c.pw.ids)
    if name == "greedy":
        r = c.greedy_dict
    else:
        r = c.by_name[name]
    if r.get("status") != "computed":
        return r, None, str(r.get("invalid_reason") or "invalid")
    if name == "random":
        n = k if k <= n_pool else n_pool
    else:
        n = len(r["selected"])
    reason = ""
    if n != k:
        if name == "greedy":
            reason = c.greedy.stop_reason if c.greedy.stop_reason == "no_affordable_gain" else "pool_smaller_than_k"
        elif name == "coverage_only":
            reason = "no_affordable_gain"
        else:
            reason = "pool_smaller_than_k"
        if k > n_pool:
            reason = "pool_smaller_than_k"
    return r, n, reason


def equal_cost_rows(pw: PathwayStudy, cells: Mapping[int, Cell], run_id: str) -> List[dict]:
    """One row per (k, strategy) for ``equal_cost_comparison.csv`` (design Data Models)."""
    rows: List[dict] = []
    for k, c in sorted(cells.items()):
        g_cov = c.greedy.coverage
        for name in EQUAL_COST_STRATEGIES:
            r, n, reason = _equal_cost_entry(c, k, name)
            ok = r.get("status") == "computed"
            cov_v = r.get("coverage", r.get("coverage_mean")) if ok else None
            rows.append({
                "run_id": run_id, "mode": "count", "pathway": pw.name, "cost_assumption": "unit",
                "cost_value": 1.0, "cost_label": EQUAL_COST_LABEL, "k": int(k), "strategy": name,
                "n_selected": n, "meets_k": bool(ok and n == k), "shortfall_reason": reason,
                "coverage": cov_v,
                "coverage_p5": r.get("coverage_p5") if ok else None,
                "coverage_p95": r.get("coverage_p95") if ok else None,
                "n_seeds": r.get("n_seeds") if ok else None,
                "baseline_weighted_distance": pw.baseline_weighted_distance,
                "coverage_fraction_of_baseline_distance": (cov_v / pw.baseline_weighted_distance
                                                           if cov_v is not None else None),
                "greedy_minus_strategy": (g_cov - cov_v) if cov_v is not None else None,
                "fairness_passed": bool(c.fairness["passed"]), "status": r.get("status", "computed")})
    return rows


def equal_cost_selection_rows(pw: PathwayStudy, cells: Mapping[int, Cell], regions: pd.DataFrame,
                              run_id: str, label: str, status: str) -> List[dict]:
    """Greedy steps (order and marginal gain) for every k, for ``equal_cost_selection.csv``."""
    meta = regions.set_index("region_id")
    rows: List[dict] = []
    for k, c in sorted(cells.items()):
        for s in c.greedy.trace:
            r = meta.loc[s.candidate_id] if s.candidate_id in meta.index else None
            rows.append({
                "run_id": run_id, "mode": "count", "pathway": pw.name, "cost_assumption": "unit", "k": int(k),
                "step": s.step, "region_id": s.candidate_id,
                "region_name": None if r is None else r["region_name"],
                "state": None if r is None else r["state"],
                "lat": None if r is None else float(r["lat"]), "lon": None if r is None else float(r["lon"]),
                "marginal_gain": s.gain, "cumulative_coverage": s.cumulative_coverage,
                "label": label, "operational_status": status})
    return rows


def displayed_low_cost_set(selected_counties: pd.DataFrame, pathway: str, k: int,
                           cost_order: Sequence[str]) -> Optional[List[str]]:
    """County ids of the displayed low-cost plan for ``k`` sites, or None when no cell has exactly k steps.
    Same rule as the retired TS ``cellForCount``: among greedy cells (pathway, cost_assumption, budget)
    with exactly k step rows, the cost assumption listed first in ``cost_order`` wins (unlisted last), then
    the smallest budget. Ids are returned in step order (Req 6.8)."""
    df = selected_counties
    if df is None or len(df) == 0:
        return None
    df = df[df["pathway"] == pathway]
    cells = []
    for (cname, budget), g in df.groupby(["cost_assumption", "budget"], sort=False):
        if len(g) == k and not pd.isna(budget):
            cells.append((cname, float(budget), g))
    if not cells:
        return None
    order = list(cost_order)
    rank = lambda c: order.index(c) if c in order else len(order)
    cname, budget, g = min(cells, key=lambda t: (rank(t[0]), t[1]))
    return [str(r) for r in g.sort_values("step")["region_id"]]


def overlap(equal_cost_ids: Sequence[str], displayed_ids: Sequence[str]) -> dict:
    """{"shared": n, "k": k, "jaccard": x} between the equal-cost greedy set and the displayed set (Req 6.8)."""
    a, b = set(map(str, equal_cost_ids)), set(map(str, displayed_ids))
    shared, union = len(a & b), len(a | b)
    return {"shared": shared, "k": len(a), "jaccard": (shared / union) if union else 1.0}


def first_pick_beneficiaries(pw: PathwayStudy, step1: str, regions: pd.DataFrame, top_n: int) -> List[dict]:
    """Target counties helped most by the first greedy pick (Req 5.6).
    Per target: weight * max(base_distance - distance_from_pick, 0). Rows are sorted descending and cut to
    ``top_n``; each carries ``n_targets_improved``, the count of targets with a positive reduction. The sum over
    ALL targets equals step 1's marginal_gain."""
    p = pw.problem
    meta = regions.set_index("region_id")
    target_ids = [i for i in pw.ids if i in meta.index and not pd.isna(meta.loc[i, "production_mg"])]
    if len(target_ids) != len(p.weights):
        raise ValueError("regions do not reproduce the pathway's target counties")
    gain = p.weights * np.maximum(p.base_distance - p.cand_distance[pw.index[str(step1)]], 0.0)
    n_improved = int((gain > 0).sum())
    order = sorted(range(len(gain)), key=lambda t: (-gain[t], target_ids[t]))[:max(int(top_n), 0)]
    rows = []
    for t in order:
        r = meta.loc[target_ids[t]]
        rows.append({"pathway": pw.name, "first_pick": str(step1), "region_id": target_ids[t],
                     "region_name": r.get("region_name"), "state": r.get("state"),
                     "weight": float(p.weights[t]), "base_distance": float(p.base_distance[t]),
                     "distance_from_pick": float(p.cand_distance[pw.index[str(step1)], t]),
                     "weighted_reduction": float(gain[t]), "n_targets_improved": n_improved})
    return rows
