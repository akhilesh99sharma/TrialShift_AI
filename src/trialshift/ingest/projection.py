"""Projection adapter: LOCA2 monthly gridded files (tasmax, tasmin, pr).

Two file kinds are used (gate ``data_readiness_download``, decision D-008):
* temperature (``tasmax``, ``tasmin``): the small county-average monthly files
  (``*.monthly.US_county_avg.nc``, 5 to 10 MB). Values are county means keyed by FIPS code.
* precipitation (``pr``): the full-grid monthly files (0.6 to 1.4 GB each), downloaded one at a
  time and reduced to the county centroid by nearest-grid-cell lookup. The reduction opens each
  NetCDF lazily with xarray and reads the time axis in blocks, so a whole grid is never held in
  memory. No county-average precipitation file exists in the LOCA2 directories.
Only county points (``C_<fips>``) are extracted; trial locations have no projected temperature. Output is monthly ``tmax_mean`` (degC), ``tmin_mean`` (degC) and
``precip_total`` (mm per month) per ``point_id``, ``model``, ``scenario``, ``year``,
``month``: the schema consumed by ``features.covariates.compute``.

Projections are scenarios, not forecasts. Unit conversion is explicit and unknown units
raise an error instead of being guessed (unit attributes were unverified at 2.3).
"""
from __future__ import annotations

import re
from functools import reduce
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from .sources import (SourceAdapter, SourceResult, STATUS_OK, SourceAccessError, fetch_to_raw,
                      filter_listing, ingest_settings, list_links, raw_file_info, write_parquet)
from .weather import load_points, fetch_with_retry

KELVIN_OFFSET = 273.15
SECONDS_PER_DAY = 86400.0
LON_WRAP_THRESHOLD = 180
LON_FULL_CIRCLE = 360.0

VAR_COLUMNS = {"tasmax": "tmax_mean", "tasmin": "tmin_mean", "pr": "precip_total"}
TIME_BLOCK = 120   # months read per block
MAX_GRID_DISTANCE_DEG = 0.2

_YEARS_RE = re.compile(r"\.(\d{4})-(\d{4})\.")


def file_year_range(name: str) -> Optional[Tuple[int, int]]:
    m = _YEARS_RE.search(name)
    return (int(m.group(1)), int(m.group(2))) if m else None


NOLEAP_DAYS = np.array([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])
COUNTY_VAR_COLUMN = {"tasmax": "tasmax_tavg", "tasmin": "tasmin_tavg"}
KELVIN_RANGE = (200.0, 340.0)
MISSING_FLAG = 1e19
def region_fips(names: Sequence[str]) -> List[Optional[str]]:
    """FIPS code from LOCA2 county region names such as 'US01001 AL Autauga'."""
    out: List[Optional[str]] = []
    for n in names:
        m = re.match(r"^US(\d{5})\b", str(n).strip())
        out.append(m.group(1) if m else None)
    return out
def county_temperature_to_degc(values: np.ndarray, declared_units: str, history: str) -> np.ndarray:
    """Kelvin to degC for the county-average files.
    The files declare units '1' (no unit). The processing history says the variable was processed
    as ``tmax@degK``; the conversion is applied only when that marker (or a Kelvin unit) is present
    and the median value is a plausible Kelvin temperature. Otherwise the unit is unknown: raise.
    """
    u = (declared_units or "").strip().lower()
    vals = np.asarray(values, dtype=float)
    good = np.isfinite(vals) & (np.abs(vals) < MISSING_FLAG)
    if u in ("k", "kelvin", "degk", "deg_k") or "@degk" in (history or "").lower():
        if good.any() and KELVIN_RANGE[0] < float(np.median(vals[good])) < KELVIN_RANGE[1]:
            return np.where(good, vals - KELVIN_OFFSET, np.nan)
    raise SourceAccessError(f"county temperature units not established (declared '{declared_units}')")
