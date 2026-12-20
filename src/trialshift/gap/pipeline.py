"""Climate-gap computation: covariate tables, delta-adjusted projections, scores.

Pure with respect to the file system. ``build_tables`` turns ``GapInputs`` into covariate
tables; ``analyse`` turns the tables into Coverage_Distance, shares above the threshold and
Gap_Score per region for the observed baseline and every projected scenario x model.

Definitions (also in ``docs/methodology.md``):

* Target environment: one county. Historical target = the county's Daymet climatology (mean
  of the baseline-year season covariates). Projected target = the same climatology after a
  per-calendar-month delta from LOCA2 (future minus historical, per county and model):
  additive for tmax and tmin, a ratio for precipitation (additive in mm where the LOCA2
  historical monthly mean is below ``precip_ratio_min_reference_mm``). The delta is applied
  to every Daymet baseline year; covariates (including the nonlinear GDD) are computed per
  year, then averaged.
* Coverage_Distance: nearest-neighbour distance to a trial location-year in Covariate_Set
  space, standardized with the trial mean and standard deviation (``gap.coverage_distance``).
* Coverage_Threshold: percentile of the *historical* distances (``gap.threshold``).
* Gap_Score of a region: ``w_r * max(0, d_r - T) / T`` where ``w_r`` is the Production_Weight
  normalized over the regions included (``1/n`` when unweighted). The national Gap_Score is
  the sum over regions.
"""
from __future__ import annotations

import copy
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from trialshift.features import covariates as cov
from trialshift.features import season_window as sw
from trialshift.gap.coverage_distance import nearest_neighbour
from trialshift.gap.inputs import MONTHLY, TREATMENT_DELTA, GapInputs
from trialshift.gap.sensitivity import uncertainty_range
from trialshift.gap.threshold import calibrate
from trialshift.gap.weighting import normalize

logger = logging.getLogger(__name__)

ScenarioKey = Tuple[str, str]  # (pathway, climate_model)
OBSERVED = "observed"


# ----------------------------------------------------------------------------- projection
def delta_adjust(baseline: pd.DataFrame, hist_proj: pd.DataFrame, fut_proj: pd.DataFrame, *,
                 min_ref_precip_mm: float = 1.0) -> Tuple[pd.DataFrame, int]:
    """Apply a per-county, per-calendar-month LOCA2 change to the Daymet baseline months.

    ``baseline`` has ``region_id, year, month`` + the monthly variables (+ ``n_days``);
    ``hist_proj`` and ``fut_proj`` are one model's historical and one scenario's future
    monthly tables. tmax and tmin: baseline + (future mean - historical mean). Precipitation:
    baseline * (future mean / historical mean), or baseline + (future mean - historical mean)
    clipped at zero where the historical mean is below ``min_ref_precip_mm``. Returns the
    adjusted table and the number of region-months that used the additive precipitation
    fallback. Regions without projection rows get NaN (excluded downstream, not imputed).
    """
    h = hist_proj.groupby(["region_id", "month"])[MONTHLY].mean()
    f = fut_proj.groupby(["region_id", "month"])[MONTHLY].mean()
    d = pd.DataFrame({
        "d_tmax": f["tmax_mean"] - h["tmax_mean"], "d_tmin": f["tmin_mean"] - h["tmin_mean"],
        "h_pr": h["precip_total"], "f_pr": f["precip_total"]}).reset_index()
    out = baseline.merge(d, on=["region_id", "month"], how="left")
    out["tmax_mean"] = out["tmax_mean"] + out["d_tmax"]
    out["tmin_mean"] = out["tmin_mean"] + out["d_tmin"]
    use_ratio = out["h_pr"] >= min_ref_precip_mm
    ratio_pr = out["precip_total"] * out["f_pr"] / out["h_pr"]
    add_pr = (out["precip_total"] + out["f_pr"] - out["h_pr"]).clip(lower=0.0)
    n_fallback = int(((~use_ratio) & out["h_pr"].notna()).sum())
    out["precip_total"] = np.where(use_ratio, ratio_pr, np.where(out["h_pr"].notna(), add_pr, np.nan))
    return out.drop(columns=["d_tmax", "d_tmin", "h_pr", "f_pr"]), n_fallback


