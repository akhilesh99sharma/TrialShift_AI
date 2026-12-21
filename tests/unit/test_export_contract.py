"""Unit tests for the export contract (task 3.4)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from trialshift.allocation.export_contract import ExportContractError, validate_result_table

ROOT = Path(__file__).resolve().parents[2]
KEYS = ["pathway", "cost_assumption", "budget", "strategy"]
MANIFEST = {"run_id": "r1", "scenario": "ssp245,ssp585"}


def _df():
    return pd.DataFrame(
        {
            "run_id": ["r1", "r1"],
            "mode": ["budget", "budget"],
            "pathway": ["ssp245", "ssp585"],
            "cost_assumption": ["low", "high"],
            "budget": [5.0, 5.0],
            "strategy": ["greedy", "greedy"],
        }
    )


def _check(df, mode="budget"):
    validate_result_table(
        df, MANIFEST, mode=mode, key_cols=KEYS,
        declared_pathways={"ssp245", "ssp585"}, declared_costs={"low", "medium", "high"},
    )


def test_clean_table_passes():
    _check(_df())


def test_every_violation_is_listed():
    df = _df()
    df.loc[1, ["run_id", "pathway", "cost_assumption", "mode"]] = ["other", "ssp126", "huge", "count"]
    with pytest.raises(ExportContractError) as e:
        _check(df)
    msg = str(e.value)
    for part in ("run_id differs", "ssp126", "huge", "mode differs"):
        assert part in msg


def test_duplicate_key_is_named():
    df = pd.concat([_df(), _df().iloc[[0]]], ignore_index=True)
    with pytest.raises(ExportContractError, match=r"duplicate key \(pathway='ssp245'"):
        _check(df)


def test_missing_columns_listed():
    with pytest.raises(ExportContractError, match="missing columns.*strategy"):
        _check(_df().drop(columns=["strategy"]))


def test_mode_mismatch_against_argument():
    with pytest.raises(ExportContractError, match="mode differs"):
        _check(_df(), mode="count")


def test_real_matched_budget_comparison_passes():
    d = ROOT / "outputs" / "allocation"
    csv = d / "matched_budget_comparison.csv"
    if not csv.exists():
        pytest.skip("real allocation export not present")
    manifest = json.loads((d / "matched_budget_comparison.manifest.json").read_text(encoding="utf-8"))
    assumptions = json.loads((d / "assumptions.json").read_text(encoding="utf-8"))
    df = pd.read_csv(csv)
    validate_result_table(
        df, manifest, mode="budget", key_cols=KEYS,
        declared_pathways=set(manifest["scenario"].split(",")),
        declared_costs=set(assumptions["cost_assumptions"]),
    )
