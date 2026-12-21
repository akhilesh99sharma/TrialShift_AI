"""Revision runner for the Equal_Cost_Experiment (Requirements 6.5-6.7, design C13).

``run(root, smoke)`` starts a Revision_Run, loads inputs exactly as ``allocation.runner.run`` does,
runs the unit-cost cells for each pathway and writes three CSVs and ``equal_cost_checks.json`` through
``ExportWriter``. Original exports are never touched; ``finish()`` verifies that.
"""
from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from trialshift.allocation import forward as fw
from trialshift.allocation import outputs as ao
from trialshift.allocation.baselines import MIN_RANDOM_SEEDS
from trialshift.allocation.validation import validate_costs_and_budgets, validate_decision_unit
from trialshift.config import load_config
from trialshift.export.evidence import EvidenceLabel
from trialshift.export.writer import ExportWriter
from trialshift.features import baseline as bl
from trialshift.features import covariates as cov
from trialshift.gap import inputs as gi
from trialshift.gap import outputs as gout
from trialshift.gap import pipeline as pl
from trialshift.gap.runner import DATA_VERSION_DEMO, DATA_VERSION_REAL, _clean_weights
from trialshift.prediction import data as D
from trialshift.revision.layout import OriginalsGuard, RevisionRun
from trialshift.run_record import RunRecord

log = logging.getLogger(__name__)

SIM = EvidenceLabel.SIMULATED.value
OBS, PRJ = EvidenceLabel.OBSERVED.value, EvidenceLabel.PROJECTED.value
LABEL, STATUS = gout.CLIMATE_SUITABILITY, "not assessed"
SMOKE_REL = Path("outputs") / "smoke"


def _start(root: Path, smoke: bool) -> RevisionRun:
    """Real runs use ``RevisionRun.start``. A smoke run writes under ``outputs/smoke/revision/``, which the
    originals guard would refuse, so it gets a guard rooted at ``outputs/smoke`` (the smoke area only)."""
    if not smoke:
        return RevisionRun.start(root, "equal_cost")
    sandbox = root / SMOKE_REL
    sandbox.mkdir(parents=True, exist_ok=True)
    rec = RunRecord(config={"task": "equal_cost", "smoke": True})
    rec.output_dir = str(sandbox / "revision" / rec.run_id)
    rec.log_path = str(Path(rec.output_dir) / "logs" / f"{rec.run_id}.log")
    run = RevisionRun(root=sandbox, record=rec, guard=OriginalsGuard.snapshot(sandbox))
    run.out_dir.mkdir(parents=True, exist_ok=True)
    rec.write()
    return run


def _beneficiary_rows(pw: fw.PathwayStudy, cells: Dict[int, fw.Cell], regions: pd.DataFrame, run_id: str,
                      top_n: int) -> List[dict]:
    k0 = min(cells)
    c = cells[k0]
    if not c.greedy.trace:
        return []
    step1 = c.greedy.trace[0]
    gain = float(step1.gain)
    rows = []
    for r in fw.first_pick_beneficiaries(pw, step1.candidate_id, regions, top_n):
        rows.append({
            "run_id": run_id, "pathway": pw.name, "plan_cost": "unit", "plan_budget": float(k0), "step": 1,
            "region_id": r["first_pick"], "target_region_id": r["region_id"], "target_name": r["region_name"],
            "target_state": r["state"], "weighted_reduction": r["weighted_reduction"],
            "share_of_pick_gain": (r["weighted_reduction"] / gain) if gain else None,
            "base_distance": r["base_distance"], "new_distance": min(r["base_distance"], r["distance_from_pick"]),
            "n_targets_improved": r["n_targets_improved"]})
    return rows


def _displayed_set_source(root: Path, smoke: bool) -> Path:
    if smoke:
        return root / SMOKE_REL / "allocation" / "DEMO_selected_counties.csv"
    return root / "outputs" / "allocation" / "selected_counties.csv"


