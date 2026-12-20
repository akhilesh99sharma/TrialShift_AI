"""Study-region definition: county centroids, county selection and the point files.

Regions are U.S. counties. Centroids come from the U.S. Census Bureau Gazetteer counties file
(internal point, ``INTPTLAT``/``INTPTLONG``). Counties are selected by their published NASS
corn-for-grain production over the baseline years; when more than ``max_counties`` counties
publish, the top counties covering ``coverage_target`` of the summed production are kept and
the cutoff and coverage are returned so they can be recorded in the Decision_Log.

Nothing here imputes values: a county without a published production in any baseline year is
not a candidate. Weights renormalise over the included counties (done downstream).
"""
from __future__ import annotations

import io
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

import numpy as np
import pandas as pd

from .sources import fetch_to_raw, ingest_settings, write_parquet


def read_gazetteer(zip_path: Path) -> pd.DataFrame:
    """County table: fips, county_name, state, lat, lon, land_area_sqmi from the Gazetteer zip."""
    with zipfile.ZipFile(zip_path) as zf:
        name = next(n for n in zf.namelist() if n.lower().endswith(".txt"))
        with zf.open(name) as fh:
            raw = pd.read_csv(io.TextIOWrapper(fh, encoding="utf-8", errors="replace"),
                              sep="\t", dtype=str)
    raw.columns = [c.strip() for c in raw.columns]
    out = pd.DataFrame({
        "fips": raw["GEOID"].str.strip().str.zfill(5),  # noqa: param (FIPS zero-pad width)
        "county_name": raw["NAME"].str.strip(),
        "state": raw["USPS"].str.strip(),
        "lat": pd.to_numeric(raw["INTPTLAT"].str.strip(), errors="coerce"),
        "lon": pd.to_numeric(raw["INTPTLONG"].str.strip(), errors="coerce"),
        "land_area_sqmi": pd.to_numeric(raw["ALAND_SQMI"].str.strip(), errors="coerce"),
    })
    return out


def select_counties(nass: pd.DataFrame, gaz: pd.DataFrame, years: Tuple[int, int],
                    max_counties: int, coverage_target: float) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Counties to include and a summary of the selection.

    Mean production is the mean over the baseline years in which a value is published.
    Returns (selected table sorted by mean production, summary dict).
    """
    base = nass[nass["year"].between(*years) & nass["production_mg"].notna()
                & (nass["production_mg"] > 0)]
    agg = (base.groupby("fips").agg(mean_production_mg=("production_mg", "mean"),
                                    n_years_published=("year", "nunique"),
                                    mean_harvested_ha=("harvested_ha", "mean"))
           .reset_index())
    n_published = len(agg)
    merged = agg.merge(gaz[["fips", "lat", "lon"]], on="fips", how="left")
    no_centroid = merged[merged["lat"].isna() | merged["lon"].isna()]
    merged = merged.drop(no_centroid.index)
    merged = merged.sort_values(["mean_production_mg", "fips"], ascending=[False, True]).reset_index(drop=True)
    total = float(merged["mean_production_mg"].sum())
    merged["cum_share"] = merged["mean_production_mg"].cumsum() / total if total else np.nan
    cutoff_applied = len(merged) > int(max_counties)
    if cutoff_applied:
        k = int(np.searchsorted(merged["cum_share"].to_numpy(), coverage_target - 1e-12) + 1)
        selected = merged.iloc[:k].copy()
    else:
        selected = merged.copy()
    covered = float(selected["mean_production_mg"].sum() / total) if total else float("nan")
    summary = {
        "baseline_years": list(years),
        "counties_with_published_production": n_published,
        "counties_without_gazetteer_centroid": no_centroid["fips"].tolist(),
        "counties_considered": int(len(merged)),
        "max_counties_before_cutoff": int(max_counties),
        "cutoff_applied": bool(cutoff_applied),
        "coverage_target": float(coverage_target),
        "counties_selected": int(len(selected)),
        "coverage_of_published_production": covered,
        "min_mean_production_mg_selected": float(selected["mean_production_mg"].min()) if len(selected) else None,
        "production_basis": "mean over baseline years with a published value; counties not published are missing, not zero",
    }
    return selected, summary


def trial_points(envs: pd.DataFrame, decimals: int = 4) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Unique trial locations (rounded coordinates) and the Env -> point_id map.

    Environments without coordinates get no point (they are listed by the caller).
    """
    e = envs.dropna(subset=["lat", "lon"]).copy()
    e["point_id"] = [f"T_{la:.{decimals}f}_{lo:.{decimals}f}" for la, lo in zip(e["lat"], e["lon"])]
    pts = (e.groupby("point_id").agg(lat=("lat", "first"), lon=("lon", "first"),
                                     n_envs=("Env", "nunique")).reset_index())
    pts["kind"] = "trial"
    return pts, e[["Env", "point_id"]]


