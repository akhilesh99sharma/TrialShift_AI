"""DEMO fixture: shape checks and a light pass through the shared feature and gap code."""
from __future__ import annotations

import pandas as pd
import pytest

from trialshift.config import load_config
from trialshift.features import covariates as cov
from trialshift.features.season_window import resolve_windows
from trialshift.gap.coverage_distance import nearest_neighbour
from trialshift.gap.weighting import normalize
from trialshift.ingest.demo import DEFAULT_DIR, DEMO_FILES, EVIDENCE_LABEL, load_demo, write_demo_parquet

pytestmark = pytest.mark.smoke


@pytest.fixture(scope="module")
def demo():
    return load_demo()


def test_all_fixture_files_are_named_demo():
    for fname in DEMO_FILES.values():
        assert "DEMO" in fname and (DEFAULT_DIR / fname).is_file()
    assert EVIDENCE_LABEL == "ILLUSTRATIVE"


def test_trials_meet_prediction_task_minimums(demo):
    pred = load_config("prediction")
    t = demo["trials"]
    assert {"hybrid", "location", "year", "yield_mg_ha"} <= set(t.columns)
    assert t["year"].nunique() >= pred["split"]["future_like_holdout"]["min_years"]
    assert t["hybrid"].nunique() >= pred["new_hybrid_task"]["min_hybrids"]
    assert len(t) >= pred["new_hybrid_task"]["min_records"]
    assert t["record_id"].is_unique and t["plot"].is_unique and t["yield_mg_ha"].notna().all()
    assert set(t["hybrid"]) <= set(demo["genotype_pcs"]["hybrid"])


def test_region_weights_and_projections(demo):
    w = demo["region_weights"]
    assert w["weight"].isna().sum() == 1                 # exercises the excluded-region path
    res = normalize(dict(zip(w["region_id"], w["weight"])))
    assert sum(res.normalized.values()) == pytest.approx(1.0)
    assert res.excluded == ["DEMO-R7"]
    p = demo["climate_projections"]
    assert set(p["scenario"]) == set(load_config("climate_gap")["scenarios"]["pathways"])
    assert p["model"].nunique() == 2 and p["year"].min() == 2041 and p["year"].max() == 2060


def test_covariates_and_coverage_distance_run_on_demo(demo):
    gap = load_config("climate_gap")
    settings = cov.covariate_settings(gap)
    env = demo["environments"]
    win = resolve_windows(env, gap)
    win["season_year"] = win["year"]
    trial = cov.compute(demo["climate_trials"], win, keys=["location"], **{
        "covariates": settings["covariates"], "base_temp_c": settings["base_temp_c"],
        "cap_temp_c": settings["cap_temp_c"]})
    assert len(trial.exclusions) == 0 and len(trial.features) == len(env)

    regions = demo["region_weights"][["region_id"]].drop_duplicates()
    hist = regions.merge(pd.DataFrame({"season_year": range(1995, 2015)}), how="cross")
    hist["year"] = hist["season_year"]
    hist = resolve_windows(hist.assign(planting_date=None), gap)
    reg = cov.compute(demo["climate_regions"], hist, keys=["region_id"], covariates=settings["covariates"],
                      base_temp_c=settings["base_temp_c"], cap_temp_c=settings["cap_temp_c"])
    assert len(reg.exclusions) == 0
    names = settings["covariates"]
    mean_regions = reg.features.groupby("region_id")[names].mean()
    dist = nearest_neighbour(mean_regions.to_numpy(), trial.features[names].to_numpy())
    far = dist[mean_regions.index.isin(["DEMO-R6", "DEMO-R7"])]
    near = dist[mean_regions.index.isin(["DEMO-R1", "DEMO-R2"])]
    assert far.min() > near.max()                         # untested hot regions are further away


def test_write_demo_parquet_to_scratch_dir(tmp_path):
    paths = write_demo_parquet(tmp_path)
    assert set(paths) == set(DEMO_FILES) and all("DEMO" in p for p in paths.values())
    assert len(pd.read_parquet(paths["trials"])) == 240
