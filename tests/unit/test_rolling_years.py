"""Unit tests for rolling held-out years (task 19.22) on the DEMO fixture (years 2015-2018)."""
import pandas as pd
import pytest

from trialshift.config import load_config
from trialshift.prediction import data as D
from trialshift.prediction import rolling_years as R
from trialshift.prediction.leakage_checks import LeakageCheckFailed


@pytest.fixture(scope="module")
def demo():
    pred = D.demo_config(load_config("prediction"))
    frame, geno, env_cols, _ = D.build_demo_dataset(pred, load_config("climate_gap"))
    return frame, geno, env_cols, pred


def test_default_years():
    assert R.TEST_YEARS == (2021, 2022, 2023)


def test_split_years_and_leakage(demo):
    frame, _g, _e, cfg = demo
    for y in (2017, 2018):
        fr = R.fold_frame(frame, y, cfg)
        assert fr["year"].max() == y
        sd = R.rolling_split(fr, y, cfg)
        res = R.check_rolling_fold(fr, sd, y)
        assert all(r.passed for r in res)
        part = pd.Series(sd.primary.train_groups)
        yr = frame.groupby("location_year")["year"].first()
        assert yr[sd.primary.train_groups].max() < y - 1
        assert set(yr[sd.primary.tune_groups]) == {y - 1}
        assert set(yr[sd.primary.test_groups]) == {y}
        assert part.is_unique


def test_2024_and_missing_years_raise(demo):
    frame, _g, _e, cfg = demo
    with pytest.raises(ValueError):
        R.rolling_split(frame, 2024, cfg)
    with pytest.raises(ValueError):
        R.rolling_split(frame, 2016, cfg)  # no year before 2015 to train on


def test_year_overlap_fails(demo):
    frame, _g, _e, cfg = demo
    sd = R.rolling_split(frame, 2018, cfg)
    sd.primary.train_groups.append(sd.primary.tune_groups[0])
    with pytest.raises(LeakageCheckFailed):
        R.check_rolling_fold(frame, sd, 2018)  # shared group between train and tune


def test_run_rolling_per_year_separate(demo):
    frame, geno, env_cols, cfg = demo
    out = R.run_rolling_years(frame, geno, env_cols, cfg, test_years=(2017, 2018))
    m = pd.DataFrame(out["metrics"])
    assert set(m["test_year"]) == {2017, 2018}
    assert set(m["fold"]) == {"rolling_2017", "rolling_2018"}
    assert m["leakage_checks_passed"].all()
    assert out["projected_fits"] == out["n_models"] * 2
    ridge = m[m["model"] == "ridge"]
    assert len(ridge) == 2 and ridge["wins_vs_baseline"].isna().all()
    assert (m["n_train"][m.test_year == 2018] > m["n_train"][m.test_year == 2017].iloc[0]).all()
    assert "Hybrid" not in str(out["environments"][0]) and "hybrid" not in out["environments"][0]
