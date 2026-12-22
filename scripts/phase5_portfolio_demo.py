"""Phase 5 coordinator-plan demo on the Fictional_Fixture (task 21.4), run through Phase3Run (DEMO).

Every site, cost and approval is fictional (tests/fixtures/pilot/). Costs are hypothetical units, not
currency. The exports carry no coordinates. Nothing is written to web/public.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "pilot"
sys.path.insert(0, str(ROOT / "src"))

from trialshift.revision.compute_ledger import ComputePlan  # noqa: E402
from trialshift.revision.phase3_common import Phase3Run  # noqa: E402
from trialshift.siteselect.constraints import Target, check_constraints  # noqa: E402
from trialshift.siteselect.params import phase5_param  # noqa: E402
from trialshift.siteselect.portfolio import backup, comparisons, plan_portfolio, result_dict  # noqa: E402

COVS = ["gdd", "precip_mm", "heat_days"]
BUDGET = 14.0
TARGET = Target("Fictional rainfed drought target", ["100-105"], "rainfed", "drought", (110, 150), 2.0, "2026-12-31")
PLAN = next(ROOT.glob("outputs/revision/a9c487da-*/analysis_plan.md"))


def main() -> None:
    sites = pd.read_csv(FIX / "fictional_sites.csv", dtype=str)
    for c in ["cost", "usable_area_ha", "planting_doy_first", "planting_doy_last", "x_km", "y_km", *COVS]:
        sites[c] = pd.to_numeric(sites[c])
    targ = pd.read_csv(FIX / "fictional_targets.csv")
    ex = pd.read_csv(FIX / "fictional_existing.csv")
    coord = pd.read_csv(FIX / "fictional_coordinator_plan.csv")["site_id"].tolist()
    locked = sites.loc[sites.must_keep == "yes", "site_id"].tolist()
    dv = {"fixture": "tests/fixtures/pilot (Fictional_Fixture, 2026-12-21)"}
    with Phase3Run.start(ROOT, "phase5-portfolio-demo", PLAN, demo=True) as pr:
        pr.run.record.config = {**pr.run.record.config, "phase": 5}
        pr.project(ComputePlan("portfolio_demo", fits=0, overhead_seconds=60.0))
        with pr.measure("portfolio_demo", 0):
            ct = check_constraints(sites, TARGET)
            kw = dict(target=TARGET, targets=targ, covariates=COVS, existing=ex, data_versions=dv)
            res = plan_portfolio(locked, sites, ct, BUDGET, **kw)
            cmp = comparisons(res, sites, ct, targets=targ, covariates=COVS, existing=ex, coordinator_plan=coord,
                              draws=int(phase5_param("portfolio", "random_draws")),
                              seed=int(phase5_param("portfolio", "seed")))
            backups = [result_dict(backup(s, locked, sites, BUDGET, **kw)) for s in res.selected[:1] + locked[:1]]
        common = dict(assumptions="Fictional_Fixture sites and targets; hypothetical cost units; budget 14 units; "
                                  "planning cutoff 2026-12-31.",
                      limitations="Illustrative example on invented data. Demonstrates the method only; no real "
                                  "site, host or location is represented.")
        status = ct.status.reset_index().rename(columns={"site_id": "fixture_site"})
        pr.write(status, "demo_constraints.csv", ["ILLUSTRATIVE"], units="pass / fail / needs review", **common)
        pr.write(cmp, "demo_comparisons.csv", ["ILLUSTRATIVE"],
                 units="gain in weighted standardized climate distance vs locked network", **common)
        out = result_dict(res)
        pr.write({"plan": out, "backups": backups, "fictional": True}, "demo_plan.json", ["ILLUSTRATIVE"],
                 sample_size=len(res.plan), **common)
        pr.finish()
    print(pr.run_id)
    print(res.status, res.message, "locked", res.locked, "added", res.selected, "cost", res.total_cost)
    print(res.contributions.to_string())
    print(cmp.to_string())
    print(json.dumps([{k: b[k] for k in ("message", "selected", "gain_vs_locked")} for b in backups], indent=1))


if __name__ == "__main__":
    main()
