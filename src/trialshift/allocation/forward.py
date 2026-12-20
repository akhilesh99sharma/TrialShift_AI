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
