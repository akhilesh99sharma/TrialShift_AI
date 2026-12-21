"""Golden fixture and Property 2 for the export contract (task 3.5, Requirement 7.2).

The static files in tests/fixtures/export_contract/ are read by this test and by
web/unit/goldenContract.unit.ts, so both sides accept and reject the same cases.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest
from hypothesis import given, settings, strategies as st

from trialshift.allocation.export_contract import ExportContractError, validate_result_table

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "export_contract"
SPEC = json.loads((FIX / "cases.json").read_text(encoding="utf-8"))
MANIFEST = json.loads((FIX / "golden.manifest.json").read_text(encoding="utf-8"))


def _validate(df: pd.DataFrame) -> None:
    validate_result_table(
        df,
        MANIFEST,
        mode=SPEC["mode"],
        key_cols=SPEC["key_cols"],
        declared_pathways=set(SPEC["declared_pathways"]),
        declared_costs=set(SPEC["declared_costs"]),
    )


def _read(name: str) -> pd.DataFrame:
    return pd.read_csv(FIX / name, dtype={"run_id": str})


@pytest.mark.parametrize("case", SPEC["cases"], ids=lambda c: c["file"])
def test_fixture_case(case):
    df = _read(case["file"])
    if case["accept"]:
        _validate(df)
        return
    with pytest.raises(ExportContractError) as exc:
        _validate(df)
    for token in case["mentions"]:
        assert token in str(exc.value)


_ident = st.text(alphabet="abcdefgh", min_size=1, max_size=6)


@settings(max_examples=60, deadline=None)
@given(
    pathway=st.sampled_from(["ssp245", "ssp585"]),
    strategy=_ident,
    budget=st.integers(min_value=1, max_value=50),
    extra=st.integers(min_value=0, max_value=3),
)
def test_property_2_duplicate_keys_rejected_and_named(pathway, strategy, budget, extra):
    """Feature trialshift-revision, Property 2: Duplicate keys are rejected."""
    base = _read("golden.csv")
    row = {
        "run_id": MANIFEST["run_id"], "mode": "count", "pathway": pathway,
        "cost_assumption": "unit", "budget": float(budget + 1000),
        "strategy": strategy, "coverage": 0.1,
    }
    clean = pd.concat([base, pd.DataFrame([row])], ignore_index=True)
    _validate(clean)
    dup = pd.concat([clean] + [pd.DataFrame([row])] * (extra + 1), ignore_index=True)
    with pytest.raises(ExportContractError) as exc:
        _validate(dup)
    msg = str(exc.value)
    assert "duplicate key" in msg
    assert repr(pathway) in msg and repr(strategy) in msg