def extract_county(path: Path, var: str, fips: Sequence[str], years: Tuple[int, int]
                   ) -> pd.DataFrame:
    """County-average monthly ``var`` (degC) for ``fips`` within ``years``; long format.
    Columns: point_id ('C_<fips>'), year, month, value. Counties absent from the file are listed
    in ``attrs['missing_fips']``.
    """
    import xarray as xr
    with xr.open_dataset(path, engine="netcdf4", decode_times=True) as ds:
        name = COUNTY_VAR_COLUMN[var]
        if name not in ds:
            raise SourceAccessError(f"variable '{name}' not found in {Path(path).name}")
        codes = region_fips([b"".join(r).decode("utf-8", "replace").strip("\x00 ")
                             for r in ds["region_name"].values])
        index = {c: i for i, c in enumerate(codes) if c}
        wanted = [f for f in fips if f in index]
        yrs_all = ds["time"].dt.year.values
        mos_all = ds["time"].dt.month.values
        tsel = np.flatnonzero((yrs_all >= years[0]) & (yrs_all <= years[1]))
        raw = ds[name].isel(time=tsel, region=[index[f] for f in wanted]).values.astype(float)
        vals = county_temperature_to_degc(raw, str(ds[name].attrs.get("units", "")),
                                          str(ds[name].attrs.get("history", ""))
                                          + str(ds.attrs.get("history", "")))
        yr, mo = yrs_all[tsel], mos_all[tsel]
    out = pd.DataFrame({
        "point_id": np.tile(["C_" + f for f in wanted], len(tsel)),
        "year": np.repeat(yr, len(wanted)), "month": np.repeat(mo, len(wanted)),
        "value": vals.reshape(-1)})
    out.attrs["missing_fips"] = [f for f in fips if f not in index]
    return out
def select_files(names: Sequence[str], regex: str, exclude: str,
                 years: Tuple[int, int]) -> List[str]:
    """Monthly files whose year range overlaps ``years`` (county-average files excluded)."""
    picked = filter_listing(names, [regex], [exclude] if exclude else [])
    out = []
    for n in picked:
        rng = file_year_range(n)
        if rng and rng[0] <= years[1] and rng[1] >= years[0]:
            out.append(n)
    return out


def convert_units(values: np.ndarray, var: str, units: str, days_in_month: np.ndarray) -> np.ndarray:
    """To degC for temperature and mm per month for precipitation; unknown units raise."""
    u = (units or "").strip().lower().replace(" ", "")
    if var in ("tasmax", "tasmin"):
        if u in ("k", "kelvin"):
            return values - KELVIN_OFFSET
        if u in ("degc", "degree_c", "degrees_c", "celsius", "c", "degree_celsius"):
            return values
    elif var == "pr":
        if u in ("kgm-2s-1", "kgm^-2s^-1", "kg/m2/s", "kgm-2/s", "mms-1", "mm/s"):
            return values * SECONDS_PER_DAY * days_in_month
        if u in ("mm/day", "mmd-1", "mmday-1", "mm/d"):
            return values * days_in_month
        if u in ("mm", "mm/month", "mmmonth-1", "kgm-2"):
            return values
    raise SourceAccessError(f"unrecognised units '{units}' for variable '{var}'")


def _coord_name(ds: Any, options: Sequence[str]) -> str:
    for o in options:
        if o in ds.coords or o in ds.dims:
            return o
    raise SourceAccessError(f"NetCDF file has none of the coordinates {list(options)}")


