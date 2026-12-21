"""Retrospective stop reason and matched-count comparison (tasks 19.10 to 19.12)."""
from pathlib import Path

import pytest

from trialshift.allocation import retro_matched as rm

ROOT = Path(__file__).resolve().parents[2]
needs_data = pytest.mark.skipif(not (ROOT / rm.STORED_RETRO).exists(), reason="stored allocation data not present")


@pytest.fixture(scope="module")
def setup_and_stored():
    from trialshift.config import load_config
    from trialshift.features import covariates as cov
    from trialshift.prediction import data as D
    pc, gc, ac = load_config("prediction"), load_config("climate_gap"), load_config("allocation")
    frame, geno, env_cols, _ = D.build_real_dataset(ROOT, pc, gc)
    cov_cols = [f"{pc['features']['weather_prefix']}{c}" for c in cov.covariate_settings(gc)["covariates"]]
    s = rm.build_setup(frame, geno, env_cols, pc, ac, cov_cols, with_evaluator=False)
    return s, rm.load_stored(ROOT), ac


@needs_data
def test_retro_replay_no_affordable_gain_28(setup_and_stored):
    s, stored, _ = setup_and_stored
    e = rm.stored_entry(stored, 40.0)
    r = rm.replay_greedy(s, 40.0, e[rm.GREEDY]["selected_site_years"])
    assert r["matrix_shape"] == [196, 27]
    assert r["stop_reason"] == "no_affordable_gain"
    assert r["n_selected"] == 28
    assert r["matches_stored_selection"] is True
    assert r["max_remaining_reducible_distance"] == 0.0


@needs_data
def test_other_budgets_stop_on_budget_and_match_stored(setup_and_stored):
    s, stored, _ = setup_and_stored
    rep = rm.stop_reason_report(s, stored)
    by = {r["budget"]: r for r in rep["per_budget"]}
    for b in (5.0, 10.0, 20.0):
        assert by[b]["stop_reason"] == "budget_exhausted" and by[b]["matches_stored_selection"]
        assert by[b]["max_remaining_reducible_distance"] > 0
    assert "distance reduction only" in rep["note"]


@needs_data
def test_matched_draws_have_exactly_28_site_years(setup_and_stored):
    s, _, ac = setup_and_stored
    seeds = [int(ac["seeds"]["allocation"]) + i for i in range(int(ac["random_baseline_seeds"]))]
    assert len(seeds) >= 100
    for sd in seeds[:5]:
        ids = rm.random_ids(s, sd, 28)
        assert len(ids) == 28 == len(set(ids))
    assert len(rm.stratified_ids(s, 28)) == 28
    c = rm.selection_counts(s, rm.greedy_ids(s, 40.0).selected)
    assert c["n_site_years"] == 28 and c["spend"] == 28.0 and c["n_plots"] > 0 and c["n_hybrids"] > 0


def test_decision_rule_triggers_when_greedy_not_below_p5():
    res = {"greedy_mae_below_matched_random_p5": False, "greedy": {"mae": 2.56},
           "random_summary": {"mae": {"p5": 2.4, "mean": 2.8}}}
    r = rm.decision_rule(res, [2023])
    assert r["triggered"] is True and "did not consistently" in r["verdict"]
    res["greedy_mae_below_matched_random_p5"] = True
    assert rm.decision_rule(res, [2023])["triggered"] is False