def run(root: Path, smoke: bool = False, *, demo_dir: Optional[Path] = None,
        config_dir: Optional[Path] = None) -> Dict[str, Any]:
    t0 = time.time()
    root = Path(root)
    rr = _start(root, smoke)
    record = rr.record
    logger = record.get_logger()
    try:
        alloc = load_config("allocation", config_dir)
        gap_cfg = load_config("climate_gap", config_dir)
        unit = validate_decision_unit(alloc["decision_unit"])
        validate_costs_and_budgets(alloc)
        n_seeds = int(alloc["random_baseline_seeds"])
        seeds = [int(alloc["seeds"]["allocation"]) + i for i in range(n_seeds)]
        if len(set(seeds)) < MIN_RANDOM_SEEDS:
            raise ValueError(f"equal-cost random comparator needs at least {MIN_RANDOM_SEEDS} seeds")
        eq = alloc["equal_cost"]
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
                             "random_seeds": [seeds[0], seeds[-1]], "n_random_seeds": n_seeds})
        record.write()

        tables = pl.build_tables(inp, gap_cfg)
        if not tables.scenarios:
            raise RuntimeError("projection input unavailable: the equal-cost study is not evaluated")
        regions = inp.regions
        raw_weights = _clean_weights(regions)
        if raw_weights is None:
            raise RuntimeError("no production weights: the equal-cost study is not evaluated")
        state_of = dict(zip(regions["region_id"], regions["state"]))
        studies = fw.build_studies(tables, covs, raw_weights, state_of)
        pathways = sorted(studies)
        n_pool = min(len(pw.ids) for pw in studies.values())
        k_cfg = list(eq["k_values"])
        dropped_k: List[int] = []
        if smoke:  # the DEMO pool is small; real runs keep the strict validation (a k above the pool raises)
            dropped_k = sorted(int(k) for k in k_cfg if int(k) > n_pool)
            k_cfg = [k for k in k_cfg if int(k) <= n_pool]
        k_values = fw.validate_equal_cost_config({"equal_cost": {"k_values": k_cfg}}, n_pool)
        overlap_ks = [int(k) for k in eq["overlap_k_values"]]
        top_n = int(eq["beneficiaries_top_n"])

        run_id = record.run_id
        comp_rows: List[dict] = []
        sel_rows: List[dict] = []
        ben_rows: List[dict] = []
        all_cells: Dict[str, Dict[int, fw.Cell]] = {}
        for pth in pathways:
            pw = studies[pth]
            cells = fw.run_equal_cost(pw, k_values, seeds)
            all_cells[pth] = cells
            comp_rows += fw.equal_cost_rows(pw, cells, run_id)
            sel_rows += fw.equal_cost_selection_rows(pw, cells, regions, run_id, LABEL, STATUS)
            ben_rows += _beneficiary_rows(pw, cells, regions, run_id, top_n)
            logger.info("pathway %s done, %.0fs", pth, time.time() - t0)
        comp, sel, ben = pd.DataFrame(comp_rows), pd.DataFrame(sel_rows), pd.DataFrame(ben_rows)
        for name, df in (("equal_cost_comparison", comp), ("equal_cost_selection", sel),
                         ("first_pick_beneficiaries", ben)):
            gout.guard_no_record_level(list(df.columns), name)

        # ---------------------------------------------------------------- checks (report only for overlap)
        invariants: List[Dict[str, Any]] = []

        def inv(name: str, ok: bool, detail: Any) -> None:
            invariants.append({"check": name, "result": "pass" if ok else "FAIL", "detail": detail})

        shortfalls = [{k: r[k] for k in ("pathway", "k", "strategy", "n_selected", "shortfall_reason")}
                      for r in comp_rows if not r["meets_k"]]
        inv("every strategy has exactly k sites or a recorded shortfall reason",
            all(r["meets_k"] or r["shortfall_reason"] for r in comp_rows),
            f"{sum(r['meets_k'] for r in comp_rows)} of {len(comp_rows)} rows meet k; {len(shortfalls)} shortfalls")
        distinct_ok, rand_ok, fair_ok = True, True, True
        for pth, cells in all_cells.items():
            for k, c in cells.items():
                for r in (c.greedy_dict, *(x for x in c.base["results"] if "selected" in x)):
                    distinct_ok &= len(r["selected"]) == len(set(r["selected"]))
                rr_ = c.by_name["random"]
                rand_ok &= rr_.get("status") == "computed" and rr_["max_total_cost"] <= k + 1e-12 \
                    and rr_["n_seeds"] >= MIN_RANDOM_SEEDS
                fair_ok &= bool(c.fairness["passed"])
        inv("selected sites are distinct within each strategy", distinct_ok, "greedy, stratified, coverage_only")
        inv("random draws stay within k and use at least the minimum seeds", rand_ok,
            f"{n_seeds} seeds; max draw cost <= k with unit costs")
        inv("fairness check passed in every cell", fair_ok, f"{sum(len(c) for c in all_cells.values())} cells")
        inv("all costs are unit costs", all(r["cost_value"] == 1.0 and r["cost_assumption"] == "unit"
                                           for r in comp_rows), fw.EQUAL_COST_LABEL)
        inv("first-pick beneficiary shares sum to at most 1 per pathway",
            all(g["share_of_pick_gain"].sum() <= 1.0 + 1e-9 for _, g in ben.groupby("pathway"))
            if len(ben) else True, f"top {top_n} targets per pathway")
        mono = True
        for pth, cells in all_cells.items():
            seq = [cells[k].greedy.coverage for k in sorted(cells)]
            mono &= all(b >= a - 1e-12 for a, b in zip(seq, seq[1:]))
        inv("greedy coverage non-decreasing in k", mono, "each pathway")

        displayed_path = _displayed_set_source(root, smoke)
        overlap_doc: Dict[str, Any] = {"reported_only": True, "source": str(displayed_path), "rows": [],
                                       "note": "consistency check, not an assertion (Requirement 6.8)"}
        displayed_sel = pd.read_csv(displayed_path) if displayed_path.is_file() else None
        if displayed_sel is None:
            overlap_doc["unavailable"] = "displayed low-cost export not found"
        else:
            order = [c for c, _ in sorted(alloc["cost_assumptions"].items(), key=lambda kv: float(kv[1]))]
            for pth in pathways:
                for k in overlap_ks:
                    ids_ec = [r["region_id"] for r in sel_rows if r["pathway"] == pth and r["k"] == k]
                    shown = fw.displayed_low_cost_set(displayed_sel, pth, k, order)
                    row: Dict[str, Any] = {"pathway": pth, "k": k}
                    if not ids_ec or shown is None:
                        row.update(shared=None, jaccard=None,
                                   unavailable="equal-cost set missing" if not ids_ec else
                                   "no displayed cell with exactly k steps")
                    else:
                        row.update(fw.overlap(ids_ec, shown))
                    overlap_doc["rows"].append(row)

        checks_doc = {"run_id": run_id, "k_values": list(k_values), "k_values_dropped_smoke_pool": dropped_k,
                      "pool_size": n_pool, "pathways": pathways, "invariants": invariants,
                      "shortfalls": shortfalls, "overlap_with_displayed_low_cost_set": overlap_doc}

        # ---------------------------------------------------------------- exports
        out_dir = rr.out_dir / "allocation"
        ctx = ao.AllocExportContext(ExportWriter(record.output_dir), record, out_dir, smoke,
                                    DATA_VERSION_DEMO if smoke else DATA_VERSION_REAL)
        period = f"{gap_cfg['scenarios']['period_start_year']}-{gap_cfg['scenarios']['period_end_year']}"
        scenario = ",".join(pathways)
        assume = (f"Equal_Cost_Experiment, Decision_Unit {unit}: unit cost per site (cost 1.0 for every county, "
                  f"no state multiplier) and equal cost, so every strategy receives budget k and selects exactly k "
                  f"sites or records a shortfall. Same candidate pool, production weights and objective "
                  f"({fw.METRIC}) as the original allocation run; k values {list(k_values)}; pathways {scenario}; "
                  f"{period} ensemble-mean climatology; covariates {covs}. Random comparator: {n_seeds} seeded "
                  f"draws, mean and 5th/95th percentile. Costs are hypothetical relative units.")
        labels = [OBS, PRJ, SIM]
        units = "coverage in standardized covariate-distance units; fractions are shares of the baseline weighted distance"
        common = dict(scenario=scenario, period=period)
        ctx.write(gout.records(comp), "equal_cost_comparison.csv",
                  ctx.manifest(labels, units=units, sample_size=int(len(comp)),
                               assumptions="One row per pathway x k x strategy. " + assume, **common))
        ctx.write(gout.records(sel), "equal_cost_selection.csv",
                  ctx.manifest(labels, units=units, sample_size=int(len(sel)),
                               assumptions="Greedy selection order and marginal gain per step for every k. label "
                                           "climate_suitability; operational status not assessed. " + assume, **common))
        ctx.write(gout.records(ben), "first_pick_beneficiaries.csv",
                  ctx.manifest(labels, units="weighted_reduction in standardized distance units; shares are of step "
                               "1 marginal gain", sample_size=int(len(ben)),
                               assumptions="Target counties that the first greedy pick helps cover most. " + assume,
                               **common))
        ctx.write(gout.clean(checks_doc), "equal_cost_checks.json",
                  ctx.manifest(labels, units=None, sample_size=int(len(comp)),
                               assumptions="Invariants, shortfalls and the overlap report. " + assume, **common))
        bad = gout.scan_exports_for_record_fields(ctx.written)
        if bad:
            raise RuntimeError(f"record-level fields in exports: {bad}")
        failed = [c for c in invariants if c["result"] != "pass"]
        record.notes.update({"equal_cost_checks": invariants, "n_shortfalls": len(shortfalls),
                             "skipped_exports": ctx.skipped, "elapsed_seconds": round(time.time() - t0, 1)})
        if failed:
            logger.error("failed invariants: %s", failed)
        rr.finish()
    except BaseException as exc:
        if record.status == "running":
            record.fail(exc)
            record.close_logger()
        raise
    return {"run_id": run_id, "out_dir": rr.out_dir, "comparison": comp, "selection": sel, "beneficiaries": ben,
            "checks": checks_doc, "written": [str(p) for p in ctx.written]}
