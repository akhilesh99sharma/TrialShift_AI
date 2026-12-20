"""Unit tests for gap.sensitivity (synthetic data)."""
import numpy as np
import pandas as pd
import pytest

from trialshift.config import load_config
from trialshift.gap.sensitivity import NOT_ESTIMABLE, run, uncertainty_range

COVS = ["tmax_mean", "tmin_mean", "precip_total", "gdd_monthly_approx"]
RULE = {"type": "percentile", "percentile": 95}


def _table(rng, n, shift=0.0, with_region=True):
    df = pd.DataFrame(rng.normal(shift, 1.0, size=(n, len(COVS))), columns=COVS)
    if with_region:
        df["region_id"] = [f"r{i}" for i in range(n)]
    return df


@pytest.fixture
def data():
    rng = np.random.default_rng(0)
    trial = _table(rng, 60, with_region=False)
    hist = _table(rng, 50)
    scen = {(p, m): _table(rng, 50, shift=s)
            for p, s in (("ssp245", 1.0), ("ssp585", 2.0)) for m in ("GFDL-ESM4", "ACCESS-CM2")}
    return trial, hist, scen


CFG = {"threshold_percentiles": [90, 99],
       "covariate_subsets": {"a": COVS[:2], "b": COVS[1:]},
       "weighting": ["weighted", "unweighted"],
       "climate_model_subsets": {"g": ["GFDL-ESM4"], "a": ["ACCESS-CM2"]},
       "scenario_subsets": {"s245": ["ssp245"], "s585": ["ssp585"]},
       "window_shift_days": [-14, 14]}


def test_report_has_alternatives_for_each_factor(data):
    trial, hist, scen = data
    weights = {f"r{i}": float(i + 1) for i in range(50)}
    rep = run(trial, hist, scen, covariates=COVS, rule_cfg=RULE, sensitivity_cfg=CFG, weights=weights)
    counts = {}
    for d in rep.deltas:
        counts[d.factor] = counts.get(d.factor, 0) + 1
    assert counts["threshold_percentile"] >= 2 and counts["covariate_subset"] >= 2
    assert counts["climate_model_subset"] >= 2 and counts["scenario_subset"] >= 2
    assert counts["weighting"] == 1  # primary weighted; unweighted alternative
    assert len(rep.window_shift_deltas) == 2
    assert rep.uncertainty_range[0] <= rep.uncertainty_range[1]


def test_threshold_deltas_are_ordered(data):
    trial, hist, scen = data
    rep = run(trial, hist, scen, covariates=COVS, rule_cfg=RULE,
              sensitivity_cfg={"threshold_percentiles": [90, 99]})
    d90, d99 = rep.deltas
    assert d90.delta_share_underrepresented >= 0 >= d99.delta_share_underrepresented


def test_shift_uses_shifted_tables(data):
    trial, hist, scen = data
    rng = np.random.default_rng(5)
    far = {k: _table(rng, 50, shift=10.0) for k in scen}
    rep = run(trial, hist, scen, covariates=COVS, rule_cfg=RULE,
              sensitivity_cfg={"window_shift_days": [14, -14]},
              shifted={14: {"scenarios": far}})
    plus, minus = rep.window_shift_deltas
    assert plus.delta_share_underrepresented > 0 and plus.delta_mean_distance > 0
    assert minus.delta_share_underrepresented == 0 and minus.delta_mean_distance == 0


def test_single_scenario_not_estimable(data):
    trial, hist, scen = data
    one = {next(iter(scen)): next(iter(scen.values()))}
    rep = run(trial, hist, one, covariates=COVS, rule_cfg=RULE, sensitivity_cfg={})
    assert rep.uncertainty_range == NOT_ESTIMABLE
    assert uncertainty_range({"a": 0.1, "b": 0.4}) == (0.1, 0.4)
    assert uncertainty_range({"a": float("nan"), "b": 0.4}) == NOT_ESTIMABLE


def test_empty_scenarios_and_bad_weighting(data):
    trial, hist, scen = data
    with pytest.raises(ValueError):
        run(trial, hist, {}, covariates=COVS, rule_cfg=RULE, sensitivity_cfg={})
    with pytest.raises(ValueError):
        run(trial, hist, scen, covariates=COVS, rule_cfg=RULE, sensitivity_cfg={"weighting": ["x"]})


def test_configured_sensitivity_section_meets_minimums():
    s = load_config("climate_gap")["sensitivity"]
    assert len(s["threshold_percentiles"]) >= 2 and len(s["covariate_subsets"]) >= 2
    assert set(s["weighting"]) == {"weighted", "unweighted"}
    assert len(s["climate_model_subsets"]) >= 2 and len(s["scenario_subsets"]) >= 2
    assert sorted(s["window_shift_days"]) == [-14, 14]
