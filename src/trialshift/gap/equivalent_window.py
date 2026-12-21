"""Equivalent-window sensitivity of the climate gap (tasks 19.13 and 19.14; Requirements 30, 34).

A trial location-year is one season and a county is a 20-year mean, and a trial that starts on its
planting date has a different length from a May to September county window. This module scores
four alternatives side by side and leaves the original pipeline untouched (it only calls
``build_tables``, ``delta_adjust``, ``cov.compute`` and the sensitivity helpers):

* ``original_reference``: trial seasons on their own windows against county climatologies (the
  stored run).
* ``shared_calendar``: every trial season on the fixed calendar window, county climatologies as
  in the original.
* ``county_year_historical``: shared-calendar trial seasons against individual historical
  county-year seasons (Daymet, one row per county and baseline year). The future side is the
  original delta-adjusted county climatology, so this alternative differs from the next only in
  how the future seasons are averaged.
* ``county_year_delta_adjusted``: shared-calendar trial seasons against individual historical
  county-year seasons and individual delta-adjusted county-year seasons (the delta applied to
  every baseline year, covariates per year, no averaging before scoring).

Each alternative derives its own scaling (trial mean and standard deviation, from
``nearest_neighbour``) and its own cutoff (``calibrate`` on its own historical distances) and
freezes both in a ``FrozenReference`` before any projection is scored. County-year indicators are
averaged with explicit weights: county weight (normalized production, or equal when none) times a
year weight that defaults to equal weight per year within a county. Counties without a weight are
dropped, as in the original.

Output rows pair the historical and future share above the cutoff and the weighted mean distance,
and give their difference (shares in percentage points).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from trialshift.revision.compute_ledger import phase3_param
from trialshift.features import covariates as cov
from trialshift.gap import pipeline as pl
from trialshift.gap import sensitivity as sens
from trialshift.gap.coverage_distance import nearest_neighbour
from trialshift.gap.inputs import TREATMENT_DELTA, GapInputs
from trialshift.gap.threshold import calibrate
from trialshift.gap.weighting import normalize

ORIGINAL = "original_reference"
SHARED_CALENDAR = "shared_calendar"
COUNTY_YEAR_HIST = "county_year_historical"
COUNTY_YEAR_DELTA = "county_year_delta_adjusted"
ALTERNATIVES = (ORIGINAL, SHARED_CALENDAR, COUNTY_YEAR_HIST, COUNTY_YEAR_DELTA)
MEAN_ROW = "mean"
CALENDAR_METHOD = "regional_calendar"

SCORE_COLUMNS = ["alternative", "scenario", "trial_windows", "historical_unit", "future_unit",
                 "year_weighting", "n_trial_rows", "threshold", "historical_share", "future_share",
                 "diff_share_pp", "historical_mean_distance", "future_mean_distance",
                 "diff_mean_distance"]


@dataclass(frozen=True)
class FrozenReference:
    """Scaling and cutoff of one alternative, fixed from its historical reference alone."""
    alternative: str
    trial_matrix: np.ndarray   # trial covariates; nearest_neighbour standardizes with their mean/std
    threshold: float
    n_trial_rows: int
    n_historical_rows: int


@dataclass
class Prepared:
    """Tables for all alternatives, built once."""
    original: pl.Tables
    shared: pl.Tables                      # trial rows on the fixed calendar (trial_only)
    hist_years: pd.DataFrame               # region_id, season_year, covariates (one row per county-year)
    future_years: Dict[Tuple[str, str], pd.DataFrame]
    covariates: List[str]


def _settings(cfg: Mapping[str, Any]) -> Dict[str, Any]:
    s = cov.covariate_settings(cfg)
    return dict(covariates=s["covariates"], base_temp_c=s["base_temp_c"], cap_temp_c=s["cap_temp_c"])


def county_year_tables(inp: GapInputs, cfg: Mapping[str, Any], tables: pl.Tables
                       ) -> Tuple[pd.DataFrame, Dict[Tuple[str, str], pd.DataFrame]]:
    """Per county-year covariates for the baseline and for each projected scenario.

    Mirrors ``pipeline.build_tables`` but keeps the years separate. Only counties that survive
    the original complete-coverage rule are kept, so the county sets match the original.
    """
    kw = _settings(cfg)
    base_years = list(range(int(cfg["baseline"]["period_start_year"]),
                            int(cfg["baseline"]["period_end_year"]) + 1))
    rids = list(inp.regions["region_id"])
    rw = pl._region_windows(rids, base_years, cfg)
    cols = ["region_id", "season_year", "window_start", "window_end"]
    hist = cov.compute(inp.region_monthly, rw[cols], keys=["region_id"], **kw).features
    hist = hist[hist["region_id"].isin(set(tables.hist["region_id"]))].reset_index(drop=True)
    future: Dict[Tuple[str, str], pd.DataFrame] = {}
    if inp.projections is None:
        return hist, future
    proj = inp.projections
    pcfg = cfg.get("projection_treatment", {})
    for (path, model), clim in tables.scenarios.items():
        fut = proj[(proj["model"] == model) & (proj["scenario"] == path)]
        if inp.projection_treatment == TREATMENT_DELTA:
            histp = proj[(proj["model"] == model) & (proj["scenario"] == "historical")]
            monthly, _ = pl.delta_adjust(
                inp.region_monthly, histp[histp["year"].between(base_years[0], base_years[-1])], fut,
                min_ref_precip_mm=float(pcfg.get("precip_ratio_min_reference_mm", 1.0)))
            windows = rw
        else:
            monthly = fut.drop(columns=["model", "scenario"])
            years = sorted(fut["year"].unique())
            windows = pl._region_windows(sorted(fut["region_id"].unique()), years, cfg)
        feat = cov.compute(monthly, windows[cols], keys=["region_id"], **kw).features
        future[(path, model)] = feat[feat["region_id"].isin(set(clim["region_id"]))].reset_index(drop=True)
    return hist, future


def prepare(inp: GapInputs, cfg: Mapping[str, Any]) -> Prepared:
    """Build the original tables, the shared-calendar trial table and the county-year tables."""
    original = pl.build_tables(inp, cfg)
    shared = pl.build_tables(inp, cfg, trial_method=CALENDAR_METHOD, trial_only=True)
    hist_years, future_years = county_year_tables(inp, cfg, original)
    return Prepared(original, shared, hist_years, future_years, list(cfg["covariates"]))


def row_weights(df: pd.DataFrame, weights: Optional[Mapping[str, Optional[float]]],
                year_weights: Optional[Mapping[int, float]] = None) -> np.ndarray:
    """Explicit per-row weights.

    County weight (production normalized over counties with a weight; ``1/n`` of the counties
    when no weights) times the year weight normalized within each county (equal when
    ``year_weights`` is None). Counties without a weight get zero. For one row per county this
    is the original per-region weight.
    """
    regions = df["region_id"]
    if weights is None:
        uniq = regions.nunique()
        county = pd.Series(1.0 / uniq if uniq else np.nan, index=regions.unique())
    else:
        norm = normalize(weights).normalized
        county = pd.Series({r: norm.get(r, 0.0) for r in regions.unique()})
    if "season_year" in df.columns and year_weights is not None:
        yw = df["season_year"].map(lambda y: float(year_weights.get(int(y), 0.0))).to_numpy()
    else:
        yw = np.ones(len(df))
    tot = pd.Series(yw, index=df.index).groupby(regions.to_numpy()).transform("sum").to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        within = np.where(tot > 0, yw / tot, 0.0)
    return county.reindex(regions).to_numpy() * within


def _stats(df: pd.DataFrame, ref: FrozenReference, covs: Sequence[str], w: np.ndarray,
           metric: Any) -> Tuple[float, float]:
    """Weighted share above the frozen cutoff and weighted mean distance."""
    d = nearest_neighbour(df[list(covs)].to_numpy(), ref.trial_matrix, metric)
    above = np.where(np.isnan(d), np.nan, (d > ref.threshold).astype(float))
    return sens._wmean(above, w), sens._wmean(d, w)


def freeze_reference(alternative: str, trial: pd.DataFrame, hist: pd.DataFrame, covs: Sequence[str],
                     rule_cfg: Mapping[str, Any], metric: Any) -> FrozenReference:
    """Cutoff from this alternative's own historical distances; nothing projected is passed in."""
    tm = trial[list(covs)].to_numpy()
    thr = calibrate(nearest_neighbour(hist[list(covs)].to_numpy(), tm, metric), rule_cfg)
    if thr <= 0:
        raise ValueError(f"{alternative}: calibrated cutoff is not positive")
    return FrozenReference(alternative, tm, float(thr), int(len(trial)), int(len(hist)))


