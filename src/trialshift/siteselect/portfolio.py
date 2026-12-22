"""Task 21.4: portfolio with locked sites, comparisons and backups (Requirements 45.3 to 45.9).

``plan_portfolio`` keeps every locked (must-keep) site, then chooses additional or replacement sites
within the budget by the same production-weighted climate distance-reduction objective and greedy rule
as the county allocation (``allocation.greedy``). Gain is reported relative to the locked network
(existing trial sites plus locked sites). Each choice's contribution is its marginal gain at the step it
was added, so contributions add up to the total gain and overlapping sites are never scored standalone.

Shared climate cells: every candidate in one climate cell gets the cell's mean climate vector (the
climate grid cannot separate them, Requirement 44.4). A second site in a cell already covered adds no
climate gain, so a shared cell is never counted twice. Overlap with existing physical trial sites is
reported per choice. A new trial at a returning farm and a new location are distinct decisions and are
reported as such.

Only candidates whose hard constraints all pass enter the ranking (``constraints.check_constraints``).
Costs are hypothetical units, never currency.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

from trialshift.allocation.greedy import CoverageProblem, greedy_select, standardize
from trialshift.siteselect.constraints import ConstraintTable, Target, check_constraints

OK, INFEASIBLE, NO_BUDGET, MISSING_DATA, NO_FEASIBLE = "ok", "infeasible", "no budget", "missing data", \
    "no feasible site"


@dataclass
class PlanResult:
    status: str
    message: str
    locked: List[str] = field(default_factory=list)
    selected: List[str] = field(default_factory=list)
    contributions: pd.DataFrame = field(default_factory=pd.DataFrame)
    locked_cost: float = 0.0
    total_cost: float = 0.0
    budget: float = 0.0
    start_distance: float = float("nan")     # weighted distance with existing sites only
    locked_distance: float = float("nan")    # with existing + locked
    plan_distance: float = float("nan")      # with existing + locked + selected
    gain_vs_locked: float = float("nan")     # locked_distance - plan_distance
    needs_review: List[str] = field(default_factory=list)
    failed: List[str] = field(default_factory=list)
    trace: Dict[str, Any] = field(default_factory=dict)

    @property
    def plan(self) -> List[str]:
        return [*self.locked, *self.selected]


def _hash(df: pd.DataFrame) -> str:
    return hashlib.sha256(pd.util.hash_pandas_object(df.reset_index(drop=True), index=False).values.tobytes()
                          ).hexdigest()[:16]


def _cell_vectors(cand: pd.DataFrame, covs: Sequence[str]) -> pd.DataFrame:
    """Give every candidate its climate cell's mean vector (same cell, same climate signal)."""
    out = cand.copy()
    if "climate_cell" in out.columns:
        means = out.groupby("climate_cell")[list(covs)].transform("mean")
        out[list(covs)] = means
    return out


def _weighted_distance(targ: np.ndarray, w: np.ndarray, pts: np.ndarray) -> float:
    if len(pts) == 0:
        return float("inf")
    return float(w @ cdist(targ, pts).min(axis=1))


