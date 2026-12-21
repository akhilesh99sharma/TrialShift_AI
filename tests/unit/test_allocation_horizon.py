"""Horizon table reproduction (task 19.28)."""
import re
from pathlib import Path

import pytest

from trialshift.allocation import horizon

ROOT = Path(__file__).resolve().parents[2]
RESULTS = Path("E:/for_Akhilesh/TrialShift_review/site_screen_results.txt")
pytestmark = pytest.mark.skipif(not (ROOT / "outputs/allocation/selected_counties.csv").exists(),
                                reason="stored allocation data not present")


@pytest.fixture(scope="module")
def table():
    return horizon.reproduce_horizon_table(ROOT)


def _independent(root):
    """Recompute the 8 values with direct calls, not through reproduce_horizon_table."""
    import copy, json, yaml, pandas as pd
    from trialshift.allocation import forward as fw
    from trialshift.allocation.greedy import build_problem, coverage, greedy_select
    from trialshift.features.baseline import baseline_spec
    from trialshift.gap import inputs, pipeline
    from trialshift.gap.runner import _clean_weights
    d = lambda s: json.loads((root / s).read_text(encoding="utf-8-sig"))
    gap = yaml.safe_load((root / "configs/climate_gap.yaml").read_text(encoding="utf-8"))
    sp = baseline_spec(gap)
    inp = inputs.load_real(root, (sp.start_year, sp.end_year))
    tb = pipeline.build_tables(inp, gap)
    covs = d("outputs/climate_gap/summary_metrics.json")["covariates"]
    wt = _clean_weights(inp.regions)
    st = set(d("outputs/allocation/assumptions.json")["trial_states_with_g2f_location"])
    reg = inp.regions.set_index("region_id")
    sel = pd.read_csv(root / "outputs/allocation/selected_counties.csv", dtype={"region_id": str})
    sel = sel[(sel.cost_assumption == "medium") & (sel.budget == 20)]
    rec = {}
    for s in (2004, 2014):
        c = copy.deepcopy(gap)
        c["baseline"].update(period_start_year=s, period_end_year=2023)
        rec[s] = pipeline.build_tables(inputs.load_real(root, (s, 2023)), c, with_scenarios=False).hist.set_index("region_id")
    out = {}
    for path, a in sel.groupby("pathway"):
        ens = fw.ensemble_table(tb.scenarios, path, covs)
        ids = ens.region_id.tolist()
        w = [wt[i] for i in ids]
        cs = [2 if reg.loc[i, "state"] in st else 3 for i in ids]
        orig = a.sort_values("step").region_id.tolist()
        h = tb.hist.set_index("region_id")
        for k, cand in zip(horizon.WINDOWS, [ens[covs], h.loc[ids, covs], rec[2004].loc[ids, covs], rec[2014].loc[ids, covs]]):
            p = build_problem(tb.trial[covs], cand, ens[covs], w, ids, cs)
            r = greedy_select(p, 20)
            den = p.weights @ p.base_distance
            out[(horizon.PATHWAY_LABEL[path], k)] = (100 * coverage(p, [ids.index(i) for i in orig]) / den, 100 * r.coverage / den)
    return out


def test_horizon_table_8_rows(table):
    assert len(table) == 8
    ref = _independent(ROOT)
    for r in table.itertuples():
        f, s = ref[(r.pathway, r.candidate_window)]
        assert abs(r.fixed_plan_pct - f) < 1e-6
        assert abs(r.reselected_plan_pct - s) < 1e-6
        assert r.n_selected == 10 and r.spend == 20.0
    # against the exploratory results file, 2 decimals
    pat = re.compile(r"^(ssp\d+) (\S+) count 10 spend 20.0 shared with original (\d+) .*?\) ([\d.]+) ([\d.]+)$")
    names = {"projected": horizon.WINDOWS[0], "historical": horizon.WINDOWS[1],
             "2004-2023": horizon.WINDOWS[2], "2014-2023": horizon.WINDOWS[3]}
    seen = 0
    for line in RESULTS.read_text(encoding="utf-16").splitlines():
        m = pat.match(line.strip())
        if not m:
            continue
        row = table[(table.pathway == horizon.PATHWAY_LABEL[m[1]]) & (table.candidate_window == names[m[2]])].iloc[0]
        assert round(row.fixed_plan_pct, 2) == float(m[4])
        assert round(row.reselected_plan_pct, 2) == float(m[5])
        assert row.retained_count == int(m[3])
        seen += 1
    assert seen == 8


def test_planner_separation_keeps_questions_apart():
    s = horizon.planner_separation()
    assert s["future_network_question"]["question"] != s["next_season_question"]["question"]
    assert "siteselect" in s["next_season_question"]["status"]
