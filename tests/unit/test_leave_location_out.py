"""Unit tests for prediction/leave_location_out.py (task 19.21) on the DEMO fixture. No real data."""
import pandas as pd
import pytest

from trialshift.config import load_config
from trialshift.prediction import data as D
from trialshift.prediction import leave_location_out as L
from trialshift.prediction.leakage_checks import LeakageCheckFailed


@pytest.fixture(scope="module")
def demo():
    pcfg = D.demo_config(load_config("prediction"))
    frame, geno, env_cols, _ = D.build_demo_dataset(pcfg, load_config("climate_gap"))
    return frame, geno, env_cols, pcfg


def _coords(rows):
    return pd.DataFrame(rows, columns=["location", "lat", "lon"])


# ---- stable site ID rule
def test_normalize_site_code():
    assert L.normalize_site_code("IAH1a") == "IAH1"
    assert L.normalize_site_code("IAH1c") == "IAH1"
    assert L.normalize_site_code("TXH1-Dry") == "TXH1"
    assert L.normalize_site_code("TXH1-Early") == "TXH1"
    assert L.normalize_site_code(" NYS1 ") == "NYS1"      # no digit-letter suffix: unchanged
    assert L.normalize_site_code("DEMO-L1") == "DEMO-L1"   # head 'DEMO' has no digit: not a treatment suffix


def test_repeated_codes_map_to_one_site():
    sm = L.derive_site_map(["IAH1", "IAH1a", "IAH1b", "TXH1", "TXH1-Dry", "NYS1"])
    assert sm.n_codes == 6 and sm.n_sites == 3
    assert sm.site_of("IAH1a") == sm.site_of("IAH1b") == sm.site_of("IAH1") == "SITE_IAH1"
    assert sm.site_of("TXH1-Dry") == sm.site_of("TXH1")
    assert sm.site_of("NYS1") != sm.site_of("TXH1")


def test_renamed_site_detected_from_coordinates():
    c = _coords([("OLD1", 40.123, -88.456), ("OLD1", 40.124, -88.455),
                 ("NEW9", 40.1234, -88.4561), ("FAR1", 41.5, -90.0)])
    sm = L.derive_site_map(["OLD1", "NEW9", "FAR1"], c)
    assert sm.site_of("OLD1") == sm.site_of("NEW9") == "SITE_NEW9"
    assert sm.site_of("FAR1") != sm.site_of("OLD1")
    assert sm.n_sites == 2
    assert any(m["reason"] == "coordinates" for m in sm.merges)


def test_coordinate_tolerance_and_missing_coordinates():
    c = _coords([("AAA1", 40.00, -90.0), ("BBB1", 40.00, -89.90), ("CCC1", None, None)])
    assert L.derive_site_map(["AAA1", "BBB1", "CCC1"], c).n_sites == 3          # ~8.5 km apart
    assert L.derive_site_map(["AAA1", "BBB1", "CCC1"], c, tol_km=10).n_sites == 2
    sm = L.derive_site_map(["AAA1", "BBB1", "CCC1"], c, tol_km=10)
    assert sm.site_of("CCC1") == "SITE_CCC1"                                     # never merged without coordinates


def test_site_map_is_deterministic_and_order_independent():
    c = _coords([("B2", 40.0, -90.0), ("A2", 40.0, -90.0), ("C3", 35.0, -80.0)])
    a = L.derive_site_map(["B2", "A2", "C3"], c)
    b = L.derive_site_map(["C3", "A2", "B2"], c.iloc[::-1])
    assert a.mapping == b.mapping
    assert a.site_of("B2") == "SITE_A2"
    rep = a.report()
    assert rep["n_raw_codes"] == 3 and rep["n_stable_sites"] == 2


def test_unknown_code_raises():
    with pytest.raises(KeyError):
        L.derive_site_map(["A1"]).site_of("Z9")


def test_demo_codes_and_coords_from_environment_table(demo):
    frame, _, _, pcfg = demo
    from trialshift.ingest.demo import load_demo
    envs = load_demo()["environments"]
    co = L.coords_for_codes(frame, envs, pcfg, env_id_col="location_year")
    sm = L.derive_site_map(frame["location"].unique(), co)
    assert (sm.n_codes, sm.n_sites) == (5, 5)


