"""Gap transitions: historical status by number of projected flags (task 19.4; Requirement 27).

Pre-registered plan A1. For each county: historical status (``at_or_below`` or ``above`` the frozen
historical cutoff) and the number of flags f in 0..4 (two climate models by two pathways; a flag is 1 when
the projected distance exceeds the cutoff). Flags are COUNTS, never probabilities.

* ``new`` gap        = status ``at_or_below`` and f >= 1
* ``persistent`` gap = status ``above`` and f >= 1
* Production-weighted share of a cell = sum of county production in the cell / total production of all
  counties. Weights are the full-precision source production (``production_mg``), not the rounded
  ``production_weight_normalized`` export column.

Decision rule (fixed): new gaps carry less than half of the weighted flagged share -> ``mostly persistent``;
more than half -> ``mostly new``; exactly half -> ``split evenly``.

Evidence labels: historical status OBSERVED, flags PROJECTED, combined export PROJECTED.
"""
from __future__ import annotations

from typing import Any, Dict, Mapping

import numpy as np
import pandas as pd

from trialshift.revision.compute_ledger import phase3_param

AT_OR_BELOW = "at_or_below"
ABOVE = "above"
STATUSES = (AT_OR_BELOW, ABOVE)
FLAG_LEVELS = (0, 1, 2, 3, 4)

#: Targets from the verified aggregate_checks.txt (rows are flags 0..4).
EXPECTED_COUNTS = {
    AT_OR_BELOW: [792, 39, 29, 34, 53],
    ABOVE: [4, 7, 9, 5, 25],
}


def _kind(status: str, flags: int) -> str:
    if flags == 0:
        return "no_flag"
    return "new" if status == AT_OR_BELOW else "persistent"


def flag_transitions(county_flags: pd.Series, hist_status: pd.Series, weights: Mapping[str, float] | pd.Series
                     ) -> pd.DataFrame:
    """Return one row per (hist_status, flags) cell: counts and production-weighted share.

    ``county_flags``: integer flag count 0..4 indexed by region_id. ``hist_status``: ``at_or_below`` or
    ``above`` indexed by region_id. ``weights``: full-precision production by region_id. The three inputs
    must cover the same counties and every county needs a finite non-negative weight.
    """
    flags = pd.Series(county_flags)
    status = pd.Series(hist_status)
    w = pd.Series(dict(weights) if isinstance(weights, Mapping) else weights, dtype=float)
    if not (flags.index.equals(status.index) or set(flags.index) == set(status.index)):
        raise ValueError("flags and hist_status cover different counties")
    if set(flags.index) != set(w.index):
        raise ValueError("weights cover different counties than the flags")
    status = status.reindex(flags.index)
    w = w.reindex(flags.index)
    if w.isna().any() or (w < 0).any() or not np.isfinite(w.to_numpy()).all():
        raise ValueError("weights must be finite and non-negative for every county")
    if not set(flags.unique()) <= set(FLAG_LEVELS):
        raise ValueError("flags must be integers 0 to 4")
    if not set(status.unique()) <= set(STATUSES):
        raise ValueError(f"hist_status must be one of {STATUSES}")
    total = float(w.sum())
    if total <= 0:
        raise ValueError("total production is zero")
    rows = []
    for s in STATUSES:
        for f in FLAG_LEVELS:
            m = (status == s) & (flags == f)
            prod = float(w[m].sum())
            rows.append({"hist_status": s, "flags": f, "kind": _kind(s, f), "n_counties": int(m.sum()),
                         "production_mg": prod, "weighted_share": prod / total})
    return pd.DataFrame(rows)


def counts_table(trans: pd.DataFrame) -> pd.DataFrame:
    """The 5-by-2 count table: rows flags 0..4, one column per historical status."""
    t = trans.pivot(index="flags", columns="hist_status", values="n_counties")
    return t[list(STATUSES)].reset_index()


def weighted_table(trans: pd.DataFrame) -> pd.DataFrame:
    t = trans.pivot(index="flags", columns="hist_status", values="weighted_share")
    return t[list(STATUSES)].reset_index()


def aggregate_checks(trans: pd.DataFrame) -> Dict[str, Any]:
    """Compare the table with the verified targets. ``all_ok`` is False on any difference."""
    cnt = counts_table(trans)
    got = {s: [int(x) for x in cnt[s]] for s in STATUSES}
    table_ok = got == EXPECTED_COUNTS
    consistent = trans[trans["flags"] == phase3_param("transitions", "n_flag_columns")].set_index("hist_status")["n_counties"]
    within, outside = int(consistent[AT_OR_BELOW]), int(consistent[ABOVE])
    flagged = int(trans.loc[trans["flags"] >= 1, "n_counties"].sum())
    ok = {"table_5x2": table_ok, "consistent_78": within + outside == phase3_param("transitions", "consistent_total") and (within, outside) == (phase3_param("transitions", "consistent_within_cutoff"), phase3_param("transitions", "consistent_already_outside")),
          "flagged_201": flagged == phase3_param("transitions", "flagged_any")}
    return {"counts": got, "expected_counts": EXPECTED_COUNTS, "flagged_any": flagged,
            "consistent_within_cutoff": within, "consistent_already_outside": outside,
            "checks": ok, "all_ok": all(ok.values())}


def decision(trans: pd.DataFrame) -> Dict[str, Any]:
    """Apply the pre-registered rule on the production-weighted flagged share."""
    fl = trans[trans["flags"] >= 1]
    new = float(fl.loc[fl["kind"] == "new", "weighted_share"].sum())
    per = float(fl.loc[fl["kind"] == "persistent", "weighted_share"].sum())
    flagged = new + per
    new_frac = new / flagged if flagged > 0 else float("nan")
    if not flagged > 0:
        verdict = "no flagged production"
    elif new_frac < 0.5:
        verdict = "mostly persistent"
    elif new_frac > 0.5:
        verdict = "mostly new"
    else:
        verdict = "split evenly"
    return {"new_weighted_share": new, "persistent_weighted_share": per, "flagged_weighted_share": flagged,
            "new_fraction_of_flagged": new_frac, "threshold": 0.5, "verdict": verdict,
            "rule": "new < half of production-weighted flagged share -> mostly persistent; > half -> mostly new"}


def flags_from_projected(projected: pd.DataFrame) -> pd.Series:
    """Flag count per region from ``coverage_projected.csv`` (ensemble_mean rows dropped)."""
    p = projected[projected["model"] != "ensemble_mean"]
    f = p.pivot(index="region_id", columns=["pathway", "model"], values="above_threshold")
    if f.shape[1] != phase3_param("transitions", "n_flag_columns") or not f.isin([0, 1]).all().all():
        raise ValueError("expected four 0/1 flag columns (2 models x 2 pathways)")
    return f.sum(axis=1).astype(int)
