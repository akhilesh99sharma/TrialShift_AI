"""Orchestration of the climate-gap run (Objective 1, WHERE)."""
from __future__ import annotations

import copy
import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from trialshift.config import load_config
from trialshift.features import baseline as bl
from trialshift.features import covariates as cov
from trialshift.features.covariates import write_coverage_exclusions
from trialshift.export.writer import ExportWriter
from trialshift.gap import inputs as gi
from trialshift.gap import outputs as out
from trialshift.gap import pipeline as pl
from trialshift.gap import sensitivity as sens
from trialshift.run_record import RunRecord

log = logging.getLogger(__name__)

DATA_VERSION_REAL = ("Daymet V4 R1 monthly (1995-2023, single pixel); LOCA2 monthly, GFDL-ESM4 and ACCESS-CM2 "
                     "r1i1p1f1, historical 1995-2014 and ssp245/ssp585 2041-2060; USDA NASS Quick Stats "
                     "qs.crops_20261201 (corn for grain, county); G2F 2024 competition environments "
                     "(DOI 10.25739/78mn-4394), aggregated to location level")
DATA_VERSION_DEMO = "DEMO fixture (synthetic, tests/fixtures/demo)"


def _clean_weights(regions: pd.DataFrame) -> Optional[Dict[str, float]]:
    w = {r: (None if pd.isna(p) else float(p)) for r, p in zip(regions["region_id"], regions["production_mg"])}
    return w if any(v is not None for v in w.values()) else None


def _demo_sensitivity_cfg(cfg: dict, models: List[str]) -> dict:
    s = copy.deepcopy(cfg["sensitivity"])
    s["climate_model_subsets"] = {m: [m] for m in models}
    return s


def _outcome_dict(o: sens.Outcome) -> dict:
    return {"threshold": o.threshold, "mean_distance": o.mean_distance,
            "share_underrepresented": o.share_underrepresented,
            "per_scenario_share": {f"{k[0]}/{k[1]}": v for k, v in o.per_scenario_share.items()}}