def plan_portfolio(locked: Sequence[str], candidates: pd.DataFrame, constraints: Optional[ConstraintTable],
                   budget: float, *, target: Target, targets: pd.DataFrame, covariates: Sequence[str],
                   existing: Optional[pd.DataFrame] = None, data_versions: Optional[Dict[str, str]] = None,
                   ) -> PlanResult:
    """Plan with locked sites. ``targets`` has the covariates and ``weight``; ``candidates`` has
    ``site_id``, ``cost``, the covariates and optional ``climate_cell`` and ``decision`` columns."""
    covs = list(covariates)
    constraints = constraints if constraints is not None else check_constraints(candidates, target)
    locked = [str(s) for s in locked]
    cand = candidates.copy()
    cand["site_id"] = cand["site_id"].astype(str)
    trace = {"candidate_set_sha": _hash(cand[["site_id", *covs]]) if len(cand) else None,
             "n_candidates": int(len(cand)), "target": target.name, "target_stress": target.stress,
             "planning_cutoff": target.planning_date, "data_versions": data_versions or {},
             "constraints": {"maturity_zones": list(target.maturity_zones),
                             "water_treatment": target.water_treatment,
                             "planting_window": list(target.planting_window), "min_area_ha": target.min_area_ha},
             "budget": budget, "cost_units": "hypothetical cost units (not currency)"}
    res = PlanResult(OK, "", locked=list(locked), budget=float(budget), trace=trace,
                     needs_review=constraints.needs_review(), failed=constraints.failed())

    def stop(status: str, msg: str) -> PlanResult:
        res.status, res.message, res.selected = status, msg, []
        return res

    if isinstance(budget, bool) or not np.isfinite(budget) or budget <= 0:
        return stop(NO_BUDGET, f"No budget: the budget is {budget}; nothing can be planned.")
    unknown = [s for s in locked if s not in set(cand["site_id"])]
    if unknown:
        return stop(INFEASIBLE, f"Infeasible plan: locked site(s) {unknown} are not in the candidate set.")
    status = constraints.status["overall"]
    bad_locked = [s for s in locked if status.get(s) != "pass"]
    if bad_locked:
        why = {s: constraints.reasons.get(s, []) for s in bad_locked}
        return stop(INFEASIBLE, f"Infeasible plan: locked site(s) fail or need review on hard constraints: {why}")
    miss = cand[cand[covs + ["cost"]].isna().any(axis=1)]["site_id"].tolist()
    if any(s in miss for s in locked):
        return stop(MISSING_DATA, f"Missing data: locked site(s) {[s for s in locked if s in miss]} lack climate "
                                  "or cost values.")
    if targets[covs + ["weight"]].isna().any().any() or len(targets) == 0:
        return stop(MISSING_DATA, "Missing data: the target table has missing covariates or weights.")
    cost = cand.set_index("site_id")["cost"]
    res.locked_cost = float(cost.loc[locked].sum()) if locked else 0.0
    if res.locked_cost > budget + 1e-12:
        return stop(INFEASIBLE, f"Infeasible plan: locked sites cost {res.locked_cost:g} hypothetical units, "
                                f"above the budget {budget:g}.")

    cand = _cell_vectors(cand, covs)
    ex = existing if existing is not None and len(existing) else None
    ref = ex[covs].to_numpy(float) if ex is not None else targets[covs].to_numpy(float)
    _, cand_z, targ_z, ex_z = standardize(ref, cand[covs].to_numpy(float), targets[covs].to_numpy(float),
                                          ex[covs].to_numpy(float) if ex is not None else np.zeros((0, len(covs))))
    w = targets["weight"].to_numpy(float)
    w = w / w.sum()
    idx = {s: i for i, s in enumerate(cand["site_id"])}
    lock_z = cand_z[[idx[s] for s in locked]] if locked else np.zeros((0, len(covs)))
    dmax = cdist(targ_z, cand_z).max() + 1.0 if len(cand_z) else 1.0
    base_ex = cdist(targ_z, ex_z).min(axis=1) if len(ex_z) else np.full(len(targ_z), dmax)
    base_lock = np.minimum(base_ex, cdist(targ_z, lock_z).min(axis=1)) if len(lock_z) else base_ex
    res.start_distance = float(w @ base_ex)
    res.locked_distance = float(w @ base_lock)

    elig = [s for s in constraints.eligible() if s not in set(locked) and s not in set(miss) and s in idx]
    remaining = float(budget) - res.locked_cost
    trace["n_eligible_unlocked"] = len(elig)
    if not elig:
        res.plan_distance, res.gain_vs_locked = res.locked_distance, 0.0
        res.contributions = pd.DataFrame(columns=["step", "site_id", "decision", "cost", "contribution",
                                                  "shares_cell_with_existing"])
        return stop(NO_FEASIBLE, "No feasible site: no unlocked candidate passes every hard constraint "
                                 f"({len(res.needs_review)} need review, {len(res.failed)} fail). "
                                 "The locked network is the plan.") if not locked else \
            _finish(res, "No feasible additional site: the locked network is the plan.", NO_FEASIBLE)
    if remaining <= 1e-12:
        res.plan_distance, res.gain_vs_locked = res.locked_distance, 0.0
        res.contributions = pd.DataFrame(columns=["step", "site_id", "decision", "cost", "contribution",
                                                  "shares_cell_with_existing"])
        return _finish(res, "No budget left after the locked sites; the locked network is the plan.", NO_BUDGET)
    sel_idx = [idx[s] for s in elig]
    prob = CoverageProblem(tuple(elig), cost.loc[elig].to_numpy(float), w, base_lock,
                           cdist(cand_z[sel_idx], targ_z))
    g = greedy_select(prob, remaining)
    res.selected = list(g.selected)
    res.total_cost = res.locked_cost + float(g.total_cost)
    chosen_z = cand_z[[idx[s] for s in res.selected]] if res.selected else np.zeros((0, len(covs)))
    cur = np.minimum(base_lock, cdist(targ_z, chosen_z).min(axis=1)) if len(chosen_z) else base_lock
    res.plan_distance = float(w @ cur)
    res.gain_vs_locked = res.locked_distance - res.plan_distance
    ex_cells = set(ex["climate_cell"]) if ex is not None and "climate_cell" in ex.columns else set()
    cmap = cand.set_index("site_id")
    rows = []
    for st in g.trace:
        r = cmap.loc[st.candidate_id]
        rows.append({"step": st.step, "site_id": st.candidate_id, "decision": r.get("decision", "unspecified"),
                     "cost": st.cost, "contribution": st.gain,
                     "shares_cell_with_existing": bool(r.get("climate_cell") in ex_cells)})
    res.contributions = pd.DataFrame(rows)
    return _finish(res, f"Plan with {len(locked)} locked and {len(res.selected)} added site(s).", OK)


