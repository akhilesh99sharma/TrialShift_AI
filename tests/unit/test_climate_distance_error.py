"""Climate distance against error (tasks 19.18 and 19.19)."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from trialshift.prediction import climate_distance_error as C

ROOT = Path(__file__).resolve().parents[2]
COLS = ["season_a", "season_b"]


def _env_tab():
    rows = [("A_2020", "A", 2020, 10, 0.0, 0.0, 40.0, -90.0),
            ("A_2021", "A", 2021, 10, 2.0, 2.0, 40.0, -90.0),
            ("B_2020", "B", 2020, 10, 4.0, 0.0, 41.0, -90.0),
            ("C_2022", "C", 2022, 20, 10.0, 0.0, 45.0, -90.0),
            ("D_2022", "D", 2022, 30, np.nan, np.nan, 35.0, -90.0)]
    t = pd.DataFrame(rows, columns=["environment", "site", "year", "n_records", COLS[0], COLS[1], "lat", "lon"])
    return t.set_index("environment")


def test_standardization_uses_training_only():
    train = np.array([[0.0], [2.0]])
    other = np.array([[1000.0]])
    ztr, zo = C.standardize_train_only(train, other)
    assert ztr.ravel().tolist() == [-1.0, 1.0]
    assert zo[0, 0] == pytest.approx(999.0)  # the far test point did not move mean or std


def test_distance_table_training_only_and_flags():
    t = _env_tab()
    d = C.distance_table(t, ["A_2020", "A_2021", "B_2020"], ["C_2022", "D_2022", "A_2020"], COLS).set_index("environment")
    # mean 2, std of [0,2,4] = sqrt(8/3) on a, std 1 (zero) on b
    sd = np.std([0.0, 2.0, 4.0])
    assert d.loc["C_2022", "climate_distance"] == pytest.approx((10.0 - 4.0) / sd)
    assert d.loc["C_2022", "nearest_train_environment"] == "B_2020"
    assert bool(d.loc["D_2022", "weather_missing"]) and np.isnan(d.loc["D_2022", "climate_distance"])
    assert d.loc["D_2022", "exclusion_reason"] == "no weather covariates"
    assert d.loc["A_2020", "repeated_site"] and not d.loc["C_2022", "repeated_site"]
    assert d.loc["A_2020", "climate_distance"] == pytest.approx(0.0)
    assert d.loc["A_2020", "geo_distance_km"] == pytest.approx(0.0, abs=1e-9)
    assert d.loc["C_2022", "nearest_train_site"] == "B"
    assert d.loc["C_2022", "geo_distance_km"] == pytest.approx(444.8, abs=1.0)  # 4 degrees of latitude


def test_training_envs_without_weather_leave_the_reference():
    t = _env_tab()
    d = C.distance_table(t, ["A_2020", "D_2022"], ["C_2022"], COLS).set_index("environment")
    assert d.loc["C_2022", "n_train_environments"] == 2 and d.loc["C_2022", "n_train_with_weather"] == 1


def test_site_draws_fixed_seed_and_whole_sites():
    sites = np.array(["a", "a", "b", "c", "c", "c"])
    d1, d2 = C.site_draws(sites, 50, 7), C.site_draws(sites, 50, 7)
    assert all((x == y).all() for x, y in zip(d1, d2))
    assert len(C.site_draws(sites, C.N_BOOT)) == 2000
    for idx in d1:  # every draw carries sites whole: counts of a and c rows are multiples of 2 and 3
        s = sites[idx]
        assert (s == "a").sum() % 2 == 0 and (s == "c").sum() % 3 == 0


def test_association_verdict_rules():
    assert C.association_verdict({"spearman": 0.5, "ci_low": 0.2, "ci_high": 0.7}) == "supported"
    assert C.association_verdict({"spearman": 0.5, "ci_low": -0.1, "ci_high": 0.8}) == "weak or not supported"
    assert C.association_verdict({"spearman": 0.2, "ci_low": 0.05, "ci_high": 0.4}) == "weak or not supported"
    assert C.association_verdict({"spearman": -0.4, "ci_low": -0.6, "ci_high": -0.1}) == "supported"
    assert C.association_verdict({"spearman": float("nan"), "ci_low": 0, "ci_high": 0}) == "not estimable"


def test_association_detects_monotone_relation():
    rng = np.random.RandomState(0)
    n = 40
    x = rng.rand(n)
    sites = np.array([f"s{i // 2}" for i in range(n)])
    a = C.association(x, 2 * x + 0.01 * rng.rand(n), C.site_draws(sites, 200, 1))
    assert a["spearman"] > 0.95 and a["ci_low"] > 0.8
    b = C.association(x, rng.rand(n), C.site_draws(sites, 200, 1))
    assert C.association_verdict(b) == "weak or not supported"


def test_paired_difference_pooled_and_clustered():
    df = pd.DataFrame({"site": ["a", "a", "b", "c"], "n_records": [10, 30, 20, 40],
                       "mae_genomic_ridge_env_only": [1.0, 2.0, 3.0, 4.0],
                       "mae_genomic_ridge": [1.1, 2.1, 3.1, 4.1], "mae_ridge": [1.5, 2.0, 3.5, 4.0]})
    out = C.paired_differences(df, [("genomic_ridge_env_only", "genomic_ridge"), ("genomic_ridge_env_only", "ridge")],
                               n_boot=200, seed=3)
    r = out[(out.reference == "genomic_ridge") & (out.weighting == "plot_weighted")].iloc[0]
    assert r.mean_difference == pytest.approx(-0.1)
    assert r.ci_low <= -0.1 + 1e-9 and r.ci_high >= -0.1 - 1e-9
    assert r.verdict.startswith("model lower MAE") or r.verdict.startswith("within noise")
    e = out[(out.reference == "ridge") & (out.weighting == "plot_weighted")].iloc[0]
    assert e.mean_difference == pytest.approx((10 * -0.5 + 30 * 0 + 20 * -0.5 + 0) / 100)
    q = out[(out.reference == "ridge") & (out.weighting == "equal_environment")].iloc[0]
    assert q.mean_difference == pytest.approx(-0.25)


def test_hybrid_rho_uses_hybrid_means_and_minimum():
    h = [f"h{i}" for i in range(12)]
    rec = pd.DataFrame({"Env": ["E1"] * 24 + ["E2"] * 5, "Hybrid": h * 2 + h[:5],
                        "y_true": list(range(12)) * 2 + list(range(5))})
    rec["pred_ridge"] = 1.0
    rec["pred_genomic_ridge"] = rec["y_true"] * 2.0
    out = C.hybrid_rho(rec, ("ridge", "genomic_ridge")).set_index("environment")
    assert out.loc["E1", "rho_genomic_ridge"] == pytest.approx(1.0)
    assert np.isnan(out.loc["E1", "rho_ridge"])      # constant prediction
    assert np.isnan(out.loc["E2", "rho_genomic_ridge"]) and out.loc["E2", "n_hybrids"] == 5


@pytest.mark.skipif(not (ROOT / "outputs/prediction/env_level_predictions.csv").exists(),
                    reason="stored predictions not present")
def test_reproduces_env_only_vs_ridge_figures():
    ep = pd.read_csv(ROOT / "outputs/prediction/env_level_predictions.csv")
    r = C.check_reproduction(ep, "primary")
    assert r["reproduced"]
    assert r["pooled_mae"]["genomic_ridge_env_only"] == pytest.approx(2.386193, abs=1e-6)
    assert r["pooled_mae"]["ridge"] == pytest.approx(2.391982, abs=1e-6)
    wide = C.env_mae_wide(ep, "primary")
    env = pd.read_csv(ROOT / "outputs/prediction/env_level_predictions.csv")
    n = env[(env.partition == "primary") & (env.model == "ridge")].set_index("environment")["n_records"]
    wide["site"] = wide["environment"].str.split("_").str[0]
    wide["n_records"] = wide["environment"].map(n)
    out = C.paired_differences(wide, [("genomic_ridge_env_only", "ridge")], n_boot=100, seed=1)
    d = out[out.weighting == "plot_weighted"].iloc[0]
    assert d.mean_difference == pytest.approx(2.386193 - 2.391982, abs=2e-6)


def test_training_site_without_coordinates_is_never_nearest():
    t = _env_tab()
    t.loc["B_2020", ["lat", "lon"]] = np.nan
    d = C.distance_table(t, ["A_2020", "A_2021", "B_2020"], ["C_2022"], COLS).set_index("environment")
    assert d.loc["C_2022", "nearest_train_site"] == "A" and np.isfinite(d.loc["C_2022", "geo_distance_km"])
    t.loc["C_2022", ["lat", "lon"]] = np.nan
    d = C.distance_table(t, ["A_2020"], ["C_2022"], COLS).set_index("environment")
    assert np.isnan(d.loc["C_2022", "geo_distance_km"]) and "no coordinates" in d.loc["C_2022", "exclusion_reason"]
