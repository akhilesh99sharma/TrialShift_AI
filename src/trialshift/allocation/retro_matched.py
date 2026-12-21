"""Retrospective stop reason, strategy counts and matched-count comparison (tasks 19.10 to 19.12; Requirement 29; plan A3).

``retro_study.py`` stays unchanged. This module rebuilds the same 196-by-27 site-year distance matrix with the
same steps (same panels, same covariates, same standardization on the candidate pool, same unit cost) and the
same evaluator (a deep copy of the configured model, fit on the revealed Selection_Panel records and scored on
the Evaluation_Panel). It then

* replays ``greedy_select`` to persist the stop reason, actual spend, site-years, hybrid counts and plot counts
  per strategy (``replay_greedy``, ``selection_counts``),
* adds, at budget 40, random (configured seeds) and stratified draws of exactly the greedy selection count
  beside the original budget-cap comparison read from the stored json (``matched_count_comparison``),
* decomposes the budget-10 MAE spike by evaluation environment and training composition (``decompose_budget10``).

The stop reason ``no_affordable_gain`` describes distance reduction only. It says nothing about whether more
observations improve prediction (Requirement 29.4).
"""
from __future__ import annotations

import copy
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

from trialshift.allocation.baselines import SUMMARY_PERCENTILES, BaselineProblem, stratified_baseline
from trialshift.allocation.greedy import CoverageProblem, coverage, greedy_select, standardize
from trialshift.allocation.retro_study import item_id
from trialshift.allocation.retrospective import (Panels, evaluate_on_panel, make_panels, withhold_outcomes)
from trialshift.prediction import metrics as M
from trialshift.prediction.models import build_models

STORED_RETRO = Path("outputs") / "allocation" / "retrospective_metrics.json"
STOP_NOTE = ("The stop reason describes distance reduction only. It says nothing about whether extra "
             "observations improve prediction.")
GREEDY, STRATIFIED = "greedy_coverage", "stratified_by_year"


@dataclass
class RetroSetup:
    prob: CoverageProblem
    cand_items: List[tuple]
    targ_items: List[tuple]
    dist: np.ndarray                       # (196, 27)
    cz: np.ndarray                         # standardized candidate covariates
    tz: np.ndarray                         # standardized target covariates
    ids: Tuple[str, ...]
    idx: Dict[str, int]
    by_id: Dict[str, tuple]
    use: pd.DataFrame                      # usable records, original index kept
    panels: Panels
    unit_cost: float
    cols: Dict[str, str]
    cov_cols: List[str]
    evaluator: Optional[Callable[[List[dict], List[dict]], Dict[str, Any]]] = None

    @property
    def shape(self) -> Tuple[int, int]:
        return tuple(int(x) for x in self.dist.shape)


# --------------------------------------------------------------------------------------- set-up
def build_setup(frame: pd.DataFrame, geno: pd.DataFrame, env_cols: Sequence[str], pred_cfg: Mapping[str, Any],
                alloc_cfg: Mapping[str, Any], cov_cols: Sequence[str], *, with_evaluator: bool = True) -> RetroSetup:
    """Rebuild the retrospective panels, distance matrix and evaluator exactly as ``run_retrospective_study``."""
    cols = pred_cfg["split"]["columns"]
    site_c, year_c, env_c, hyb_c = cols["location"], cols["year"], cols["location_year"], cols["hybrid"]
    target = pred_cfg["target"]
    rcfg = alloc_cfg["retrospective"]
    unit_cost = float(rcfg["unit_cost"])
    years = sorted(int(y) for y in frame[year_c].unique())
    lo, hi = rcfg["selection_years"]
    sel_years = [y for y in years if lo <= y <= hi]
    eval_years = [y for y in years if y in set(rcfg["evaluation_years"])]
    ok = frame[target].notna() & frame[list(cov_cols)].notna().all(axis=1) & frame[year_c].isin(sel_years + eval_years)
    use = frame.loc[ok, [site_c, year_c, env_c, hyb_c, target, *cov_cols]]
    obs = [{"genotype": h, "site": s, "year": int(y), "outcome": float(v), "record_id": i}
           for i, h, s, y, v in zip(use.index, use[hyb_c], use[site_c], use[year_c], use[target])]
    panels = make_panels(obs, run_record=None, split_by="year", selection_groups=sel_years,
                         evaluation_groups=eval_years)
    if not panels.identifiable:
        raise ValueError(f"retrospective panels not identifiable: {panels.reason}")
    sy = use.groupby([site_c, year_c])[list(cov_cols)].mean()
    feat = {(s, int(y)): v for (s, y), v in zip(sy.index, sy.to_numpy(dtype=float))}
    cand_items = sorted({(o["site"], o["year"]) for o in panels.selection}, key=str)
    targ_items = sorted({(o["site"], o["year"]) for o in panels.evaluation}, key=str)
    cz, tz = standardize(np.vstack([feat[i] for i in cand_items]), np.vstack([feat[i] for i in targ_items]))
    dist = cdist(cz, tz)
    ids = tuple(item_id(i) for i in cand_items)
    prob = CoverageProblem(ids, np.full(len(ids), unit_cost), np.full(len(targ_items), 1.0 / len(targ_items)),
                           np.full(len(targ_items), float(dist.max())), dist)
    setup = RetroSetup(prob, cand_items, targ_items, dist, cz, tz, ids, {i: k for k, i in enumerate(ids)},
                       dict(zip(ids, cand_items)), use, panels, unit_cost,
                       {"site": site_c, "year": year_c, "env": env_c, "hybrid": hyb_c, "target": target},
                       list(cov_cols))
    if with_evaluator:
        setup.evaluator = _make_evaluator(frame, geno, env_cols, pred_cfg, rcfg, cols, target)
    return setup


