"""Coverage threshold calibration from historical distances only (Req 8.4).

The signature deliberately has no parameter for projected data.
"""
from __future__ import annotations

from typing import Any, Mapping

import numpy as np


def calibrate(historical_distances, rule_cfg: Mapping[str, Any]) -> float:
    """Apply the configured rule (currently ``percentile``) to historical distances."""
    d = np.asarray(historical_distances, dtype=float).ravel()
    d = d[~np.isnan(d)]
    if d.size == 0:
        raise ValueError("No historical distances available for threshold calibration")
    rule_type = rule_cfg.get("type")
    if rule_type == "percentile":
        if "percentile" not in rule_cfg:
            raise ValueError("threshold_rule.percentile is required")
        q = float(rule_cfg["percentile"])
        if not 0.0 <= q <= 100.0:
            raise ValueError("threshold_rule.percentile must be within [0, 100]")
        return float(np.percentile(d, q))
    raise ValueError(f"Unsupported threshold rule type: {rule_type!r}")