def score_county_seasons(prep: Prepared, cfg: Mapping[str, Any],
                         raw_weights: Optional[Mapping[str, Optional[float]]], *,
                         year_weights: Optional[Mapping[int, float]] = None) -> pd.DataFrame:
    """Score the four alternatives; one row per alternative and scenario plus a ``mean`` row.

    Returns ``SCORE_COLUMNS``. ``diff_*`` is future minus historical (shares in percentage
    points). ``mean`` is the unweighted mean over scenarios, as in the original headline.
    """
    covs, metric, rule = prep.covariates, cfg.get("distance_metric"), cfg["threshold_rule"]
    orig, shared = prep.original, prep.shared
    clim_w = {k: row_weights(v, raw_weights) for k, v in orig.scenarios.items()}
    hist_w = row_weights(orig.hist, raw_weights)
    yw_label = "equal weight per year" if year_weights is None else "explicit year weights"
    plan = [
        (ORIGINAL, orig.trial, "planting_date where valid, else fixed calendar", "county climatology",
         "delta-adjusted county climatology", orig.hist, hist_w, orig.scenarios, clim_w, "not applicable"),
        (SHARED_CALENDAR, shared.trial, "fixed calendar", "county climatology",
         "delta-adjusted county climatology", orig.hist, hist_w, orig.scenarios, clim_w, "not applicable"),
        (COUNTY_YEAR_HIST, shared.trial, "fixed calendar", "county-year seasons",
         "delta-adjusted county climatology", prep.hist_years, row_weights(prep.hist_years, raw_weights, year_weights),
         orig.scenarios, clim_w, yw_label),
        (COUNTY_YEAR_DELTA, shared.trial, "fixed calendar", "county-year seasons",
         "delta-adjusted county-year seasons", prep.hist_years, row_weights(prep.hist_years, raw_weights, year_weights),
         prep.future_years,
         {k: row_weights(v, raw_weights, year_weights) for k, v in prep.future_years.items()}, yw_label),
    ]
    rows: List[Dict[str, Any]] = []
    for alt, trial, twin, hunit, funit, hist, hw, scen, sw_, ywl in plan:
        ref = freeze_reference(alt, trial, hist, covs, rule, metric)   # frozen before projections
        h_share, h_dist = _stats(hist, ref, covs, hw, metric)
        per = {k: _stats(df, ref, covs, sw_[k], metric) for k, df in scen.items()}
        base = dict(alternative=alt, trial_windows=twin, historical_unit=hunit, future_unit=funit,
                    year_weighting=ywl, n_trial_rows=ref.n_trial_rows, threshold=ref.threshold,
                    historical_share=h_share, historical_mean_distance=h_dist)
        entries = [(f"{k[0]}/{k[1]}", v) for k, v in per.items()]
        if per:
            entries.append((MEAN_ROW, (float(np.nanmean([v[0] for v in per.values()])),
                                       float(np.nanmean([v[1] for v in per.values()])))))
        for name, (fs, fd) in entries:
            rows.append({**base, "scenario": name, "future_share": fs, "future_mean_distance": fd,
                         "diff_share_pp": (fs - h_share) * 100.0, "diff_mean_distance": fd - h_dist})
    return pd.DataFrame(rows, columns=SCORE_COLUMNS)


