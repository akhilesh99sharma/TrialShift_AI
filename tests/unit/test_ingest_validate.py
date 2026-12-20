import json

import pandas as pd
import pytest
from hypothesis import given, settings, strategies as st

from trialshift.ingest.validate import (
    AttritionError, JoinValidator, apply_unit_policy, attrition,
    fit_on_training, write_ingestion_report,
)


def _v():
    return JoinValidator.from_config()


def _df():
    return pd.DataFrame({
        "geno": ["a", "b", "c", "a"],
        "env": ["e1", "e1", "e2", "e1"],
        "yield": [1.0, None, 3.0, 4.0],
        "unit": ["Mg/ha"] * 4,
    })


def _run(df, **kw):
    args = dict(crs="EPSG:4326", key_cols=["geno", "env"], required_fields=["geno", "env", "yield"],
                yield_unit_col="unit", genotype_col="geno", genotype_reference={"a", "b", "c"},
                env_col="env", environment_ids={"e1", "e2"})
    args.update(kw)
    return {c.name: c for c in _v().check(df, **args)}


def test_config_values_used():
    v = _v()
    assert v.crs == "EPSG:4326" and v.yield_unit == "Mg/ha" and "bu/ac" in v.conversions


def test_checks_report_counts():
    r = _run(_df())
    assert len(r) == 6
    assert not r["duplicate_keys"].passed and r["duplicate_keys"].affected == 2
    assert not r["missing_values"].passed and r["missing_values"].affected == 1
    assert r["crs"].passed and r["yield_unit"].passed
    assert r["genotype_integrity"].passed and r["environment_record"].passed


def test_failures_and_no_imputation():
    df = _df()
    before = df.copy()
    r = _run(df, crs="EPSG:3857", genotype_reference={"a"}, environment_ids={"e1"})
    assert not r["crs"].passed and r["crs"].affected == 4
    assert r["genotype_integrity"].affected == 2
    assert r["environment_record"].affected == 1
    pd.testing.assert_frame_equal(df, before)


def test_unit_policy_converts_or_excludes():
    df = pd.DataFrame({"yield": [100.0, 5.0, 7.0, 1.0],
                       "unit": ["bu/ac", "Mg/ha", "stone", None]})
    out, dropped = apply_unit_policy(df, "yield", "unit", "Mg/ha", {"bu/ac": 0.0627})
    assert dropped == 2 and len(out) == 2
    assert out["yield"].tolist() == pytest.approx([6.27, 5.0])
    assert set(out["unit"]) == {"Mg/ha"}


def test_attrition_balance_and_error():
    a = attrition("j", 10, 7, {"unit_mismatch": 2, "unmatched": 1})
    assert a.dropped_total == 3 and a.attrition_pct == pytest.approx(30.0)
    with pytest.raises(AttritionError):
        attrition("j", 10, 8, {"x": 1})


@settings(max_examples=100)
@given(st.integers(0, 1000), st.lists(st.integers(0, 50), max_size=5))
def test_attrition_identity_property(extra, drops):
    # Feature: trialshift-ai, Property 20: Join attrition accounting always balances
    n_in = extra + sum(drops)
    a = attrition("j", n_in, extra, {f"r{i}": d for i, d in enumerate(drops)})
    assert a.input_count - a.dropped_total == a.output_count


def test_report_failed_and_passed(tmp_path):
    bad = _run(_df())
    rep, jp, mp = write_ingestion_report(tmp_path, "run-1", list(bad.values()),
                                         [attrition("j", 4, 4, {})], {"yield": 1})
    assert rep.status == "failed" and rep.exit_code() == 1
    d = json.loads(jp.read_text(encoding="utf-8"))
    assert d["run_id"] == "run-1" and d["status"] == "failed"
    assert "run-1" in mp.read_text(encoding="utf-8")

    ok = _run(pd.DataFrame({"geno": ["a"], "env": ["e1"], "yield": [1.0], "unit": ["Mg/ha"]}))
    rep2, _, _ = write_ingestion_report(tmp_path / "o2", "run-2", list(ok.values()))
    assert rep2.status == "passed" and rep2.exit_code() == 0


def test_aborted_report_failed(tmp_path):
    rep, jp, _ = write_ingestion_report(tmp_path, "r3", aborted=True, abort_reason="boom")
    assert rep.status == "failed" and jp.exists()


def test_fit_on_training_only():
    seen = []
    def fit(train):
        seen.append(list(train)); return sum(train) / len(train)
    fitted, outs = fit_on_training(fit, [1, 3], [100], [200], apply=lambda m, x: [v - m for v in x])
    assert seen == [[1, 3]] and fitted == 2 and outs == [[98], [198]]
