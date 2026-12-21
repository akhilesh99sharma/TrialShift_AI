"""Unit tests for the weighting comparison, selector separation and decision rule (task 19.23) and the
in-memory out-of-fold store used by tasks 19.26 and 19.27."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from trialshift.config import load_config
from trialshift.prediction import data as D
from trialshift.prediction import repeated_cv as RC
from trialshift.prediction import validation_analyses as V

ROOT = Path(__file__).resolve().parents[2]


def _env_table(maes, n=(10, 10, 10, 10)):
    rows = []
    for model, vals in maes.items():
        for i, v in enumerate(vals):
            rows.append({"model": model, "environment": f"E{i}", "n_records": n[i], "mae": v})
    return pd.DataFrame(rows)


def test_env_long_wins_and_both_weightings():
    t = _env_table({"ridge": [1, 1, 1, 1], "hgb": [0.5, 0.5, 0.5, 2.0]}, n=(1, 1, 1, 100))
    long = V.env_long(t, "a", "u")
    h = long[long["model"] == "hgb"].iloc[0]
    assert (h.wins_vs_ridge, h.n_envs_compared) == (3, 4)
    assert h.mae_equal_environment == pytest.approx(0.875)
    assert h.mae_plot_weighted == pytest.approx((1.5 + 200) / 103)


def test_weighting_table_flags_disagreement():
    t = _env_table({"ridge": [1, 1, 1, 1], "hgb": [0.5, 0.5, 0.5, 2.0]}, n=(1, 1, 1, 100))
    w = V.weighting_table(V.env_long(t, "a", "u"))
    h = w[w["model"] == "hgb"].iloc[0]
    assert h.diff_vs_ridge_equal_environment < 0 < h.diff_vs_ridge_plot_weighted
    assert bool(h.weightings_disagree) and h.wins_text == "3/4"
    assert w[w["model"] == "ridge"]["weightings_disagree"].iloc[0] is None


def test_rule_beats_ridge_needs_majority_and_interval():
    assert V.paired_rule([-0.1, -0.12, -0.09, -0.11, -0.1, -0.13])["verdict"] == V.BEATS
    # 7 of 10 lower but the interval includes 0
    mixed = V.paired_rule([-0.1] * 7 + [0.3] * 3)
    assert mixed["frac_lower"] == pytest.approx(0.7) and mixed["verdict"] == V.NO_DIFF
    # interval excludes 0 on the positive side: ridge better, never "beats ridge"
    worse = V.paired_rule([0.1, 0.12, 0.09, 0.11, 0.1, 0.13])
    assert worse["verdict"] == V.NO_DIFF and "ridge has lower MAE" in worse["note"]
    # interval below 0 but lower MAE in only half the units is not "more than 50%"
    assert V.paired_rule([-1.0, -1.0, -1.0, -1.0, 0.0, 0.0, 0.0, 0.0])["verdict"] == V.NO_DIFF
    assert V.paired_rule([-0.1])["verdict"] == V.NO_DIFF


def test_decision_rows_cover_both_weightings():
    per = pd.DataFrame({"unit": [1, 1, 2, 2, 3, 3, 4, 4], "model": ["ridge", "hgb"] * 4,
                        "mae_plot_weighted": [1.0, 0.9] * 4, "mae_equal_environment": [1.0, 1.1] * 4})
    d = V.decision_rows("repeated_cv", "repetition", per)
    assert set(d["weighting"]) == {"plot_weighted", "equal_environment"}
    v = d.set_index("weighting")["verdict"]
    assert v["plot_weighted"] == V.BEATS and v["equal_environment"] == V.NO_DIFF


def test_selector_separation_is_not_executed_with_reason():
    s = V.selector_separation()
    assert len(s) == 1 and s["status"].iloc[0] == "not executed"
    assert "prior-climate" in s["reason"].iloc[0] and s["prior_climate_selector_result"].iloc[0] is None


def test_rolling_rows_show_each_year_without_pooling():
    m = pd.DataFrame([
        {"test_year": y, "model": mod, "mae_plot_weighted": a, "mae_equal_environment": b,
         "wins_vs_baseline": None if mod == "ridge" else 3, "n_envs_compared": None if mod == "ridge" else 5}
        for y, vals in ((2021, (1.0, 1.1)), (2022, (1.0, 0.9)))
        for mod, a, b in (("ridge", vals[0], vals[0]), ("hgb", vals[1], vals[1]))])
    r = V.rolling_rows(m)
    assert list(r["test_year"]) == [2021, 2022]
    assert r["diff_plot_weighted"].round(3).tolist() == [0.1, -0.1]


@pytest.mark.skipif(not (ROOT / "outputs" / "prediction" / "env_level_predictions.csv").is_file(),
                    reason="stored original environment table not present")
def test_original_reference_wins_30_27_16():
    ep = pd.read_csv(ROOT / "outputs" / "prediction" / "env_level_predictions.csv")
    w = V.weighting_table(V.original_reference(ep)).set_index(["unit", "model"])
    assert w.loc[("original_primary", "genomic_ridge"), "wins_text"] == "30/54"
    assert w.loc[("original_primary", "hgb"), "wins_text"] == "27/54"
    assert w.loc[("original_future_like_2023", "hgb"), "wins_text"] == "16/27"


@pytest.fixture(scope="module")
def demo():
    pred = D.demo_config(load_config("prediction"))
    frame, geno, env_cols, _ = D.build_demo_dataset(pred, load_config("climate_gap"))
    return frame, geno, env_cols, pred


def test_oof_store_collects_in_memory_for_every_repetition(demo):
    frame, geno, env_cols, cfg = demo
    store = V.OOFStore(frame, cfg)
    out = RC.run_repeated_cv(frame, geno, env_cols, cfg, seeds=(301, 302), collect=store)
    assert store.tags("rep") == ["rep01", "rep02"]
    n_models = out["model"].nunique()
    for tag in ("rep01", "rep02"):
        p = store.plots(tag)
        assert {"Env", "Hybrid", "y_true"} <= set(p.columns)
        assert len([c for c in p.columns if c.startswith("pred_")]) == n_models
        assert set(store.items[tag]["half"]) == set(out["model"])
        assert np.isfinite(p.filter(like="pred_").to_numpy()).all()
        # test environments never appear among the training environments of that split
        assert not (set(p["Env"]) & set(store.items[tag]["train_envs"]))
    # the in-memory MAE equals the exported plot-pooled MAE of the same repetition
    r1 = out[(out["repetition"] == 1) & (out["model"] == "ridge")].iloc[0]
    p = store.plots("rep01")
    assert (p["pred_ridge"] - p["y_true"]).abs().mean() == pytest.approx(r1["mae_plot_pooled"])


def test_trait_from_frame_has_ranking_columns(demo):
    frame, _g, _e, cfg = demo
    t = V.trait_from_frame(frame, cfg)
    assert list(t.columns) == ["Env", "Year", "Field_Location", "Hybrid", "Yield_Mg_ha"]
    assert len(t) == len(frame)