# ----------------------------------------------------------------------------- 19.14
def _mean_row(scores: pd.DataFrame, alt: str) -> pd.Series:
    r = scores[(scores["alternative"] == alt) & (scores["scenario"] == MEAN_ROW)]
    if r.empty:
        raise ValueError(f"no mean row for {alt}")
    return r.iloc[0]


def fixed_calendar_shift(scores: pd.DataFrame) -> Dict[str, float]:
    """Original and fixed-calendar projected values from a ``score_county_seasons`` table."""
    o, s = _mean_row(scores, ORIGINAL), _mean_row(scores, SHARED_CALENDAR)
    return {"original_share": float(o["future_share"]), "fixed_calendar_share": float(s["future_share"]),
            "original_threshold": float(o["threshold"]), "fixed_calendar_threshold": float(s["threshold"]),
            "original_mean_distance": float(o["future_mean_distance"]),
            "fixed_calendar_mean_distance": float(s["future_mean_distance"]),
            "shift_pp": (float(s["future_share"]) - float(o["future_share"])) * 100.0}


HOLD_VARIANTS = {"full": (), "gdd_held": ("gdd_monthly_approx",), "precip_held": ("precip_total",),
                 "gdd_and_precip_held": ("gdd_monthly_approx", "precip_total")}


def _hold_at_historical(scen: Mapping[Any, pd.DataFrame], hist: pd.DataFrame,
                        cols: Sequence[str]) -> Dict[Any, pd.DataFrame]:
    """Projected tables with ``cols`` replaced by each county's historical value."""
    h = hist.set_index("region_id")
    out = {}
    for k, df in scen.items():
        d = df.copy()
        for c in cols:
            d[c] = d["region_id"].map(h[c])
        out[k] = d
    return out


