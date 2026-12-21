"""Gap transitions (task 19.4): reproduce the verified 5-by-2 table on a constructed county set."""
import pandas as pd
import pytest

from trialshift.gap import transitions as T


def _build(counts):
    flags, status, ids = [], [], []
    n = 0
    for s in T.STATUSES:
        for f, c in enumerate(counts[s]):
            for _ in range(c):
                ids.append(f"{n:05d}")
                flags.append(f)
                status.append(s)
                n += 1
    return pd.Series(flags, index=ids), pd.Series(status, index=ids), pd.Series(1.0 + 0.123456789 * pd.RangeIndex(n), index=ids)


def test_flag_transitions_reproduces_aggregate_checks():
    flags, status, w = _build(T.EXPECTED_COUNTS)
    tr = T.flag_transitions(flags, status, w)
    cnt = T.counts_table(tr)
    assert list(cnt["at_or_below"]) == [792, 39, 29, 34, 53]
    assert list(cnt["above"]) == [4, 7, 9, 5, 25]
    chk = T.aggregate_checks(tr)
    assert chk["consistent_within_cutoff"] + chk["consistent_already_outside"] == 78 == 53 + 25
    assert chk["flagged_any"] == 201
    assert chk["all_ok"]
    assert tr["weighted_share"].sum() == pytest.approx(1.0)
    assert tr["n_counties"].sum() == 997


def test_aggregate_checks_fail_on_any_difference():
    c = {k: list(v) for k, v in T.EXPECTED_COUNTS.items()}
    c["above"][2] += 1
    c["above"][0] -= 1
    flags, status, w = _build(c)
    assert not T.aggregate_checks(T.flag_transitions(flags, status, w))["all_ok"]


def test_decision_rule_and_full_precision_weights():
    flags = pd.Series([1, 2, 0], index=["a", "b", "c"])
    status = pd.Series(["at_or_below", "above", "above"], index=flags.index)
    tr = T.flag_transitions(flags, status, {"a": 1.0, "b": 3.0, "c": 6.0})
    d = T.decision(tr)
    assert d["new_fraction_of_flagged"] == pytest.approx(0.25)
    assert d["verdict"] == "mostly persistent"
    tr = T.flag_transitions(flags, status, {"a": 3.0, "b": 1.0, "c": 6.0})
    assert T.decision(tr)["verdict"] == "mostly new"


def test_rejects_missing_weight_and_bad_flags():
    flags = pd.Series([1, 5], index=["a", "b"])
    status = pd.Series(["above", "above"], index=flags.index)
    with pytest.raises(ValueError):
        T.flag_transitions(flags, status, {"a": 1.0, "b": 1.0})
    with pytest.raises(ValueError):
        T.flag_transitions(pd.Series([1, 2], index=["a", "b"]), status, {"a": 1.0, "b": float("nan")})
