"""Input tables for the climate-gap run (real data and the DEMO fixture).

Both loaders return the same ``GapInputs`` so the analysis code does not know which it got.
Nothing here computes a result. Trial records (plots, hybrids, yields) are never loaded:
the gap analysis needs only environments (location, year, coordinates, planting date).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd

TREATMENT_DELTA = "delta"      # Daymet baseline + (LOCA2 future - LOCA2 historical)
TREATMENT_DIRECT = "direct"    # projected table already on the baseline scale (DEMO only)
MONTHLY = ["tmax_mean", "tmin_mean", "precip_total"]


@dataclass
class GapInputs:
    is_demo: bool
    #: env_id, location_id (NaN when the environment has no weather point), year, lat, lon,
    #: planting_date
    trial_envs: pd.DataFrame
    #: env_id, year, month, tmax_mean, tmin_mean, precip_total, n_days
    trial_monthly: pd.DataFrame
    #: region_id, region_name, state, lat, lon, production_mg (NaN = not published)
    regions: pd.DataFrame
    #: region_id, year, month, tmax_mean, tmin_mean, precip_total, n_days (baseline years)
    region_monthly: pd.DataFrame
    #: region_id, model, scenario, year, month, tmax_mean, tmin_mean, precip_total or None
    projections: Optional[pd.DataFrame]
    projection_treatment: str
    sources: Dict[str, Any] = field(default_factory=dict)


def _paths(root: Path) -> Dict[str, Path]:
    d = root / "data" / "processed"
    return {
        "weather": d / "weather_monthly.parquet",
        "projection": d / "projection_monthly.parquet",
        "nass": d / "nass_county_corn.parquet",
        "envs": d / "g2f_environments.parquet",
        "point_map": d / "g2f_env_point_map.parquet",
        "counties": d / "study_counties.parquet",
        "centroids": d / "county_centroids.parquet",
    }


def real_input_paths(root: Path) -> Dict[str, Path]:
    """Files the full run reads (registered as run inputs)."""
    return _paths(Path(root))


def load_real(root: Path, baseline_years: tuple[int, int] = (1995, 2014)) -> GapInputs:
    """Daymet trial and county weather, LOCA2 county projections, NASS weights, G2F environments.

    A missing projection or NASS file does not stop the load: ``projections`` is None or the
    production column is all NaN, and the caller runs in reduced-coverage mode.
    """
    root = Path(root)
    p = _paths(root)
    sources: Dict[str, Any] = {}
    for need in ("weather", "envs", "point_map", "counties"):
        if not p[need].is_file():
            raise FileNotFoundError(f"required input missing: {p[need]}")

    weather = pd.read_parquet(p["weather"])
    envs = pd.read_parquet(p["envs"])
    pmap = pd.read_parquet(p["point_map"])
    counties = pd.read_parquet(p["counties"])
    cent = pd.read_parquet(p["centroids"]) if p["centroids"].is_file() else None

    trial_env = envs.rename(columns={"Env": "env_id", "Year": "year"})[
        ["env_id", "year", "lat", "lon", "planting_date"]].merge(
        pmap.rename(columns={"Env": "env_id", "point_id": "location_id"}), on="env_id", how="left")
    trial_env["year"] = trial_env["year"].astype(int)
    tw = weather[weather["point_id"].str.startswith("T_")]
    trial_monthly = (trial_env.dropna(subset=["location_id"])[["env_id", "location_id"]]
                     .merge(tw, left_on="location_id", right_on="point_id", how="inner")
                     .drop(columns=["location_id", "point_id"]))
    trial_env = trial_env[["env_id", "location_id", "year", "lat", "lon", "planting_date"]]

    regions = counties[["fips", "lat", "lon"]].rename(columns={"fips": "region_id"}).copy()
    if cent is not None:
        names = cent[["fips", "county_name", "state"]].rename(
            columns={"fips": "region_id", "county_name": "region_name"})
        regions = regions.merge(names, on="region_id", how="left")
    else:
        regions["region_name"], regions["state"] = None, None
    prod = pd.Series(dtype=float)
    if p["nass"].is_file():
        n = pd.read_parquet(p["nass"])
        b = n[n["year"].between(*baseline_years)]
        # Mean over the baseline years with a published value; unpublished stays missing.
        prod = b.dropna(subset=["production_mg"]).groupby("fips")["production_mg"].mean()
        sources["nass_file"] = str(p["nass"])
    regions["production_mg"] = regions["region_id"].map(prod)
    regions = regions[["region_id", "region_name", "state", "lat", "lon", "production_mg"]]

    cw = weather[weather["point_id"].str.startswith("C_")].copy()
    cw["region_id"] = cw["point_id"].str[2:]
    region_monthly = cw[cw["region_id"].isin(regions["region_id"])
                        & cw["year"].between(*baseline_years)].drop(columns=["point_id"])

    projections = None
    if p["projection"].is_file():
        pr = pd.read_parquet(p["projection"])
        pr["region_id"] = pr["point_id"].str[2:]
        projections = pr.drop(columns=["point_id"])
        sources["projection_file"] = str(p["projection"])
    sources.update(weather_file=str(p["weather"]), environments_file=str(p["envs"]),
                   point_map_file=str(p["point_map"]), counties_file=str(p["counties"]))
    return GapInputs(False, trial_env, trial_monthly, regions, region_monthly, projections,
                     TREATMENT_DELTA, sources)


def load_demo(path: Optional[Path] = None) -> GapInputs:
    """The synthetic DEMO fixture. Every value is invented; results are ILLUSTRATIVE."""
    from trialshift.ingest.demo import load_demo as _load

    d = _load(path)
    env = d["environments"].rename(columns={"location_year": "env_id", "location": "location_id"})
    env = env[["env_id", "location_id", "year", "lat", "lon", "planting_date"]].copy()
    env["planting_date"] = pd.to_datetime(env["planting_date"])
    tm = env[["env_id", "location_id"]].merge(
        d["climate_trials"].rename(columns={"location": "location_id"}), on="location_id")
    tm = tm.drop(columns=["location_id"])
    tm["n_days"] = pd.to_datetime(dict(year=tm["year"], month=tm["month"], day=1)).dt.days_in_month

    w = d["region_weights"]
    regions = pd.DataFrame({"region_id": w["region_id"], "region_name": w["region_id"],
                            "state": "DEMO", "lat": w["lat"], "lon": w["lon"],
                            "production_mg": w["production_mg"]})
    rm = d["climate_regions"].copy()
    rm["n_days"] = pd.to_datetime(dict(year=rm["year"], month=rm["month"], day=1)).dt.days_in_month
    return GapInputs(True, env, tm, regions, rm, d["climate_projections"].copy(),
                     TREATMENT_DIRECT, {"fixture": "tests/fixtures/demo"})
