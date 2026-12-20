"""Production weighting and normalization (Req 8.5, 8.6)."""
from __future__ import annotations

import math
from typing import Mapping, NamedTuple, Optional


class WeightingResult(NamedTuple):
    normalized: dict
    unweighted: dict
    excluded: list


def _missing(w) -> bool:
    return w is None or (isinstance(w, float) and math.isnan(w))


def normalize(region_weights: Mapping[str, Optional[float]]) -> WeightingResult:
    """Normalize weights to sum to 1 over regions that have a weight.

    Regions with a missing weight are excluded from the normalized set and
    listed in ``excluded``. ``unweighted`` is the pass-through input mapping
    (all regions, weight-free view: region -> 1.0 is NOT assumed; the original
    values are returned unchanged).
    """
    unweighted = dict(region_weights)
    included = {k: float(v) for k, v in unweighted.items() if not _missing(v)}
    excluded = [k for k, v in unweighted.items() if _missing(v)]
    if any(v < 0 or math.isinf(v) for v in included.values()):
        raise ValueError("Production weights must be finite and non-negative")
    total = sum(included.values())
    if included and total <= 0:
        raise ValueError("Production weights sum to zero; cannot normalize")
    normalized = {k: v / total for k, v in included.items()} if included else {}
    return WeightingResult(normalized, unweighted, excluded)
