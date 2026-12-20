"""Orchestration of the allocation run (Objective 3, WHAT NEXT)."""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from trialshift.allocation import forward as fw
from trialshift.allocation import outputs as ao
from trialshift.allocation.retro_study import run_retrospective_study
from trialshift.allocation.sensitivity import COST_LABEL, validate_grid_inputs
from trialshift.allocation.validation import validate_costs_and_budgets, validate_decision_unit
from trialshift.config import load_config
from trialshift.export.evidence import EvidenceLabel, enforce_wording
from trialshift.export.writer import ExportWriter
from trialshift.features import baseline as bl
from trialshift.features import covariates as cov
from trialshift.gap import inputs as gi
from trialshift.gap import outputs as gout
from trialshift.gap import pipeline as pl
from trialshift.gap.runner import DATA_VERSION_DEMO, DATA_VERSION_REAL, _clean_weights
from trialshift.prediction import data as D
from trialshift.run_record import RunRecord

log = logging.getLogger(__name__)
LABEL, STATUS = gout.CLIMATE_SUITABILITY, "not assessed"
OBS, PRJ, PRD, SIM = (EvidenceLabel.OBSERVED.value, EvidenceLabel.PROJECTED.value,
                      EvidenceLabel.PREDICTED.value, EvidenceLabel.SIMULATED.value)


def _fmt(v: Optional[float]) -> str:
    return "n/a" if v is None else f"{v:.4g}"


def retrospective_statements(retro: Dict[str, Any]) -> List[str]:
    """Measured differences only (metric, matched baseline, split); no cost-benefit wording."""
    out: List[str] = []
    ev = ",".join(str(y) for y in retro["panels"]["evaluation_years"])
    for e in retro["per_budget"]:
        g, s, r = e["greedy_coverage"], e["stratified_by_year"], e["random"]
        if g is None:
            continue
        share = e.get("greedy_mae_lower_than_share_of_random_draws")
        txt = (f"At budget {e['budget']:g} site-years (hypothetical unit cost), on the {ev} Evaluation_Panel, "
               f"greedy coverage selection had MAE {_fmt(g['mae'])}, versus {_fmt(r['mae']['mean'])} for the "
               f"random mean (5th to 95th percentile {_fmt(r['mae']['p5'])} to {_fmt(r['mae']['p95'])}) and "
               f"{_fmt(s['mae'] if s else None)} for stratified selection. Within-environment Spearman was "
               f"{_fmt(g['spearman_within_env'])}, versus {_fmt(r['spearman_within_env']['mean'])} and "
               f"{_fmt(s['spearman_within_env'] if s else None)}. Evaluation_Panel climate coverage was "
               f"{_fmt(g['coverage'])}, versus {_fmt(r['coverage']['mean'])} and {_fmt(s['coverage'] if s else None)}."
               + ("" if share is None else f" Greedy MAE was lower than {share:.0%} of the random draws."))
        out.append(enforce_wording(txt, EvidenceLabel.SIMULATED, retrospective=True))
    return out