def decompose_fixed_calendar_shift(prep: Prepared, cfg: Mapping[str, Any],
                                   raw_weights: Optional[Mapping[str, Optional[float]]]) -> pd.DataFrame:
    """Hold accumulated GDD and precipitation at historical values, in turn, for both windows.

    For each trial-window setting (original, fixed calendar) and each variant (nothing held, GDD
    held, precipitation held, both held) the projected scenarios keep the setting's own historical
    cutoff and scaling. ``contribution_pp`` is the full projected share minus the held share: how
    much of the projected share the projected change in that variable carries. ``shift_pp`` is the
    fixed-calendar share minus the original share within a variant, and ``shift_explained_pp`` is
    the full shift minus the shift with the variable held. ``no_gdd`` (covariate omitted) is not
    repeated here; the stored +1.43 point result stays the reference.
    """
    covs, metric, rule = prep.covariates, cfg.get("distance_metric"), cfg["threshold_rule"]
    orig = prep.original
    w = {k: row_weights(v, raw_weights) for k, v in orig.scenarios.items()}
    settings = {ORIGINAL: orig.trial, SHARED_CALENDAR: prep.shared.trial}
    res: Dict[Tuple[str, str], Tuple[float, float, float]] = {}
    for setting, trial in settings.items():
        ref = freeze_reference(setting, trial, orig.hist, covs, rule, metric)
        for variant, held in HOLD_VARIANTS.items():
            scen = _hold_at_historical(orig.scenarios, orig.hist, held)
            per = [_stats(df, ref, covs, w[k], metric) for k, df in scen.items()]
            res[(setting, variant)] = (float(np.nanmean([p[0] for p in per])),
                                       float(np.nanmean([p[1] for p in per])), ref.threshold)
    rows = []
    for setting in settings:
        full = res[(setting, "full")][0]
        for variant in HOLD_VARIANTS:
            share, dist, thr = res[(setting, variant)]
            shift = (res[(SHARED_CALENDAR, variant)][0] - res[(ORIGINAL, variant)][0]) * 100.0
            full_shift = (res[(SHARED_CALENDAR, "full")][0] - res[(ORIGINAL, "full")][0]) * 100.0
            rows.append({"trial_windows": setting, "variant": variant,
                         "held_at_historical": ",".join(HOLD_VARIANTS[variant]) or "none",
                         "threshold": thr, "future_share": share, "future_mean_distance": dist,
                         "contribution_pp": (full - share) * 100.0,
                         "shift_pp": shift, "shift_explained_pp": full_shift - shift})
    return pd.DataFrame(rows)
# ----------------------------------------------------------------------------- 19.15
SWEEP_PERCENTILES = tuple(range(90, 100))
RANGE_STATEMENT = ("The four model and pathway results (ssp245 and ssp585, ACCESS-CM2 and GFDL-ESM4) give a "
                   "range across those four runs. They are not confidence bounds.")
SWEEP_COLUMNS = ["alternative", "percentile", "threshold", "scenario", "historical_share", "future_share",
                 "change_from_historical_pp", "historical_mean_distance", "future_mean_distance"]
SETTINGS = (ORIGINAL, SHARED_CALENDAR)
def _setting_trial(prep: Prepared, alt: str) -> pd.DataFrame:
    return prep.original.trial if alt == ORIGINAL else prep.shared.trial