def _finish(res: PlanResult, msg: str, status: str) -> PlanResult:
    res.status, res.message = status, msg
    if np.isnan(res.plan_distance):
        res.plan_distance, res.gain_vs_locked = res.locked_distance, 0.0
    return res


def evaluate_selection(sites: Sequence[str], locked: Sequence[str], candidates: pd.DataFrame, *,
                       targets: pd.DataFrame, covariates: Sequence[str],
                       existing: Optional[pd.DataFrame] = None) -> float:
    """Gain relative to the locked network of a given set of added sites (same objective)."""
    covs = list(covariates)
    cand = _cell_vectors(candidates.assign(site_id=candidates["site_id"].astype(str)), covs).set_index("site_id")
    ex = existing if existing is not None and len(existing) else None
    ref = ex[covs].to_numpy(float) if ex is not None else targets[covs].to_numpy(float)
    _, cz, tz, ez = standardize(ref, cand[covs].to_numpy(float), targets[covs].to_numpy(float),
                                ex[covs].to_numpy(float) if ex is not None else np.zeros((0, len(covs))))
    w = targets["weight"].to_numpy(float)
    w = w / w.sum()
    pos = {s: i for i, s in enumerate(cand.index)}
    dmax = cdist(tz, cz).max() + 1.0
    base = cdist(tz, ez).min(axis=1) if len(ez) else np.full(len(tz), dmax)
    lk = [pos[s] for s in locked]
    if lk:
        base = np.minimum(base, cdist(tz, cz[lk]).min(axis=1))
    add = [pos[s] for s in sites if s not in set(locked)]
    cur = np.minimum(base, cdist(tz, cz[add]).min(axis=1)) if add else base
    return float(w @ base - w @ cur)