# ----------------------------------------------------------------------------- tables
@dataclass
class Tables:
    trial: pd.DataFrame                       # env_id, location_id, season_year, covariates
    hist: pd.DataFrame                        # region_id + covariates (baseline climatology)
    scenarios: Dict[ScenarioKey, pd.DataFrame]  # region_id + covariates (projected climatology)
    exclusions: pd.DataFrame                  # group, id, season_year, reason
    window_counts: Dict[str, int]
    notes: Dict[str, Any] = field(default_factory=dict)


def _cfg_with_method(cfg: Mapping[str, Any], method: str) -> dict:
    out = copy.deepcopy(dict(cfg))
    out["season_window"]["method"] = method
    return out


def _region_windows(region_ids: Sequence[str], years: Sequence[int], cfg: Mapping[str, Any]) -> pd.DataFrame:
    rec = pd.DataFrame([(r, y) for r in region_ids for y in years], columns=["region_id", "year"])
    w = sw.resolve_windows(rec, _cfg_with_method(cfg, sw.METHOD_CALENDAR))
    return w.rename(columns={"year": "season_year"})


def scenario_models(inp: GapInputs, cfg: Mapping[str, Any]) -> List[str]:
    """Climate models to use: the configured ones present in the data (DEMO: all present)."""
    if inp.projections is None:
        return []
    present = sorted(inp.projections["model"].unique())
    if inp.is_demo:
        return present
    return [m for m in cfg["scenarios"]["climate_models"] if m in present]


def _climatology(feat: pd.DataFrame, years: Sequence[int], covariates: Sequence[str],
                 group: str, excl: List[dict]) -> pd.DataFrame:
    """Per-region mean over ``years``; regions missing any year are excluded (no imputation)."""
    need = len(set(years))
    g = feat.groupby("region_id")
    n = g["season_year"].nunique()
    keep = n[n == need].index
    for r, k in n[n != need].items():
        excl.append({"group": group, "id": r, "season_year": None,
                     "reason": f"incomplete season coverage: {k} of {need} years"})
    clim = feat[feat["region_id"].isin(keep)].groupby("region_id", as_index=False)[list(covariates)].mean()
    return clim