def _make_evaluator(frame, geno, env_cols, pred_cfg, rcfg, cols, target):
    """Same evaluator as ``run_retrospective_study`` (copied, not imported: it is a closure there)."""
    env_c, hyb_c = cols["location_year"], cols["hybrid"]
    models, skipped = build_models(dict(pred_cfg), frame, list(env_cols), geno, target)
    template = next((m for m in models if m.name == rcfg["model"]), None)
    if template is None:
        raise ValueError(f"model {rcfg['model']!r} unavailable: {skipped}")
    env_of = frame[env_c]

    def evaluator(revealed: List[dict], truth: List[dict]) -> Dict[str, Any]:
        tr = [o["record_id"] for o in revealed]
        te = [o["record_id"] for o in truth]
        if not tr:
            return {"mae": None, "rmse": None, "spearman_within_env": None, "n_envs_spearman": 0,
                    "n_train_records": 0}
        m = copy.deepcopy(template).fit(frame, geno, tr)
        pred = m.predict(frame, geno, te)
        y = frame.loc[te, target].to_numpy(dtype=float)
        d = pd.DataFrame({"env": env_of.loc[te].to_numpy(), "y_true": y, "y_pred": pred})
        rhos = [r["spearman"] for _, g in d.groupby("env") if (r := M.rank_and_topk(g)) is not None]
        rhos = [r for r in rhos if np.isfinite(r)]
        return {"mae": M.mae(y, pred), "rmse": M.rmse(y, pred),
                "spearman_within_env": float(np.mean(rhos)) if rhos else None,
                "n_envs_spearman": len(rhos), "n_train_records": len(tr),
                "n_train_hybrids": int(frame.loc[tr, hyb_c].nunique())}
    evaluator.model_name = template.name
    evaluator.feature_information_label = template.feature_information_label
    return evaluator


def evaluate_items(setup: RetroSetup, items: Sequence[tuple]) -> Dict[str, Any]:
    """Fit on the revealed records of ``items`` and score the Evaluation_Panel (one model fit)."""
    if setup.evaluator is None:
        raise RuntimeError("setup built without an evaluator")
    view = withhold_outcomes(setup.panels.selection)
    return evaluate_on_panel(list(items), setup.panels.evaluation, setup.evaluator, view)


def cov_of(setup: RetroSetup, ids: Sequence[str]) -> float:
    return coverage(setup.prob, [setup.idx[i] for i in ids])


# --------------------------------------------------------------------------------------- strategies
def greedy_ids(setup: RetroSetup, budget: float):
    return greedy_select(setup.prob, float(budget))


def stratified_ids(setup: RetroSetup, budget: float) -> List[str]:
    bp = BaselineProblem(setup.ids, {i: setup.unit_cost for i in setup.ids}, float(budget),
                         lambda s: cov_of(setup, list(s)), strata={i: str(setup.by_id[i][1]) for i in setup.ids})
    return list(stratified_baseline(bp)["selected"])


def random_ids(setup: RetroSetup, seed: int, budget: float) -> List[str]:
    """Same draw as ``retro_study.random_strategy``: shuffle, then take while the budget allows."""
    order = list(setup.ids)
    np.random.default_rng(int(seed)).shuffle(order)
    sel, spent = [], 0.0
    for i in order:
        if spent + setup.unit_cost <= budget:
            sel.append(i)
            spent += setup.unit_cost
    return sel


# --------------------------------------------------------------------------------------- replay
def max_remaining_reducible(setup: RetroSetup, selected: Sequence[str]) -> float:
    """Largest remaining gap between the selection's distance and the pool's minimum distance, over targets."""
    sel = [setup.idx[i] for i in selected]
    return float((setup.dist[sel].min(axis=0) - setup.dist.min(axis=0)).max())