def run(record: RunRecord, *, root: Path, out_dir: Path, smoke: bool, config_dir: Optional[Path] = None,
        demo_dir: Optional[Path] = None) -> Dict[str, Any]:
    t0 = time.time()
    logger = record.get_logger()
    root, out_dir = Path(root), Path(out_dir)
    alloc = load_config("allocation", config_dir)
    gap_cfg = load_config("climate_gap", config_dir)
    pred_cfg = load_config("prediction", config_dir)

    # ---- validate Decision_Unit, costs and budgets before any computation
    unit = validate_decision_unit(alloc["decision_unit"])
    validate_costs_and_budgets(alloc)
    cost_assumptions, budgets = validate_grid_inputs(alloc["cost_assumptions"], alloc["budget_levels"])
    n_seeds = int(alloc["random_baseline_seeds"])
    seeds = [int(alloc["seeds"]["allocation"]) + i for i in range(n_seeds)]
    mult_value = float(alloc["cost_structure"]["new_state_multiplier"])

    spec = bl.baseline_spec(gap_cfg)
    covs = cov.covariate_settings(gap_cfg)["covariates"]
    inp = gi.load_demo(demo_dir) if smoke else gi.load_real(root, (spec.start_year, spec.end_year))
    if not smoke:
        for p in gi.real_input_paths(root).values():
            if p.is_file():
                record.add_input(p)
        for p in D.input_paths(root).values():
            record.add_input(p)
    record.config = {**record.config, "allocation": alloc}
    record.notes.update({"evidence_label": "ILLUSTRATIVE" if smoke else SIM, "decision_unit": unit,
                         "cost_label": COST_LABEL, "random_seeds": [seeds[0], seeds[-1]], "n_random_seeds": n_seeds})
    record.write()
    out_dir.mkdir(parents=True, exist_ok=True)
    ctx = ao.AllocExportContext(ExportWriter(record.output_dir), record, out_dir, smoke,
                                DATA_VERSION_DEMO if smoke else DATA_VERSION_REAL)

    # ================================================================ forward study
    tables = pl.build_tables(inp, gap_cfg)
    if not tables.scenarios:
        raise RuntimeError("projection input unavailable: the forward allocation study is not evaluated")
    logger.info("tables built: %d trial rows, %d baseline counties, %.0fs", len(tables.trial), len(tables.hist),
                time.time() - t0)
    regions = inp.regions
    raw_weights = _clean_weights(regions)
    if raw_weights is None:
        raise RuntimeError("no production weights: the forward allocation study is not evaluated")
    state_of = {r: s for r, s in zip(regions["region_id"], regions["state"])}
    trials = gout.trial_locations(tables, inp)
    trial_states = None
    cent_path = root / "data" / "processed" / "county_centroids.parquet"
    if not smoke and cent_path.is_file():
        record.add_input(cent_path)
        trial_states = fw.nearest_centroid_states(trials, pd.read_parquet(cent_path))
    cost_note = ("hypothetical: per-site-year cost = cost assumption x multiplier; counties in a state with no "
                 f"existing G2F trial location x {mult_value:g}" if trial_states is not None else
                 "hypothetical: uniform per-site-year cost (no state lookup for the DEMO fixture)")
    trial_pts = tables.trial[covs].to_numpy(dtype=float)

    pathways = sorted({k[0] for k in tables.scenarios})
    comp_rows: List[dict] = []
    sel_rows: List[dict] = []
    score_rows: List[dict] = []
    grids: Dict[str, Any] = {}
    fairness: List[dict] = []
    monotone: List[dict] = []
    pool_info: Dict[str, Any] = {}
    n_alloc, max_ratio = 0, 0.0
    studies: Dict[str, fw.PathwayStudy] = {}
    w_norm: Dict[str, float] = {}
    for pth in pathways:
        ens = fw.ensemble_table(tables.scenarios, pth, covs)
        pw = fw.build_pathway(pth, ens, trial_pts, covs, raw_weights, state_of)
        studies[pth] = pw
        mult = fw.cost_multipliers(pw.ids, state_of, trial_states, mult_value)
        pool_info[pth] = fw.pool_record(unit, pw.ids, covs, ens)
        res = fw.run_pathway(pw, cost_assumptions, budgets, mult, seeds, cost_note)
        grids[pth] = res["grid"]
        cells = res["cells"]
        comp_rows += fw.comparison_rows(pw, cells)
        sel_rows += fw.selected_rows(pw, cells, regions, LABEL, STATUS)
        score_rows += fw.candidate_score_rows(pw, regions, mult, w_norm, LABEL, STATUS)
        for (cname, b), c in sorted(cells.items()):
            f = c.fairness
            fairness.append({"pathway": pth, "cost_assumption": cname, "budget": b, "passed": f["passed"],
                             "checks": f["checks"], "issues": f["issues"], "strategies": f["strategies"],
                             "shared": f["shared"]})
            for r in (c.greedy_dict, *c.base["results"]):
                if r.get("status") == "computed":
                    n_alloc += 1
                    spent = r.get("total_cost", r.get("max_total_cost", 0.0)) or 0.0
                    max_ratio = max(max_ratio, spent / b)
        for cname in cost_assumptions:
            seq = [cells[(cname, float(b))].greedy.coverage for b in sorted(budgets)]
            monotone.append({"pathway": pth, "cost_assumption": cname, "coverage_by_budget": seq,
                             "non_decreasing": bool(all(b2 >= b1 - 1e-12 for b1, b2 in zip(seq, seq[1:])))})
        logger.info("pathway %s done, %.0fs", pth, time.time() - t0)

    comp = pd.DataFrame(comp_rows)
    sel = pd.DataFrame(sel_rows)
    scores = pd.DataFrame(score_rows)
    for name, df in (("matched_budget_comparison", comp), ("selected_counties", sel), ("candidate_scores", scores)):
        gout.guard_no_record_level(list(df.columns), name)

    # ================================================================ retrospective study
    pcfg = D.demo_config(pred_cfg) if smoke else pred_cfg
    if smoke:
        frame, geno, env_cols, info = D.build_demo_dataset(pcfg, gap_cfg, demo_dir)
    else:
        frame, geno, env_cols, info = D.build_real_dataset(root, pcfg, gap_cfg)
    cov_cols = [f"{pcfg['features']['weather_prefix']}{c}" for c in covs]
    retro = run_retrospective_study(frame, geno, env_cols, pcfg, alloc, cov_cols, budgets, seeds, record, smoke)
    retro_ok = retro["benefit"] == "identifiable"
    logger.info("retrospective: %s %s, %.0fs", retro["benefit"], retro.get("reason"), time.time() - t0)

    # ================================================================ checks
    checks: List[Dict[str, Any]] = []

    def check(name: str, ok: bool, detail: Any) -> None:
        checks.append({"check": name, "result": "pass" if ok else "FAIL", "detail": detail})

    check("exactly one Decision_Unit, validated before computation", True, {"decision_unit": unit})
    check("costs and budgets validated (positive; 2-5 costs; 3-7 budgets)", True,
          {"cost_assumptions": cost_assumptions, "budget_levels": budgets})
    check("all strategies share costs, pool, constraints and budget (fairness check per cell)",
          all(f["passed"] for f in fairness), f"{sum(f['passed'] for f in fairness)} of {len(fairness)} cells passed")
    check("every strategy allocation within its Budget_Level", max_ratio <= 1.0 + 1e-12,
          f"{n_alloc} allocations; max cost/budget {max_ratio:.4f}")
    check("random baseline uses at least 100 distinct configured seeds", len(set(seeds)) >= 100, f"{len(set(seeds))} seeds")
    check("sensitivity grid complete (100% of cost x budget combinations)",
          all(g["completeness"] == 1.0 for g in grids.values()),
          {p: f"{g['n_combinations']} of {g['expected_combinations']}" for p, g in grids.items()})
    check("greedy coverage non-decreasing in budget (each pathway x cost)",
          all(m["non_decreasing"] for m in monotone),
          [m for m in monotone if not m["non_decreasing"]] or f"{len(monotone)} sequences")
    check("every cost labeled hypothetical", all(r["cost_label"] == COST_LABEL for r in comp_rows), COST_LABEL)
    check("retrospective panels disjoint (identifiable) or reason recorded", retro_ok or bool(retro.get("reason")),
          retro["benefit"] if retro_ok else retro["reason"])
    if retro_ok:
        check("retrospective strategies not rejected for overspending",
              all(e["n_rejected_overspend"] == 0 for e in retro["per_budget"]), "0 rejected")

    # ================================================================ exports
    period_f = f"{gap_cfg['scenarios']['period_start_year']}-{gap_cfg['scenarios']['period_end_year']}"
    assume = (f"Decision_Unit {unit}: candidate site-years are county centroids, one projected season "
              f"({period_f} ensemble-mean climatology, pathways {', '.join(pathways)}); existing trials are G2F "
              f"trial location-years; targets are projected county climates weighted by NASS production; "
              f"objective is {fw.METRIC}; covariates {covs}, standardized with the trial-network mean and "
              f"std (as in Objective 1). Costs: {cost_note}. Cost assumptions {cost_assumptions} and budget "
              f"levels {budgets} are hypothetical relative units. Random baseline: {n_seeds} seeds, mean and "
              f"5th/95th percentile. Stratified baseline: round-robin over states. Coverage-only baseline: "
              f"greedy on unweighted targets, scored with the weighted objective.")
    labels = [OBS, PRJ, SIM]
    units_cov = "coverage in standardized covariate-distance units; fractions are shares of the baseline weighted distance"
    common = dict(scenario=",".join(pathways), period=period_f)
    ctx.write(gout.records(scores), "candidate_scores.csv",
              ctx.manifest(labels, units=units_cov, sample_size=int(len(scores)),
                           assumptions="Stand-alone marginal coverage gain of each candidate county (no other new site "
                                       "selected). label climate_suitability, not an operational site. " + assume, **common))
    ctx.write(gout.records(comp), "matched_budget_comparison.csv",
              ctx.manifest(labels, units=units_cov, sample_size=int(len(comp)),
                           assumptions="One row per pathway x cost assumption x budget x strategy; the data behind the "
                                       "coverage-versus-budget curves. " + assume, **common))
    ctx.write(gout.records(sel), "selected_counties.csv",
              ctx.manifest(labels, units=units_cov, sample_size=int(len(sel)),
                           assumptions="Greedy selections in selection order, every pathway x cost x budget. label "
                                       "climate_suitability; operational status not assessed. " + assume, **common))
    fcfg = alloc["forward"]
    mp, mc = float(fcfg["map_budget"]), fcfg["map_cost_assumption"]
    sm = sel[(sel["budget"] == mp) & (sel["cost_assumption"] == mc)]
    meta_cols = ["pathway", "region_id", "region_name", "state", "step", "label", "operational_status"]
    ctx.write(gout.geojson_points(sm, meta_cols), "selected_counties_map.geojson",
              ctx.manifest(labels, units="degrees (WGS84)", sample_size=int(len(sm)),
                           assumptions=f"Greedy selection at budget {mp:g}, cost assumption '{mc}', county centroids as "
                                       "points. " + assume, **common))
    grid_doc = {"cost_label": COST_LABEL, "grids": {p: g for p, g in grids.items()},
                "note": "Value statements are measured coverage differences against matched baselines only."}
    ctx.write(gout.clean(grid_doc), "sensitivity_grid.json",
              ctx.manifest(labels, units=units_cov, sample_size=int(sum(g["n_combinations"] for g in grids.values())),
                           assumptions="Full cost assumption x budget level grid per pathway. " + assume, **common))
    assumptions_doc = {
        "decision_unit": unit, "feasibility_rule": "county_has_complete_projected_covariates",
        "candidate_pool": pool_info, "cost_assumptions": {k: {"value": v, "label": COST_LABEL}
                                                         for k, v in cost_assumptions.items()},
        "cost_structure": {**alloc["cost_structure"], "applied": cost_note, "label": COST_LABEL},
        "budget_levels": budgets, "random_baseline_seeds": n_seeds, "objective": fw.METRIC,
        "baselines": ["stratified (by state)", "random (mean, 5th/95th percentile)", "coverage_only (unweighted targets)"],
        "trial_locations": int(len(trials)), "trial_states_with_g2f_location": sorted(trial_states) if trial_states else None,
        "genotype_aware_extension": "not implemented (optional)",
        "retrospective_config": alloc["retrospective"]}
    ctx.write(gout.clean(assumptions_doc), "assumptions.json",
              ctx.manifest(labels, units=None, sample_size=None, assumptions=assume, **common))

    limits_extra: List[str] = []
    if retro_ok:
        stmts = retrospective_statements(retro)
        rdoc = {"benefit": retro["benefit"], "model": retro["model"],
                "model_feature_information_label": retro["model_feature_information_label"],
                "panels": retro["panels"], "per_budget": retro["per_budget"],
                "reference_all_selection_panel": retro["reference_all_selection_panel"],
                "n_random_seeds": retro["n_random_seeds"], "value_statements": stmts, "cost_label": COST_LABEL,
                "evidence_combination": "OBSERVED outcomes + PREDICTED by a fitted model + SIMULATED selection = SIMULATED",
                "note": retro["evaluation_envs_note"]}
        p = retro["panels"]
        ctx.write(gout.clean(rdoc), "retrospective_metrics.json",
                  ctx.manifest([OBS, PRD, SIM], units="MAE and RMSE in Mg/ha; Spearman dimensionless; coverage in "
                               "standardized distance units",
                               sample_size=int(p["n_evaluation_records"]), scenario=None,
                               period=f"selection {p['selection_years'][0]}-{p['selection_years'][-1]}; "
                                      f"evaluation {','.join(map(str, p['evaluation_years']))}",
                               split=f"Selection_Panel years {p['selection_years']}, Evaluation_Panel years "
                                     f"{p['evaluation_years']}, disjoint on (genotype, site, year)",
                               assumptions=f"Evaluator: {retro['model']} ({retro['model_feature_information_label']}) fit "
                                           "on the revealed Selection_Panel records and scored on the Evaluation_Panel. "
                                           "Strategies choose site-years under a budget (hypothetical unit cost); "
                                           "outcomes are withheld until a site-year is selected. Aggregate metrics "
                                           "only; no record-level rows are exported."))
    else:
        limits_extra.append("Retrospective selection metrics are omitted: " + str(retro.get("reason")))
        record.notes["retrospective_status"] = {"benefit": retro["benefit"], "reason": retro.get("reason")}

    # ---- figures
    demo = smoke
    fig_m = ctx.manifest(labels, units="share of baseline weighted distance", sample_size=int(len(comp)),
                         assumptions=assume, **common)
    ctx.write_figure(ao.figure_coverage_vs_budget(comp, demo), "coverage_vs_budget", fig_m)
    ctx.write_figure(ao.figure_selected_map(sel, regions, trials, mp, mc, demo), "selected_counties_map",
                     ctx.manifest(labels, units="degrees", sample_size=int(len(sm)), assumptions=assume, **common))
    if retro_ok:
        ctx.write_figure(ao.figure_retrospective(retro, demo), "retrospective_mae_spearman",
                         ctx.manifest([OBS, PRD, SIM], units="Mg/ha; Spearman dimensionless",
                                      sample_size=int(retro["panels"]["n_evaluation_records"]),
                                      split="Selection_Panel vs Evaluation_Panel years, disjoint",
                                      assumptions="See retrospective_metrics.json."))

    # ---- bad fields scan, limitations, checks
    bad = gout.scan_exports_for_record_fields(ctx.written)
    check("no G2F record-level fields in data exports", not bad, bad or f"scanned {len(ctx.written)} files")
    prefix = "DEMO_" if smoke else ""
    lim = ["# Limitations of the budget-aware allocation study", ""]
    if smoke:
        lim += ["These results come from the DEMO fixture and are ILLUSTRATIVE.", ""]
    lim += [f"- {x}" for x in [*ao.LIMITATIONS, *limits_extra]]
    lim_path = out_dir / f"{prefix}limitations.md"
    lim_path.write_text("\n".join(lim) + "\n", encoding="utf-8")
    chk_path = out_dir / f"{prefix}checks.json"
    chk_path.write_text(json.dumps(gout.clean({"run_id": record.run_id, "checks": checks}), indent=2), encoding="utf-8")
    for pth in (lim_path, chk_path):
        record.add_output(pth)

    record.notes.update({
        "allocation_fairness": {"all_passed": all(f["passed"] for f in fairness), "cells": fairness},
        "budget_checks": {"n_allocations_checked": n_alloc, "max_cost_to_budget_ratio": max_ratio,
                          "budget_levels": budgets, "greedy_monotone_in_budget": monotone},
        "candidate_pool": pool_info, "cost_structure": cost_note,
        "retrospective_benefit": retro["benefit"], "retrospective_reason": retro.get("reason"),
        "checks": checks, "skipped_exports": ctx.skipped, "elapsed_seconds": round(time.time() - t0, 1)})
    failed = [c for c in checks if c["result"] != "pass"]
    if failed:
        logger.error("failed checks: %s", failed)
    return {"comparison": comp, "selected": sel, "scores": scores, "grids": grids, "retro": retro, "checks": checks,
            "written": [str(p) for p in ctx.written], "out_dir": out_dir, "fairness": fairness}