# ---- folds and leakage
def test_folds_have_zero_shared_sites_and_groups(demo):
    frame, _, _, pcfg = demo
    sm = L.derive_site_map(frame["location"].unique())
    gsite = L.group_site_lookup(frame, pcfg, sm)
    for i, site in enumerate(sm.sites):
        fold = L.build_fold(frame, pcfg, sm, site, i)
        sp = fold.sd.primary
        assert {gsite[g] for g in sp.test_groups} == {site}
        assert len(sp.test_groups) == 4                        # all 4 years of that site
        assert not ({gsite[g] for g in sp.train_groups} | {gsite[g] for g in sp.tune_groups}) & {site}
        assert not set(sp.train_groups) & set(sp.tune_groups)
        assert sp.n_train and sp.n_tune and sp.n_test
        assert all(r.passed for r in L.fold_leakage_checks(frame, fold, gsite, ["location_year", "hybrid", "plot"]))


def test_renamed_site_environments_all_in_test(demo):
    frame, _, _, pcfg = demo
    f2 = frame.copy()
    f2.loc[f2["location_year"].str.startswith("DEMO-L1_2017"), "location"] = "DEMO-L1a"  # renamed code, same site
    mapping = {c: ("SITE_L1" if c in ("DEMO-L1", "DEMO-L1a") else f"SITE_{c}") for c in f2["location"].unique()}
    sm = L.SiteMap(mapping, 2.0, 2)
    gsite = L.group_site_lookup(f2, pcfg, sm)
    fold = L.build_fold(f2, pcfg, sm, "SITE_L1", 0)
    assert {gsite[g] for g in fold.sd.primary.test_groups} == {"SITE_L1"}
    assert len(fold.sd.primary.test_groups) == 4
    assert not any(gsite[g] == "SITE_L1" for g in fold.sd.primary.train_groups + fold.sd.primary.tune_groups)


def test_shared_site_check_fails_when_site_leaks(demo):
    frame, _, _, pcfg = demo
    sm = L.derive_site_map(frame["location"].unique())
    gsite = L.group_site_lookup(frame, pcfg, sm)
    fold = L.build_fold(frame, pcfg, sm, sm.sites[0], 0)
    leaked = fold.sd.primary.test_groups[0]
    fold.sd.primary.train_groups.append(leaked + "_x")
    gsite[leaked + "_x"] = gsite[leaked]
    assert not L.check_zero_shared_sites(fold.sd, gsite).passed


def test_row_after_2023_raises(demo):
    frame, geno, env_cols, pcfg = demo
    bad = frame.copy()
    bad.loc[bad.index[0], "year"] = 2024
    sm = L.derive_site_map(frame["location"].unique())
    with pytest.raises(RuntimeError):
        L.run_leave_location_out(bad, geno, env_cols, pcfg, sm)


def test_projected_fits():
    assert L.projected_fits(45, 7) == 315
    assert L.projected_fits(45, 7, check_invariance=True) == 945


# ---- end-to-end on DEMO
def test_run_on_demo_fixture(demo):
    frame, geno, env_cols, pcfg = demo
    sm = L.derive_site_map(frame["location"].unique())
    res = L.run_leave_location_out(frame, geno, env_cols, pcfg, sm, sites=sm.sites[:2])
    fm = res.fold_metrics
    assert set(fm["site"]) == set(sm.sites[:2])
    assert fm["leakage_checks_passed"].all() and res.summary()["all_leakage_checks_passed"]
    for col in ("mae", "rmse", "mae_per_env_mean", "n_test_envs", "interval_empirical_coverage",
                "mean_interval_width", "spearman_hybrid_mean", "env_wins_vs_baseline"):
        assert col in fm.columns
    assert (fm["n_test_envs"] == 4).all()
    assert fm.groupby("site")["model"].nunique().eq(fm["model"].nunique()).all()
    assert fm["mae"].notna().all()
    assert res.n_fits == len(sm.sites[:2]) * fm["model"].nunique()
    assert "env" in res.env_metrics.columns and "record_id" not in res.env_metrics.columns
    assert "record_id" not in fm.columns


def test_run_with_invariance_check_on_one_fold(demo):
    frame, geno, env_cols, pcfg = demo
    sm = L.derive_site_map(frame["location"].unique())
    models, _ = L.build_models(pcfg, frame, env_cols, geno, pcfg["target"])
    res = L.run_leave_location_out(frame, geno, env_cols, pcfg, sm, models=models[:1], sites=sm.sites[:1],
                                   check_invariance=True)
    assert res.n_fits == 3 and len(res.fold_metrics) == 1


def test_leakage_failure_raises(demo, monkeypatch):
    frame, geno, env_cols, pcfg = demo
    sm = L.derive_site_map(frame["location"].unique())
    from trialshift.prediction.leakage_checks import CheckResult
    monkeypatch.setattr(L, "check_zero_shared_sites", lambda sd, g: CheckResult("zero_shared_sites", False, "forced"))
    with pytest.raises(LeakageCheckFailed):
        L.run_leave_location_out(frame, geno, env_cols, pcfg, sm, sites=sm.sites[:1])