def _pathway_of(key: str) -> str:
    return key.split("/")[0]
def cutoff_sweep(prep: Prepared, cfg: Mapping[str, Any],
                 raw_weights: Optional[Mapping[str, Optional[float]]],
                 percentiles: Sequence[int] = SWEEP_PERCENTILES,
                 alternatives: Sequence[str] = SETTINGS) -> pd.DataFrame:
    """Cutoff at each percentile of the setting's own historical distances (90th to 99th).
    Each row gives the projected share, the CORRESPONDING historical share (the historical share
    above that same cutoff) and their difference in percentage points, paired with the weighted
    mean distance (which does not depend on the cutoff). Rows: each model and pathway, the mean over
    the models of each pathway (``pathway:ssp245``) and the mean over all four (``mean``). The
    four results give a range, not confidence bounds.
    """
    covs, metric, rule = prep.covariates, cfg.get("distance_metric"), dict(cfg["threshold_rule"])
    orig = prep.original
    hw = row_weights(orig.hist, raw_weights)
    sw_ = {k: row_weights(v, raw_weights) for k, v in orig.scenarios.items()}
    rows: List[Dict[str, Any]] = []
    for alt in alternatives:
        trial = _setting_trial(prep, alt)
        for q in percentiles:
            ref = freeze_reference(alt, trial, orig.hist, covs, {**rule, "type": "percentile", "percentile": float(q)},
                                   metric)
            h_share, h_dist = _stats(orig.hist, ref, covs, hw, metric)
            per = {f"{k[0]}/{k[1]}": _stats(df, ref, covs, sw_[k], metric) for k, df in orig.scenarios.items()}
            groups: Dict[str, List[Tuple[float, float]]] = {}
            for name, v in per.items():
                groups.setdefault(f"pathway:{_pathway_of(name)}", []).append(v)
            entries = list(per.items()) + [(g, (float(np.nanmean([x[0] for x in vs])),
                                                float(np.nanmean([x[1] for x in vs]))))
                                           for g, vs in groups.items()]
            entries.append((MEAN_ROW, (float(np.nanmean([v[0] for v in per.values()])),
                                       float(np.nanmean([v[1] for v in per.values()])))))
            for name, (fs, fd) in entries:
                rows.append({"alternative": alt, "percentile": int(q), "threshold": ref.threshold,
                             "scenario": name, "historical_share": h_share, "future_share": fs,
                             "change_from_historical_pp": (fs - h_share) * 100.0,
                             "historical_mean_distance": h_dist, "future_mean_distance": fd})
    return pd.DataFrame(rows, columns=SWEEP_COLUMNS)
# ----------------------------------------------------------------------------- 19.16
INFLUENCE_PP = 1.0
SITE_COLUMNS = ["alternative", "step", "site_id", "n_trial_rows_removed", "n_trial_rows_left", "threshold",
                "historical_share", "mean_future_share", "change_pp", "flagged", "status"]
def _mean_share(trial: pd.DataFrame, orig: pl.Tables, covs: Sequence[str], rule: Mapping[str, Any],
                metric: Any, hw: np.ndarray, sw_: Mapping[Any, np.ndarray], label: str
                ) -> Tuple[float, float, float]:
    """Threshold, historical share and mean projected share for one trial table (cutoff re-derived)."""
    ref = freeze_reference(label, trial, orig.hist, covs, rule, metric)
    h = _stats(orig.hist, ref, covs, hw, metric)[0]
    f = float(np.nanmean([_stats(df, ref, covs, sw_[k], metric)[0] for k, df in orig.scenarios.items()]))
    return ref.threshold, h, f
