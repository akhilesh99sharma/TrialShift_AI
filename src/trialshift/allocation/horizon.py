"""Horizon table (task 19.28; Requirement 28; analysis plan A9). Evidence label: SIMULATED.

Holds the trial network, standardization, the 997 projected county targets, costs, weights and the
objective fixed. Only the candidate climate window changes: projected 2041-2060, historical
1995-2014, 2004-2023 and 2014-2023. "Fixed" rescored the original county IDs; "reselected" ran the same
greedy algorithm on the changed candidates. Values are percent of starting production-weighted distance
removed. This is a sensitivity test on period averages and an in-sample comparison, not a measure of
realized field performance, return on investment, yield gain or stress probability.
It does not create or use the Phase 5 siteselect package.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd
import yaml

from trialshift.revision.compute_ledger import phase3_param
from trialshift.allocation import forward as fw
from trialshift.allocation.greedy import build_problem, coverage, greedy_select
from trialshift.features.baseline import baseline_spec
from trialshift.gap import inputs, pipeline
from trialshift.gap.runner import _clean_weights

ROOT = Path(__file__).resolve().parents[3]
BUDGET = 20
COST_ASSUMPTION = "medium"
PATHWAY_LABEL = {"ssp245": "SSP2-4.5", "ssp585": "SSP5-8.5"}
WINDOWS = ("projected 2041-2060", "historical 1995-2014", "historical 2004-2023", "historical 2014-2023")
COLUMNS = ["pathway", "candidate_window", "fixed_plan_pct", "reselected_plan_pct", "retained_count",
           "n_selected", "spend", "fixed_plan_ids", "reselected_ids", "retained_ids"]


def _doc(root: Path, rel: str) -> Any:
    return json.loads((root / rel).read_text(encoding="utf-8-sig"))


def reproduce_horizon_table(root: Optional[Path] = None) -> pd.DataFrame:
    """Recompute the 8-row horizon table from the stored data (4 windows x 2 pathways)."""
    root = Path(root) if root else ROOT
    gap = yaml.safe_load((root / "configs/climate_gap.yaml").read_text(encoding="utf-8"))
    spec = baseline_spec(gap)
    inp = inputs.load_real(root, (spec.start_year, spec.end_year))
    tables = pipeline.build_tables(inp, gap)
    covs = _doc(root, "outputs/climate_gap/summary_metrics.json")["covariates"]
    weights = _clean_weights(inp.regions)
    states = set(_doc(root, "outputs/allocation/assumptions.json")["trial_states_with_g2f_location"])
    regions = inp.regions.set_index("region_id")
    selected = pd.read_csv(root / "outputs/allocation/selected_counties.csv", dtype={"region_id": str})
    selected = selected[(selected.cost_assumption == COST_ASSUMPTION) & (selected.budget == BUDGET)]
    recent: Dict[int, pd.DataFrame] = {}
    for start in phase3_param("recent_window_starts"):
        cfg = copy.deepcopy(gap)
        cfg["baseline"].update(period_start_year=start, period_end_year=phase3_param("recent_window_end"))
        new_inp = inputs.load_real(root, (start, phase3_param("recent_window_end")))
        recent[start] = pipeline.build_tables(new_inp, cfg, with_scenarios=False).hist.set_index("region_id")
        if len(recent[start]) != phase3_param("n_projected_counties"):
            raise ValueError(f"window {start}-2023 has {len(recent[start])} counties, expected 997")
    rows = []
    for path, sub in selected.groupby("pathway"):
        ens = fw.ensemble_table(tables.scenarios, path, covs)
        ids = ens.region_id.tolist()
        if len(ids) != phase3_param("n_projected_counties") or len(set(ids)) != phase3_param("n_projected_counties"):
            raise ValueError(f"{path}: expected 997 unique projected county targets, got {len(ids)}")
        w = [weights[i] for i in ids]
        costs = [2 if regions.loc[i, "state"] in states else 3 for i in ids]
        orig = sub.sort_values("step").region_id.tolist()
        hist = tables.hist.set_index("region_id")
        candidates = {
            WINDOWS[0]: ens[covs],
            WINDOWS[1]: hist.loc[ids, covs],
            WINDOWS[2]: recent[2004].loc[ids, covs],
            WINDOWS[3]: recent[2014].loc[ids, covs],
        }
        for label, cand in candidates.items():
            prob = build_problem(tables.trial[covs], cand, ens[covs], w, ids, costs)
            res = greedy_select(prob, BUDGET)
            if label == WINDOWS[0] and orig != res.selected:
                raise ValueError(f"{path}: projected reselection does not reproduce the original plan")
            denom = prob.weights @ prob.base_distance
            fixed = coverage(prob, [ids.index(i) for i in orig])
            kept = [i for i in orig if i in set(res.selected)]
            rows.append({
                "pathway": PATHWAY_LABEL.get(path, path), "candidate_window": label,
                "fixed_plan_pct": float(100 * fixed / denom), "reselected_plan_pct": float(100 * res.coverage / denom),
                "retained_count": len(kept), "n_selected": len(res.selected), "spend": float(res.total_cost),
                "fixed_plan_ids": ";".join(orig), "reselected_ids": ";".join(res.selected),
                "retained_ids": ";".join(kept)})
    return pd.DataFrame(rows, columns=COLUMNS)


def planner_separation() -> Dict[str, Any]:
    """Structured statement keeping the future-network and next-season questions apart (plan A9)."""
    return {
        "evidence_label": "SIMULATED",
        "future_network_question": {
            "question": "What if trials were run under the projected climate of 2041-2060?",
            "candidate_climate": "projected 2041-2060 ensemble mean, the same array as the targets",
            "status": "existing results retained; period and cost assumptions are labelled wherever shown",
            "answers": "a simulation of a future network",
            "does_not_answer": "where a team can experience those conditions next season",
        },
        "next_season_question": {
            "question": "Where do eligible fields already experience conditions relevant to the target?",
            "candidate_description": "recent observed seasons and management of each eligible field",
            "target_options": ["current market", "a stress such as heat near flowering", "a future scenario"],
            "scoring": "each site under multiple seasons; expected gain, variation and a backup plan",
            "status": "not implemented here; deferred to Phase 5 (siteselect package not created)",
            "certainty": "never implies certainty about next year's weather",
        },
        "horizon_table_role": ("sensitivity test on period averages and an in-sample comparison of the "
                               "future-network framing; only the candidate climate window changes"),
        "not_measured": ["realized field performance", "financial return", "yield gain",
                         "probability of encountering a particular stress"],
        "published_numbers": "none replaced by this table",
        "source": "SITE_AND_STARTUP_PLAN.md section 1; analysis_plan.md A9",
    }


def run_horizon(root: Optional[Path] = None, plan: Optional[Path] = None):
    """Run A9 through Phase3Run in a new Revision_Run; write horizon_table.csv and planner_separation.json."""
    from trialshift.revision.compute_ledger import ComputePlan
    from trialshift.revision.phase3_common import Phase3Run

    root = Path(root) if root else ROOT
    if plan is None:
        plan = next(root.glob("outputs/revision/a9c487da-*/analysis_plan.md"))
    with Phase3Run.start(root, "phase3-horizon", plan) as pr:
        pr.project(ComputePlan("horizon_table", fits=0, overhead_seconds=phase3_param("horizon_overhead_seconds")))
        with pr.measure("horizon_table", 0):
            table = reproduce_horizon_table(root)
        common = dict(
            assumptions=("Hypothetical medium cost assumption, budget 20; candidate climate window is the only input "
                         "changed; trial network, standardization, 997 projected county targets, costs, weights and "
                         "objective held fixed."),
            limitations=("Sensitivity test on period averages and an in-sample comparison. Does not measure realized "
                         "field performance, financial return, yield gain or stress probability."))
        pr.write(table, "horizon_table.csv", ["SIMULATED"], units="percent of starting weighted distance removed",
                 scenario="SSP2-4.5 and SSP5-8.5", period="candidate windows 1995-2014, 2004-2023, 2014-2023, 2041-2060",
                 **common)
        pr.write(planner_separation(), "planner_separation.json", ["SIMULATED"], sample_size=2, **common)
        pr.finish()
        return pr.run_id, table


if __name__ == "__main__":
    rid, t = run_horizon()
    print(rid)
    print(t[["pathway", "candidate_window", "fixed_plan_pct", "reselected_plan_pct", "retained_count"]].to_string())
