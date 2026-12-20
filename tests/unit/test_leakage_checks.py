"""Unit tests for prediction.leakage_checks (Req 9.5, 10.3, 10.4, 10.6-10.8)."""

import dataclasses

import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from trialshift.config import load_config
from trialshift.prediction.leakage_checks import (
    LeakageCheckFailed,
    TestPartitionAccessError,
    TestPartitionGuard,
    check_duplicate_aggregate,
    check_fitted_parameter_invariance,
    check_no_test_derived_in_train,
    check_zero_shared_groups,
    run_all,
)
from trialshift.prediction.splits import DEFAULT_COLUMNS, assign_partitions, make_grouped_split
from trialshift.run_record import RunRecord


def make_frame(seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    rid = 0
    for y in (2020, 2021, 2022, 2023):
        for l in range(5):
            for h in range(8):
                rows.append({"record_id": f"r{rid}", "hybrid": f"H{h}", "location": f"L{l}", "year": y,
                             "plot": f"p{rid}", "x1": float(rng.normal()), "x2": float(rng.normal()),
                             "yield": float(rng.normal(10, 1))})
                rid += 1
    return pd.DataFrame(rows)


@pytest.fixture
def setup(tmp_path):
    cfg = load_config("prediction")
    cfg["split"]["columns"] = dict(DEFAULT_COLUMNS)  # synthetic frame uses the default names
    df = make_frame()
    sd = make_grouped_split(df, "location_year", cfg)
    part = assign_partitions(df, sd)
    tr, te = df[part == "train"], df[part == "test"]
    feats = ["x1", "x2"]
    return dict(df=df, sd=sd, Xtr=tr[feats], ytr=tr["yield"], Xte=te[feats], yte=te["yield"], tmp=tmp_path)


def pipe():
    return make_pipeline(StandardScaler(), Ridge(alpha=1.0))


def test_clean_run_passes_and_records(setup):
    rec = RunRecord(output_dir=str(setup["tmp"]))
    res = run_all(rec, setup["sd"], setup["df"], setup["Xtr"], setup["ytr"], setup["Xte"], setup["yte"],
                  pipeline_factory=pipe, model_id="ridge")
    assert all(r.passed for r in res)
    note = rec.notes["leakage_checks"]["ridge"]
    assert note["passed"] and note["failed"] == []
    assert len(note["results"]) == 4


def test_shared_groups_detected(setup):
    sd = setup["sd"]
    bad_primary = dataclasses.replace(sd.primary, test_groups=sd.primary.test_groups + sd.primary.train_groups[:1])
    bad = dataclasses.replace(sd, primary=bad_primary)
    assert not check_zero_shared_groups(bad).passed


def test_test_rows_in_train_detected(setup):
    Xtr = pd.concat([setup["Xtr"], setup["Xte"].iloc[:2]])
    r = check_no_test_derived_in_train(Xtr, setup["Xte"])
    assert not r.passed and r.counts["shared_ids"] == 2


def test_leaky_scaler_fails_invariance(setup):
    def leaky_fit(Xtr, ytr, Xte, yte):
        scaler = StandardScaler().fit(pd.concat([Xtr, Xte]))  # fitted on train + test
        model = Ridge().fit(scaler.transform(Xtr), ytr)
        return make_pipeline(scaler, model)

    r = check_fitted_parameter_invariance(leaky_fit, setup["Xtr"], setup["ytr"], setup["Xte"], setup["yte"])
    assert not r.passed


def test_duplicate_crossing_partitions_detected(setup):
    df, sd = setup["df"].copy(), setup["sd"]
    part = assign_partitions(df, sd)
    tr_idx = df.index[part == "train"][0]
    te_idx = df.index[part == "test"][0]
    df["source_record_id"] = None
    df.loc[te_idx, "source_record_id"] = df.loc[tr_idx, "record_id"]  # aggregate derived from a train record
    assert not check_duplicate_aggregate(df, sd).passed


def test_run_all_raises_with_names_and_records(setup):
    rec = RunRecord(output_dir=str(setup["tmp"]))
    Xtr = pd.concat([setup["Xtr"], setup["Xte"].iloc[:1]])
    ytr = pd.concat([setup["ytr"], setup["yte"].iloc[:1]])
    with pytest.raises(LeakageCheckFailed) as ei:
        run_all(rec, setup["sd"], setup["df"], Xtr, ytr, setup["Xte"], setup["yte"], pipeline_factory=pipe)
    assert "no_test_derived_in_train" in ei.value.failed
    assert rec.notes["leakage_checks"]["default"]["passed"] is False


def test_test_partition_guard():
    g = TestPartitionGuard("m")
    with pytest.raises(TestPartitionAccessError):
        g.read_test(lambda: 1)
    g.freeze_tuning()
    assert g.read_test(lambda: 42) == 42
    with pytest.raises(TestPartitionAccessError):
        g.read_test(lambda: 42)