def influential_site_removal(prep: Prepared, cfg: Mapping[str, Any],
                             raw_weights: Optional[Mapping[str, Optional[float]]],
                             threshold_pp: float = INFLUENCE_PP,
                             alternatives: Sequence[str] = SETTINGS) -> pd.DataFrame:
    """First pass: drop each trial site (stable ``location_id``) in turn. A site is influential when
    removing it changes the projected mean share by at least ``threshold_pp`` percentage points.
    Second pass: rerun once without all influential sites. The cutoff is re-derived from the
    historical distances to the remaining trial rows each time (own historical reference).
    """
    covs, metric, rule = prep.covariates, cfg.get("distance_metric"), cfg["threshold_rule"]
    orig = prep.original
    hw = row_weights(orig.hist, raw_weights)
    sw_ = {k: row_weights(v, raw_weights) for k, v in orig.scenarios.items()}
    rows: List[Dict[str, Any]] = []
    for alt in alternatives:
        trial = _setting_trial(prep, alt)
        thr0, h0, f0 = _mean_share(trial, orig, covs, rule, metric, hw, sw_, alt)
        rows.append({"alternative": alt, "step": "baseline", "site_id": "none", "n_trial_rows_removed": 0,
                     "n_trial_rows_left": len(trial), "threshold": thr0, "historical_share": h0,
                     "mean_future_share": f0, "change_pp": 0.0, "flagged": False, "status": "computed"})
        flagged: List[str] = []
        for site in sorted(trial["location_id"].dropna().astype(str).unique()):
            keep = trial[trial["location_id"].astype(str) != site]
            if keep.empty:
                continue
            thr, h, f = _mean_share(keep, orig, covs, rule, metric, hw, sw_, alt)
            ch = (f - f0) * 100.0
            hit = abs(ch) >= threshold_pp - 1e-12
            if hit:
                flagged.append(site)
            rows.append({"alternative": alt, "step": "first_pass_single_site", "site_id": site,
                         "n_trial_rows_removed": int(len(trial) - len(keep)), "n_trial_rows_left": int(len(keep)),
                         "threshold": thr, "historical_share": h, "mean_future_share": f, "change_pp": ch,
                         "flagged": bool(hit), "status": "computed"})
        keep = trial[~trial["location_id"].astype(str).isin(flagged)]
        if flagged and keep.empty:
            rows.append({"alternative": alt, "step": "rerun_without_flagged", "site_id": ";".join(flagged),
                         "n_trial_rows_removed": int(len(trial)), "n_trial_rows_left": 0,
                         "threshold": float("nan"), "historical_share": float("nan"),
                         "mean_future_share": float("nan"), "change_pp": float("nan"), "flagged": True,
                         "status": "not executed: every site was flagged, no trial rows left"})
        elif flagged:
            thr, h, f = _mean_share(keep, orig, covs, rule, metric, hw, sw_, alt)
            rows.append({"alternative": alt, "step": "rerun_without_flagged", "site_id": ";".join(flagged),
                         "n_trial_rows_removed": int(len(trial) - len(keep)), "n_trial_rows_left": int(len(keep)),
                         "threshold": thr, "historical_share": h, "mean_future_share": f,
                         "change_pp": (f - f0) * 100.0, "flagged": True, "status": "computed"})
        else:
            rows.append({"alternative": alt, "step": "rerun_without_flagged", "site_id": "none",
                         "n_trial_rows_removed": 0, "n_trial_rows_left": len(trial), "threshold": thr0,
                         "historical_share": h0, "mean_future_share": f0, "change_pp": 0.0, "flagged": False,
                         "status": "not executed: no site changed the projected mean share by "
                                   f"{threshold_pp:g} percentage points"})
    return pd.DataFrame(rows, columns=SITE_COLUMNS)
NEGLIGIBLE_DISTANCE_DIFF = 0.001
DISTANCE_COLUMNS = ["pathway", "n_models", "mean_of_model_distances", "distance_on_mean_climate", "difference",
                    "negligible", "share_mean_of_models", "share_on_mean_climate"]
