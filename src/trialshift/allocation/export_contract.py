"""Export contract for result tables (design C10, Requirements 7.2 and 7.4).

Rejects a table whose rows cannot be looked up safely by key. Collects every
violation and raises once, so a maintainer sees all problems together.
"""
from __future__ import annotations

from typing import Literal, Mapping, Sequence

import pandas as pd

PATHWAY_COL = "pathway"
COST_COL = "cost_assumption"
RUN_COL = "run_id"
MODE_COL = "mode"
_MAX_LISTED = 10


class ExportContractError(ValueError):
    """A result table breaks the export contract. The message lists every violation."""

    def __init__(self, violations: Sequence[str]):
        self.violations = list(violations)
        super().__init__(
            "export contract violated: " + "; ".join(self.violations)
        )


def _scenario_pathways(manifest: Mapping) -> set[str]:
    raw = manifest.get("scenario")
    if not raw:
        return set()
    return {p.strip() for p in str(raw).split(",") if p.strip()}


def validate_result_table(
    df: pd.DataFrame,
    manifest: Mapping,
    *,
    mode: Literal["budget", "count"],
    key_cols: Sequence[str],
    declared_pathways: set[str],
    declared_costs: set[str],
) -> None:
    """Raise ExportContractError listing every violation; return None when clean.

    The run_id and mode checks apply when the table carries those columns.
    """
    violations: list[str] = []
    required = list(dict.fromkeys([*key_cols, PATHWAY_COL, COST_COL]))
    missing = [c for c in required if c not in df.columns]
    if missing:
        violations.append(f"missing columns: {missing}")

    present_keys = [c for c in key_cols if c in df.columns]
    if present_keys and not missing:
        dup = df[df.duplicated(subset=present_keys, keep=False)]
        keys = dup[present_keys].drop_duplicates()
        for row in list(keys.itertuples(index=False, name=None))[:_MAX_LISTED]:
            named = ", ".join(f"{c}={v!r}" for c, v in zip(present_keys, row))
            violations.append(f"duplicate key ({named})")
        if len(keys) > _MAX_LISTED:
            violations.append(f"{len(keys) - _MAX_LISTED} more duplicate keys")

    if RUN_COL in df.columns:
        expected = manifest.get("run_id")
        bad = sorted({str(v) for v in df[RUN_COL].unique() if str(v) != str(expected)})
        if bad:
            violations.append(f"run_id differs from manifest run_id {expected!r}: {bad}")

    if PATHWAY_COL in df.columns:
        scenario = _scenario_pathways(manifest)
        seen = {str(v) for v in df[PATHWAY_COL].unique()}
        bad = sorted(seen - scenario)
        if bad:
            violations.append(
                f"pathway not in manifest scenario {sorted(scenario)}: {bad}"
            )
        bad = sorted((seen & scenario) - set(declared_pathways))
        if bad:
            violations.append(
                f"pathway not in declared pathways {sorted(declared_pathways)}: {bad}"
            )

    if COST_COL in df.columns:
        bad = sorted({str(v) for v in df[COST_COL].unique()} - set(declared_costs))
        if bad:
            violations.append(
                f"cost assumption not in declared costs {sorted(declared_costs)}: {bad}"
            )

    if MODE_COL in df.columns:
        bad = sorted({str(v) for v in df[MODE_COL].unique() if str(v) != mode})
        if bad:
            violations.append(f"mode differs from {mode!r}: {bad}")

    if violations:
        raise ExportContractError(violations)
