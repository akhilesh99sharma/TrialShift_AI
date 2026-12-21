"""Unit tests for repeated grouped folds (task 19.20) on the DEMO fixture."""
import pytest

from trialshift.config import load_config
from trialshift.prediction import data as D
from trialshift.prediction import repeated_cv as R
from trialshift.prediction.leakage_checks import LeakageCheckFailed
from trialshift.prediction.splits import PARTITIONS
from trialshift.revision.phase3_common import Label2024Error


@pytest.fixture(scope="module")
def demo():
    pred = D.demo_config(load_config("prediction"))
    frame, geno, env_cols, _ = D.build_demo_dataset(pred, load_config("climate_gap"))
    return frame, geno, env_cols, pred


def test_plan_constants():
    assert R.SEEDS == tuple(range(301, 311)) and R.N_REPETITIONS == 10


def test_splits_disjoint_and_leakage_passes(demo):
    frame, _g, _e, cfg = demo
    for sd in R.build_repeated_splits(frame, cfg, R.SEEDS[:4]):
        sets = {p: set(sd.primary.groups(p)) for p in PARTITIONS}
        assert not (sets["train"] & sets["tune"]) and not (sets["train"] & sets["test"]) \
            and not (sets["tune"] & sets["test"])
        assert all(r.passed for r in R.check_repetition_split(frame, sd))


def test_seeds_deterministic_and_distinct(demo):
    frame, _g, _e, cfg = demo
    a = R.build_repeated_splits(frame, cfg, R.SEEDS[:3])
    b = R.build_repeated_splits(frame, cfg, R.SEEDS[:3])
    assert [s.to_dict() for s in a] == [s.to_dict() for s in b]
    assert [s.seed for s in a] == [301, 302, 303]
    assert len({tuple(s.primary.test_groups) for s in a}) > 1


def test_original_config_untouched(demo):
    _f, _g, _e, cfg = demo
    seed = cfg["seeds"]["split"]
    R.repetition_config(cfg, 301)
    assert cfg["seeds"]["split"] == seed and cfg["split"]["future_like_holdout"]["enabled"]


def test_2024_row_raises(demo):
    frame, _g, _e, cfg = demo
    bad = frame.copy()
    bad.loc[bad.index[0], cfg["split"]["columns"]["year"]] = 2024
    with pytest.raises(Label2024Error):
        R.build_repeated_splits(bad, cfg, R.SEEDS[:1])


def test_failed_leakage_check_raises(demo, monkeypatch):
    frame, _g, _e, cfg = demo
    sd = R.build_repeated_splits(frame, cfg, R.SEEDS[:1])[0]
    sd.primary.tune_groups.append(sd.primary.train_groups[0])
    with pytest.raises(LeakageCheckFailed):
        R.check_repetition_split(frame, sd)


def test_metrics_shape_and_no_record_columns(demo):
    frame, geno, env_cols, cfg = demo
    out = R.run_repeated_cv(frame, geno, env_cols, cfg, R.SEEDS[:2])
    assert list(out.columns) == R.METRIC_COLUMNS
    assert set(out["repetition"]) == {1, 2} and set(out["seed"]) == {301, 302}
    base = out[out.role == "baseline"]
    assert len(base) == 2 and base["wins_vs_ridge"].isna().all()
    non = out[out.role != "baseline"]
    assert (non["wins_vs_ridge"] <= non["n_envs_compared"]).all()
    assert out["mae_plot_pooled"].gt(0).all() and out["coverage_80"].between(0, 1).all()
    assert not {"record_id", "y_true", "y_pred", "Hybrid", "plot"} & set(out.columns)