def extract_points(path: Path, var: str, points: pd.DataFrame, years: Tuple[int, int],
                   max_distance_deg: float = MAX_GRID_DISTANCE_DEG, block: int = TIME_BLOCK
                   ) -> pd.DataFrame:
    """Monthly values of ``var`` at ``points`` within ``years``; long format.

    Columns: point_id, year, month, value. Points farther than ``max_distance_deg`` from the
    nearest grid cell are omitted (the frame's ``attrs['far_points']`` lists them).
    """
    import xarray as xr

    with xr.open_dataset(path, engine="netcdf4", decode_times=True, chunks=None) as ds:
        # LOCA2 monthly files name the variable '<var>_tavg' (e.g. 'pr_tavg'); verified 2026-12-02.
        vname = next((v for v in (var, f"{var}_tavg") if v in ds), None)
        if vname is None:
            raise SourceAccessError(f"variable '{var}' not found in {Path(path).name}")
        da = ds[vname]
        noleap = str(ds["time"].attrs.get("calendar_type", "")).lower() in ("noleap", "365_day")
        lat_n = _coord_name(ds, ("lat", "latitude"))
        lon_n = _coord_name(ds, ("lon", "longitude"))
        units = str(da.attrs.get("units", ""))
        grid_lat = np.asarray(ds[lat_n].values, dtype=float)
        grid_lon = np.asarray(ds[lon_n].values, dtype=float)
        lons = points["lon"].to_numpy(dtype=float)
        if np.nanmax(grid_lon) > LON_WRAP_THRESHOLD:
            lons = lons % LON_FULL_CIRCLE
        lats = points["lat"].to_numpy(dtype=float)
        ilat = np.abs(grid_lat[None, :] - lats[:, None]).argmin(axis=1)
        dlon = np.abs(grid_lon[None, :] - lons[:, None])
        if np.nanmax(grid_lon) > LON_WRAP_THRESHOLD:
            dlon = np.minimum(dlon, LON_FULL_CIRCLE - dlon)
        ilon = dlon.argmin(axis=1)
        dist = np.maximum(np.abs(grid_lat[ilat] - lats), dlon[np.arange(len(lons)), ilon])
        near = dist <= max_distance_deg
        idx = np.flatnonzero(near)
        years_all = ds["time"].dt.year.values
        tsel = np.flatnonzero((years_all >= years[0]) & (years_all <= years[1]))
        frames: List[pd.DataFrame] = []
        if len(idx) and len(tsel):
            la = xr.DataArray(ilat[idx], dims="point")
            lo = xr.DataArray(ilon[idx], dims="point")
            for s in range(0, len(tsel), block):
                ti = tsel[s:s + block]
                part = da.isel(time=ti).isel({lat_n: la, lon_n: lo}).load()
                tm = part["time"]
                if noleap:   # LOCA2 uses a 365-day calendar: February always has 28 days
                    dim = NOLEAP_DAYS[tm.dt.month.values - 1].astype(float)
                else:
                    dim = tm.dt.days_in_month.values.astype(float)
                vals = convert_units(part.transpose("time", "point").values.astype(float), var,
                                     units, dim[:, None])
                yr = tm.dt.year.values
                mo = tm.dt.month.values
                frames.append(pd.DataFrame({
                    "point_id": np.tile(points["point_id"].to_numpy()[idx], len(ti)),
                    "year": np.repeat(yr, len(idx)),
                    "month": np.repeat(mo, len(idx)),
                    "value": vals.reshape(-1),
                }))
    out = (pd.concat(frames, ignore_index=True) if frames
           else pd.DataFrame(columns=["point_id", "year", "month", "value"]))
    out.attrs["far_points"] = points["point_id"].to_numpy()[~near].tolist()
    out.attrs["units"] = units
    return out


