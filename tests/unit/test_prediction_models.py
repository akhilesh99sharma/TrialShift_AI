"""Unit tests for prediction/models.py (task 8.3) on synthetic data."""

import numpy as np
import pandas as pd
import pytest

from trialshift.prediction import models as M


def _cfg(**over):
    cfg = {
        "seeds": {"model": 7},
        "split": {"columns": {"hybrid": "hybrid"}},
        "baseline_model": "ridge",
        "models": {
            "ridge_alpha": 1.0,
            "genotype_reduction": {"method": "truncated_svd", "n_components": 5},
            "genomic_ridge_alpha": 1.0,
            "hist_gradient_boosting": {"max_iter": 30, "learning_rate": 0.1},
            "retrospective_feature_columns": ["gdd"],
        },
    }
    cfg.update(over)
    return cfg


def _data(n_h=40, n_snp=30, reps=6, seed=0):
    rng = np.random.default_rng(seed)
    geno = pd.DataFrame(rng.integers(0, 3, (n_h, n_snp)).astype(float),
                        index=[f"h{i}" for i in range(n_h)], columns=[f"s{j}" for j in range(n_snp)])
    geno.iloc[0, 0] = np.nan
    rows = []
    for h in geno.index:
        for r in range(reps):
            rows.append({"hybrid": h, "gdd": rng.normal(), "soil": rng.normal()})
    df = pd.DataFrame(rows)
    df["yield"] = 2 * df["gdd"] + df["hybrid"].map(geno.iloc[:, 1]) + rng.normal(0, 0.1, len(df))
    return df, geno


def test_models_built_with_labels_and_roles():
    df, geno = _data()
    ms, skipped = M.build_models(_cfg(), df, ["gdd", "soil"], geno)
    names = {m.name for m in ms}
    assert {"ridge", "genomic_ridge", "hgb", "hgb_env_only", "hgb_genotype_only",
            "genomic_ridge_env_only", "genomic_ridge_genotype_only"} == names
    assert skipped == []
    by = {m.name: m for m in ms}
    assert by["ridge"].feature_information_label == M.LABEL_RETROSPECTIVE
    assert by["hgb_genotype_only"].feature_information_label == M.LABEL_PRE_PLANTING
    assert by["hgb_genotype_only"].describe()["env_columns"] == []


def test_pre_planting_label_when_no_retrospective_columns():
    df, geno = _data()
    ms, _ = M.build_models(_cfg(), df, ["soil"], geno)
    assert all(m.feature_information_label == M.LABEL_PRE_PLANTING for m in ms)


def test_skip_without_genotype_or_env():
    df, geno = _data()
    ms, skipped = M.build_models(_cfg(), df, ["gdd"], None)
    assert {m.name for m in ms} == {"ridge", "genomic_ridge_env_only", "hgb_env_only"}
    assert {s["model"] for s in skipped} >= {"genomic_ridge", "hgb", "hgb_genotype_only"}
    assert all(s["reason"] and s["status"] == "not evaluated" for s in skipped)
    ms2, sk2 = M.build_models(_cfg(), df, ["nonexistent"], geno)
    assert {m.name for m in ms2} == {"genomic_ridge_genotype_only", "hgb_genotype_only"}
    assert any(s["model"] == "ridge" for s in sk2)


def test_fit_predict_all_models_and_determinism():
    df, geno = _data()
    train = list(df.index[df["hybrid"].isin(geno.index[:30])])
    test = list(df.index[~df["hybrid"].isin(geno.index[:30])])  # new hybrids
    ms, _ = M.build_models(_cfg(), df, ["gdd", "soil"], geno)
    for m in ms:
        p1 = m.fit(df, geno, train).predict(df, geno, test)
        assert p1.shape == (len(test),) and np.isfinite(p1).all()
    h = [m for m in ms if m.name == "hgb"][0]
    ms2, _ = M.build_models(_cfg(), df, ["gdd", "soil"], geno)
    h2 = [m for m in ms2 if m.name == "hgb"][0]
    assert np.allclose(h.fit(df, geno, train).predict(df, geno, test),
                       h2.fit(df, geno, train).predict(df, geno, test))


def test_training_mean_baseline():
    df, geno = _data()
    ms, _ = M.build_models(_cfg(baseline_model="training_mean"), df, ["gdd"], geno)
    base = [m for m in ms if m.role == "baseline"][0]
    idx = list(df.index[:50])
    pred = base.fit(df, geno, idx).predict(df, geno, [0, 1])
    assert np.allclose(pred, df.loc[idx, "yield"].mean())
    assert base.feature_information_label == M.LABEL_PRE_PLANTING
    with pytest.raises(ValueError):
        M.build_models(_cfg(baseline_model="nope"), df, ["gdd"], geno)


def test_genotype_reduction_uses_training_hybrids_only():
    df, geno = _data()
    train = list(df.index[df["hybrid"].isin(geno.index[:20])])
    m = [x for x in M.build_models(_cfg(), df, ["gdd"], geno)[0] if x.name == "hgb_genotype_only"][0]
    m.fit(df, geno, train)
    assert set(m.reducer_.columns_) == set(geno.columns)
    expected = np.nanmean(geno.iloc[:20].to_numpy(), axis=0)
    assert np.allclose(m.reducer_.mean_, np.nan_to_num(expected), atol=1e-5)
    # changing test-hybrid genotypes does not change fitted reducer
    geno2 = geno.copy()
    geno2.iloc[20:] = 1.0
    m2 = [x for x in M.build_models(_cfg(), df, ["gdd"], geno2)[0] if x.name == "hgb_genotype_only"][0]
    m2.fit(df, geno2, train)
    assert np.allclose(m.reducer_.svd_.components_, m2.reducer_.svd_.components_)


def test_genotype_reduction_record():
    rec = M.genotype_reduction_record(_cfg(), n_snps=30, n_train_hybrids=4, split_id="s1")
    assert rec["method"] == "truncated_svd" and rec["n_components_effective"] == 3
    assert rec["recorded_before_test_evaluation"] is True and rec["seed"] == 7


def test_unknown_test_hybrid_counted_not_crash():
    df, geno = _data()
    m = [x for x in M.build_models(_cfg(), df, ["gdd"], geno)[0] if x.name == "hgb"][0]
    m.fit(df, geno, list(df.index[:100]))
    df2 = df.copy()
    df2.loc[df2.index[-1], "hybrid"] = "unknown"
    m.predict(df2, geno, [df2.index[-1]])
    assert m.n_missing_genotype_predict_ == 1
