"""County climate profile and county maize production exports for the Showcase (task 26.1, M5g; Requirement 28.3, 28.4).

Aggregate county-level values only. Nothing here is a new analysis result: the season covariates are the ones the
climate-gap run used. They are rebuilt with the pipeline's own ``gap.pipeline.build_tables`` (same code, same
``configs/climate_gap.yaml``, same processed monthly tables ``weather_monthly.parquet`` and
``projection_monthly.parquet``), because the run keeps the county covariate tables in memory and does not write
them. No raw file is read and no G2F record-level column is read or written.

Definitions, copied from the pipeline (``gap/pipeline.py``):

* Observed season climate = the county's Daymet climatology: the mean over the baseline years (1995-2014) of the
  fixed-calendar season covariates (1 May to 30 September).
* Projected change for one pathway and model = the projected climatology (Daymet baseline after a per-county,
  per-calendar-month LOCA2 delta: additive for temperature, a ratio for precipitation) minus the observed
  climatology, as a season-level difference. The export holds the mean of that difference across the climate
  models. Precipitation change is a difference in mm (the ratio is applied month by month inside the pipeline).
* Production = the NASS corn-for-grain production (bushels) mean over the baseline years with a published value,
  and the Production_Weight the climate-gap run exported (``coverage_observed.csv``), copied unchanged.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

import numpy as np
import pandas as pd

from trialshift.export.evidence import EvidenceLabel, combine, enforce_wording
from trialshift.export.manifest import Manifest, utc_now_iso
from trialshift.export.writer import ExportWriter

FIPS_WIDTH = 5
GAP_DIR = "climate_gap"
PROFILE_NAME = "county_climate_profile"
PRODUCTION_NAME = "county_production"
PATHWAYS = ("ssp245", "ssp585")
COVARIATES = ("tmax_mean", "tmin_mean", "precip_total", "gdd_monthly_approx")
COVARIATE_UNITS = {
    "tmax_mean": "degC",
    "tmin_mean": "degC",
    "precip_total": "mm per season",
    "gdd_monthly_approx": "degC-days per season",
}
DELTA_UNITS = {
    "tmax_mean": "degC",
    "tmin_mean": "degC",
    "precip_total": "mm per season",
    "gdd_monthly_approx": "degC-days per season",
}
PRODUCTION_UNIT = "bushels per year"
FORBIDDEN_COLUMN_NAMES = ("hybrid", "plot", "yield", "replicate", "block", "range", "pass", "env", "env_id",
                          "genotype", "stand_count", "date_planted", "plot_id", "record_id", "row_id",
                          "sample_id", "hybrid_id", "y_true", "y_pred", "field_location_plot")
NOT_EVALUATED = "not evaluated"
STATUS_COMPLETE = "computed"
STATUS_PARTIAL = "partial"

CLIMATE_DECIMALS = 4
PRODUCTION_DECIMALS = 2


class CountyProfileError(ValueError):
    """A county profile export cannot be built honestly."""


def delta_column(covariate: str, pathway: str) -> str:
    return f"delta_{covariate}_{pathway}"


def profile_columns() -> List[str]:
    cols = ["fips", "county_name", "state", *COVARIATES]
    for p in PATHWAYS:
        cols += [delta_column(c, p) for c in COVARIATES]
    cols += [f"n_models_{p}" for p in PATHWAYS]
    cols += ["evidence_observed", "evidence_change", "evidence_label", "status"]
    return cols


PRODUCTION_COLUMNS = ["fips", "county_name", "state", "production_bu_mean_annual", "n_years_published",
                      "production_weight_normalized", "status"]


def check_no_record_level(columns: Sequence[str], name: str) -> None:
    bad = [c for c in columns if c.lower() in FORBIDDEN_COLUMN_NAMES]
    if bad:
        raise CountyProfileError(f"{name}: record-level G2F fields {bad} must not be exported")


def _fips(v: Any) -> str:
    return str(v).strip().zfill(FIPS_WIDTH)


# --------------------------------------------------------------------------- pure table logic
def ensemble_delta(hist: pd.DataFrame, projected: Mapping[str, pd.DataFrame], pathway: str,
                   covariates: Sequence[str] = COVARIATES) -> pd.DataFrame:
    """Per county: mean over the climate models of (projected climatology - observed climatology).

    ``hist`` has ``region_id`` + covariates. ``projected`` maps ``model`` -> a table with ``region_id`` +
    covariates for this pathway. A county missing from a model's table (the pipeline excluded it) is left out of
    that model's mean; ``n_models`` counts the models that contributed. A county with no model gets NaN and
    ``n_models`` 0 (never zero change).
    """
    h = hist.set_index("region_id")[list(covariates)]
    parts = []
    for model in sorted(projected):
        p = projected[model].set_index("region_id")[list(covariates)]
        d = (p.reindex(h.index) - h)
        parts.append(d)
    if not parts:
        out = pd.DataFrame(np.nan, index=h.index, columns=list(covariates))
        out["n_models"] = 0
        return out.reset_index()
    stack = pd.concat(parts, keys=range(len(parts)))
    mean = stack.groupby(level=1).mean().reindex(h.index)
    n_models = pd.concat([x.notna().all(axis=1) for x in parts], axis=1).sum(axis=1).astype(int)
    mean["n_models"] = n_models
    mean.loc[mean["n_models"] == 0, list(covariates)] = np.nan
    return mean.reset_index()


def profile_frame(regions: pd.DataFrame, hist: pd.DataFrame,
                  scenarios: Mapping[str, Mapping[str, pd.DataFrame]],
                  covariates: Sequence[str] = COVARIATES) -> pd.DataFrame:
    """One row per county: observed season climate, ensemble-mean change for each pathway, counts and status.

    ``regions`` has ``region_id, region_name, state``. ``scenarios`` maps pathway -> {model: table}.
    """
    base = regions[["region_id", "region_name", "state"]].copy()
    base["region_id"] = base["region_id"].map(_fips)
    if base["region_id"].duplicated().any():
        raise CountyProfileError("duplicate county FIPS in the region table")
    h = hist.copy()
    h["region_id"] = h["region_id"].map(_fips)
    frame = base.merge(h[["region_id", *covariates]], on="region_id", how="left")
    for path in PATHWAYS:
        proj = {m: t.assign(region_id=t["region_id"].map(_fips)) for m, t in scenarios.get(path, {}).items()}
        d = ensemble_delta(h, proj, path, covariates)
        d = d.rename(columns={**{c: delta_column(c, path) for c in covariates}, "n_models": f"n_models_{path}"})
        frame = frame.merge(d, on="region_id", how="left")
        frame[f"n_models_{path}"] = frame[f"n_models_{path}"].fillna(0).astype(int)
    obs_ok = frame[list(covariates)].notna().all(axis=1)
    delta_cols = [delta_column(c, p) for p in PATHWAYS for c in covariates]
    any_delta = frame[delta_cols].notna().any(axis=1)
    all_delta = frame[delta_cols].notna().all(axis=1)
    obs_label = [EvidenceLabel.OBSERVED.value if ok else None for ok in obs_ok]
    chg_label = [EvidenceLabel.PROJECTED.value if ok else None for ok in any_delta]
    frame["evidence_observed"] = pd.Series(obs_label, index=frame.index, dtype=object)
    frame["evidence_change"] = pd.Series(chg_label, index=frame.index, dtype=object)
    frame["evidence_label"] = pd.Series(
        [combine([x for x in (o, c) if x]).value if (o or c) else None for o, c in zip(obs_label, chg_label)],
        index=frame.index, dtype=object)
    frame["status"] = np.where(obs_ok & all_delta, STATUS_COMPLETE,
                               np.where(obs_ok | any_delta, STATUS_PARTIAL, NOT_EVALUATED))
    frame = frame.rename(columns={"region_id": "fips", "region_name": "county_name"})
    for c in (*covariates, *delta_cols):
        frame[c] = frame[c].round(CLIMATE_DECIMALS)
    return frame[profile_columns()].sort_values("fips").reset_index(drop=True)


def production_frame(regions: pd.DataFrame, nass: pd.DataFrame, weights: pd.DataFrame,
                     start_year: int, end_year: int) -> pd.DataFrame:
    """One row per county: mean annual production over the baseline years (published years only) and the weight.

    ``nass`` has ``fips, year, production_bu`` (county-year). ``weights`` has ``region_id`` and
    ``production_weight_normalized`` (the climate-gap export, copied unchanged). A county without a published
    value keeps null (never zero).
    """
    b = nass[nass["year"].between(start_year, end_year)].dropna(subset=["production_bu"]).copy()
    b["fips"] = b["fips"].map(_fips)
    g = b.groupby("fips")["production_bu"]
    prod = pd.DataFrame({"production_bu_mean_annual": g.mean(), "n_years_published": g.size()})
    base = regions[["region_id", "region_name", "state"]].rename(
        columns={"region_id": "fips", "region_name": "county_name"}).copy()
    base["fips"] = base["fips"].map(_fips)
    w = weights[["region_id", "production_weight_normalized"]].copy()
    w["fips"] = w["region_id"].map(_fips)
    out = base.merge(prod, left_on="fips", right_index=True, how="left").merge(
        w[["fips", "production_weight_normalized"]], on="fips", how="left")
    out["n_years_published"] = out["n_years_published"].fillna(0).astype(int)
    out["production_bu_mean_annual"] = out["production_bu_mean_annual"].round(PRODUCTION_DECIMALS)
    have = out["production_bu_mean_annual"].notna() & out["production_weight_normalized"].notna()
    some = out["production_bu_mean_annual"].notna() | out["production_weight_normalized"].notna()
    out["status"] = np.where(have, STATUS_COMPLETE, np.where(some, STATUS_PARTIAL, NOT_EVALUATED))
    return out[PRODUCTION_COLUMNS].sort_values("fips").reset_index(drop=True)


def to_records(frame: pd.DataFrame) -> List[Dict[str, Any]]:
    """Plain Python records; missing values become None (written as an empty CSV cell, never as zero)."""
    out = []
    for row in frame.to_dict(orient="records"):
        clean = {}
        for k, v in row.items():
            if v is None or (isinstance(v, float) and np.isnan(v)) or v is pd.NA:
                clean[k] = None
            elif hasattr(v, "item"):
                clean[k] = v.item()
            else:
                clean[k] = v
        out.append(clean)
    return out


# --------------------------------------------------------------------------- units text
def profile_units(window: str, base_temp: float, cap_temp: float) -> str:
    cov = "; ".join(f"{c} {u}" for c, u in COVARIATE_UNITS.items())
    delta = "; ".join(f"delta_<variable>_<pathway> for {c} in {u}" for c, u in DELTA_UNITS.items())
    return (f"Observed season climate (season {window}, mean of the baseline years): {cov}. "
            f"gdd_monthly_approx is a monthly-mean approximation with base {base_temp:g} degC and cap {cap_temp:g} degC. "
            f"Projected change (2041-2060 minus the baseline, mean across climate models): {delta}. "
            "n_models_<pathway> counts the climate models averaged (dimensionless).")


def production_units() -> str:
    return (f"production_bu_mean_annual in {PRODUCTION_UNIT} (USDA NASS corn for grain, mean over the baseline years "
            "with a published value); n_years_published in years; production_weight_normalized dimensionless "
            "(weights sum to 1 over the counties with a published value)")


# --------------------------------------------------------------------------- driver
def load_processed(root: Path, cfg: Mapping[str, Any]):
    """Pipeline inputs, tables and the baseline years, reusing the climate-gap loaders unchanged."""
    from trialshift.features import baseline as bl
    from trialshift.gap import inputs as gi
    from trialshift.gap import pipeline as pl

    spec = bl.baseline_spec(cfg)
    inp = gi.load_real(Path(root), (spec.start_year, spec.end_year))
    tables = pl.build_tables(inp, cfg, with_scenarios=True)
    return spec, inp, tables


def missing_inputs(root: Path) -> List[str]:
    """Processed tables the profile needs that are not on disk (reported, never guessed)."""
    from trialshift.gap import inputs as gi

    p = gi.real_input_paths(Path(root))
    need = ("weather", "counties", "projection", "nass")
    return [str(p[k].as_posix()) for k in need if not p[k].is_file()]


def _manifest_of(path: Path) -> Dict[str, Any]:
    return json.loads(Path(path).with_name(Path(path).stem + ".manifest.json").read_text(encoding="utf-8"))


def build_profile_exports(root: Path, out_dir: Path, run_record: Any, cfg: Mapping[str, Any],
                          weights_path: Optional[Path] = None) -> Dict[str, Any]:
    """Write ``county_climate_profile.csv`` and ``county_production.csv`` (each with a manifest) under outputs/climate_gap.

    ``root`` is the repository root, ``out_dir`` the outputs root that holds ``run_records/``.
    """
    root, out_dir = Path(root), Path(out_dir)
    gap_dir = out_dir / GAP_DIR
    weights_path = weights_path or gap_dir / "coverage_observed.csv"
    parent = _manifest_of(weights_path)
    missing = missing_inputs(root)
    limitations_missing: List[str] = []
    if missing:
        limitations_missing.append(f"Processed tables not available and therefore not exported: {', '.join(missing)}.")

    from trialshift.gap import inputs as gi

    window = (f"{cfg['season_window']['fallback_start_mmdd']} to {cfg['season_window']['fallback_end_mmdd']} "
              "(month-day, fixed calendar window used for every county)")
    gdd = cfg["covariate_notes"]["gdd_monthly_approx"]
    writer = ExportWriter(out_dir)
    weights = pd.read_csv(weights_path, dtype={"region_id": str})
    written: List[Path] = []
    summary: Dict[str, Any] = {"missing_inputs": missing}

    nass_path = gi.real_input_paths(root)["nass"]
    run_record.add_input(weights_path)

    # ---- profile
    if any(Path(p).name in ("weather_monthly.parquet", "study_counties.parquet", "projection_monthly.parquet")
           for p in missing):
        summary["profile"] = "not written: a processed climate table is missing"
    else:
        spec, inp, tables = load_processed(root, cfg)
        for p in gi.real_input_paths(root).values():
            if Path(p).is_file():
                run_record.add_input(p)
        scen: Dict[str, Dict[str, pd.DataFrame]] = {}
        for (path_, model), t in tables.scenarios.items():
            scen.setdefault(path_, {})[model] = t
        regions = weights[["region_id", "region_name", "state"]]
        frame = profile_frame(regions, tables.hist, scen)
        check_no_record_level(list(frame.columns), PROFILE_NAME)
        models = sorted({m for v in scen.values() for m in v})
        notes = []
        if not scen:
            notes.append("No projected covariate table is available, so the projected change columns are empty.")
        evidence = combine([x for x in frame["evidence_label"].dropna().unique()] or ["OBSERVED"]).value
        assumptions = (
            f"Observed season climate is the mean over the baseline years {spec.start_year}-{spec.end_year} of the "
            f"Daymet season covariates, season window {window}. Projected change is the 2041-2060 climatology "
            f"(Daymet baseline plus the LOCA2 change per county and calendar month: additive for temperature, a "
            f"ratio for precipitation) minus the baseline, as a season-level difference, averaged across the "
            f"climate models {', '.join(models)} (equal weights; n_models_<pathway> counts them). The covariate "
            f"tables are rebuilt with the climate-gap pipeline's own build_tables from data/processed monthly "
            f"tables, because the run does not write them; counties and names are those of "
            f"outputs/climate_gap/coverage_observed.csv (run {parent['run_id']}). A county the pipeline excluded "
            f"keeps a null (never zero). Values are rounded to {CLIMATE_DECIMALS} decimals. "
            f"gdd_monthly_approx: base {gdd['base_temp_c']:g} degC, cap {gdd['cap_temp_c']:g} degC. "
            "No G2F record-level field is read or written.")
        limitations = " ".join([
            parent.get("limitations") or "",
            "County values describe the county's Census internal point, not its cropland.",
            "Change columns are scenario differences between two climatologies, not forecasts.",
            *notes, *limitations_missing]).strip()
        enforce_wording(f"{assumptions} {limitations}", evidence)
        m = Manifest(run_id=run_record.run_id, generated_at=utc_now_iso(),
                     source="TrialShift AI county climate profile (Daymet V4 R1 observed season climate, LOCA2 "
                            "projected change; aggregate county values from data/processed)",
                     data_version=parent["data_version"], evidence_type=evidence,
                     units=profile_units(window, float(gdd["base_temp_c"]), float(gdd["cap_temp_c"])),
                     scenario="baseline; ssp245; ssp585 (ensemble mean of " + ", ".join(models) + ")",
                     period=f"{spec.start_year}-{spec.end_year}; 2041-2060", split=None, sample_size=len(frame),
                     assumptions=assumptions, limitations=limitations, status="computed")
        path = gap_dir / f"{PROFILE_NAME}.csv"
        paths = writer.write(to_records(frame), m, path, is_metric=True, source_path=weights_path)
        written += list(paths)
        summary["profile"] = {"path": str(paths[0]), "rows": len(frame), "bytes": paths[0].stat().st_size,
                              "evidence_type": evidence, "status_counts": frame["status"].value_counts().to_dict(),
                              "null_cells": int(frame[profile_columns()[3:-4]].isna().sum().sum())}

    # ---- production
    if not nass_path.is_file():
        summary["production"] = f"not written: {nass_path.as_posix()} is missing"
    else:
        from trialshift.features import baseline as bl

        spec = bl.baseline_spec(cfg)
        nass = pd.read_parquet(nass_path)
        run_record.add_input(nass_path)
        regions = weights[["region_id", "region_name", "state"]]
        frame = production_frame(regions, nass, weights, int(spec.start_year), int(spec.end_year))
        check_no_record_level(list(frame.columns), PRODUCTION_NAME)
        assumptions = (
            f"production_bu_mean_annual is the mean of the USDA NASS Quick Stats corn-for-grain county production "
            f"(bushels, table data/processed/nass_county_corn.parquet) over the baseline years {spec.start_year}-"
            f"{spec.end_year} with a published value; n_years_published counts those years. "
            f"production_weight_normalized is copied unchanged from outputs/climate_gap/coverage_observed.csv "
            f"(run {parent['run_id']}), the Production_Weight the climate-gap run used (mean 1995-2014 production "
            "normalized to sum to 1 over the counties in the study set). A county without a published value keeps a "
            f"null (never zero). Mean production rounded to {PRODUCTION_DECIMALS} decimals. No monetary value is "
            "computed or exported.")
        limitations = (
            "Counties below the NASS publication threshold have no value, and missing is not zero. Production is "
            "the NASS county estimate of corn for grain only; it is not suitability, and future cropping patterns "
            "are not modeled. " + " ".join(limitations_missing)).strip()
        enforce_wording(f"{assumptions} {limitations}", "OBSERVED")
        m = Manifest(run_id=run_record.run_id, generated_at=utc_now_iso(),
                     source="TrialShift AI county maize production (USDA NASS Quick Stats corn for grain, county; "
                            "Production_Weight from the climate-gap run)",
                     data_version=parent["data_version"], evidence_type="OBSERVED", units=production_units(),
                     scenario="baseline", period=f"{spec.start_year}-{spec.end_year}", split=None,
                     sample_size=len(frame), assumptions=assumptions, limitations=limitations, status="computed")
        path = gap_dir / f"{PRODUCTION_NAME}.csv"
        paths = writer.write(to_records(frame), m, path, is_metric=True, source_path=weights_path)
        written += list(paths)
        summary["production"] = {"path": str(paths[0]), "rows": len(frame), "bytes": paths[0].stat().st_size,
                                 "evidence_type": "OBSERVED", "status_counts": frame["status"].value_counts().to_dict()}
    for p in written:
        run_record.add_output(p)
    summary["written"] = [str(p) for p in written]
    return summary