def build_tables(inp: GapInputs, cfg: Mapping[str, Any], *, shift_days: int = 0,
                 trial_method: Optional[str] = None, with_scenarios: bool = True,
                 trial_only: bool = False) -> Tables:
    """Covariate tables for trials, baseline regions and projected regions.

    ``shift_days`` shifts every Season_Window (trials, regions, projections) by that many
    days; ``trial_method`` overrides the trial window method (e.g. all fixed calendar).
    """
    settings = cov.covariate_settings(cfg)
    covs = settings["covariates"]
    kw = dict(covariates=covs, base_temp_c=settings["base_temp_c"], cap_temp_c=settings["cap_temp_c"])
    excl: List[dict] = []

    # --- trials: one season per environment, own year, Daymet at the trial point
    envs = inp.trial_envs.copy()
    no_pt = envs["location_id"].isna() | envs["lat"].isna() | envs["lon"].isna()
    for e, y in envs.loc[no_pt, ["env_id", "year"]].itertuples(index=False):
        excl.append({"group": "trial", "id": e, "season_year": int(y),
                     "reason": "no coordinates, so no weather point"})
    envs = envs[~no_pt]
    tcfg = _cfg_with_method(cfg, trial_method) if trial_method else cfg
    tw = sw.resolve_windows(envs, tcfg, year_col="year", planting_col="planting_date")
    counts = sw.method_counts(tw)
    tw = tw.rename(columns={"year": "season_year"})[
        ["env_id", "season_year", "window_start", "window_end", "window_method"]]
    if shift_days:
        tw = sw.shift_windows_frame(tw, shift_days)
    tres = cov.compute(inp.trial_monthly, tw, keys=["env_id"], **kw)
    trial = tres.features.merge(envs[["env_id", "location_id"]], on="env_id", how="left")
    for r in tres.exclusions.itertuples(index=False):
        excl.append({"group": "trial", "id": r.env_id, "season_year": int(r.season_year), "reason": r.reason})

    if trial_only:
        ex = pd.DataFrame(excl, columns=["group", "id", "season_year", "reason"])
        return Tables(trial, pd.DataFrame(columns=["region_id", *covs]), {}, ex, counts, {})

    # --- baseline regions
    base_years = list(range(int(cfg["baseline"]["period_start_year"]), int(cfg["baseline"]["period_end_year"]) + 1))
    rids = list(inp.regions["region_id"])
    rw = _region_windows(rids, base_years, cfg)
    if shift_days:
        rw = sw.shift_windows_frame(rw, shift_days)
    hres = cov.compute(inp.region_monthly, rw[["region_id", "season_year", "window_start", "window_end"]],
                       keys=["region_id"], **kw)
    for r in hres.exclusions.itertuples(index=False):
        excl.append({"group": "region_baseline", "id": r.region_id, "season_year": int(r.season_year),
                     "reason": r.reason})
    hist = _climatology(hres.features, base_years, covs, "region_baseline", excl)
    scen: Dict[ScenarioKey, pd.DataFrame] = {}
    notes: Dict[str, Any] = {"projection_precip_additive_fallback_region_months": {}}
    if with_scenarios and inp.projections is not None:
        sc = cfg["scenarios"]
        proj = inp.projections
        for model in scenario_models(inp, cfg):
            for path in sc["pathways"]:
                fut = proj[(proj["model"] == model) & (proj["scenario"] == path)]
                if fut.empty:
                    continue
                if inp.projection_treatment == TREATMENT_DELTA:
                    histp = proj[(proj["model"] == model) & (proj["scenario"] == "historical")]
                    pcfg = cfg.get("projection_treatment", {})
                    monthly, nfb = delta_adjust(
                        inp.region_monthly, histp[histp["year"].between(base_years[0], base_years[-1])],
                        fut, min_ref_precip_mm=float(pcfg.get("precip_ratio_min_reference_mm", 1.0)))
                    notes["projection_precip_additive_fallback_region_months"][f"{path}/{model}"] = nfb
                    years, windows = base_years, rw
                else:  # direct: projected months are already on the analysis scale
                    monthly = fut.drop(columns=["model", "scenario"])
                    years = sorted(fut["year"].unique())
                    windows = _region_windows(sorted(fut["region_id"].unique()), years, cfg)
                    if shift_days:
                        windows = sw.shift_windows_frame(windows, shift_days)
                res = cov.compute(monthly, windows[["region_id", "season_year", "window_start", "window_end"]],
                                  keys=["region_id"], **kw)
                for r in res.exclusions.itertuples(index=False):
                    excl.append({"group": f"region_{path}/{model}", "id": r.region_id,
                                 "season_year": int(r.season_year), "reason": r.reason})
                scen[(path, model)] = _climatology(res.features, years, covs, f"region_{path}/{model}", excl)
    ex = pd.DataFrame(excl, columns=["group", "id", "season_year", "reason"])
    return Tables(trial, hist, scen, ex, counts, notes)


# ----------------------------------------------------------------------------- scoring
@dataclass
class Scored:
    """Per-region scores for one target set."""
    frame: pd.DataFrame     # region_id, coverage_distance, above, weight, gap_unweighted, gap_weighted
    summary: Dict[str, Any]


