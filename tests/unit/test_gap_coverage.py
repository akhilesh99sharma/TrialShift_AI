import numpy as np
import pytest

from trialshift.gap.coverage_distance import NoTrialDataError, nearest_neighbour
from trialshift.gap.threshold import calibrate
from trialshift.gap.weighting import normalize


def test_nn_matches_bruteforce_and_standardizes_on_trial():
    rng = np.random.default_rng(0)
    trial = rng.normal(5, 2, (30, 3))
    tgt = rng.normal(5, 2, (10, 3))
    d = nearest_neighbour(tgt, trial, {"distance_metric": "euclidean"})
    m, s = trial.mean(0), trial.std(0)
    brute = [np.min(np.linalg.norm((trial - m) / s - (t - m) / s, axis=1)) for t in tgt]
    assert np.allclose(d, brute)
    d2 = nearest_neighbour(tgt, trial, "cityblock")
    assert d2.shape == (10,) and np.all(d2 >= 0)


def test_nn_missing_rows_excluded(caplog):
    trial = np.array([[0.0, 0.0], [1.0, 1.0], [np.nan, 2.0]])
    tgt = np.array([[0.0, 0.0], [np.nan, 1.0]])
    d = nearest_neighbour(tgt, trial)
    assert d[0] == pytest.approx(0.0) and np.isnan(d[1])
    assert "Excluded" in caplog.text


def test_nn_no_trial_data():
    with pytest.raises(NoTrialDataError):
        nearest_neighbour(np.zeros((2, 2)), np.empty((0, 2)))
    with pytest.raises(NoTrialDataError):
        nearest_neighbour(np.zeros((2, 2)), np.full((3, 2), np.nan))


def test_threshold_percentile():
    assert calibrate(np.arange(101.0), {"type": "percentile", "percentile": 95}) == pytest.approx(95.0)
    with pytest.raises(ValueError):
        calibrate([], {"type": "percentile", "percentile": 95})
    with pytest.raises(ValueError):
        calibrate([1.0], {"type": "mean"})


def test_weighting_normalizes_and_excludes():
    r = normalize({"a": 1.0, "b": 3.0, "c": None, "d": float("nan")})
    assert r.normalized == {"a": 0.25, "b": 0.75}
    assert r.excluded == ["c", "d"]
    assert set(r.unweighted) == {"a", "b", "c", "d"}
    with pytest.raises(ValueError):
        normalize({"a": 0.0})
    assert normalize({"a": None}).normalized == {}
