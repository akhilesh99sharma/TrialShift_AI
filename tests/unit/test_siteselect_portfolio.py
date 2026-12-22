"""Task 21.4: constraints and portfolio (Property 30) on the Fictional_Fixture."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings, strategies as st

from trialshift.siteselect.constraints import FAIL, PASS, REVIEW, Target, check_constraints
from trialshift.siteselect.portfolio import (INFEASIBLE, MISSING_DATA, NO_BUDGET, NO_FEASIBLE, OK, backup,
                                             comparisons, plan_portfolio)

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "pilot"
COVS = ["gdd", "precip_mm", "heat_days"]
TARGET = Target("Fictional rainfed drought target", ["100-105"], "rainfed", "drought", (110, 150), 2.0, "2026-12-31")


@pytest.fixture(scope="module")
def fx():
    sites = pd.read_csv(FIX / "fictional_sites.csv", dtype={"host_approval": str, "crew_ok": str,
                                                            "maturity_zone": str})
    assert sites["label"].str.contains("Fictional_Fixture").all()
    return sites, pd.read_csv(FIX / "fictional_targets.csv"), pd.read_csv(FIX / "fictional_existing.csv")


def test_constraint_statuses_on_fixture(fx):
    sites, _, _ = fx
    ct = check_constraints(sites, TARGET).status
    assert ct.loc["FX-011", "permission"] == FAIL               # host said no
    assert ct.loc["FX-013", "permission"] == REVIEW             # blank approval stays "needs review"
    assert ct.loc["FX-014", "permission"] == REVIEW             # approval dated after the planning date
    assert ct.loc["FX-015", "water_treatment"] == FAIL          # irrigated site, rainfed target
    assert ct.loc["FX-007", "water_treatment"] == FAIL          # suits only heat: not a drought site
    assert ct.loc["FX-016", "overall"] == REVIEW                # unknown maturity zone and crew
    assert ct.loc["FX-001", "overall"] == PASS


def test_plan_locks_and_contributions_add_up(fx):
    sites, targ, ex = fx
    r = plan_portfolio(["FX-001", "FX-002"], sites, None, 14, target=TARGET, targets=targ, covariates=COVS,
                       existing=ex)
    assert r.status == OK and r.plan[:2] == ["FX-001", "FX-002"]
    assert r.total_cost <= 14
    assert abs(r.contributions["contribution"].sum() - r.gain_vs_locked) < 1e-9
    ct = check_constraints(sites, TARGET).status["overall"]
    assert all(ct[s] == PASS for s in r.plan)
    # shared climate cell: never two sites from one cell
    cells = sites.set_index("site_id").loc[r.plan, "climate_cell"]
    assert cells.is_unique


def test_comparisons_and_backup(fx):
    sites, targ, ex = fx
    kw = dict(target=TARGET, targets=targ, covariates=COVS, existing=ex)
    r = plan_portfolio(["FX-001", "FX-002"], sites, None, 14, **kw)
    cmp = comparisons(r, sites, check_constraints(sites, TARGET), targets=targ, covariates=COVS, existing=ex,
                      coordinator_plan=["FX-001", "FX-002", "FX-003", "FX-004", "FX-007"], draws=50, seed=1)
    assert list(cmp.plan) == ["proposed (greedy)", "coordinator plan", "matched random (mean)", "geographic spread"]
    assert "FX-007" in cmp.loc[1, "note"]
    gone = r.selected[0]
    b = backup(gone, ["FX-001", "FX-002"], sites, 14, **kw)
    assert gone not in b.plan and b.status == OK and b.trace["removed"] == gone
    b2 = backup("FX-001", ["FX-001", "FX-002"], sites, 14, **kw)   # access revoked at a locked site
    assert "FX-001" not in b2.plan and b2.trace["removed_was_locked"]


def test_explicit_messages(fx):
    sites, targ, ex = fx
    kw = dict(target=TARGET, targets=targ, covariates=COVS, existing=ex)
    assert plan_portfolio([], sites, None, 0, **kw).status == NO_BUDGET
    r = plan_portfolio(["FX-011"], sites, None, 10, **kw)
    assert r.status == INFEASIBLE and "FX-011" in r.message
    r = plan_portfolio(["FX-001", "FX-002", "FX-003"], sites, None, 5, **kw)
    assert r.status == INFEASIBLE and "above the budget" in r.message
    only_bad = sites[sites.site_id.isin(["FX-011", "FX-013", "FX-015"])]
    r = plan_portfolio([], only_bad, None, 10, **kw)
    assert r.status == NO_FEASIBLE and "No feasible site" in r.message
    m = sites.copy()
    m.loc[m.site_id == "FX-001", "gdd"] = np.nan
    assert plan_portfolio(["FX-001"], m, None, 10, **kw).status == MISSING_DATA


ATTR = st.sampled_from(["yes", "no", ""])


@settings(max_examples=60, deadline=None)
@given(st.lists(st.tuples(ATTR, st.sampled_from(["100-105", "110-115", ""]), st.sampled_from(["no", "yes"]),
                          st.floats(1, 10), st.integers(1, 3), st.booleans(), st.booleans()),
                min_size=2, max_size=12),
       st.floats(1, 20), st.data())
def test_property_30_constraints_and_locks_hold(rows, budget, data):
    rng = np.random.default_rng(len(rows))
    df = pd.DataFrame([{"site_id": f"S{i}", "host_approval": a, "host_approval_date": "2026-01-01" if not late
                        else "2027-06-01", "maturity_zone": mz, "irrigated": irr, "suits_stress": "drought",
                        "planting_doy_first": 120, "planting_doy_last": 140, "usable_area_ha": area,
                        "equipment_ok": "yes", "crew_ok": "yes", "cost": c, "x_km": i, "y_km": 0,
                        "climate_cell": f"c{i % 4}", "gdd": float(rng.normal(1600, 100)),
                        "precip_mm": float(rng.normal(350, 30)), "heat_days": float(rng.normal(3, 1))}
                       for i, (a, mz, irr, area, c, late, _) in enumerate(rows)])
    targ = pd.DataFrame({"gdd": rng.normal(1600, 120, 10), "precip_mm": rng.normal(350, 40, 10),
                         "heat_days": rng.normal(3, 1, 10), "weight": rng.uniform(0.1, 1, 10)})
    locked = data.draw(st.lists(st.sampled_from(df.site_id.tolist()), unique=True, max_size=3))
    ct = check_constraints(df, TARGET)
    r = plan_portfolio(locked, df, ct, budget, target=TARGET, targets=targ, covariates=COVS)
    status = ct.status["overall"]
    locked_ok = all(status[s] == PASS for s in locked)
    if not locked_ok or df.set_index("site_id").loc[locked, "cost"].sum() > budget:
        assert r.status == INFEASIBLE and r.selected == []
    else:
        assert r.status in (OK, NO_FEASIBLE, NO_BUDGET)
        assert all(s in r.plan for s in locked)
        assert all(status[s] == PASS for s in r.plan)
        assert r.total_cost <= budget + 1e-9 or not r.selected
    # information dated after the planning date is never read: approvals dated late are needs review
    late = df.host_approval_date > TARGET.planning_date
    assert (ct.status.loc[df.site_id[late], "permission"] == REVIEW).all()