def county_points(selected: pd.DataFrame) -> pd.DataFrame:
    pts = pd.DataFrame({"point_id": "C_" + selected["fips"], "lat": selected["lat"].to_numpy(),
                        "lon": selected["lon"].to_numpy(), "kind": "county"})
    return pts.reset_index(drop=True)


def in_extent(points: pd.DataFrame, lat_range, lon_range) -> pd.Series:
    return points["lat"].between(*lat_range) & points["lon"].between(*lon_range)


def build_regions(cfg: Mapping[str, Any], raw_dir: Path, processed: Path, session: Any,
                  run_record: Any) -> Dict[str, Any]:
    """Fetch the Gazetteer, select counties and write the region and point files."""
    rs = ingest_settings(cfg, "regions")
    timeout = float(ingest_settings(cfg).get("request_timeout_s", 60))  # noqa: param (FIPS zero-pad width)
    dest = raw_dir / "census" / rs["gazetteer_url"].rsplit("/", 1)[-1]
    info = fetch_to_raw(rs["gazetteer_url"], dest, session, run_record, timeout)
    gaz = read_gazetteer(dest)
    nass = pd.read_parquet(processed / "nass_county_corn.parquet")
    base = cfg["climate_gap"]["baseline"]
    years = (int(base["period_start_year"]), int(base["period_end_year"]))
    selected, summary = select_counties(nass, gaz, years, int(rs["max_counties"]),
                                        float(rs["coverage_target"]))
    envs = pd.read_parquet(processed / "g2f_environments.parquet")
    tpts, env_map = trial_points(envs)
    cpts = county_points(selected)
    ws = ingest_settings(cfg, "weather")
    lat_r, lon_r = ws["lat_range"], ws["lon_range"]
    t_in = in_extent(tpts, lat_r, lon_r)
    c_in = in_extent(cpts, lat_r, lon_r)
    outside = {"trial_points_outside_daymet_extent": tpts.loc[~t_in, "point_id"].tolist(),
               "county_points_outside_daymet_extent": cpts.loc[~c_in, "point_id"].tolist()}
    weather_pts = pd.concat([tpts[t_in], cpts[c_in]], ignore_index=True)[["point_id", "lat", "lon", "kind"]]
    proj_pts = pd.concat([cpts, tpts], ignore_index=True)[["point_id", "lat", "lon", "kind"]]
    write_parquet(gaz, processed / "county_centroids.parquet", run_record)
    write_parquet(selected.drop(columns=["cum_share"]).assign(
        cum_share=selected["cum_share"]), processed / "study_counties.parquet", run_record)
    write_parquet(env_map, processed / "g2f_env_point_map.parquet", run_record)
    for name, df in (("points_weather", weather_pts), ("points_projection", proj_pts)):
        p = processed / f"{name}.csv"
        df.to_csv(p, index=False, encoding="utf-8", lineterminator="\n")
        run_record.add_output(p)
    summary.update({
        "gazetteer_url": rs["gazetteer_url"], "gazetteer_sha256": info.get("sha256"),
        "gazetteer_rows": int(len(gaz)),
        "trial_locations": int(len(tpts)), "trial_envs_without_coordinates":
            sorted(set(envs["Env"]) - set(env_map["Env"])),
        "weather_points": int(len(weather_pts)), "projection_points": int(len(proj_pts)),
        **outside})
    return summary
