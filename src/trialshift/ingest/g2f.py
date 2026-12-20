"""G2F adapter: anonymous HTTPS CyVerse listing (Training_data/, Testing_data/).

The hidden-label file ``Testing_data/7_Testing_Observed_Values.csv`` is removed from the
listing by ``hidden_labels.filter_from_config`` before anything is downloaded or read.
Soil files belong to the soil adapter. Column names inside the files are unverified until
task 4.4; the year filter applies only when the configured year column exists.

Verified file formats (task 4.4, 2026-11-30): CSV tables, the TASSEL "Numeric" genotype
text file (first line ``<Numeric>``, then a tab-separated table whose first column is the
hybrid id under the header ``<Marker>``) and the tab-separated ``key_inbreds`` list.
An environment table (one row per Env with coordinates, planting and harvest dates) is
derived from the meta and trait files; nothing is imputed.
"""
from __future__ import annotations

import re
from pathlib import Path, PurePosixPath
from typing import Any, Dict, List, Mapping, Optional, Sequence

import pandas as pd

from .sources import (SourceAdapter, SourceResult, STATUS_OK, SourceAccessError, filter_listing,
                      fetch_to_raw, hidden_filtered, ingest_settings, list_links, raw_file_info,
                      read_csv_robust, source_entry, write_parquet)


def list_remote_files(session: Any, base_url: str, subdirs: Sequence[str],
                      timeout: float = 60.0) -> List[str]:
    """Relative paths ('Training_data/x.csv') of the files in each configured sub-directory."""
    base = base_url if base_url.endswith("/") else base_url + "/"
    out: List[str] = []
    for sub in subdirs:
        names = list_links(session, f"{base}{sub}/", timeout)
        out += [f"{sub}/{n}" for n in names if not n.endswith("/")]
    if not out:
        raise SourceAccessError(f"no files listed under {base} {list(subdirs)}")
    return out


def role_of(filename: str, roles: Mapping[str, str]) -> Optional[str]:
    for role, pattern in roles.items():
        if re.search(pattern, filename):
            return role
    return None


def apply_year_subset(df: pd.DataFrame, column: Optional[str], year_min: int, year_max: int
                      ) -> tuple[pd.DataFrame, int]:
    """Keep rows with year in [year_min, year_max]; rows with no year value are kept."""
    if not column or column not in df.columns:
        return df, 0
    years = pd.to_numeric(df[column], errors="coerce")
    keep = years.isna() | years.between(year_min, year_max)
    return df[keep].copy(), int((~keep).sum())


def read_g2f_file(path: Path, role: Optional[str]) -> pd.DataFrame:
    """Read one G2F file by role: genotype (TASSEL numeric), key_inbreds (TSV) or CSV."""
    if role == "genotype":
        df = pd.read_csv(path, sep="\t", skiprows=1, low_memory=False)
        df = df.rename(columns={df.columns[0]: "Hybrid"})
        marker_cols = [c for c in df.columns if c != "Hybrid"]
        df[marker_cols] = df[marker_cols].astype("float32")
        return df
    if role == "key_inbreds":
        return pd.read_csv(path, sep="\t", dtype=str, encoding_errors="replace")
    return read_csv_robust(path)


def _mode_date(series: pd.Series) -> pd.Series:
    d = pd.to_datetime(series, format="%m/%d/%y", errors="coerce")
    return d.dropna().mode().iloc[0:1]


def build_environments(meta: pd.DataFrame, trait: Optional[pd.DataFrame],
                       cols: Mapping[str, Any]) -> pd.DataFrame:
    """One row per Env: coordinates, planting and harvest dates, irrigation.

    Coordinates come from the weather-station latitude/longitude; when absent, from the mean
    of the field-corner coordinates (``coord_source`` records which). Missing stays missing.
    Planting and harvest dates are the most common plot-level date of the Env (trait file) or
    the meta ``Date_Planted`` column (test split).
    """
    lat_c, lon_c = cols["station_lat"], cols["station_lon"]
    corner_lat = [c for c in meta.columns if c.startswith(cols["corner_lat_prefix"])]
    corner_lon = [c for c in meta.columns if c.startswith(cols["corner_lon_prefix"])]
    env = pd.DataFrame({"Env": meta["Env"].astype(str)})
    env["Year"] = pd.to_numeric(meta["Year"], errors="coerce").astype("Int64")
    lat = pd.to_numeric(meta[lat_c], errors="coerce")
    lon = pd.to_numeric(meta[lon_c], errors="coerce")
    clat = meta[corner_lat].apply(pd.to_numeric, errors="coerce").mean(axis=1) if corner_lat else lat * float("nan")
    clon = meta[corner_lon].apply(pd.to_numeric, errors="coerce").mean(axis=1) if corner_lon else lon * float("nan")
    has_station = lat.notna() & lon.notna()
    has_corner = clat.notna() & clon.notna()
    env["lat"] = lat.where(has_station, clat.where(has_corner))
    env["lon"] = lon.where(has_station, clon.where(has_corner))
    env["coord_source"] = "missing"
    env.loc[has_corner, "coord_source"] = "field_corner_mean"
    env.loc[has_station, "coord_source"] = "weather_station"
    env["irrigated"] = meta.get("Irrigated")
    planted = pd.Series(pd.NaT, index=env.index, dtype="datetime64[ns]")
    harvested = planted.copy()
    if trait is not None and "Date_Planted" in trait.columns:
        pl = trait.groupby("Env")["Date_Planted"].apply(_mode_date).droplevel(1)
        planted = env["Env"].map(pl)
        if "Date_Harvested" in trait.columns:
            hv = trait.groupby("Env")["Date_Harvested"].apply(_mode_date).droplevel(1)
            harvested = env["Env"].map(hv)
    elif cols.get("meta_planting_date") in meta.columns:
        planted = pd.to_datetime(meta[cols["meta_planting_date"]], errors="coerce")
    env["planting_date"] = pd.to_datetime(planted, errors="coerce")
    env["harvest_date"] = pd.to_datetime(harvested, errors="coerce")
    return env.reset_index(drop=True)


