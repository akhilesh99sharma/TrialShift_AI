"""Baseline alignment between historical (Daymet) and projected (LOCA2) groups.

Approved 2026-11-30: a 1995-2014 overlap baseline (20 years). The minimum length and the
treatment are read from ``configs/climate_gap.yaml`` (``baseline.method``,
``baseline.period_start_year``, ``baseline.period_end_year``, ``baseline.min_years``).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

import pandas as pd

OVERLAP = "baseline_period_overlap"
DELTA = "delta_correction"
BIAS = "bias_correction"
DEFAULT_MIN_YEARS = 20  # Requirement 7.x minimum; overridable via baseline.min_years


class BaselineError(ValueError):
    """Raised when the baseline settings do not satisfy the requirement."""


@dataclass(frozen=True)
class BaselineSpec:
    method: str
    start_year: int | None
    end_year: int | None
    justification: str

    @property
    def years(self) -> list[int]:
        if self.start_year is None or self.end_year is None:
            return []
        return list(range(self.start_year, self.end_year + 1))


def baseline_spec(cfg: Mapping[str, Any]) -> BaselineSpec:
    """Validate and return the baseline settings.

    A period-overlap baseline must span at least ``min_years`` years. Delta or bias
    treatments are accepted with a recorded justification.
    """
    b = cfg["baseline"]
    method = b["method"]
    spec = BaselineSpec(method, b.get("period_start_year"), b.get("period_end_year"),
                        b.get("justification", ""))
    if not spec.justification.strip():
        raise BaselineError("baseline.justification must be recorded in the config")
    if method == OVERLAP:
        if spec.start_year is None or spec.end_year is None:
            raise BaselineError("baseline period years are required for baseline_period_overlap")
        n = spec.end_year - spec.start_year + 1
        min_years = int(b.get("min_years", DEFAULT_MIN_YEARS))
        if n < min_years:
            raise BaselineError(f"baseline period has {n} years; at least {min_years} required "
                                "or use delta_correction / bias_correction")
    elif method not in (DELTA, BIAS):
        raise BaselineError(f"unknown baseline method {method!r}")
    return spec


def restrict_to_baseline(df: pd.DataFrame, spec: BaselineSpec, *, year_col: str = "season_year"
                         ) -> pd.DataFrame:
    """Rows whose year lies in the baseline period."""
    if not spec.years:
        return df.copy()
    return df[df[year_col].between(spec.start_year, spec.end_year)].copy()


def missing_baseline_years(df: pd.DataFrame, spec: BaselineSpec, *, entity_cols: Iterable[str],
                           year_col: str = "season_year") -> pd.DataFrame:
    """Entity-year pairs of the baseline period absent from ``df`` (full alignment check)."""
    cols = list(entity_cols)
    if not spec.years:
        return pd.DataFrame(columns=[*cols, year_col])
    have = set(map(tuple, df[[*cols, year_col]].itertuples(index=False, name=None)))
    entities = df[cols].drop_duplicates().itertuples(index=False, name=None)
    miss = [(*e, y) for e in entities for y in spec.years if (*e, y) not in have]
    return pd.DataFrame(miss, columns=[*cols, year_col])


def baseline_means(df: pd.DataFrame, spec: BaselineSpec, *, entity_cols: Iterable[str],
                   value_cols: Iterable[str], year_col: str = "season_year") -> pd.DataFrame:
    """Per-entity mean over the baseline period (used for delta treatment)."""
    sub = restrict_to_baseline(df, spec, year_col=year_col)
    return sub.groupby(list(entity_cols), as_index=False)[list(value_cols)].mean()