class ProjectionAdapter(SourceAdapter):
    name = "projection"
    config_key = "climate_projection"
    description = ("LOCA2 monthly tasmax/tasmin/pr from anonymous HTTPS, reduced to point values "
                   "per model, scenario, year and month without loading full grids")

    def outputs(self) -> Sequence[str]:
        return ("data/processed/projection_monthly.parquet",)

    def _fetch(self, cfg: Mapping[str, Any], raw_dir: Path, run_record: Any, session: Any,
               out_dir: Path) -> SourceResult:
        ps = ingest_settings(cfg, "projection")
        sc = cfg["climate_gap"]["scenarios"]
        timeout = float(ingest_settings(cfg).get("request_timeout_s", 60))  # noqa: param (fallback; value lives in configs/data_sources.yaml)
        base = ps["base_url"] if ps["base_url"].endswith("/") else ps["base_url"] + "/"
        pts_all = load_points(ps)
        if pts_all.empty:
            raise SourceAccessError("no points configured for projection extraction")
        is_county = pts_all["point_id"].str.startswith("C_")
        pts = pts_all[is_county].reset_index(drop=True)
        if pts.empty:
            raise SourceAccessError("no county points for projection extraction")
        fips = [p[2:] for p in pts["point_id"]]
        county_vars = list(ps.get("county_variables", ["tasmax", "tasmin"]))
        retries, backoff = int(ps.get("retries", 5)), float(ps.get("backoff_s", 10.0))  # noqa: param (fallback; value lives in configs/data_sources.yaml)
        log = run_record.get_logger() if run_record is not None else None
        hist = tuple(ps["historical_years"])
        fut = (int(sc["period_start_year"]), int(sc["period_end_year"]))
        combos = [(ps["scenarios_historical"], hist)] + [(p, fut) for p in sc["pathways"]]
        result = SourceResult(
            source="projection", status=STATUS_OK,
            subset={"models": list(sc["climate_models"]), "scenarios": [c[0] for c in combos],
                    "years": {c[0]: list(c[1]) for c in combos}, "n_points": int(len(pts)),
                    "variables": list(ps["variables"]), "resolution": "monthly",
                    "temperature": "county-average monthly files (county mean, degC)",
                    "precipitation": "full-grid monthly files, nearest 1/16 degree cell to the county centroid (mm per month)",
                    "pr_units_declared": {}})
        result.dropped.append({"reason": "trial locations have no projected temperature "
                                         "(county-average files only)",
                               "points": int((~is_county).sum())})
        tables: List[pd.DataFrame] = []
        for model in sc["climate_models"]:
            run = sc.get("model_runs", {}).get(model, "r1i1p1f1")
            for scen, yrs in combos:
                per_var: Dict[str, pd.DataFrame] = {}
                for var in ps["variables"]:
                    url = f"{base}{model}/{ps['resolution_dir']}/{run}/{scen}/{var}/"
                    names = [n for n in list_links(session, url, timeout) if not n.endswith("/")]
                    cty = var in county_vars
                    files = select_files(names, ps["county_regex"] if cty else ps["file_regex"],
                                         "" if cty else ps.get("exclude_regex", ""), yrs)
                    if not files:
                        result.dropped.append({"model": model, "scenario": scen, "variable": var,
                                               "reason": f"no monthly file overlaps {yrs}"})
                        break
                    parts = []
                    is_cty = var in county_vars
                    for fn in files:
                        dest = raw_dir / "loca2" / model / scen / (f"{var}_county" if is_cty else var) / fn
                        if log is not None:
                            log.info("LOCA2 %s %s %s %s", model, scen, var, fn)
                        info = fetch_with_retry(url + fn, dest, session, run_record, timeout,
                                                retries, backoff)
                        result.raw_files.append(raw_file_info(info))
                        if is_cty:
                            parts.append(extract_county(dest, var, fips, yrs))
                        else:
                            part = extract_points(dest, var, pts, yrs)
                            result.subset["pr_units_declared"][fn] = part.attrs.get("units")
                            parts.append(part)
                    for f in sorted({f for p in parts for f in p.attrs.get("missing_fips", [])}):
                        result.dropped.append({"point_id": "C_" + f, "model": model, "scenario": scen,
                                               "variable": var, "reason": "county not in LOCA2 county file"})
                    far = sorted({p for part in parts for p in part.attrs.get("far_points", [])})
                    for p in far:
                        result.dropped.append({"point_id": p, "model": model, "scenario": scen,
                                               "variable": var,
                                               "reason": "no grid cell within max distance"})
                    df = pd.concat(parts, ignore_index=True)
                    df = df[(df["year"] >= yrs[0]) & (df["year"] <= yrs[1])]
                    per_var[var] = df.rename(columns={"value": VAR_COLUMNS[var]})
                if len(per_var) != len(ps["variables"]):
                    result.dropped.append({"model": model, "scenario": scen,
                                           "reason": "incomplete variable set; combination dropped"})
                    continue
                merged = reduce(lambda a, b: a.merge(b, on=["point_id", "year", "month"], how="inner"),
                                per_var.values())
                merged.insert(1, "model", model)
                merged.insert(2, "scenario", scen)
                tables.append(merged)
        if not tables:
            raise SourceAccessError("no LOCA2 model/scenario combination could be extracted")
        table = pd.concat(tables, ignore_index=True)
        path = write_parquet(table, out_dir / "projection_monthly.parquet", run_record)
        result.outputs["projection_monthly"] = str(path)
        result.rows["projection_monthly"] = len(table)
        return result