def distance_definitions(prep: Prepared, cfg: Mapping[str, Any],
                         raw_weights: Optional[Mapping[str, Optional[float]]]) -> pd.DataFrame:
    """Mean of per-model weighted distances against weighted distance on the mean climate.
    The mean climate averages each covariate over the models of a pathway for each county (the
    ensemble mean the forward planner uses). Same trial table and historical cutoff for both.
    """
    covs, metric, rule = prep.covariates, cfg.get("distance_metric"), cfg["threshold_rule"]
    orig = prep.original
    ref = freeze_reference(ORIGINAL, orig.trial, orig.hist, covs, rule, metric)
    rows = []
    for path in sorted({k[0] for k in orig.scenarios}):
        keys = [k for k in orig.scenarios if k[0] == path]
        per = [_stats(orig.scenarios[k], ref, covs, row_weights(orig.scenarios[k], raw_weights), metric) for k in keys]
        stack = pd.concat([orig.scenarios[k][["region_id", *covs]] for k in keys])
        counts = stack.groupby("region_id")["region_id"].transform("size")
        mean_clim = stack[counts == len(keys)].groupby("region_id", as_index=False)[list(covs)].mean()
        sh, ds = _stats(mean_clim, ref, covs, row_weights(mean_clim, raw_weights), metric)
        m = float(np.nanmean([p[1] for p in per]))
        rows.append({"pathway": path, "n_models": len(keys), "mean_of_model_distances": m,
                     "distance_on_mean_climate": ds, "difference": ds - m,
                     "negligible": bool(abs(ds - m) < NEGLIGIBLE_DISTANCE_DIFF),
                     "share_mean_of_models": float(np.nanmean([p[0] for p in per])),
                     "share_on_mean_climate": sh})
    return pd.DataFrame(rows, columns=DISTANCE_COLUMNS)
# ----------------------------------------------------------------------------- verdict and note (19.17)
ROBUST = "robust to the window"
WINDOW_DEPENDENT = "window-dependent"
OPPOSITE_SIGN_OR_GAP_PP = 3.0
def window_verdict(scores: pd.DataFrame, gap_pp: float = OPPOSITE_SIGN_OR_GAP_PP) -> Dict[str, Any]:
    """Pre-registered rule (plan A4) on the ``mean`` rows.
    Robust when every alternative's projected share exceeds its own historical share. Window-dependent
    when any alternative's change from its own historical share has the opposite sign to the original
    change or differs from it by more than ``gap_pp`` percentage points.
    """
    m = scores[scores["scenario"] == MEAN_ROW].set_index("alternative")
    orig_change = float(m.loc[ORIGINAL, "diff_share_pp"])
    per, reasons = {}, []
    for alt in m.index:
        ch = float(m.loc[alt, "diff_share_pp"])
        exceeds = bool(m.loc[alt, "future_share"] > m.loc[alt, "historical_share"])
        opposite = bool(np.sign(ch) != np.sign(orig_change))
        far = bool(abs(ch - orig_change) > gap_pp)
        per[alt] = {"historical_share_pct": float(m.loc[alt, "historical_share"] * 100),
                    "future_share_pct": float(m.loc[alt, "future_share"] * 100), "change_pp": ch,
                    "exceeds_own_historical": exceeds, "opposite_sign_to_original": opposite,
                    "differs_from_original_by_more_than_gap": far,
                    "difference_from_original_change_pp": ch - orig_change}
        if not exceeds:
            reasons.append(f"{alt}: projected share does not exceed its own historical share")
        if opposite:
            reasons.append(f"{alt}: change has the opposite sign to the original")
        if far:
            reasons.append(f"{alt}: change differs from the original change by {ch - orig_change:+.2f} pp "
                           f"(more than {gap_pp:g} pp)")
    dependent = any(v["opposite_sign_to_original"] or v["differs_from_original_by_more_than_gap"]
                    for v in per.values())
    robust = all(v["exceeds_own_historical"] for v in per.values()) and not dependent
    return {"verdict": ROBUST if robust else WINDOW_DEPENDENT, "rule": "plan A4 decision rule",
            "gap_pp": gap_pp, "original_change_pp": orig_change, "per_alternative": per, "reasons": reasons}
