"""Tests for hybrid-level ranking (tasks 19.24, 19.25). Real-data tests skip if the restricted files are absent."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from trialshift.prediction import hybrid_ranking as H

ROOT = Path(__file__).resolve().parents[2]
PRED = ROOT / "outputs" / "prediction"
TRAIT = ROOT / "data" / "processed" / "g2f_trait_train.parquet"
needs_data = pytest.mark.skipif(
    not (TRAIT.is_file() and (PRED / "restricted" / "held_out_predictions_primary_record_level.csv").is_file()),
    reason="restricted prediction files not present")


@pytest.fixture(scope="module")
def stored():
    trait = pd.read_parquet(TRAIT, columns=["Env", "Year", "Field_Location", "Hybrid", "Yield_Mg_ha"])
    trait = trait[trait["Yield_Mg_ha"].notna()]
    sd = json.loads((PRED / "split_definition.json").read_text(encoding="utf-8"))
    out = {}
    for part in ("primary", "future_like"):
        pred = pd.read_csv(PRED / "restricted" / f"held_out_predictions_{part}_record_level.csv")
        per_h, grand = H.train_hybrid_means(trait[trait["Env"].isin(set(sd[part]["train_groups"]))])
        plots = H.seen_filter(pred, per_h.index)
        out[part] = (plots, H.hybrid_env_means(plots, list(H.PRIMARY_MODELS)))
    return out


def _mean_rho(means, col):
    return float(np.nanmean([H.rank_env(g, col)["rho"] for _, g in means.groupby("Env") if len(g) >= 10]))


@needs_data
def test_hybrid_pairs_24042_11538(stored):
    assert len(stored["primary"][0]) == 35808 and len(stored["future_like"][0]) == 18164
    assert len(stored["primary"][1]) == 24042
    assert len(stored["future_like"][1]) == 11538


@needs_data
def test_hybrid_rho_2023(stored):
    m = stored["future_like"][1]
    assert _mean_rho(m, "pred_hgb_genotype_only") == pytest.approx(0.3982, abs=0.0005)
    assert _mean_rho(m, "pred_hgb") == pytest.approx(0.3333, abs=0.0005)


@needs_data
def test_env_wins_30_27_16():
    e = pd.read_csv(PRED / "env_level_predictions.csv")
    q = e[e.partition == "primary"].pivot(index="environment", columns="model", values="mae")
    assert int(((q["genomic_ridge"] - q["ridge"]) < 0).sum()) == 30
    assert int(((q["hgb"] - q["ridge"]) < 0).sum()) == 27
    f = e[e.partition == "future_like"].pivot(index="environment", columns="model", values="mae")
    assert len(q) == 54 and len(f) == 27
    assert int(((f["hgb"] - f["ridge"]) < 0).sum()) == 16


def test_rules_ties_topk_eligibility():
    assert H.top_k_size(25) == 3 and H.top_k_size(5) == 1 and H.top_k_size(20) == 2
    y = np.arange(10, 0, -1, dtype=float)
    ids = np.array([f"h{i}" for i in range(10)])
    r = H.top_k_precision(y, np.ones(10), ids)  # all tied: ID ascending picks h0
    assert r["k"] == 1 and r["precision"] == 1.0 and r["ties_at_cut"] == 10
    means = pd.DataFrame({"Env": ["E1"] * 19, "Hybrid": [f"h{i}" for i in range(19)],
                          "y_true": np.arange(19.0), "pred_a": np.arange(19.0), "train_hybrid_mean": np.arange(19.0)})
    t = H.rank_table(means, ["pred_a"], partition="p", env_year={"E1": 2020}, env_site={"E1": "S"})
    assert not t["eligible"].any() and t["rho"].isna().all()


def test_baseline_unseen_gets_grand_mean():
    m = pd.DataFrame({"Env": ["E"] * 2, "Hybrid": ["a", "z"], "y_true": [1.0, 2.0]})
    out = H.add_baseline(m, pd.Series({"a": 5.0}), 3.0)
    assert out[H.BASELINE].tolist() == [5.0, 3.0]


def test_design_check_incomplete_and_complete():
    t = pd.DataFrame({"Env": ["E"] * 3, "Block": [1, 1, 1], "Replicate": [1, 1, 1], "Range": [1, np.nan, 1], "Pass": [1, 1, 1]})
    assert H.design_check(t, ["E"])["means_used"] == "unadjusted"
    assert H.design_check(t.fillna(1), ["E"])["means_used"] == "design_adjusted"


def test_cluster_interval_and_exports_have_no_record_columns():
    v = np.array([0.1, 0.2, 0.15, 0.3, 0.25, 0.2])
    c = np.array(["a", "a", "b", "b", "c", "c"])
    ci = H.cluster_bootstrap_mean(v, c, n_boot=500)
    assert ci["lo"] > 0 and ci["n_clusters"] == 3
    from trialshift.revision.phase3_common import reject_record_level
    means = pd.DataFrame({"Env": ["E"] * 20, "Hybrid": [f"h{i}" for i in range(20)], "y_true": np.arange(20.0),
                          "pred_a": np.arange(20.0)[::-1], H.BASELINE: np.arange(20.0)})
    t = H.rank_table(means, ["pred_a"], partition="p", env_year={"E": 2020}, env_site={"E": "S"})
    reject_record_level(t, "by_env")
    reject_record_level(H.rules_json(H.design_check(pd.DataFrame({"Env": ["E"], "Block": [1], "Replicate": [1], "Range": [np.nan], "Pass": [1]}), ["E"])), "rules")