def comparisons(res: PlanResult, candidates: pd.DataFrame, constraints: ConstraintTable, *,
                targets: pd.DataFrame, covariates: Sequence[str], existing: Optional[pd.DataFrame] = None,
                coordinator_plan: Optional[Sequence[str]] = None, draws: int = 200, seed: int = 303
                ) -> pd.DataFrame:
    """Proposed plan vs coordinator plan, matched random and simple geographic spread (same budget,
    same eligible pool, same locked network)."""
    elig = [s for s in constraints.eligible() if s not in set(res.locked)]
    cost = candidates.assign(site_id=candidates["site_id"].astype(str)).set_index("site_id")["cost"]
    remaining = res.budget - res.locked_cost
    kw = dict(targets=targets, covariates=covariates, existing=existing)
    rows = [{"plan": "proposed (greedy)", "n_added": len(res.selected), "added_cost": res.total_cost - res.locked_cost,
             "gain_vs_locked": res.gain_vs_locked, "note": ""}]
    if coordinator_plan is not None:
        cp = [str(s) for s in coordinator_plan if str(s) not in set(res.locked)]
        bad = [s for s in cp if s not in set(elig)]
        rows.append({"plan": "coordinator plan", "n_added": len(cp), "added_cost": float(cost.loc[cp].sum()),
                     "gain_vs_locked": evaluate_selection(cp, res.locked, candidates, **kw),
                     "note": f"sites not passing hard constraints: {bad}" if bad else ""})
    rng = np.random.default_rng(seed)
    gains = []
    for _ in range(draws):
        order = rng.permutation(elig)
        pick, spent = [], 0.0
        for s in order:
            if spent + cost[s] <= remaining + 1e-12:
                pick.append(s)
                spent += cost[s]
        gains.append(evaluate_selection(pick, res.locked, candidates, **kw))
    gains = np.array(gains) if gains else np.array([0.0])
    rows.append({"plan": "matched random (mean)", "n_added": None, "added_cost": None,
                 "gain_vs_locked": float(gains.mean()),
                 "note": f"{draws} draws, seed {seed}; 5th-95th percentile "
                         f"{np.percentile(gains, 5):.4f} to {np.percentile(gains, 95):.4f}"})
    rows.append({"plan": "geographic spread", **_spread(res, candidates, elig, cost, remaining, kw)})
    return pd.DataFrame(rows)


def _spread(res, candidates, elig, cost, remaining, kw) -> Dict[str, Any]:
    """Farthest-point spread on the planar coordinates (x_km, y_km), from the locked network."""
    xy = candidates.assign(site_id=candidates["site_id"].astype(str)).set_index("site_id")[["x_km", "y_km"]]
    anchor = [xy.loc[s].to_numpy(float) for s in res.locked]
    pick, spent, pool = [], 0.0, [s for s in sorted(elig)]
    while True:
        aff = [s for s in pool if spent + cost[s] <= remaining + 1e-12]
        if not aff:
            break
        if anchor:
            d = {s: min(np.linalg.norm(xy.loc[s].to_numpy(float) - a) for a in anchor) for s in aff}
        else:
            c = xy.loc[aff].mean().to_numpy(float)
            d = {s: np.linalg.norm(xy.loc[s].to_numpy(float) - c) for s in aff}
        s = max(aff, key=lambda k: (d[k], k))
        pick.append(s)
        spent += cost[s]
        anchor.append(xy.loc[s].to_numpy(float))
        pool.remove(s)
    return {"n_added": len(pick), "added_cost": spent,
            "gain_vs_locked": evaluate_selection(pick, res.locked, candidates, **kw), "note": "farthest-point"}


def backup(unavailable: str, locked: Sequence[str], candidates: pd.DataFrame, budget: float, *,
           target: Target, targets: pd.DataFrame, covariates: Sequence[str],
           existing: Optional[pd.DataFrame] = None, data_versions: Optional[Dict[str, str]] = None) -> PlanResult:
    """Remove the unavailable field (access revoked) and recompute the plan from scratch."""
    cand = candidates[candidates["site_id"].astype(str) != str(unavailable)]
    lk = [s for s in locked if str(s) != str(unavailable)]
    res = plan_portfolio(lk, cand, None, budget, target=target, targets=targets, covariates=covariates,
                         existing=existing, data_versions=data_versions)
    res.trace["removed"] = str(unavailable)
    res.trace["removed_was_locked"] = str(unavailable) in set(map(str, locked))
    res.message = f"Backup without {unavailable}: " + res.message
    return res


def result_dict(res: PlanResult) -> Dict[str, Any]:
    d = {k: getattr(res, k) for k in ("status", "message", "locked", "selected", "locked_cost", "total_cost",
                                      "budget", "start_distance", "locked_distance", "plan_distance",
                                      "gain_vs_locked", "needs_review", "failed", "trace")}
    d["contributions"] = res.contributions.to_dict(orient="records")
    return json.loads(json.dumps(d, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