def _score(df: pd.DataFrame, trial_mat: np.ndarray, thr: float, covs: Sequence[str],
           raw_weights: Optional[Mapping[str, float]], metric: Any) -> Scored:
    d = nearest_neighbour(df[list(covs)].to_numpy(), trial_mat, metric)
    out = pd.DataFrame({"region_id": df["region_id"].to_numpy(), "coverage_distance": d})
    ok = ~np.isnan(d)
    out["above"] = np.where(ok, (d > thr).astype(float), np.nan)
    excess = np.where(ok, np.maximum(0.0, d - thr) / thr, np.nan)
    n_ok = int(ok.sum())
    out["gap_unweighted"] = excess / n_ok if n_ok else np.nan
    w = np.full(len(out), np.nan)
    excluded_w: List[str] = []
    if raw_weights is not None:
        res = normalize({r: raw_weights.get(r) for r in out["region_id"]})
        excluded_w = list(res.excluded)
        w_raw = np.array([res.normalized.get(r, np.nan) for r in out["region_id"]], dtype=float)
        okw = ok & ~np.isnan(w_raw)
        tot = w_raw[okw].sum()
        w = np.where(okw, w_raw / tot if tot > 0 else np.nan, np.nan)
    out["weight"] = w
    out["gap_weighted"] = excess * w
    okw = ~np.isnan(w)
    s: Dict[str, Any] = {
        "n_regions": int(len(out)), "n_scored": n_ok,
        "n_without_weight": int(len(excluded_w)),
        "share_above_unweighted": float(np.nanmean(out["above"])) if n_ok else None,
        "mean_distance_unweighted": float(np.nanmean(d)) if n_ok else None,
        "gap_score_unweighted": float(np.nansum(out["gap_unweighted"])) if n_ok else None,
        "share_above_weighted": float(np.nansum(out["above"].to_numpy() * np.where(okw, w, 0))) if okw.any() else None,
        "mean_distance_weighted": float(np.nansum(np.where(okw, d * w, 0))) if okw.any() else None,
        "gap_score_weighted": float(np.nansum(out["gap_weighted"])) if okw.any() else None,
    }
    return Scored(out, s)


@dataclass
class Analysis:
    covariates: List[str]
    threshold: float
    threshold_rule: Dict[str, Any]
    n_trial_rows: int
    n_trial_locations: int
    observed: Scored
    scenarios: Dict[ScenarioKey, Scored]
    ensembles: Dict[str, Scored]               # pathway -> mean over models
    uncertainty: Dict[str, Any]
    excluded_regions: Dict[str, List[str]]
    weights_available: bool
    nearest_check: Dict[str, Any]


_SUMMARY_KEYS = ["share_above_unweighted", "mean_distance_unweighted", "gap_score_unweighted",
                 "share_above_weighted", "mean_distance_weighted", "gap_score_weighted"]


def _ensemble(members: Sequence[Scored]) -> Scored:
    """Mean over models of per-region values and of summary values (equal model weights)."""
    cols = ["coverage_distance", "above", "weight", "gap_unweighted", "gap_weighted"]
    frames = [m.frame.set_index("region_id")[cols] for m in members]
    stack = pd.concat(frames, keys=range(len(frames)))
    mean = stack.groupby(level=1).mean().reset_index()
    summ: Dict[str, Any] = {"n_models": len(members)}
    for k in _SUMMARY_KEYS:
        vals = [m.summary[k] for m in members if m.summary.get(k) is not None]
        summ[k] = float(np.mean(vals)) if vals else None
    summ["n_regions"] = int(len(mean))
    summ["n_scored"] = int(mean["coverage_distance"].notna().sum())
    return Scored(mean, summ)


