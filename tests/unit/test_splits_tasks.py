"""Unit tests for prediction.splits and prediction.tasks (Req 9.1-9.8, 10.1, 10.2, 11.10)."""

import json

import numpy as np
import pandas as pd
import pytest

from trialshift.config import load_config
from trialshift.prediction.splits import (
    DEFAULT_COLUMNS,
    MissingSplitDefinitionError,
    assign_partitions,
    duplicate_aggregate_violations,
    load_split_definition,
    make_grouped_split,
    require_definitions,
)
from trialshift.prediction.tasks import build_tasks, new_hybrid_task, observed_hybrid_task


def make_frame(years=(2020, 2021, 2022, 2023), locs=5, hybrids=30, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    rid = 0
    for y in years:
        for l in range(locs):
            for h in rng.choice(hybrids, size=12, replace=False):
                rows.append({"record_id": f"r{rid}", "hybrid": f"H{h}", "location": f"L{l}", "year": y,
                             "plot": f"p{rid}", "yield": float(rng.normal(10, 1))})
                rid += 1
    return pd.DataFrame(rows)


@pytest.fixture
def cfg():
    c = load_config("prediction")
    # configs/prediction.yaml maps the real G2F names; these synthetic frames use the defaults.
    c["split"]["columns"] = dict(DEFAULT_COLUMNS)
    return c


def test_zero_shared_groups_and_exhaustive(cfg, tmp_path):
    df = make_frame()
    sd = make_grouped_split(df, "location_year", cfg, tmp_path)
    sets = [set(sd.primary.groups(p)) for p in ("train", "tune", "test")]
    assert not (sets[0] & sets[1]) and not (sets[0] & sets[2]) and not (sets[1] & sets[2])
    assert set().union(*sets) == {f"L{l}_{y}" for l in range(5) for y in (2020, 2021, 2022, 2023)}
    part = assign_partitions(df, sd)
    assert part.notna().all()
    assert sd.n_train + sd.n_tune + sd.n_test == len(df)
    assert (part == "test").sum() == sd.n_test


def test_deterministic_given_seed(cfg):
    df = make_frame()
    a = make_grouped_split(df, "location_year", cfg)
    b = make_grouped_split(df, "location_year", cfg)
    assert a.primary == b.primary


def test_writes_timestamped_definition_and_echo(cfg, tmp_path):
    sd = make_grouped_split(make_frame(), "location_year", cfg, tmp_path)
    data = json.loads((tmp_path / "split_definition.json").read_text(encoding="utf-8"))
    assert data["created_at"] and data["seed"] == cfg["seeds"]["split"] and data["group_key_type"] == "location_year"
    assert (tmp_path / "split_config_echo.json").is_file()
    assert load_split_definition(tmp_path) == sd


def test_future_like_holds_out_latest_year(cfg):
    sd = make_grouped_split(make_frame(), "location_year", cfg)
    fl = sd.future_like
    assert fl is not None and fl.holdout_years == [2023]
    assert all(g.endswith("_2023") for g in fl.test_groups) and len(fl.test_groups) == 5
    assert not any(g.endswith("_2023") for g in fl.train_groups + fl.tune_groups)


def test_future_like_skipped_below_three_years(cfg):
    sd = make_grouped_split(make_frame(years=(2021, 2022)), "location_year", cfg)
    assert sd.future_like is None and "at least 3" in sd.future_like_skipped_reason


def test_year_group_key(cfg):
    sd = make_grouped_split(make_frame(years=tuple(range(2014, 2024))), "year", cfg)
    assert set(sd.primary.train_groups).isdisjoint(sd.primary.test_groups)


def test_too_few_groups_raises(cfg):
    with pytest.raises(ValueError):
        make_grouped_split(make_frame(years=(2020,), locs=2), "location_year", cfg)


def test_missing_definition_error(tmp_path):
    with pytest.raises(MissingSplitDefinitionError) as e:
        require_definitions(tmp_path)
    assert e.value.missing == ["split_definition", "task_definitions"]
    assert list(tmp_path.iterdir()) == []  # no metrics or files written


def test_missing_task_definition_named(cfg, tmp_path):
    make_grouped_split(make_frame(), "location_year", cfg, tmp_path)
    with pytest.raises(MissingSplitDefinitionError) as e:
        require_definitions(tmp_path)
    assert e.value.missing == ["task_definitions"]


def test_duplicates_and_aggregates_share_partition(cfg):
    df = make_frame()
    # duplicate plot recorded under an inconsistent location_year label
    dup = df.iloc[[0]].copy()
    dup["record_id"] = "dup0"
    dup["location_year"] = "Lx_1999"
    df["location_year"] = df["location"] + "_" + df["year"].astype(str)
    dup["location_year"] = "L4_2023" if df.iloc[0]["location_year"] != "L4_2023" else "L3_2023"
    # aggregate in another group derived from a source record
    agg = df.iloc[[40]].copy()
    agg["record_id"] = "agg0"
    agg["plot"] = "agg"
    agg["location_year"] = "L0_2020" if df.iloc[40]["location_year"] != "L0_2020" else "L1_2020"
    agg["source_record_id"] = df.iloc[40]["record_id"]
    full = pd.concat([df, dup, agg], ignore_index=True)
    sd = make_grouped_split(full, "location_year", cfg)
    part = assign_partitions(full, sd)
    assert part.iloc[-2] == part.iloc[0]
    assert part.iloc[-1] == part.iloc[40]
    assert duplicate_aggregate_violations(full, sd) == 0
    # sets remain disjoint after merging
    assert not set(sd.primary.test_groups) & set(sd.primary.train_groups)


def test_violation_detected_when_forced_apart(cfg):
    df = make_frame()
    df["location_year"] = df["location"] + "_" + df["year"].astype(str)
    sd = make_grouped_split(df, "location_year", cfg)
    # tamper: duplicate of a train record that sits in a test group
    tr = df[assign_partitions(df, sd) == "train"].iloc[0]
    te_group = sd.primary.test_groups[0]
    dup = tr.copy()
    dup["location_year"] = te_group
    bad = pd.concat([df, dup.to_frame().T], ignore_index=True)
    assert duplicate_aggregate_violations(bad, sd) >= 1


def test_tasks_observed_and_new_hybrid(cfg, tmp_path):
    df = make_frame()
    sd = make_grouped_split(df, "location_year", cfg, tmp_path)
    obs = observed_hybrid_task(df, sd)
    train_h = set(df.loc[obs.train_index, "hybrid"])
    assert set(df.loc[obs.test_index, "hybrid"]) <= train_h
    assert set(df.loc[obs.test_index, "location"] + df.loc[obs.test_index, "year"].astype(str)).isdisjoint(
        set(df.loc[obs.train_index, "location"] + df.loc[obs.train_index, "year"].astype(str)))
    reasons: list[str] = []
    assert new_hybrid_task(df, sd, 20, 200, skip_log=reasons) is None
    assert "below configured minimum" in reasons[0]


def test_new_hybrid_task_built_when_supported(cfg):
    df = make_frame()
    sd = make_grouped_split(df, "location_year", cfg)
    # make test-only hybrids
    test_mask = assign_partitions(df, sd) == "test"
    df.loc[test_mask, "hybrid"] = "T" + df.loc[test_mask, "record_id"]
    t = new_hybrid_task(df, sd, 5, 10)
    assert t is not None and t.n_test == int(test_mask.sum())
    assert not set(df.loc[t.test_index, "hybrid"]) & set(df.loc[t.train_index, "hybrid"])


def test_build_tasks_writes_definitions_and_logs_skip(cfg, tmp_path):
    df = make_frame()
    sd = make_grouped_split(df, "location_year", cfg, tmp_path)
    tasks, doc = build_tasks(df, sd, cfg, tmp_path)
    assert {t.partition for t in tasks} == {"primary", "future_like"}
    assert any(s["task"] == "new_hybrid" and s["status"] == "not evaluated" for s in doc["skipped"])
    assert doc["created_at"]
    assert require_definitions(tmp_path).split_id == sd.split_id


def test_prediction_config_still_loads():
    c = load_config("prediction")
    assert c["split"]["future_like_holdout"]["min_years"] == 3
