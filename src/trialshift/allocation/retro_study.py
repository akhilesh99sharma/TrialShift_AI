"""Retrospective selection experiment on G2F (OBSERVED outcomes, SIMULATED selection).

Selection_Panel and Evaluation_Panel are whole years, so they share no (genotype, site, year)
observation. Strategies pick site-years under a budget from the Selection_Panel; outcomes of a
site-year are revealed only once it is selected. The evaluator fits a model on the revealed
records and scores the Evaluation_Panel (MAE, RMSE, within-environment Spearman).

Selection uses only season covariates (never outcomes). The target climate (Evaluation_Panel
site-years) is treated as known when selecting, the analogue of the projected targets in the
forward study. Features are realized-season weather, so the evaluator is retrospective.
"""
from __future__ import annotations

import copy
import dataclasses
from typing import Any, Dict, List, Mapping, Optional, Sequence

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from scipy.stats import spearmanr

from trialshift.allocation.baselines import BaselineProblem, stratified_baseline
from trialshift.allocation.greedy import CoverageProblem, coverage, greedy_select, standardize
from trialshift.allocation.retrospective import SelectionBenefit, make_panels, run_retrospective, withhold_outcomes, evaluate_on_panel
from trialshift.prediction import metrics as M
from trialshift.allocation.baselines import SUMMARY_PERCENTILES
from trialshift.prediction.models import build_models


def item_id(item: tuple) -> str:
    return f"{item[0]}|{item[1]}"


def _summ(vals: Sequence[float]) -> Dict[str, Optional[float]]:
    a = np.asarray([v for v in vals if v is not None and np.isfinite(v)], dtype=float)
    if not len(a):
        return {"mean": None, "p5": None, "p95": None}
    return {"mean": float(a.mean()), "p5": float(np.percentile(a, SUMMARY_PERCENTILES[0])), "p95": float(np.percentile(a, SUMMARY_PERCENTILES[1]))}