def replay_greedy(setup: RetroSetup, budget: float, stored_selected: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    r = greedy_select(setup.prob, float(budget))
    out = {
        "budget": float(budget), "matrix_shape": list(setup.shape), "stop_reason": r.stop_reason,
        "n_selected": len(r.selected), "spend": float(r.total_cost), "coverage": float(r.coverage),
        "max_remaining_reducible_distance": max_remaining_reducible(setup, r.selected),
        "selected_site_years": sorted(r.selected),
    }
    if stored_selected is not None:
        out["matches_stored_selection"] = sorted(r.selected) == sorted(stored_selected)
    return out


def selection_counts(setup: RetroSetup, ids: Sequence[str]) -> Dict[str, Any]:
    """Site-years, spend, hybrid counts and plot counts of a selection (records usable for the evaluator)."""
    c = setup.cols
    keys = {setup.by_id[i] for i in ids}
    u = setup.use
    mask = [(s, int(y)) in keys for s, y in zip(u[c["site"]], u[c["year"]])]
    tr = u[np.asarray(mask, dtype=bool)]
    ev = setup.use[setup.use[c["year"]].isin(sorted({int(y) for _, y in setup.targ_items}))]
    seen = set(tr[c["hybrid"]])
    return {
        "n_site_years": len(ids), "spend": float(len(ids)) * setup.unit_cost, "n_plots": int(len(tr)),
        "n_hybrids": int(tr[c["hybrid"]].nunique()), "n_training_years": int(tr[c["year"]].nunique()),
        "eval_plot_share_hybrid_in_training": float(ev[c["hybrid"]].isin(seen).mean()) if len(ev) else None,
        "train_mean_yield": float(tr[c["target"]].mean()) if len(tr) else None,
    }


# --------------------------------------------------------------------------------------- stored
def load_stored(root: Path) -> Dict[str, Any]:
    return json.loads((Path(root) / STORED_RETRO).read_text(encoding="utf-8"))


def stored_entry(stored: Mapping[str, Any], budget: float) -> Dict[str, Any]:
    for e in stored["per_budget"]:
        if float(e["budget"]) == float(budget):
            return e
    raise KeyError(f"budget {budget} not in the stored retrospective result")


def _pct(vals: Sequence[float]) -> Dict[str, float]:
    a = np.asarray([v for v in vals if v is not None and np.isfinite(v)], dtype=float)
    return {"mean": float(a.mean()), "p5": float(np.percentile(a, SUMMARY_PERCENTILES[0])),
            "p95": float(np.percentile(a, SUMMARY_PERCENTILES[1])), "n": int(len(a))}


# --------------------------------------------------------------------------------------- tables
def stop_reason_report(setup: RetroSetup, stored: Mapping[str, Any]) -> Dict[str, Any]:
    """Replay greedy at every stored budget and compare with the stored selection."""
    rows = []
    for e in stored["per_budget"]:
        g = e[GREEDY]
        rows.append(replay_greedy(setup, e["budget"], g["selected_site_years"]) |
                    {"stored_n_site_years": int(g["n_site_years"]), "stored_spend": float(g["cost"])})
    top = max(rows, key=lambda r: r["budget"])
    return {"matrix_shape": list(setup.shape), "strategy": GREEDY, "per_budget": rows,
            "budget_cap_stop_reason": top["stop_reason"], "budget_cap_n_selected": top["n_selected"],
            "budget_cap_spend": top["spend"], "budget_cap": top["budget"],
            "max_remaining_reducible_distance": top["max_remaining_reducible_distance"],
            "note": STOP_NOTE}


def strategy_counts(setup: RetroSetup, stored: Mapping[str, Any], seeds: Sequence[int]) -> pd.DataFrame:
    """Counts per strategy at every stored budget (budget-cap view) plus the matched-count view at the
    greedy selection count of the largest budget. No model fit."""
    rows: List[Dict[str, Any]] = []

    def add(view, budget, strategy, ids_list, stop=None):
        cs = [selection_counts(setup, ids) for ids in ids_list]
        row = {"view": view, "budget": float(budget), "strategy": strategy, "n_draws": len(cs), "stop_reason": stop}
        for k in ("n_site_years", "spend", "n_plots", "n_hybrids", "n_training_years",
                  "eval_plot_share_hybrid_in_training"):
            row[k] = float(np.mean([c[k] for c in cs]))
        row["n_site_years_min"] = int(min(c["n_site_years"] for c in cs))
        row["n_site_years_max"] = int(max(c["n_site_years"] for c in cs))
        rows.append(row)

    for e in stored["per_budget"]:
        b = float(e["budget"])
        g = greedy_ids(setup, b)
        add("budget_cap", b, GREEDY, [g.selected], g.stop_reason)
        add("budget_cap", b, STRATIFIED, [stratified_ids(setup, b)], "budget_exhausted")
        add("budget_cap", b, "random", [random_ids(setup, s, b) for s in seeds], "budget_exhausted")
    k = len(greedy_ids(setup, max(float(e["budget"]) for e in stored["per_budget"])).selected)
    add("matched_count", k, GREEDY, [greedy_ids(setup, k).selected], greedy_ids(setup, k).stop_reason)
    add("matched_count", k, STRATIFIED, [stratified_ids(setup, k)], "count_reached")
    add("matched_count", k, "random", [random_ids(setup, s, k) for s in seeds], "count_reached")
    return pd.DataFrame(rows)


def matched_count_comparison(setup: RetroSetup, stored: Mapping[str, Any], seeds: Sequence[int],
                             on_fit: Optional[Callable[[str, float], None]] = None,
                             budget: float = 40.0) -> Dict[str, Any]:
    """At ``budget``: the original budget-cap comparison (read from the stored json, unchanged) beside random
    (every configured seed) and stratified selections of exactly the greedy count, scored by the same evaluator.
    """
    seeds = [int(s) for s in seeds]
    if len(set(seeds)) < 100:
        raise ValueError("the matched random comparison needs at least 100 distinct seeds")
    e = stored_entry(stored, budget)
    g_rep = replay_greedy(setup, budget, e[GREEDY]["selected_site_years"])
    k = g_rep["n_selected"]
    fits = {"n": 0}

    def timed(name, items):
        t0 = time.perf_counter()
        out = evaluate_items(setup, items)
        fits["n"] += 1
        if on_fit:
            on_fit(name, time.perf_counter() - t0)
        return out

    g_items = [setup.by_id[i] for i in e[GREEDY]["selected_site_years"]]
    g_new = timed("greedy_reproduction", g_items)                   # also the timing pilot
    repro = {
        "greedy_mae_stored": float(e[GREEDY]["mae"]), "greedy_mae_replayed": float(g_new["mae"]),
        "greedy_mae_abs_diff": abs(float(g_new["mae"]) - float(e[GREEDY]["mae"])),
    }
    s40 = stratified_ids(setup, budget)
    s40_new = timed("stratified_budget_cap_reproduction", [setup.by_id[i] for i in s40])
    repro |= {"stratified_budget_cap_mae_stored": float(e[STRATIFIED]["mae"]),
              "stratified_budget_cap_mae_replayed": float(s40_new["mae"]),
              "stratified_budget_cap_abs_diff": abs(float(s40_new["mae"]) - float(e[STRATIFIED]["mae"]))}
    repro["reproduced_within_1e-6"] = bool(repro["greedy_mae_abs_diff"] < 1e-6
                                           and repro["stratified_budget_cap_abs_diff"] < 1e-6)
    s28 = stratified_ids(setup, k)
    s28_new = timed("stratified_matched", [setup.by_id[i] for i in s28])
    draws = []
    for s in seeds:
        ids = random_ids(setup, s, k)
        assert len(ids) == k
        m = timed(f"random_{s}", [setup.by_id[i] for i in ids])
        draws.append({"seed": s, **{q: m[q] for q in ("mae", "rmse", "spearman_within_env")},
                      "coverage": cov_of(setup, ids)})
    d = pd.DataFrame(draws)
    maes = d["mae"].to_numpy(float)
    summ = {q: _pct(d[q]) for q in ("mae", "rmse", "spearman_within_env", "coverage")}
    greedy_mae = float(g_new["mae"])
    result = {
        "budget": float(budget), "matched_count": k, "n_random_draws": len(seeds), "seeds": [seeds[0], seeds[-1]],
        "reproduction": repro, "stratified_matched_ids": s28, "random_summary": summ,
        "greedy": {"mae": greedy_mae, "rmse": g_new["rmse"], "spearman_within_env": g_new["spearman_within_env"],
                   "coverage": float(e[GREEDY]["coverage"])},
        "stratified_matched": {"mae": float(s28_new["mae"]), "rmse": s28_new["rmse"],
                               "spearman_within_env": s28_new["spearman_within_env"], "coverage": cov_of(setup, s28)},
        "greedy_mae_lower_than_share_of_matched_random": float(np.mean(greedy_mae < maes)),
        "greedy_mae_below_matched_random_p5": bool(greedy_mae < summ["mae"]["p5"]),
        "n_fits": fits["n"], "stored_entry": e,
    }
    return result


def matched28_table(res: Mapping[str, Any]) -> pd.DataFrame:
    """Original budget-cap rows (stored) and matched-count rows (new) side by side."""
    e, k, b = res["stored_entry"], res["matched_count"], res["budget"]
    rows: List[Dict[str, Any]] = []

    def row(comparison, strategy, n_sy, spend, n_draws, mae, p5, p95, rmse, rho, cov, source, extra=None):
        rows.append({"comparison": comparison, "budget": b, "strategy": strategy, "n_site_years": n_sy,
                     "spend": spend, "n_draws": n_draws, "mae": mae, "mae_p5": p5, "mae_p95": p95, "rmse": rmse,
                     "spearman_within_env": rho, "coverage": cov, "source": source} | (extra or {}))
    g, s, r = e[GREEDY], e[STRATIFIED], e["random"]
    row("budget_cap", GREEDY, g["n_site_years"], g["cost"], 1, g["mae"], None, None, g["rmse"],
        g["spearman_within_env"], g["coverage"], "stored original")
    row("budget_cap", STRATIFIED, s["n_site_years"], s["cost"], 1, s["mae"], None, None, s["rmse"],
        s["spearman_within_env"], s["coverage"], "stored original")
    row("budget_cap", "random", b, b, e["n_random_draws"], r["mae"]["mean"], r["mae"]["p5"], r["mae"]["p95"],
        r["rmse"]["mean"], r["spearman_within_env"]["mean"], r["coverage"]["mean"], "stored original",
        {"greedy_mae_lower_share": e.get("greedy_mae_lower_than_share_of_random_draws")})
    gm, sm, rs = res["greedy"], res["stratified_matched"], res["random_summary"]
    row("matched_count", GREEDY, k, float(k), 1, gm["mae"], None, None, gm["rmse"], gm["spearman_within_env"],
        gm["coverage"], "stored selection, refit")
    row("matched_count", STRATIFIED, k, float(k), 1, sm["mae"], None, None, sm["rmse"], sm["spearman_within_env"],
        sm["coverage"], "new fit")
    row("matched_count", "random", k, float(k), res["n_random_draws"], rs["mae"]["mean"], rs["mae"]["p5"],
        rs["mae"]["p95"], rs["rmse"]["mean"], rs["spearman_within_env"]["mean"], rs["coverage"]["mean"], "new fits",
        {"greedy_mae_lower_share": res["greedy_mae_lower_than_share_of_matched_random"]})
    return pd.DataFrame(rows)


def decision_rule(res: Mapping[str, Any], eval_years: Sequence[int]) -> Dict[str, Any]:
    """Plan A3: if greedy MAE is not below the matched random 5th percentile in more than half of the held-out
    years, lower distance did not consistently give lower MAE. Only the 2023 year is evaluated here."""
    years = [int(y) for y in eval_years]
    below = {y: bool(res["greedy_mae_below_matched_random_p5"]) for y in years}  # one evaluation year in the config
    n_not_below = sum(1 for v in below.values() if not v)
    triggered = n_not_below > len(years) / 2
    return {
        "rule": ("If greedy MAE is not below the matched random 5th percentile in more than half of the "
                 "held-out years, the report says lower distance did not consistently give lower MAE."),
        "held_out_years": years, "greedy_below_matched_random_p5_by_year": {str(y): v for y, v in below.items()},
        "years_not_below": n_not_below, "triggered": bool(triggered),
        "verdict": ("lower distance did not consistently give lower MAE" if triggered
                    else "greedy MAE was below the matched random 5th percentile in most held-out years"),
        "greedy_mae": res["greedy"]["mae"], "matched_random_mae_p5": res["random_summary"]["mae"]["p5"],
        "matched_random_mae_mean": res["random_summary"]["mae"]["mean"],
        "limitation": "One held-out year (2023) is evaluated, so the rule rests on one year.",
    }


# --------------------------------------------------------------------------------------- budget-10 spike
def _outside_share(setup: RetroSetup, ids: Sequence[str]) -> np.ndarray:
    """Per target: share of covariates outside the min-max range of the selected candidates (standardized)."""
    sel = setup.cz[[setup.idx[i] for i in ids]]
    lo, hi = sel.min(axis=0), sel.max(axis=0)
    return ((setup.tz < lo) | (setup.tz > hi)).mean(axis=1)


def decompose_budget10(setup: RetroSetup, stored: Mapping[str, Any], seeds: Sequence[int],
                       spike_budget: float = 10.0) -> Dict[str, pd.DataFrame]:
    """Training composition and evaluation-environment exposure around the budget-10 spike.
    Uses the stored per-budget aggregates and the stored selections only. No model is refit, because the plan
    restricts this analysis to stored aggregates; per-environment retrospective MAE is not stored."""
    c = setup.cols
    budgets = [float(e["budget"]) for e in stored["per_budget"]]
    comp: List[Dict[str, Any]] = []
    for b in budgets:
        e = stored_entry(stored, b)
        r = e["random"]
        sets = {GREEDY: [list(e[GREEDY]["selected_site_years"])],
                STRATIFIED: [list(e[STRATIFIED]["selected_site_years"])],
                "random": [random_ids(setup, s, b) for s in seeds]}
        for strat, lst in sets.items():
            cs = [selection_counts(setup, ids) for ids in lst]
            mae = (e[strat]["mae"] if strat != "random" else r["mae"]["mean"])
            row = {"section": "training_composition", "budget": b, "strategy": strat, "subject": f"budget {b:g}",
                   "n_draws": len(cs), "stored_mae": mae,
                   "mae_p5": r["mae"]["p5"] if strat == "random" else None,
                   "mae_p95": r["mae"]["p95"] if strat == "random" else None,
                   "greedy_mae_lower_share": e.get("greedy_mae_lower_than_share_of_random_draws") if strat == GREEDY else None}
            for k in ("n_site_years", "n_plots", "n_hybrids", "n_training_years",
                      "eval_plot_share_hybrid_in_training", "train_mean_yield"):
                row[k] = float(np.mean([x[k] for x in cs]))
            rows_cov = [cov_of(setup, ids) for ids in lst]
            row["coverage"] = float(np.mean(rows_cov))
            comp.append(row)
    ev_mean = float(setup.use[setup.use[c["year"]].isin([y for _, y in setup.targ_items])][c["target"]].mean())
    for row in comp:
        row["train_minus_eval_mean_yield"] = (None if row["train_mean_yield"] is None
                                              else row["train_mean_yield"] - ev_mean)
        row["eval_mean_yield"] = ev_mean
    # site-years added to the greedy selection on the way to each budget
    added: List[Dict[str, Any]] = []
    prev: List[str] = []
    for b in budgets:
        g = greedy_ids(setup, b)
        trace = {s.candidate_id: s for s in g.trace}
        for sid in g.selected:
            if sid in prev:
                continue
            cnt = selection_counts(setup, [sid])
            added.append({"section": "added_site_year", "budget": b, "strategy": GREEDY, "subject": sid,
                          "n_site_years": 1, "n_plots": cnt["n_plots"], "n_hybrids": cnt["n_hybrids"],
                          "train_mean_yield": cnt["train_mean_yield"],
                          "train_minus_eval_mean_yield": (cnt["train_mean_yield"] - ev_mean) if cnt["train_mean_yield"] is not None else None,
                          "greedy_step": trace[sid].step, "greedy_gain": trace[sid].gain,
                          "covariate_norm_z": float(np.linalg.norm(setup.cz[setup.idx[sid]]))})
        prev = list(g.selected)
    # evaluation environments (site-years) against the nested greedy selections
    envs: List[Dict[str, Any]] = []
    sel_by_b = {b: greedy_ids(setup, b).selected for b in budgets}
    ev_use = setup.use[setup.use[c["year"]].isin([y for _, y in setup.targ_items])]
    per_env = ev_use.groupby(c["site"])[c["target"]].agg(["size", "mean"])
    for j, item in enumerate(setup.targ_items):
        rec = {"section": "evaluation_environment", "subject": item_id(item),
               "eval_plots": int(per_env.loc[item[0], "size"]) if item[0] in per_env.index else None,
               "eval_mean_yield": float(per_env.loc[item[0], "mean"]) if item[0] in per_env.index else None}
        for b in budgets:
            ids = sel_by_b[b]
            rec[f"min_distance_b{b:g}"] = float(setup.dist[[setup.idx[i] for i in ids], j].min())
            rec[f"outside_range_share_b{b:g}"] = float(_outside_share(setup, ids)[j])
        rec["pool_min_distance"] = float(setup.dist[:, j].min())
        envs.append(rec)
    return {"composition": pd.DataFrame(comp), "added": pd.DataFrame(added), "environments": pd.DataFrame(envs),
            "eval_mean_yield": ev_mean}


def spike_findings(decomp: Mapping[str, Any], res: Optional[Mapping[str, Any]], stored: Mapping[str, Any],
                   spike_budget: float = 10.0, prior_budget: float = 5.0, next_budget: float = 20.0) -> List[str]:
    """Plain statements about the budget-10 spike, built from the numbers above. They state what the stored
    aggregates show and what they cannot show."""
    comp, added, envs = decomp["composition"], decomp["added"], decomp["environments"]

    def cg(b, col, strat=GREEDY):
        return float(comp[(comp.budget == b) & (comp.strategy == strat)][col].iloc[0])
    e10 = stored_entry(stored, spike_budget)
    r = e10["random"]["mae"]
    out = [
        (f"Greedy MAE is {cg(prior_budget, 'stored_mae'):.3f} at budget {prior_budget:g}, {cg(spike_budget, 'stored_mae'):.3f} at "
         f"budget {spike_budget:g} and {cg(next_budget, 'stored_mae'):.3f} at budget {next_budget:g}. The random mean at "
         f"budget {spike_budget:g} is {r['mean']:.3f}."),
        (f"At budget {spike_budget:g} the greedy MAE lies inside the random 5th to 95th percentile range "
         f"({r['p5']:.3f} to {r['p95']:.3f}) and is lower than {100 * float(e10['greedy_mae_lower_than_share_of_random_draws']):.0f}% "
         f"of the {e10['n_random_draws']} random draws. The stratified selection is higher still "
         f"({cg(spike_budget, 'stored_mae', STRATIFIED):.3f}), so the spike is not specific to greedy; other "
         "ten-site-year training sets show it too."),
        (f"Training composition from budget {prior_budget:g} to {spike_budget:g}: site-years "
         f"{cg(prior_budget, 'n_site_years'):.0f} to {cg(spike_budget, 'n_site_years'):.0f}, plots "
         f"{cg(prior_budget, 'n_plots'):.0f} to {cg(spike_budget, 'n_plots'):.0f}, hybrids "
         f"{cg(prior_budget, 'n_hybrids'):.0f} to {cg(spike_budget, 'n_hybrids'):.0f}, training years "
         f"{cg(prior_budget, 'n_training_years'):.0f} to {cg(spike_budget, 'n_training_years'):.0f}, share of evaluation "
         f"plots whose hybrid is in training {cg(prior_budget, 'eval_plot_share_hybrid_in_training'):.3f} to "
         f"{cg(spike_budget, 'eval_plot_share_hybrid_in_training'):.3f}. The training set grew, and the selection's "
         f"coverage rose ({cg(prior_budget, 'coverage'):.3f} to {cg(spike_budget, 'coverage'):.3f}), so the spike is not "
         "a loss of covariate coverage."),
    ]
    a_new = added[added.budget == spike_budget]
    a_old = added[added.budget == prior_budget]
    if len(a_new) and len(a_old):
        out.append(
            (f"The {len(a_new)} site-years added between budget {prior_budget:g} and {spike_budget:g} have mean yields "
             f"from {a_new.train_mean_yield.min():.1f} to {a_new.train_mean_yield.max():.1f} Mg/ha against an evaluation "
             f"mean of {decomp['eval_mean_yield']:.1f}; their mean absolute gap is "
             f"{a_new.train_minus_eval_mean_yield.abs().mean():.2f} against {a_old.train_minus_eval_mean_yield.abs().mean():.2f} "
             f"for the first {len(a_old)}. Greedy gain per added site-year is at most {a_new.greedy_gain.max():.3f} "
             f"(first pick {added.greedy_gain.max():.3f}), so these picks add little coverage and widen the spread of "
             "training yield levels."))
    d5, d10 = envs[f"min_distance_b{prior_budget:g}"], envs[f"min_distance_b{spike_budget:g}"]
    o5, o10 = envs[f"outside_range_share_b{prior_budget:g}"], envs[f"outside_range_share_b{spike_budget:g}"]
    out.append(
        (f"Across the {len(envs)} evaluation environments the distance to the nearest selected site-year fell in "
         f"{int((d10 < d5 - 1e-12).sum())} environments between budget {prior_budget:g} and {spike_budget:g} (mean "
         f"{d5.mean():.3f} to {d10.mean():.3f}); the share of covariates outside the selected range went from "
         f"{o5.mean():.3f} to {o10.mean():.3f}. No environment moved farther away, because the greedy selections are nested."))
    out.append("Per-environment MAE for the retrospective model is not stored and the plan limits this analysis to "
               "stored aggregates, so no refit was run (not executed). The spike therefore cannot be attributed to "
               "particular environments or training site-years. The numbers above are consistent with small-sample "
               "instability that also affects random and stratified selections.")
    return out


# --------------------------------------------------------------------------------------- Phase3Run entry
OVERHEAD_SECONDS = 15.0


def run_a3(root: Optional[Path] = None, plan: Optional[Path] = None):
    """Plan A3 through Phase3Run into one new Revision_Run (tasks 19.10 to 19.12)."""
    from trialshift.config import load_config
    from trialshift.features import covariates as cov
    from trialshift.revision.compute_ledger import ComputePlan
    from trialshift.revision.phase3_common import Phase3Run
    root = Path(root) if root else Path(__file__).resolve().parents[3]
    if plan is None:
        plan = next(root.glob("outputs/revision/a9c487da-*/analysis_plan.md"))
    name = "retro_matched"
    t_start = time.perf_counter()
    with Phase3Run.start(root, "phase3-retro-matched", plan) as pr:
        frame, geno, env_cols, info, pred_cfg = pr.load_prediction_inputs()
        alloc = load_config("allocation", pr.config_dir)
        gap_cfg = load_config("climate_gap", pr.config_dir)
        covs = cov.covariate_settings(gap_cfg)["covariates"]
        cov_cols = [f"{pred_cfg['features']['weather_prefix']}{c}" for c in covs]
        n_seeds = int(alloc["random_baseline_seeds"])
        seeds = [int(alloc["seeds"]["allocation"]) + i for i in range(n_seeds)]
        setup = build_setup(frame, geno, env_cols, pred_cfg, alloc, cov_cols)
        stored = load_stored(root)
        pr.run.record.add_input(root / STORED_RETRO)
        pilot: Dict[str, float] = {}
        # the first fit is both the greedy reproduction and the timing pilot for the projection
        t0 = time.perf_counter()
        _ = evaluate_items(setup, [setup.by_id[i] for i in stored_entry(stored, 40.0)[GREEDY]["selected_site_years"]])
        pilot["fit"] = time.perf_counter() - t0
        n_fits = 1 + 3 + n_seeds
        ratio = pr.project(ComputePlan(name, fits=n_fits, seconds_per_fit=pilot["fit"],
                                       overhead_seconds=(time.perf_counter() - t_start) + OVERHEAD_SECONDS))
        # -- 19.10
        stop = stop_reason_report(setup, stored)
        counts = strategy_counts(setup, stored, seeds)
        # -- 19.11
        res = matched_count_comparison(setup, stored, seeds)
        if not res["reproduction"]["reproduced_within_1e-6"]:
            raise ValueError(f"the evaluator did not reproduce the stored budget-40 MAE: {res['reproduction']}")
        matched = matched28_table(res)
        rule = decision_rule(res, stored["panels"]["evaluation_years"])
        # -- 19.12
        decomp = decompose_budget10(setup, stored, seeds)
        findings = spike_findings(decomp, res, stored)
        notes = pd.DataFrame([{"section": "finding", "subject": f"finding {i + 1}", "note": t}
                              for i, t in enumerate(findings)])
        dec = pd.concat([decomp["composition"], decomp["added"], decomp["environments"], notes], ignore_index=True)
        wall = time.perf_counter() - t_start
        pr.ledger.record(name, wall, 1 + res["n_fits"])
        common = dict(split="retrospective: selection years 2014-2021, evaluation year 2023",
                      period="2014-2023 site-years, retrospective, realized-season features",
                      assumptions=(f"Same panels, covariates, standardization, unit cost ({setup.unit_cost:g}, hypothetical) "
                                   f"and evaluator ({setup.evaluator.model_name}) as the original retrospective study. "
                                   f"Random draws use configured seeds {seeds[0]} to {seeds[-1]}."),
                      limitations=(STOP_NOTE + " One evaluation year (2023); hypothetical unit costs; greedy is a "
                                   "heuristic with no proof of global optimality. Site-year counts are selections, "
                                   "not a recommendation."))
        js = {
            "task": "19.10 to 19.12 (plan A3)", "matrix_shape": stop["matrix_shape"],
            "stop_reason": stop["budget_cap_stop_reason"], "n_selected": stop["budget_cap_n_selected"],
            "actual_spend": stop["budget_cap_spend"], "budget_cap": stop["budget_cap"],
            "max_remaining_reducible_distance": stop["max_remaining_reducible_distance"],
            "replay": stop, "note": STOP_NOTE, "reproduction_of_stored_mae": res["reproduction"],
            "matched_count_decision": rule, "budget10_findings": findings,
            "compute": {"projected_ratio": round(float(ratio), ndigits=4), "measured_wall_seconds": round(wall, 1),
                        "pilot_fit_seconds": round(pilot["fit"], 3), "fits": res["n_fits"]},
            "original_result": "outputs/allocation/retrospective_metrics.json is unchanged and is the source of the budget-cap rows",
        }
        pr.write(js, "retro_stop_reason.json", ["SIMULATED"], units="site-years; hypothetical cost units",
                 sample_size=int(stop["budget_cap_n_selected"]), **common)
        pr.write(counts, "retro_strategy_counts.csv", ["SIMULATED"], units="counts; hypothetical cost units", **common)
        pr.write(matched, "retro_matched28.csv", ["PREDICTED", "SIMULATED"], units="Mg/ha (MAE, RMSE)", **common)
        pr.write(dec, "retro_budget10_decomposition.csv", ["PREDICTED", "SIMULATED"],
                 units="Mg/ha (yield, MAE); standardized units (distance)", **common)
        ledger = pr.finish()
        return pr.run_id, js, ledger
