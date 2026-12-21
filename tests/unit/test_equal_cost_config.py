"""Unit tests for validate_equal_cost_config (task 4.1, Req 6.2, 6.4)."""
from __future__ import annotations

import pytest
import yaml

from trialshift.allocation.forward import validate_equal_cost_config
from trialshift.config import CONFIG_DIR, load_config

POOL = 997


def _cfg(k_values):
    return {"equal_cost": {"k_values": k_values}}


def test_shipped_config_block_validates():
    cfg = yaml.safe_load((CONFIG_DIR / "allocation.yaml").read_text())
    block = cfg["equal_cost"]
    assert validate_equal_cost_config(cfg, POOL) == tuple(sorted(block["k_values"]))
    assert set(block["overlap_k_values"]) <= set(block["k_values"])
    assert block["beneficiaries_top_n"] >= 1


def test_shipped_config_still_loads():
    assert "equal_cost" in load_config("allocation")


def test_sorted_unique():
    assert validate_equal_cost_config(_cfg([20, 5, 5, 1, 20]), POOL) == (1, 5, 20)


def test_returns_tuple_of_ints():
    out = validate_equal_cost_config(_cfg([3, 2]), POOL)
    assert isinstance(out, tuple) and all(type(v) is int for v in out)


def test_k_equal_to_pool_size_allowed():
    assert validate_equal_cost_config(_cfg([POOL]), POOL) == (POOL,)


@pytest.mark.parametrize("bad", [[0], [-1, 5], [1.5], [True], ["5"], [None], [], "5", 5])
def test_invalid_k_values_raise(bad):
    with pytest.raises(ValueError):
        validate_equal_cost_config(_cfg(bad), POOL)


def test_k_above_pool_raises():
    with pytest.raises(ValueError, match="exceeds"):
        validate_equal_cost_config(_cfg([5, POOL + 1]), POOL)


@pytest.mark.parametrize("cfg", [{}, {"equal_cost": {}}, {"equal_cost": None}, None])
def test_missing_block_raises(cfg):
    with pytest.raises(ValueError):
        validate_equal_cost_config(cfg, POOL)