def logical_name(rel_path: str, roles: Mapping[str, str]) -> str:
    p = PurePosixPath(rel_path)
    role = role_of(p.name, roles)
    split = "test" if p.parts[0].lower().startswith("testing") else "train"
    return f"{role}_{split}" if role else re.sub(r"\W+", "_", p.stem.lower())


class G2FAdapter(SourceAdapter):
    name = "g2f"
    config_key = "g2f"
    description = ("G2F 2024 GxE competition files over anonymous HTTPS; hidden-label files "
                   "excluded; training years restricted to the configured subset")

    def outputs(self) -> Sequence[str]:
        return ("data/processed/g2f_<role>_<train|test>.parquet",)

    def _fetch(self, cfg: Mapping[str, Any], raw_dir: Path, run_record: Any, session: Any,
               out_dir: Path) -> SourceResult:
        ing = ingest_settings(cfg, "g2f")
        entry = source_entry(cfg, "g2f")
        timeout = float(ingest_settings(cfg).get("request_timeout_s", 60))  # noqa: param (fallback; value lives in configs/data_sources.yaml)
        base = ing["base_url"] if ing["base_url"].endswith("/") else ing["base_url"] + "/"

        listing = list_remote_files(session, base, ing["subdirs"], timeout)
        listing = hidden_filtered(listing, cfg, run_record, "g2f", entry)
        selected = [rel for rel in listing
                    if filter_listing([PurePosixPath(rel).name], ing.get("include_patterns", []),
                                      ing.get("exclude_patterns", []))]
        result = SourceResult(source="g2f", status=STATUS_OK,
                              subset={"base_url": base, "files": selected,
                                      "year_min": ing["year_min"], "year_max": ing["year_max"]})
        metas: Dict[str, pd.DataFrame] = {}
        traits: Dict[str, pd.DataFrame] = {}
        envs: List[pd.DataFrame] = []
        for rel in selected:
            dest = raw_dir / "g2f" / Path(*PurePosixPath(rel).parts)
            info = fetch_to_raw(base + rel, dest, session, run_record, timeout)
            result.raw_files.append(raw_file_info(info))
            role = role_of(PurePosixPath(rel).name, ing.get("file_roles", {}))
            df = read_g2f_file(dest, role)
            n_in = len(df)
            if rel.lower().startswith("training"):
                df, dropped = apply_year_subset(df, ing.get("year_column"), ing["year_min"],
                                                ing["year_max"])
                if dropped:
                    result.dropped.append({"file": rel, "reason": "outside year subset",
                                           "rows": dropped})
            name = logical_name(rel, ing.get("file_roles", {}))
            path = write_parquet(df, out_dir / f"g2f_{name}.parquet", run_record)
            result.outputs[name] = str(path)
            result.rows[name] = len(df)
            if len(df) != n_in:
                result.rows[f"{name}_input"] = n_in
            if role == "meta":
                metas[name] = df
            elif role == "trait":
                traits[name] = df
        for split in ("train", "test"):
            if f"meta_{split}" in metas and ing.get("env_columns"):
                env = build_environments(metas[f"meta_{split}"], traits.get(f"trait_{split}"),
                                         ing["env_columns"])
                env["split"] = split
                envs.append(env)
        if envs:
            table = pd.concat(envs, ignore_index=True)
            path = write_parquet(table, out_dir / "g2f_environments.parquet", run_record)
            result.outputs["environments"] = str(path)
            result.rows["environments"] = len(table)
        return result
