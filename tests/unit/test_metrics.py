import numpy as np
import pandas as pd

from trialshift.prediction import metrics as m


def test_basic_errors():
    assert m.mae([1, 2], [2, 4]) == 1.5
    assert abs(m.rmse([0, 0], [3, 4]) - np.sqrt(12.5)) < 1e-12


def test_r2_sentinel():
    assert m.r2_or_undefined([1.0], [1.0]) == "undefined"
    assert m.r2_or_undefined([2, 2, 2], [1, 2, 3]) == "undefined"
    assert m.r2_or_undefined([1, 2, 3], [1, 2, 3]) == 1.0


def test_rank_topk_threshold():
    small = pd.DataFrame({"y_true": range(9), "y_pred": range(9)})
    assert m.rank_and_topk(small) is None
    g = pd.DataFrame({"y_true": range(25), "y_pred": range(25)})
    r = m.rank_and_topk(g)
    assert r["k"] == 3 and r["spearman"] == 1.0 and r["topk_overlap"] == 3


def test_fold_summary():
    s = m.summarize_folds([1.0, 3.0], [10, 20])
    assert s["mean"] == 2.0 and s["n_total"] == 30 and s["n_folds"] == 2


def test_conformal_coverage():
    rng = np.random.default_rng(0)
    yt = rng.normal(size=2000)
    yp = yt + rng.normal(size=2000)
    hw = m.fit_conformal_halfwidth(yt[:1000], yp[:1000])
    lo, hi = m.conformal_intervals(yp[1000:], hw)
    cov = m.prediction_interval_coverage(yt[1000:], lo, hi)
    assert m.is_calibrated(cov)
    assert not m.is_calibrated(0.9)
    assert m.is_calibrated(0.75)


def test_top_failures_cap():
    df = pd.DataFrame({"y_true": np.arange(30.0), "y_pred": np.zeros(30)})
    out = m.top_failures(df)
    assert len(out) == 10 and out["abs_error"].min() == 20
    assert len(m.top_failures(df.head(4))) == 4