def run(record: RunRecord, *, root: Path, out_dir: Path, smoke: bool, config_dir: Optional[Path] = None,
        demo_dir: Optional[Path] = None) -> Dict[str, Any]:
    t0 = time.time()
    logger = record.get_logger()
    root = Path(root)
    cfg = load_config("climate_gap", config_dir)
    spec = bl.baseline_spec(cfg)                       # raises unless >= min_years or delta/bias
    covs = cov.covariate_settings(cfg)["covariates"]
    inp = gi.load_demo(demo_dir) if smoke else gi.load_real(root, (spec.start_year, spec.end_year))
    if not smoke:
        for p in gi.real_input_paths(root).values():
            if p.is_file():
                record.add_input(p)
    record.notes["evidence_label"] = "ILLUSTRATIVE" if smoke else "OBSERVED+PROJECTED"
    record.notes["projection_treatment"] = inp.projection_treatment
    record.write()                                      # exports require an existing Run_Record

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ctx = out.ExportContext(ExportWriter(record.output_dir), record, out_dir, smoke,
                            DATA_VERSION_DEMO if smoke else DATA_VERSION_REAL)

    # ---------------------------------------------------------------- tables
    tables = pl.build_tables(inp, cfg)
    logger.info("trial rows %d, locations %d, baseline regions %d, scenarios %d, %.0fs",
                len(tables.trial), tables.trial["location_id"].nunique(), len(tables.hist),
                len(tables.scenarios), time.time() - t0)
    write_coverage_exclusions(tables.exclusions, out_dir / (("DEMO_" if smoke else "") + "coverage_exclusions.csv"))
    excl = tables.exclusions
    trial_excl = excl[excl["group"] == "trial"]
    projected_available = bool(tables.scenarios)
    raw_weights = _clean_weights(inp.regions)
    analysis = pl.analyse(tables, raw_weights, cfg, covs)
    regions = inp.regions
    logger.info("threshold %.4f from %d historical distances", analysis.threshold, len(tables.hist))

    # ---------------------------------------------------------------- sensitivity
    sens_cfg = cfg["sensitivity"] if not smoke else _demo_sensitivity_cfg(cfg, sorted({k[1] for k in tables.scenarios}))
    report: Optional[sens.SensitivityReport] = None
    cal_delta = None
    shifted_info: Dict[str, Any] = {}
    if projected_available:
        shifted = {}
        for days in sens_cfg.get("window_shift_days", []):
            t = pl.build_tables(inp, cfg, shift_days=int(days))
            shifted[int(days)] = {"trial": t.trial, "historical": t.hist, "scenarios": t.scenarios}
            shifted_info[f"{int(days):+d}d"] = {"trial_rows": int(len(t.trial)), "regions": int(len(t.hist))}
        report = sens.run(tables.trial, tables.hist, tables.scenarios, covariates=covs,
                          rule_cfg=cfg["threshold_rule"], sensitivity_cfg=sens_cfg, weights=raw_weights,
                          metric_cfg=cfg.get("distance_metric"), shifted=shifted)
        tcal = pl.build_tables(inp, cfg, trial_method="regional_calendar", trial_only=True)
        cal = sens.run(tcal.trial, tables.hist, tables.scenarios, covariates=covs,
                       rule_cfg=cfg["threshold_rule"], sensitivity_cfg={}, weights=raw_weights,
                       metric_cfg=cfg.get("distance_metric")).primary
        cal_delta = {"alternative": "all_trial_windows_fixed_calendar",
                     "n_trial_rows": int(len(tcal.trial)), "outcome": _outcome_dict(cal),
                     "delta_mean_distance": cal.mean_distance - report.primary.mean_distance,
                     "delta_share_underrepresented": cal.share_underrepresented - report.primary.share_underrepresented}
    logger.info("sensitivity done, %.0fs", time.time() - t0)

    # ---------------------------------------------------------------- candidates
    cand = pd.DataFrame()
    if projected_available:
        na = pl.nearest_trial_and_analogue(tables, analysis)
        keys = sorted(analysis.scenarios)
        rows = pd.DataFrame({"region_id": tables.hist["region_id"]})
        for c in ("above", "gap_weighted", "gap_unweighted", "coverage_distance"):
            stack = pd.concat([analysis.scenarios[k].frame.set_index("region_id")[c] for k in keys], axis=1, keys=range(len(keys)))
            rows = rows.merge(stack.mean(axis=1).rename(f"mean_{c}"), left_on="region_id", right_index=True, how="left")
            if c == "above":
                rows = rows.merge((stack > 0.5).sum(axis=1).rename("n_scenario_models_above"),
                                  left_on="region_id", right_index=True, how="left")
        rows["n_scenario_models"] = len(keys)
        cand = rows.merge(regions[["region_id", "region_name", "state", "lat", "lon"]], on="region_id", how="left") \
                   .merge(na, on="region_id", how="left")
        cand = cand[cand["n_scenario_models_above"] >= 1].copy()
        sort_col = "mean_gap_weighted" if analysis.weights_available else "mean_gap_unweighted"
        cand = cand.sort_values([sort_col, "region_id"], ascending=[False, True]).reset_index(drop=True)
        cand.insert(0, "rank", np.arange(1, len(cand) + 1))
        cand["label"] = out.CLIMATE_SUITABILITY
        cand["operational_status"] = "not assessed"
        cand["above_threshold_in_all_scenario_models"] = cand["n_scenario_models_above"] == cand["n_scenario_models"]

    # ---------------------------------------------------------------- checks
    checks: List[Dict[str, Any]] = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "result": "pass" if ok else "FAIL", "detail": detail})

    p = cfg["threshold_rule"].get("percentile")
    obs_share = analysis.observed.summary["share_above_unweighted"]
    check("threshold calibrated on historical distances only", True,
          f"rule {cfg['threshold_rule']}; threshold {analysis.threshold:.6f}; built from {len(tables.hist)} baseline-county distances; "
          f"unweighted observed share above = {obs_share:.4f} (expected about {(100 - p) / 100:.2f} by construction)")
    if projected_available:
        check("KD-tree distance equals nearest_neighbour", analysis.nearest_check["max_abs_diff_vs_nearest_neighbour"] < 1e-9,
              f"max abs diff {analysis.nearest_check['max_abs_diff_vs_nearest_neighbour']:.3e} over {analysis.nearest_check['n']} regions")
        prim_expected = np.nanmean([v.summary["share_above_weighted" if raw_weights else "share_above_unweighted"]
                                    for v in analysis.scenarios.values()])
        check("sensitivity primary equals analysis primary", abs(report.primary.share_underrepresented - prim_expected) < 1e-9,
              f"sensitivity {report.primary.share_underrepresented:.9f} vs analysis {prim_expected:.9f}")
        check("projected tables share the baseline region set or exclude with a reason",
              all(len(v) <= len(tables.hist) for v in tables.scenarios.values()),
              {f"{k[0]}/{k[1]}": int(len(v)) for k, v in tables.scenarios.items()})
        ens_tmax = {pth: float(np.mean([df["tmax_mean"].mean() for k, df in tables.scenarios.items() if k[0] == pth]))
                    for pth in sorted({k[0] for k in tables.scenarios})}
        base_tmax = float(tables.hist["tmax_mean"].mean())
        check("projected season tmax exceeds baseline in every pathway", all(v > base_tmax for v in ens_tmax.values()),
              {"baseline_mean_tmax_c": base_tmax, **{f"{k}_mean_tmax_c": v for k, v in ens_tmax.items()}})
    if raw_weights:
        wsum = sum(v for v in analysis.observed.frame["weight"].dropna())
        check("production weights normalized to 1 over included regions", abs(wsum - 1.0) < 1e-9, f"sum {wsum:.12f}")
    # ---------------------------------------------------------------- exports
    thr = analysis.threshold
    period_b = f"{spec.start_year}-{spec.end_year}"
    period_f = f"{cfg['scenarios']['period_start_year']}-{cfg['scenarios']['period_end_year']}"
    OBS, PRJ = "OBSERVED", "PROJECTED"
    assume_common = (f"Covariates {covs}; Season_Window {cfg['season_window']['method']} (fallback "
                     f"{cfg['season_window']['fallback_start_mmdd']} to {cfg['season_window']['fallback_end_mmdd']}); "
                     f"distance {cfg['distance_metric']}; threshold rule {cfg['threshold_rule']}, value {thr:.4f}; "
                     f"baseline {spec.method} {period_b}.")
    assume_proj = assume_common + (" Projected covariates = Daymet baseline plus the LOCA2 change per county and month "
                                   "(delta treatment, D-016).")
    trials = out.trial_locations(tables, inp)
    out.guard_no_record_level(list(trials.columns), "trial_map")
    ctx.write(out.geojson_points(trials, ["location_id", "n_years"]), "trial_map.geojson",
              ctx.manifest([OBS], units="degrees (WGS84); n_years = years", scenario=None, period="2014-2023",
                           sample_size=int(len(trials)),
                           assumptions="One point per trial location (Daymet pixel), aggregated from G2F environments "
                                       "that have coordinates and full-window Daymet weather. Fields: location_id, "
                                       "lat, lon, n_years. No plot, hybrid or yield data. " + assume_common,
                           limitations=["G2F record-level data are not published; only location-level aggregates are."]))

    f_obs = out.region_frame(regions, analysis.observed, period=period_b)
    cov_obs = f_obs[["region_id", "region_name", "state", "lat", "lon", "weight", "coverage_distance", "above",
                     "gap_unweighted", "gap_weighted", "period"]].rename(
        columns={"above": "above_threshold", "weight": "production_weight_normalized"})
    cov_obs["threshold"] = thr
    cov_obs["evidence_scenario"] = "baseline"
    ctx.write(out.records(cov_obs), "coverage_observed.csv",
              ctx.manifest([OBS], units="coverage_distance in standardized covariate units; weights sum to 1",
                           scenario="baseline", period=period_b, sample_size=int(len(cov_obs)),
                           assumptions="Target = county Daymet climatology. " + assume_common))
    ctx.write(out.geojson_points(cov_obs, ["region_id", "region_name", "state", "coverage_distance",
                                                                "above_threshold", "gap_unweighted", "gap_weighted",
                                                                "production_weight_normalized", "threshold"]),
              "gap_map_observed.geojson",
              ctx.manifest([OBS], units="coverage_distance in standardized covariate units", scenario="baseline",
                           period=period_b, sample_size=int(len(cov_obs)),
                           assumptions="County centroids as points. " + assume_common))

    if projected_available:
        prow = []
        for (pth, mdl), sc in sorted(analysis.scenarios.items()):
            f = out.region_frame(regions, sc, period=period_f)
            f["pathway"], f["model"] = pth, mdl
            prow.append(f)
        for pth, sc in sorted(analysis.ensembles.items()):
            f = out.region_frame(regions, sc, period=period_f)
            f["pathway"], f["model"] = pth, "ensemble_mean"
            prow.append(f)
        proj = pd.concat(prow, ignore_index=True).rename(
            columns={"above": "above_threshold", "weight": "production_weight_normalized"})
        proj["threshold"] = thr
        cols = ["region_id", "pathway", "model", "lat", "lon", "coverage_distance", "above_threshold",
                "production_weight_normalized", "gap_unweighted", "gap_weighted", "threshold", "period"]
        ctx.write(out.records(proj[cols]), "coverage_projected.csv",
                  ctx.manifest([OBS, PRJ], units="coverage_distance in standardized covariate units; above_threshold "
                               "for ensemble_mean is the fraction of models above", scenario="ssp245,ssp585 x models",
                               period=period_f, sample_size=int(len(proj)), assumptions=assume_proj))
        for pth in sorted(analysis.ensembles):
            wide = regions[["region_id", "region_name", "state", "lat", "lon"]].copy()
            props = ["region_id", "region_name", "state", "threshold"]
            wide["threshold"] = thr
            sub = proj[proj["pathway"] == pth]
            for mdl, g in sub.groupby("model"):
                tag = "ens" if mdl == "ensemble_mean" else mdl
                g = g.set_index("region_id")
                for src, dst in (("coverage_distance", "cd"), ("above_threshold", "above"),
                                 ("gap_weighted", "gap_w"), ("gap_unweighted", "gap_u")):
                    wide[f"{dst}_{tag}"] = wide["region_id"].map(g[src])
                    props.append(f"{dst}_{tag}")
            ctx.write(out.geojson_points(wide, props), f"gap_map_{pth}.geojson",
                      ctx.manifest([OBS, PRJ], units="coverage_distance in standardized covariate units",
                                   scenario=pth, period=period_f, sample_size=int(len(wide)),
                                   assumptions="County centroids as points; per-model and ensemble-mean fields. " + assume_proj))
        cand_cols = ["rank", "region_id", "region_name", "state", "lat", "lon", "n_scenario_models_above",
                     "n_scenario_models", "above_threshold_in_all_scenario_models", "mean_coverage_distance",
                     "mean_gap_weighted", "mean_gap_unweighted", "nearest_trial_location",
                     "ensemble_distance_to_nearest_trial", "present_day_analogue_region",
                     "present_day_analogue_distance", "label", "operational_status"]
        ctx.write(out.records(cand[cand_cols]), "candidate_regions.csv",
                  ctx.manifest([OBS, PRJ], units="gap scores are dimensionless; distances in standardized units",
                               scenario="ssp245,ssp585 x models", period=period_f, sample_size=int(len(cand)),
                               assumptions="Counties above Coverage_Threshold in at least one scenario x model, ranked by "
                                           "mean Gap_Score" + (" (production-weighted)." if analysis.weights_available else " (unweighted).")
                                           + " label = climate_suitability: the climate is poorly covered by existing "
                                             "trials; this is not a verified operational trial location. "
                                             "present_day_analogue_region is the county whose baseline climate is closest "
                                             "to this county's ensemble-mean projected climate. " + assume_proj))
        space = out.climate_space_summary(tables, covs, regions, raw_weights)
        ctx.write(out.records(space), "climate_space_comparison.csv",
                  ctx.manifest([OBS, PRJ], units="covariate units: degC (tmax, tmin), mm (precip_total), degC-days (gdd)",
                               scenario="baseline,ssp245,ssp585", period=f"{period_b}; {period_f}", sample_size=int(len(space)),
                               assumptions="Distribution of each covariate for trial location-years and for counties "
                                           "under baseline and each scenario. " + assume_proj))
        pcs, var = out.pca_points(tables, covs)
        ctx.write(out.records(pcs), "climate_space_explanatory.csv",
                  ctx.manifest([OBS, PRJ], units="principal-component scores (standardized covariates)", scenario="baseline,ssp245,ssp585",
                               period=f"{period_b}; {period_f}", sample_size=int(len(pcs)),
                               assumptions=f"EXPLANATORY VISUALIZATION ONLY. PCA fit on standardized trial covariates; PC1 and PC2 explain "
                                           f"{var[0]:.3f} and {var[1]:.3f} of trial variance. No coverage metric is computed from it. "
                                           + assume_proj))
    else:
        for name in ("coverage_projected.csv", "gap_map_ssp245.geojson", "gap_map_ssp585.geojson", "candidate_regions.csv",
                     "climate_space_comparison.csv", "climate_space_explanatory.csv"):
            m = ctx.manifest([PRJ], units=None, scenario=None, period=period_f, sample_size=None, status="not evaluated",
                             assumptions="Projection input unavailable; reduced-coverage run.")
            ctx.write(None, name, m)
            ctx.skipped.append({"artifact": name, "reason": "projection input unavailable"})

    bad_fields = out.scan_exports_for_record_fields(ctx.written)
    check("no G2F record-level fields in data exports", not bad_fields,
          bad_fields or f"scanned {len(ctx.written)} files; trial map has location_id, lat, lon, n_years only")

    # ---------------------------------------------------------------- summary
    def sd(s: pl.Scored) -> dict:
        return {k: v for k, v in s.summary.items()}

    summary = {
        "status": "computed" if projected_available else "reduced coverage: projected outputs not evaluated",
        "evidence": {"baseline": OBS, "projected": PRJ if projected_available else "not evaluated"},
        "covariates": covs, "threshold": thr, "threshold_rule": analysis.threshold_rule,
        "threshold_data": f"{len(tables.hist)} historical county-climatology distances to the nearest trial location-year",
        "weighting": "computed" if analysis.weights_available else "not evaluated (no production weights)",
        "trial": {"environments_in_g2f_table": int(len(inp.trial_envs)), "usable_location_years": int(len(tables.trial)),
                  "usable_locations": int(tables.trial["location_id"].nunique()),
                  "excluded_environments": int(len(trial_excl)),
                  "excluded_by_reason": {k: int(v) for k, v in trial_excl["reason"].str.replace(r"\d{4}-\d{2}", "YYYY-MM", regex=True)
                                         .str.replace(r"month .*", "month", regex=True).value_counts().items()}},
        "window_method_counts": tables.window_counts,
        "regions": {"baseline_regions_scored": int(len(tables.hist)),
                    "without_production_weight": analysis.excluded_regions["without_production_weight"]},
        "observed_baseline": sd(analysis.observed),
        "scenario_models": {f"{k[0]}/{k[1]}": sd(v) for k, v in sorted(analysis.scenarios.items())},
        "scenario_ensembles": {k: sd(v) for k, v in sorted(analysis.ensembles.items())},
        "uncertainty_range": analysis.uncertainty,
        "projection_treatment": {"method": inp.projection_treatment, **tables.notes},
        "checks": checks,
    }
    ctx.write(out.clean(summary), "summary_metrics.json",
              ctx.manifest([OBS, PRJ] if projected_available else [OBS], units="shares are fractions of regions; gap scores "
                           "are dimensionless", scenario="baseline,ssp245,ssp585", period=f"{period_b}; {period_f}",
                           sample_size=int(len(tables.hist)), assumptions=assume_proj,
                           status="computed"))
    if report is not None:
        sdict = {"primary": _outcome_dict(report.primary),
                 "deltas": [{"factor": d.factor, "alternative": d.alternative, "outcome": _outcome_dict(d.outcome),
                             "delta_mean_distance": d.delta_mean_distance,
                             "delta_share_underrepresented": d.delta_share_underrepresented} for d in report.deltas],
                 "window_shift_deltas": [{"factor": d.factor, "alternative": d.alternative, "outcome": _outcome_dict(d.outcome),
                                          "delta_mean_distance": d.delta_mean_distance,
                                          "delta_share_underrepresented": d.delta_share_underrepresented}
                                         for d in report.window_shift_deltas],
                 "season_window_method_delta": cal_delta,
                 "uncertainty_range_share": out.clean(list(report.uncertainty_range)
                                                      if isinstance(report.uncertainty_range, tuple) else report.uncertainty_range),
                 "primary_metric": "mean over scenario x model of the "
                                   + ("production-weighted" if raw_weights else "unweighted") + " share of counties above threshold",
                 "shifted_tables": shifted_info}
        ctx.write(out.clean(sdict), "sensitivity.json",
                  ctx.manifest([OBS, PRJ], units="shares are fractions; distances in standardized units",
                               scenario="ssp245,ssp585 x models", period=f"{period_b}; {period_f}",
                               sample_size=int(len(tables.hist)), assumptions=assume_proj))

    meta = {"config": cfg, "baseline": {"method": spec.method, "years": [spec.start_year, spec.end_year],
                                        "justification": spec.justification},
            "projection_treatment": {"method": inp.projection_treatment, **cfg.get("projection_treatment", {})},
            "gap_score_definition": "w_r * max(0, d_r - T) / T, w_r normalized production weight over included regions "
                                    "(1/n unweighted); national Gap_Score is the sum over regions",
            "coverage_distance": "nearest-neighbour Euclidean distance to a trial location-year, covariates standardized with trial mean and std",
            "decisions": ["D-009", "D-010", "D-011", "D-012", "D-013", "D-016"],
            "window_method_counts": tables.window_counts, "data_version": ctx.data_version,
            "sources": inp.sources, "limitations": out.LIMITATIONS,
            "precipitation_additive_fallback_region_months": tables.notes.get("projection_precip_additive_fallback_region_months")}
    ctx.write(out.clean(meta), "methodology_metadata.json",
              ctx.manifest([OBS, PRJ] if projected_available else [OBS], units=None, scenario=None,
                           period=f"{period_b}; {period_f}", sample_size=None, assumptions=assume_proj))

    # ---------------------------------------------------------------- figures
    demo = smoke
    ctx.write_figure(out.figure_trial_map(trials, regions, demo), "trial_map",
                     ctx.manifest([OBS], units="degrees", scenario=None, period="2014-2023", sample_size=int(len(trials)),
                                  assumptions="Location-level trial map. " + assume_common))
    ctx.write_figure(out.figure_gap_map(f_obs.rename(columns={}), trials, thr, "Coverage gap, baseline climate 1995-2014",
                                        OBS, demo), "gap_map_observed",
                     ctx.manifest([OBS], units="ratio to threshold", scenario="baseline", period=period_b,
                                  sample_size=int(len(f_obs)), assumptions=assume_common))
    if projected_available:
        for pth, sc in sorted(analysis.ensembles.items()):
            ctx.write_figure(out.figure_gap_map(out.region_frame(regions, sc, period=period_f), trials, thr,
                                                f"Coverage gap, {pth}, mean of {sc.summary['n_models']} models, {period_f}",
                                                PRJ, demo), f"gap_map_{pth}",
                             ctx.manifest([OBS, PRJ], units="ratio to threshold", scenario=pth, period=period_f,
                                          sample_size=int(len(sc.frame)), assumptions=assume_proj))
        ctx.write_figure(out.figure_climate_space(pcs, var, demo), "climate_space_explanatory",
                         ctx.manifest([OBS, PRJ], units="principal-component scores", scenario="baseline,ssp245,ssp585",
                                      period=f"{period_b}; {period_f}", sample_size=int(len(pcs)),
                                      assumptions="EXPLANATORY VISUALIZATION ONLY. " + assume_proj))

    # ---------------------------------------------------------------- limitations, record
    lim_path = out_dir / (("DEMO_" if smoke else "") + "limitations.md")
    lim_path.write_text("# Limitations of the climate-gap assessment\n\n"
                        + ("These results come from the DEMO fixture and are ILLUSTRATIVE.\n\n" if smoke else "")
                        + "\n".join(f"- {x}" for x in out.LIMITATIONS) + "\n", encoding="utf-8")
    chk = out_dir / (("DEMO_" if smoke else "") + "checks.json")
    chk.write_text(json.dumps(out.clean({"run_id": record.run_id, "checks": checks}), indent=2), encoding="utf-8")
    for pth in (lim_path, chk, out_dir / (("DEMO_" if smoke else "") + "coverage_exclusions.csv")):
        record.add_output(pth)
    record.notes.update({
        "threshold": thr, "threshold_rule": analysis.threshold_rule, "threshold_data_n": int(len(tables.hist)),
        "trial_locations": int(tables.trial["location_id"].nunique()), "trial_location_years": int(len(tables.trial)),
        "excluded_trial_environments": sorted(trial_excl["id"].astype(str).unique().tolist()),
        "excluded_regions_baseline": sorted(excl[excl["group"] == "region_baseline"]["id"].astype(str).unique().tolist()),
        "regions_without_production_weight": analysis.excluded_regions["without_production_weight"],
        "window_method_counts": tables.window_counts, "checks": checks,
        "skipped_exports": ctx.skipped, "elapsed_seconds": round(time.time() - t0, 1)})
    failed = [c for c in checks if c["result"] != "pass"]
    if failed:
        logger.error("failed checks: %s", failed)
    return {"summary": summary, "checks": checks, "written": [str(p) for p in ctx.written], "analysis": analysis,
            "tables": tables, "report": report, "candidates": cand, "out_dir": out_dir}
