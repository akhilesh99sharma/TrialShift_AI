"""Tests for gap.equivalent_window (tasks 19.13 and 19.14).

The DEMO tests check structure and the freeze rule on the synthetic fixture. The stored-value
test reruns the real pipeline (about 45 s) and is skipped when the processed inputs are absent.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from trialshift.config import load_config
from trialshift.gap import equivalent_window as ew
from trialshift.gap import inputs as gi
from trialshift.gap.runner import _clean_weights

ROOT = Path(__file__).resolve().parents[2]
STORED = ROOT / "outputs" / "climate_gap" / "sensitivity.json"
REAL = ROOT / "data" / "processed" / "weather_monthly.parquet"


@pytest.fixture(scope="module")
def demo():
    cfg = load_config("climate_gap")
    inp = gi.load_demo()
    return cfg, inp, ew.prepare(inp, cfg), _clean_weights(inp.regions)


def test_four_alternatives_with_paired_values(demo):
    cfg, _, prep, w = demo
    sc = ew.score_county_seasons(prep, cfg, w)
    assert list(sc.columns) == ew.SCORE_COLUMNS
    assert set(sc["alternative"]) == set(ew.ALTERNATIVES)
    assert (sc["scenario"] == ew.MEAN_ROW).sum() == 4
    np.testing.assert_allclose(sc["diff_share_pp"], (sc["future_share"] - sc["historical_share"]) * 100)
    np.testing.assert_allclose(sc["diff_mean_distance"], sc["future_mean_distance"] - sc["historical_mean_distance"])


def test_county_year_alternatives_share_cutoff_and_freeze(demo):
    cfg, _, prep, w = demo
    sc = ew.score_county_seasons(prep, cfg, w)
    m = sc[sc["scenario"] == ew.MEAN_ROW].set_index("alternative")
    assert m.loc[ew.COUNTY_YEAR_HIST, "threshold"] == m.loc[ew.COUNTY_YEAR_DELTA, "threshold"]
    # Cutoff comes from historical rows only: changing the projections cannot move it.
    shifted = ew.Prepared(prep.original, prep.shared, prep.hist_years,
                          {k: v.assign(tmax_mean=v["tmax_mean"] + 5.0) for k, v in prep.future_years.items()},
                          prep.covariates)
    sc2 = ew.score_county_seasons(shifted, cfg, w)
    pd.testing.assert_series_equal(sc["threshold"], sc2["threshold"])


def test_original_reference_matches_pipeline(demo):
    cfg, _, prep, w = demo
    from trialshift.gap import sensitivity as sens
    prim = sens._outcome(prep.original.trial, prep.original.hist, prep.original.scenarios, prep.covariates,
                         cfg["threshold_rule"], cfg.get("distance_metric"), w)
    row = ew._mean_row(ew.score_county_seasons(prep, cfg, w), ew.ORIGINAL)
    assert row["threshold"] == pytest.approx(prim.threshold, abs=1e-12)
    assert row["future_share"] == pytest.approx(prim.share_underrepresented, abs=1e-12)
    assert row["future_mean_distance"] == pytest.approx(prim.mean_distance, abs=1e-12)


def test_row_weights_explicit_and_normalized():
    df = pd.DataFrame({"region_id": ["a", "a", "b", "c"], "season_year": [2000, 2001, 2000, 2000]})
    w = ew.row_weights(df, {"a": 2.0, "b": 2.0, "c": None})
    np.testing.assert_allclose(w, [0.25, 0.25, 0.5, 0.0])
    w2 = ew.row_weights(df, {"a": 2.0, "b": 2.0, "c": None}, {2000: 3.0, 2001: 1.0})
    np.testing.assert_allclose(w2, [0.375, 0.125, 0.5, 0.0])
    assert ew.row_weights(df, None).sum() == pytest.approx(1.0)


def test_decomposition_structure_and_holds(demo):
    cfg, _, prep, w = demo
    dc = ew.decompose_fixed_calendar_shift(prep, cfg, w)
    assert len(dc) == 8
    assert set(dc["variant"]) == set(ew.HOLD_VARIANTS)
    full = dc[dc["variant"] == "full"]
    assert (full["contribution_pp"] == 0).all()
    held = ew._hold_at_historical(prep.original.scenarios, prep.original.hist, ["gdd_monthly_approx"])
    h = prep.original.hist.set_index("region_id")["gdd_monthly_approx"]
    for df in held.values():
        np.testing.assert_allclose(df["gdd_monthly_approx"], df["region_id"].map(h))


@pytest.mark.skipif(not (REAL.is_file() and STORED.is_file()), reason="real processed inputs not available")
def test_fixed_calendar_shift_7_56_to_9_41():
    stored = json.loads(STORED.read_text(encoding="utf-8"))
    prim = stored["primary"]
    cal = stored["season_window_method_delta"]["outcome"]
    cfg = load_config("climate_gap")
    inp = gi.load_real(ROOT, (1995, 2014))
    prep = ew.prepare(inp, cfg)
    w = _clean_weights(inp.regions)
    sc = ew.score_county_seasons(prep, cfg, w)
    got = ew.fixed_calendar_shift(sc)
    assert got["original_share"] == pytest.approx(prim["share_underrepresented"], abs=1e-6) == pytest.approx(0.075636, abs=1e-6)
    assert got["fixed_calendar_share"] == pytest.approx(cal["share_underrepresented"], abs=1e-6)
    assert got["fixed_calendar_share"] == pytest.approx(0.094148, abs=1e-6)
    assert got["original_threshold"] == pytest.approx(prim["threshold"], abs=1e-6)
    assert got["fixed_calendar_threshold"] == pytest.approx(cal["threshold"], abs=1e-6)
    assert round(got["original_threshold"], 3) == 0.659 and round(got["fixed_calendar_threshold"], 3) == 0.510
    assert got["original_mean_distance"] == pytest.approx(prim["mean_distance"], abs=1e-6)
    assert got["fixed_calendar_mean_distance"] == pytest.approx(cal["mean_distance"], abs=1e-6)
    assert round(got["original_mean_distance"], 3) == 0.451 and round(got["fixed_calendar_mean_distance"], 3) == 0.331
    # Decomposition on the same tables; the full variant reproduces the shift.
    dc = ew.decompose_fixed_calendar_shift(prep, cfg, w)
    f = dc[dc["variant"] == "full"].set_index("trial_windows")
    assert f.loc[ew.SHARED_CALENDAR, "future_share"] == pytest.approx(0.094148, abs=1e-6)
    assert f.loc[ew.ORIGINAL, "future_share"] == pytest.approx(0.075636, abs=1e-6)
    assert set(dc["variant"]) == set(ew.HOLD_VARIANTS)


# ----------------------------------------------------------------------------- 19.15 to 19.17
def test_cutoff_sweep_pairs_corresponding_historical_share(demo):
    cfg, _, prep, w = demo
    sw = ew.cutoff_sweep(prep, cfg, w)
    assert list(sw.columns) == ew.SWEEP_COLUMNS
    assert sorted(sw["percentile"].unique()) == list(range(90, 100))
    np.testing.assert_allclose(sw["change_from_historical_pp"], (sw["future_share"] - sw["historical_share"]) * 100)
    o = sw[(sw["alternative"] == ew.ORIGINAL) & (sw["scenario"] == ew.MEAN_ROW)].sort_values("percentile")
    assert o["threshold"].is_monotonic_increasing
    assert o["future_mean_distance"].nunique() == 1       # distance does not depend on the cutoff
    assert o["historical_share"].is_monotonic_decreasing or o["historical_share"].nunique() == 1


def test_influential_site_removal_rule_and_rerun(demo):
    cfg, _, prep, w = demo
    st = ew.influential_site_removal(prep, cfg, w, threshold_pp=0.0, alternatives=[ew.ORIGINAL])
    assert st[st["step"] == "first_pass_single_site"]["flagged"].all()      # every change is at least 0 pp
    assert st[st["step"] == "rerun_without_flagged"]["status"].iloc[0].startswith("not executed")
    single = st[st["step"] == "first_pass_single_site"]
    cut = float(single["change_pp"].abs().median())
    mid = ew.influential_site_removal(prep, cfg, w, threshold_pp=cut, alternatives=[ew.ORIGINAL])
    single = mid[mid["step"] == "first_pass_single_site"]
    flagged = single[single["flagged"]]
    assert (flagged["change_pp"].abs() >= cut - 1e-9).all()
    assert (single[~single["flagged"]]["change_pp"].abs() < cut).all()
    if 0 < len(flagged) < len(single):
        rerun = mid[mid["step"] == "rerun_without_flagged"].iloc[0]
        assert set(rerun["site_id"].split(";")) == set(flagged["site_id"]) and rerun["status"] == "computed"
    st2 = ew.influential_site_removal(prep, cfg, w, threshold_pp=1e6, alternatives=[ew.ORIGINAL])
    assert not st2["flagged"].any()
    assert st2[st2["step"] == "rerun_without_flagged"]["status"].iloc[0].startswith("not executed")


def test_distance_definitions_two_values(demo):
    cfg, _, prep, w = demo
    dd = ew.distance_definitions(prep, cfg, w)
    assert list(dd.columns) == ew.DISTANCE_COLUMNS
    np.testing.assert_allclose(dd["difference"], dd["distance_on_mean_climate"] - dd["mean_of_model_distances"])
    assert (dd["negligible"] == (dd["difference"].abs() < 0.001)).all()


def test_window_verdict_rule():
    def table(fut, hist):
        return pd.DataFrame({"alternative": list(ew.ALTERNATIVES), "scenario": ew.MEAN_ROW,
                             "future_share": fut, "historical_share": hist,
                             "diff_share_pp": [(f - h) * 100 for f, h in zip(fut, hist)]})
    ok = ew.window_verdict(table([0.08, 0.09, 0.07, 0.08], [0.03, 0.04, 0.03, 0.03]))
    assert ok["verdict"] == ew.ROBUST
    far = ew.window_verdict(table([0.08, 0.15, 0.07, 0.08], [0.03, 0.03, 0.03, 0.03]))
    assert far["verdict"] == ew.WINDOW_DEPENDENT
    opp = ew.window_verdict(table([0.08, 0.02, 0.07, 0.08], [0.03, 0.03, 0.03, 0.03]))
    assert opp["verdict"] == ew.WINDOW_DEPENDENT


def test_gdd_bias_note_wording(demo):
    cfg, _, prep, w = demo
    note = ew.gdd_bias_note(ew.decompose_fixed_calendar_shift(prep, cfg, w))
    assert "opposite directions" in note["direction"]["relationship"]
    assert "not shared by all groups" in note["direction"]["not_shared_by_all_groups"]
    assert note["quantification_by_group"]["status"] == "not executed"
    assert "17.6% and 66.9%" in note["gdd_held_variant_caveat"]["reported_values_pct"]["19.14 reported"]
    assert "inconsistent" in note["gdd_held_variant_caveat"]["caveat"]
