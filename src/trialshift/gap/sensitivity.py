"""Sensitivity analysis and uncertainty range for the climate gap (Req 7.2, 8.8, 8.9).

Pure: operates on in-memory covariate tables and weights, performs no I/O.
Each factor (threshold percentile, covariate subset, weighting, climate model
subset, scenario subset, season-window shift) is varied one at a time against
the primary setting and reported as deltas.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd

from trialshift.gap.coverage_distance import nearest_neighbour
from trialshift.gap.threshold import calibrate
from trialshift.gap.weighting import normalize

NOT_ESTIMABLE = "not_estimable"
REGION_COL = "region_id"
ScenarioKey = tuple  # (pathway, climate_model)


@dataclass(frozen=True)
class Outcome:
    """Headline result of one setting."""

    threshold: float
    mean_distance: float  # weighted mean Coverage_Distance over scenarios
    share_underrepresented: float  # weighted share of regions above threshold
    per_scenario_share: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Delta:
    factor: str
    alternative: str
    outcome: Outcome
    delta_mean_distance: float
    delta_share_underrepresented: float


@dataclass(frozen=True)
class SensitivityReport:
    primary: Outcome
    deltas: list
    window_shift_deltas: list
    uncertainty_range: Any  # (min, max) of share_underrepresented, or "not_estimable"

    def to_dict(self) -> dict:
        def d(x: Delta) -> dict:
            return {"factor": x.factor, "alternative": x.alternative,
                    "delta_mean_distance": x.delta_mean_distance,
                    "delta_share_underrepresented": x.delta_share_underrepresented}
        return {"primary": self.primary.__dict__,
                "deltas": [d(x) for x in self.deltas],
                "window_shift_deltas": [d(x) for x in self.window_shift_deltas],
                "uncertainty_range": self.uncertainty_range}


def uncertainty_range(shares_by_scenario: Mapping[Any, float]):
    """(min, max) of the metric across scenarios; "not_estimable" for fewer than 2."""
    vals = [float(v) for v in shares_by_scenario.values()
            if v is not None and not math.isnan(float(v))]
    if len(vals) < 2:
        return NOT_ESTIMABLE
    return (min(vals), max(vals))


def _region_weights(regions: pd.Series, weights: Mapping[str, float] | None) -> np.ndarray:
    """Per-row weights normalized over rows with a weight; zero for excluded regions."""
    n = len(regions)
    if weights is None:
        return np.full(n, 1.0 / n) if n else np.array([])
    norm = normalize(weights).normalized
    w = np.array([norm.get(r, 0.0) for r in regions], dtype=float)
    return w


def _wmean(values: np.ndarray, w: np.ndarray) -> float:
    ok = ~np.isnan(values) & (w > 0)
    if not ok.any() or w[ok].sum() <= 0:
        return float("nan")
    return float(np.sum(values[ok] * w[ok]) / np.sum(w[ok]))


def _outcome(trial: pd.DataFrame, hist: pd.DataFrame, scenarios: Mapping[ScenarioKey, pd.DataFrame],
             covariates: Sequence[str], rule_cfg: Mapping[str, Any], metric_cfg: Any,
             weights: Mapping[str, float] | None) -> Outcome:
    cols = list(covariates)
    thr = calibrate(nearest_neighbour(hist[cols].to_numpy(), trial[cols].to_numpy(), metric_cfg), rule_cfg)
    dists, shares = [], {}
    for key, df in scenarios.items():
        d = nearest_neighbour(df[cols].to_numpy(), trial[cols].to_numpy(), metric_cfg)
        w = _region_weights(df[REGION_COL], weights)
        above = np.where(np.isnan(d), np.nan, (d > thr).astype(float))
        shares[key] = _wmean(above, w)
        dists.append(_wmean(d, w))
    return Outcome(thr, float(np.nanmean(dists)) if dists else float("nan"),
                   float(np.nanmean(list(shares.values()))) if shares else float("nan"), shares)


def _delta(factor: str, alt: str, out: Outcome, prim: Outcome) -> Delta:
    return Delta(factor, alt, out, out.mean_distance - prim.mean_distance,
                 out.share_underrepresented - prim.share_underrepresented)


def _select(scenarios: Mapping[ScenarioKey, pd.DataFrame], *, pathways=None, models=None):
    return {k: v for k, v in scenarios.items()
            if (pathways is None or k[0] in pathways) and (models is None or k[1] in models)}


def run(trial: pd.DataFrame, historical: pd.DataFrame,
        scenarios: Mapping[ScenarioKey, pd.DataFrame], *,
        covariates: Sequence[str], rule_cfg: Mapping[str, Any],
        sensitivity_cfg: Mapping[str, Any], weights: Mapping[str, float] | None = None,
        metric_cfg: Any = None,
        shifted: Mapping[int, Mapping[str, Any]] | None = None) -> SensitivityReport:
    """Vary each factor against the primary setting and report deltas.

    ``trial``/``historical`` are covariate tables; ``scenarios`` maps
    (pathway, model) to a projected covariate table. All target tables need a
    ``region_id`` column. ``shifted`` maps a shift in days (e.g. -14, 14) to
    ``{"trial", "historical", "scenarios"}`` tables already recomputed on the
    shifted season window; missing entries fall back to the unshifted tables.
    """
    if not scenarios:
        raise ValueError("At least one scenario is required")
    primary = _outcome(trial, historical, scenarios, covariates, rule_cfg, metric_cfg, weights)
    deltas: list[Delta] = []

    for q in sensitivity_cfg.get("threshold_percentiles", []):
        out = _outcome(trial, historical, scenarios, covariates,
                       {**rule_cfg, "type": "percentile", "percentile": q}, metric_cfg, weights)
        deltas.append(_delta("threshold_percentile", str(q), out, primary))

    for name, subset in (sensitivity_cfg.get("covariate_subsets") or {}).items():
        out = _outcome(trial, historical, scenarios, list(subset), rule_cfg, metric_cfg, weights)
        deltas.append(_delta("covariate_subset", name, out, primary))

    for mode in sensitivity_cfg.get("weighting", []):
        if mode not in ("weighted", "unweighted"):
            raise ValueError(f"Unknown weighting mode: {mode!r}")
        # The primary is weighted when weights are supplied, else unweighted;
        # only the other mode is a distinct alternative.
        if (mode == "weighted") == (weights is not None):
            continue
        w = weights if mode == "weighted" else None
        out = _outcome(trial, historical, scenarios, covariates, rule_cfg, metric_cfg, w)
        deltas.append(_delta("weighting", mode, out, primary))

    for name, models in (sensitivity_cfg.get("climate_model_subsets") or {}).items():
        sub = _select(scenarios, models=set(models))
        if sub:
            deltas.append(_delta("climate_model_subset", name,
                                 _outcome(trial, historical, sub, covariates, rule_cfg, metric_cfg, weights),
                                 primary))
    for name, paths in (sensitivity_cfg.get("scenario_subsets") or {}).items():
        sub = _select(scenarios, pathways=set(paths))
        if sub:
            deltas.append(_delta("scenario_subset", name,
                                 _outcome(trial, historical, sub, covariates, rule_cfg, metric_cfg, weights),
                                 primary))

    shift_deltas: list[Delta] = []
    for days in sensitivity_cfg.get("window_shift_days", []):
        tabs = (shifted or {}).get(days, {})
        out = _outcome(tabs.get("trial", trial), tabs.get("historical", historical),
                       tabs.get("scenarios", scenarios), covariates, rule_cfg, metric_cfg, weights)
        shift_deltas.append(_delta("season_window_shift", f"{days:+d}d", out, primary))

    return SensitivityReport(primary, deltas, shift_deltas, uncertainty_range(primary.per_scenario_share))