def analyse(tables: Tables, raw_weights: Optional[Mapping[str, float]], cfg: Mapping[str, Any],
            covariates: Optional[Sequence[str]] = None) -> Analysis:
    """Coverage_Distance, threshold, shares and Gap_Score for the baseline and each scenario."""
    covs = list(covariates or cfg["covariates"])
    metric = cfg.get("distance_metric")
    trial_mat = tables.trial[covs].to_numpy()
    d_hist = nearest_neighbour(tables.hist[covs].to_numpy(), trial_mat, metric)
    thr = calibrate(d_hist, cfg["threshold_rule"])  # historical distances only
    if thr <= 0:
        raise ValueError("calibrated Coverage_Threshold is not positive")
    obs = _score(tables.hist, trial_mat, thr, covs, raw_weights, metric)
    scen = {k: _score(df, trial_mat, thr, covs, raw_weights, metric) for k, df in tables.scenarios.items()}
    ens: Dict[str, Scored] = {}
    for path in sorted({k[0] for k in scen}):
        ens[path] = _ensemble([v for k, v in scen.items() if k[0] == path])
    unc: Dict[str, Any] = {}
    for key in ("share_above_weighted", "share_above_unweighted", "gap_score_weighted", "gap_score_unweighted"):
        by_sm = {f"{k[0]}/{k[1]}": v.summary[key] for k, v in scen.items() if v.summary.get(key) is not None}
        by_p = {p: v.summary[key] for p, v in ens.items() if v.summary.get(key) is not None}
        unc[key] = {"across_scenario_model": _json_range(uncertainty_range(by_sm)),
                    "across_pathway_ensemble": _json_range(uncertainty_range(by_p))}
    excl_w = sorted(r for r in tables.hist["region_id"] if raw_weights is None or raw_weights.get(r) is None
                    or (isinstance(raw_weights.get(r), float) and np.isnan(raw_weights.get(r))))
    if raw_weights is None:
        excl_w = []
    return Analysis(covs, float(thr), dict(cfg["threshold_rule"]), int(len(tables.trial)),
                    int(tables.trial["location_id"].nunique()), obs, scen, ens, unc,
                    {"without_production_weight": excl_w}, raw_weights is not None, {})


def _json_range(r: Any) -> Any:
    return list(r) if isinstance(r, tuple) else r


# ----------------------------------------------------------------------------- candidates
def nearest_trial_and_analogue(tables: Tables, analysis: Analysis, metric_ok: bool = True) -> pd.DataFrame:
    """Per region, from the ensemble-mean projected covariates: the nearest trial *location*
    and the nearest *present-day* region (climate analogue, excluding the region itself).

    The nearest-trial distance is cross-checked against ``nearest_neighbour``.
    """
    covs = analysis.covariates
    trial = tables.trial
    mu = trial[covs].mean().to_numpy()
    sd = trial[covs].std(ddof=0).to_numpy()
    sd = np.where(sd > 0, sd, 1.0)
    tt = cKDTree((trial[covs].to_numpy() - mu) / sd)
    allp = pd.concat([df.set_index("region_id")[covs] for df in tables.scenarios.values()],
                     keys=range(len(tables.scenarios)))
    ens = allp.groupby(level=1).mean().dropna()
    z = (ens.to_numpy() - mu) / sd
    d, idx = tt.query(z, k=1)
    ref = nearest_neighbour(ens.to_numpy(), trial[covs].to_numpy())
    max_diff = float(np.max(np.abs(ref - d))) if len(d) else 0.0
    analysis.nearest_check = {"max_abs_diff_vs_nearest_neighbour": max_diff, "n": int(len(d))}
    hist = tables.hist.set_index("region_id")[covs]
    ht = cKDTree((hist.to_numpy() - mu) / sd)
    k = min(2, len(hist))
    dd, ii = ht.query(z, k=k)
    if k == 1:
        dd, ii = dd.reshape(-1, 1), ii.reshape(-1, 1)
    hid = hist.index.to_numpy()
    an_id, an_d = [], []
    for row, (r, drow, irow) in enumerate(zip(ens.index, dd, ii)):
        pick = next((j for j in range(k) if hid[irow[j]] != r), None)
        an_id.append(hid[irow[pick]] if pick is not None else None)
        an_d.append(float(drow[pick]) if pick is not None else np.nan)
    return pd.DataFrame({"region_id": ens.index, "nearest_trial_location": trial["location_id"].to_numpy()[idx],
                         "ensemble_distance_to_nearest_trial": d,
                         "present_day_analogue_region": an_id, "present_day_analogue_distance": an_d})