def run_retrospective_study(frame: pd.DataFrame, geno: pd.DataFrame, env_cols: Sequence[str],
                            pred_cfg: Mapping[str, Any], alloc_cfg: Mapping[str, Any],
                            cov_cols: Sequence[str], budgets: Sequence[float], seeds: Sequence[int],
                            record: Any, smoke: bool) -> Dict[str, Any]:
    cols = pred_cfg["split"]["columns"]
    site_c, year_c, env_c, hyb_c = cols["location"], cols["year"], cols["location_year"], cols["hybrid"]
    target = pred_cfg["target"]
    rcfg = alloc_cfg["retrospective"]
    unit_cost = float(rcfg["unit_cost"])

    def nid(reason: str, **extra: Any) -> Dict[str, Any]:
        return {"benefit": SelectionBenefit.NOT_IDENTIFIABLE.value, "reason": reason, **extra}

    missing = [c for c in cov_cols if c not in frame.columns]
    if missing:
        return nid(f"season covariate columns missing from the record table: {missing}")

    years = sorted(int(y) for y in frame[year_c].unique())
    if smoke:
        sel_years, eval_years = years[:-1], years[-1:]
    else:
        lo, hi = rcfg["selection_years"]
        sel_years = [y for y in years if lo <= y <= hi]
        eval_years = [y for y in years if y in set(rcfg["evaluation_years"])]
    if not sel_years or not eval_years:
        return nid(f"no data in the configured years (selection {sel_years}, evaluation {eval_years})")

    # Records usable for selection and evaluation: a yield and a complete covariate vector.
    ok = frame[target].notna() & frame[list(cov_cols)].notna().all(axis=1) & frame[year_c].isin(sel_years + eval_years)
    dropped = int((frame[year_c].isin(sel_years + eval_years) & ~ok).sum())
    use = frame.loc[ok, [site_c, year_c, env_c, hyb_c, target, *cov_cols]]
    obs = [{"genotype": h, "site": s, "year": int(y), "outcome": float(v), "record_id": i}
           for i, h, s, y, v in zip(use.index, use[hyb_c], use[site_c], use[year_c], use[target])]
    panels = make_panels(obs, run_record=None, split_by="year", selection_groups=sel_years,
                         evaluation_groups=eval_years)
    sy = use.groupby([site_c, year_c])[list(cov_cols)].mean()
    feat = {(s, int(y)): v for (s, y), v in zip(sy.index, sy.to_numpy(dtype=float))}
    compact = {
        "split_by": "year", "benefit": panels.benefit.value, "reason": panels.reason,
        "selection_years": sel_years, "evaluation_years": eval_years,
        "unused_years": [y for y in years if y not in sel_years + eval_years],
        "n_selection_records": len(panels.selection), "n_evaluation_records": len(panels.evaluation),
        "n_selection_site_years": len({(o["site"], o["year"]) for o in panels.selection}),
        "n_evaluation_site_years": len({(o["site"], o["year"]) for o in panels.evaluation}),
        "records_dropped_missing_yield_or_covariates": dropped,
        "disjoint_on": ["genotype", "site", "year"],
        "evaluation_site_years": sorted(item_id(i) for i in {(o["site"], o["year"]) for o in panels.evaluation}),
    }
    record.notes["retrospective_panels"] = compact          # recorded before any strategy runs
    record.write()
    if not panels.identifiable:
        return nid(panels.reason or "panels not identifiable", panels=compact)

    # ----- coverage problem on season covariates (no outcomes)
    cand_items = sorted({(o["site"], o["year"]) for o in panels.selection}, key=str)
    targ_items = sorted({(o["site"], o["year"]) for o in panels.evaluation}, key=str)
    cz, tz = standardize(np.vstack([feat[i] for i in cand_items]), np.vstack([feat[i] for i in targ_items]))
    dist = cdist(cz, tz)
    ids = tuple(item_id(i) for i in cand_items)
    prob = CoverageProblem(ids, np.full(len(ids), unit_cost), np.full(len(targ_items), 1.0 / len(targ_items)),
                           np.full(len(targ_items), float(dist.max())), dist)
    idx = {i: k for k, i in enumerate(prob.candidate_ids)}
    by_id = dict(zip(ids, cand_items))

    def cov_items(items: Sequence[tuple]) -> float:
        return coverage(prob, [idx[item_id(i)] for i in items])

    # ----- evaluator
    models, skipped = build_models(dict(pred_cfg), frame, list(env_cols), geno, target)
    template = next((m for m in models if m.name == rcfg["model"]), None)
    if template is None:
        return nid(f"model {rcfg['model']!r} unavailable: {skipped}", panels=compact)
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

    # ----- strategies (work on site-year items; costs uniform hypothetical unit cost)
    def greedy_strategy(view, budget):
        assert set(map(item_id, view.items)) == set(ids)
        return [by_id[i] for i in greedy_select(prob, budget).selected]

    def stratified_strategy(view, budget):
        bp = BaselineProblem(ids, {i: unit_cost for i in ids}, float(budget),
                             lambda s: cov_items([by_id[i] for i in s]),
                             strata={i: str(by_id[i][1]) for i in ids})
        return [by_id[i] for i in stratified_baseline(bp)["selected"]]

    def random_strategy(seed):
        def f(view, budget):
            order = list(ids)
            np.random.default_rng(int(seed)).shuffle(order)
            sel, spent = [], 0.0
            for i in order:
                if spent + unit_cost <= budget:
                    sel.append(by_id[i])
                    spent += unit_cost
            return sel
        return f

    strategies: Dict[str, Any] = {"greedy_coverage": greedy_strategy, "stratified_by_year": stratified_strategy}
    for s in seeds:
        strategies[f"random_{int(s)}"] = random_strategy(s)
    costs = {i: unit_cost for i in cand_items}

    # Reference: all Selection_Panel records revealed (no budget); not a strategy.
    ref_view = withhold_outcomes(panels.selection)
    reference = evaluate_on_panel(cand_items, panels.evaluation, evaluator, ref_view)

    per_budget: List[Dict[str, Any]] = []
    for b in budgets:
        res = run_retrospective(panels, strategies, costs, float(b), evaluator, run_record=None)
        rows = {}
        for name, mt in res.results.items():
            mt = dict(mt)
            mt["coverage"] = cov_items([tuple(i) for i in mt["selected"]])
            rows[name] = mt
        rnd = [v for k, v in rows.items() if k.startswith("random_")]
        entry: Dict[str, Any] = {"budget": float(b), "unit_cost": unit_cost, "cost_label": "hypothetical",
                                 "n_rejected_overspend": len(res.rejected), "n_random_draws": len(rnd)}
        for name in ("greedy_coverage", "stratified_by_year"):
            v = rows.get(name)
            entry[name] = None if v is None else {
                "n_site_years": len(v["selected"]), "cost": v["cost"], "coverage": v["coverage"],
                "mae": v["mae"], "rmse": v["rmse"], "spearman_within_env": v["spearman_within_env"],
                "n_envs_spearman": v["n_envs_spearman"], "n_train_records": v["n_train_records"],
                "selected_site_years": sorted(item_id(tuple(i)) for i in v["selected"])}
        entry["random"] = {k: _summ([r[k] for r in rnd]) for k in ("coverage", "mae", "rmse", "spearman_within_env")}
        g = rows.get("greedy_coverage")
        if g is not None and g["mae"] is not None and rnd:
            maes = np.array([r["mae"] for r in rnd], dtype=float)
            entry["greedy_mae_lower_than_share_of_random_draws"] = float(np.mean(g["mae"] < maes))
        covs_r = np.array([r["coverage"] for r in rnd], dtype=float)
        maes_r = np.array([r["mae"] if r["mae"] is not None else np.nan for r in rnd], dtype=float)
        okc = np.isfinite(covs_r) & np.isfinite(maes_r)
        entry["spearman_coverage_vs_mae_across_random_draws"] = (
            float(spearmanr(covs_r[okc], maes_r[okc])[0]) if okc.sum() > 2 and np.ptp(covs_r[okc]) > 0 else None)
        per_budget.append(entry)

    return {"benefit": SelectionBenefit.IDENTIFIABLE.value, "reason": None, "panels": compact,
            "model": template.name, "model_feature_information_label": template.feature_information_label,
            "per_budget": per_budget, "reference_all_selection_panel": {
                k: reference.get(k) for k in ("mae", "rmse", "spearman_within_env", "n_envs_spearman",
                                              "n_train_records", "evaluation_sample_size")},
            "n_random_seeds": len(list(seeds)), "evaluation_envs_note": "within-env Spearman uses environments with >= 10 records"}
