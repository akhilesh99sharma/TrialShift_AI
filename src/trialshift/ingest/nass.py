"""NASS adapter: registration-free Quick Stats bulk file ``qs.crops_YYYYMMDD.txt.gz``.

The 1.06 GB gzip is streamed to ``data/raw/nass/`` and read in chunks, keeping only county
rows for corn for grain, ACRES HARVESTED and PRODUCTION (bushels). Suppressed values such
as ``(D)`` become missing, never zero, and the "other (combined) counties" code 998 is
dropped. Production weights must therefore be renormalised over included counties.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence
from urllib.parse import urljoin

import pandas as pd

from .sources import (SourceAdapter, SourceResult, STATUS_OK, SourceAccessError, fetch_to_raw,
                      ingest_settings, raw_file_info, write_parquet)

NEEDED_COLUMNS = ("SOURCE_DESC", "COMMODITY_DESC", "UTIL_PRACTICE_DESC", "AGG_LEVEL_DESC",
                  "SHORT_DESC", "YEAR", "STATE_FIPS_CODE", "STATE_ALPHA", "COUNTY_CODE",
                  "COUNTY_NAME", "VALUE")
OTHER_COUNTIES_CODE = "998"


def discover_bulk_url(session: Any, listing_url: str, timeout: float = 60.0) -> str:
    """Newest ``qs.crops_YYYYMMDD.txt.gz`` link on the NASS datasets listing page."""
    resp = session.get(listing_url, timeout=timeout)
    resp.raise_for_status()
    found = re.findall(r'href="([^"]*qs\.crops_(\d{8})\.txt\.gz)"', resp.text, flags=re.IGNORECASE)
    if not found:
        raise SourceAccessError(f"no qs.crops_*.txt.gz link on {listing_url}")
    best = max(found, key=lambda t: t[1])[0]
    return urljoin(listing_url, best)


def _to_number(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series.astype("string").str.replace(",", "", regex=False).str.strip(),
                         errors="coerce").astype("float64")


def filter_quickstats(path: Path, ns: Mapping[str, Any]) -> tuple[pd.DataFrame, Dict[str, int]]:
    """Chunked filter of a Quick Stats file into a county-year table.

    Returns (table, counts). Counts: rows_read, rows_kept, suppressed_values,
    other_counties_dropped, duplicates_dropped.
    """
    short = dict(ns["short_desc"])
    wanted = {v: k for k, v in short.items()}
    counts = {"rows_read": 0, "rows_kept": 0, "suppressed_values": 0,
              "other_counties_dropped": 0, "duplicates_dropped": 0}
    parts: List[pd.DataFrame] = []
    reader = pd.read_csv(
        path, sep="\t", dtype=str, usecols=lambda c: c in NEEDED_COLUMNS,
        compression="infer", chunksize=int(ns.get("chunksize", 500_000)),  # noqa: param (fallback; value lives in configs/data_sources.yaml)
        keep_default_na=False, na_values=[""], encoding_errors="replace")
    checked = False
    for chunk in reader:
        if not checked:
            missing = [c for c in NEEDED_COLUMNS if c not in chunk.columns]
            if missing:
                raise SourceAccessError(f"Quick Stats file lacks columns {missing}")
            checked = True
        counts["rows_read"] += len(chunk)
        year = pd.to_numeric(chunk["YEAR"], errors="coerce")
        m = (chunk["COMMODITY_DESC"].eq(ns["commodity"])
             & chunk["UTIL_PRACTICE_DESC"].eq(ns["util_practice"])
             & chunk["AGG_LEVEL_DESC"].eq(ns["agg_level"])
             & chunk["SOURCE_DESC"].isin(list(ns["source_desc"]))
             & chunk["SHORT_DESC"].isin(list(wanted))
             & year.between(int(ns["year_min"]), int(ns["year_max"])))
        sub = chunk[m].copy()
        if sub.empty:
            continue
        sub["metric"] = sub["SHORT_DESC"].map(wanted)
        sub["value"] = _to_number(sub["VALUE"])
        counts["suppressed_values"] += int(sub["value"].isna().sum())
        sub["county_code"] = sub["COUNTY_CODE"].fillna("").str.strip().str.zfill(3)
        other = sub["county_code"].isin([OTHER_COUNTIES_CODE, "000"])
        counts["other_counties_dropped"] += int(other.sum())
        sub = sub[~other]
        sub["fips"] = sub["STATE_FIPS_CODE"].str.strip().str.zfill(2) + sub["county_code"]
        sub["year"] = pd.to_numeric(sub["YEAR"]).astype(int)
        sub[["STATE_ALPHA", "COUNTY_NAME"]] = sub[["STATE_ALPHA", "COUNTY_NAME"]].fillna("")
        parts.append(sub[["fips", "STATE_ALPHA", "COUNTY_NAME", "year", "metric", "value"]])
        counts["rows_kept"] += len(sub)
    if not parts:
        return pd.DataFrame(columns=["fips", "state", "county_name", "year", "harvested_acres",
                                     "production_bu", "harvested_ha", "production_mg"]), counts
    long = pd.concat(parts, ignore_index=True)
    before = len(long)
    long = long.drop_duplicates(["fips", "year", "metric"], keep="first")
    counts["duplicates_dropped"] = before - len(long)
    wide = long.pivot(index=["fips", "STATE_ALPHA", "COUNTY_NAME", "year"], columns="metric",
                      values="value").reset_index()
    wide.columns.name = None
    for col in ("harvested_acres", "production_bu"):
        if col not in wide.columns:
            wide[col] = float("nan")
    wide = wide.rename(columns={"STATE_ALPHA": "state", "COUNTY_NAME": "county_name"})
    wide["harvested_ha"] = wide["harvested_acres"] * float(ns["acre_to_ha"])
    wide["production_mg"] = wide["production_bu"] * float(ns["bu_to_mg"])
    cols = ["fips", "state", "county_name", "year", "harvested_acres", "production_bu",
            "harvested_ha", "production_mg"]
    return wide[cols].sort_values(["fips", "year"]).reset_index(drop=True), counts


class NASSAdapter(SourceAdapter):
    name = "nass"
    config_key = "nass"
    description = ("USDA NASS Quick Stats bulk crops file filtered to county corn-for-grain "
                   "harvested area and production (county-year table)")

    def outputs(self) -> Sequence[str]:
        return ("data/processed/nass_county_corn.parquet",)

    def _fetch(self, cfg: Mapping[str, Any], raw_dir: Path, run_record: Any, session: Any,
               out_dir: Path) -> SourceResult:
        ns = ingest_settings(cfg, "nass")
        timeout = float(ingest_settings(cfg).get("request_timeout_s", 60))  # noqa: param (fallback; value lives in configs/data_sources.yaml)
        url = ns.get("bulk_url") or discover_bulk_url(session, ns["listing_url"], timeout)
        dest = raw_dir / "nass" / url.rsplit("/", 1)[-1]
        info = fetch_to_raw(url, dest, session, run_record, timeout)
        table, counts = filter_quickstats(dest, ns)
        if table.empty:
            raise SourceAccessError("Quick Stats file held no matching county corn rows")
        result = SourceResult(
            source="nass", status=STATUS_OK, raw_files=[raw_file_info(info)],
            subset={"url": url, "years": [ns["year_min"], ns["year_max"]],
                    "short_desc": dict(ns["short_desc"]), "counts": counts})
        for key in ("suppressed_values", "other_counties_dropped", "duplicates_dropped"):
            if counts[key]:
                result.dropped.append({"reason": key, "rows": counts[key]})
        path = write_parquet(table, out_dir / "nass_county_corn.parquet", run_record)
        result.outputs["nass_county_corn"] = str(path)
        result.rows["nass_county_corn"] = len(table)
        return result