NOT_EXECUTED = "not executed"
def gdd_bias_note(decomp: pd.DataFrame) -> Dict[str, Any]:
    """GDD bias statement (Requirement 34) with the decomposition caveat. No daily data are read here."""
    held = decomp[decomp["variant"].isin(["gdd_held", "gdd_and_precip_held"])]
    return {
        "direction": {
            "floor": "The monthly GDD approximation applies the base-temperature floor to monthly means, which "
                     "biases accumulated GDD low.",
            "cap": "The monthly cap at the upper temperature biases accumulated GDD high.",
            "relationship": "The floor and the cap act in opposite directions.",
            "not_shared_by_all_groups": "The bias is not shared by all groups. The cap binds mainly in hot "
                                        "months, in southern counties, and more in projections, so trial "
                                        "seasons, historical counties and projected counties are affected "
                                        "differently."},
        "quantification_by_group": {
            "status": NOT_EXECUTED,
            "reason": "No observed daily weather series are loaded by this analysis, so the bias is not "
                      "quantified for trial, historical county and projected county groups. The direction of "
                      "the net bias for each group is uncertain."},
        "loca2_daymet_discrepancy_by_region_and_month": {
            "status": NOT_EXECUTED,
            "reason": "Needs data independent of the correction fit; none is available in this run."},
        "gdd_held_variant_caveat": {
            "reported_values_pct": {"19.14 reported": "17.6% and 66.9%"},
            "caveat": "The GDD-held variant keeps accumulated GDD at the historical value while the "
                      "temperature covariates change, so the covariates are mutually inconsistent. These "
                      "numbers are reported as computed and are not a clean attribution of the shift to GDD.",
            "computed_rows": decomp.loc[held.index, ["trial_windows", "variant", "future_share", "contribution_pp",
                                                      "shift_pp", "shift_explained_pp"]].to_dict("records")},
        "no_gdd_reference": "The stored no_gdd test (+1.43 percentage points) is cited, not rerun."}
def run_equivalent_window(root: Optional[Any] = None, plan: Optional[Any] = None):
    """Run A4 (tasks 19.13 to 19.17) through Phase3Run into one new Revision_Run."""
    from pathlib import Path
    from trialshift.config import load_config
    from trialshift.gap.runner import _clean_weights
    from trialshift.revision.compute_ledger import ComputePlan
    from trialshift.revision.phase3_common import Phase3Run
    root = Path(root) if root else Path(__file__).resolve().parents[3]
    if plan is None:
        plan = next(root.glob("outputs/revision/a9c487da-*/analysis_plan.md"))
    with Phase3Run.start(root, "phase3-equivalent-window", plan) as pr:
        pr.project(ComputePlan("equivalent_window", fits=0, overhead_seconds=phase3_param("equivalent_window_overhead_seconds")))
        cfg = load_config("climate_gap")
        from trialshift.gap import inputs as gi
        inp = gi.load_real(root, tuple(phase3_param("equivalent_window")))
        w = _clean_weights(inp.regions)
        with pr.measure("equivalent_window", 0):
            prep = prepare(inp, cfg)
            scores = score_county_seasons(prep, cfg, w)
            decomp = decompose_fixed_calendar_shift(prep, cfg, w)
            sweep = cutoff_sweep(prep, cfg, w)
            sites = influential_site_removal(prep, cfg, w)
            dist = distance_definitions(prep, cfg, w)
        verdict = window_verdict(scores)
        note = gdd_bias_note(decomp)
        note["window_verdict"] = verdict
        note["fixed_calendar_shift"] = fixed_calendar_shift(scores)
        note["range_statement"] = RANGE_STATEMENT
        common = dict(period="1995-2014 baseline; 2041-2060 projection (ssp245, ssp585)")
        lim = ("Four model and pathway results give a range, not confidence bounds. Site IDs are the pipeline's "
               "location_id. Checks marked not executed were not run.")
        pr.write(scores, "equivalent_window_scores.csv", ["PROJECTED"], units="share as fraction; diff in "
                 "percentage points", assumptions="Each alternative derives and freezes its own scaling and cutoff "
                 "from its own historical reference.", limitations=lim, **common)
        pr.write(decomp, "fixed_calendar_decomposition.csv", ["PROJECTED"], units="percentage points",
                 assumptions="Accumulated GDD and precipitation held at historical values in turn.",
                 limitations=lim + " The GDD-held variant is internally inconsistent (temperature changes while "
                 "GDD is held).", **common)
        pr.write(sweep, "cutoff_sweep.csv", ["PROJECTED"], units="percentage points change from the "
                 "corresponding historical share; distance in standardized units", limitations=lim, **common)
        pr.write(sites, "influential_site_removal.csv", ["PROJECTED"], units="percentage points",
                 assumptions="Site is influential when its removal changes the projected mean share by at "
                             "least 1 percentage point.", limitations=lim, **common)
        pr.write(dist, "distance_definitions.csv", ["PROJECTED"], units="standardized distance",
                 limitations=lim, **common)
        pr.write(note, "gdd_bias_note.json", ["PROJECTED"], sample_size=1, limitations=lim, **common)
        pr.finish()
    return scores, decomp, sweep, sites, dist, verdict, note
