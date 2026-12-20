"""Weather adapter: Daymet V4 R1 single-pixel REST API (primary).

One request per point returns daily CSV for the configured years. Raw CSV is kept under
``data/raw/daymet/``; the processed table is monthly (``features.covariates.daily_to_monthly``,
which rebuilds dates from ``yday`` because Daymet uses a 365-day calendar). Alternates
(PRISM, NASA POWER) would implement :class:`WeatherProvider`; none is implemented.
"""
from __future__ import annotations

import io
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence
from urllib.parse import urlencode

import pandas as pd
import requests

from ..features.covariates import daily_to_monthly
from .sources import (SourceAdapter, SourceResult, STATUS_OK, SourceAccessError, fetch_to_raw,
                      ingest_settings, raw_file_info, read_csv_robust, sleep_between, write_parquet)

REQUIRED_DAILY = ("year", "yday", "tmax", "tmin", "prcp")


class WeatherProvider:
    """Interface an alternate weather source implements (same ``fetch`` contract)."""

    name = "weather"

    def fetch_point(self, point: Mapping[str, Any], settings: Mapping[str, Any],
                    dest: Path, session: Any, run_record: Any, timeout: float) -> pd.DataFrame:
        raise NotImplementedError


def load_points(settings: Mapping[str, Any], processed: Optional[Path] = None,
                g2f_meta_columns: Optional[Mapping[str, str]] = None,
                meta_path: Optional[Path] = None) -> pd.DataFrame:
    """Points (point_id, lat, lon) from the inline list, a CSV file and optional G2F meta.

    Duplicates by ``point_id`` keep the first occurrence. Rows with non-numeric coordinates
    are dropped; the returned frame has ``attrs['dropped']`` listing them.
    """
    frames: List[pd.DataFrame] = []
    inline = settings.get("points") or []
    if inline:
        frames.append(pd.DataFrame(inline)[["point_id", "lat", "lon"]])
    if settings.get("points_file"):
        frames.append(read_csv_robust(settings["points_file"])[["point_id", "lat", "lon"]])
    if g2f_meta_columns and meta_path is not None and Path(meta_path).is_file():
        meta = pd.read_parquet(meta_path)
        cols = dict(g2f_meta_columns)
        if all(c in meta.columns for c in cols.values()):
            sub = meta[[cols["point_id"], cols["lat"], cols["lon"]]].drop_duplicates()
            sub.columns = ["point_id", "lat", "lon"]
            frames.append(sub)
    if not frames:
        return pd.DataFrame(columns=["point_id", "lat", "lon"])
    pts = pd.concat(frames, ignore_index=True)
    pts["point_id"] = pts["point_id"].astype(str)
    pts["lat"] = pd.to_numeric(pts["lat"], errors="coerce")
    pts["lon"] = pd.to_numeric(pts["lon"], errors="coerce")
    bad = pts[pts[["lat", "lon"]].isna().any(axis=1)]
    pts = pts.drop(bad.index).drop_duplicates("point_id", keep="first").reset_index(drop=True)
    pts.attrs["dropped"] = [{"point_id": r.point_id, "reason": "non-numeric coordinates"}
                            for r in bad.itertuples()]
    return pts


def split_by_range(points: pd.DataFrame, lat_range: Sequence[float], lon_range: Sequence[float],
                   max_points: Optional[int]) -> tuple[pd.DataFrame, List[Dict[str, Any]]]:
    """Keep points on the configured grid extent and under the cap; list the rest as dropped."""
    dropped: List[Dict[str, Any]] = list(points.attrs.get("dropped", []))
    inside = points["lat"].between(*lat_range) & points["lon"].between(*lon_range)
    dropped += [{"point_id": r.point_id, "reason": "outside Daymet extent"}
                for r in points[~inside].itertuples()]
    kept = points[inside].reset_index(drop=True)
    if max_points is not None and len(kept) > int(max_points):
        dropped += [{"point_id": r.point_id, "reason": "over max_points"}
                    for r in kept.iloc[int(max_points):].itertuples()]
        kept = kept.iloc[: int(max_points)].reset_index(drop=True)
    return kept, dropped


def parse_daymet_csv(text: str) -> pd.DataFrame:
    """Parse a Daymet single-pixel CSV (metadata lines, then a 'year,yday,...' header)."""
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if ln.lower().startswith("year,yday")), None)
    if start is None:
        raise SourceAccessError("Daymet response has no 'year,yday' header line")
    df = pd.read_csv(io.StringIO("\n".join(lines[start:])))
    df.columns = [re.split(r"\s*\(", c)[0].strip().lower() for c in df.columns]
    missing = [c for c in REQUIRED_DAILY if c not in df.columns]
    if missing:
        raise SourceAccessError(f"Daymet response lacks columns {missing}")
    return df


RETRY_STATUS = (408, 429, 500, 502, 503, 504)
AUTH_STATUS = (401, 403)


class AuthRefusedError(SourceAccessError):
    """The API answered 401/403: a registration gate, never worked around."""


def fetch_with_retry(url: str, dest: Path, session: Any, run_record: Any, timeout: float,
                     retries: int = 5, backoff_s: float = 5.0, sleep: Any = time.sleep) -> Dict[str, Any]:
    """``fetch_to_raw`` with exponential backoff on connection errors, timeouts and 408/429/5xx.

    401/403 raise :class:`AuthRefusedError` immediately. Other HTTP errors are re-raised.
    """
    last: Optional[Exception] = None
    for attempt in range(int(retries) + 1):
        try:
            return fetch_to_raw(url, dest, session, run_record, timeout)
        except requests.HTTPError as exc:
            code = exc.response.status_code if exc.response is not None else None
            if code in AUTH_STATUS:
                raise AuthRefusedError(f"HTTP {code} from {url.split('?')[0]}") from exc
            if code not in RETRY_STATUS:
                raise
            last = exc
        except (requests.ConnectionError, requests.Timeout) as exc:
            last = exc
        if attempt < int(retries):
            sleep(float(backoff_s) * (2 ** attempt))
    assert last is not None
    raise last


def safe_id(point_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", str(point_id))


class WeatherAdapter(SourceAdapter):
    name = "weather"
    config_key = "weather"
    description = "Daymet V4 R1 daily weather per point, aggregated to monthly means/totals"

    def outputs(self) -> Sequence[str]:
        return ("data/processed/weather_monthly.parquet",)

    def request_url(self, settings: Mapping[str, Any], lat: float, lon: float) -> str:
        q = {"lat": f"{lat:.5f}", "lon": f"{lon:.5f}", "vars": ",".join(settings["variables"]),
             "start": f"{int(settings['start_year'])}-01-01", "end": f"{int(settings['end_year'])}-12-31",
             "format": "csv"}
        return f"{settings['api_url']}?{urlencode(q)}"

    def _fetch(self, cfg: Mapping[str, Any], raw_dir: Path, run_record: Any, session: Any,
               out_dir: Path) -> SourceResult:
        ws = ingest_settings(cfg, "weather")
        timeout = float(ingest_settings(cfg).get("request_timeout_s", 60))  # noqa: param (fallback; value lives in configs/data_sources.yaml / log cadence)
        pts = load_points(ws, out_dir, ws.get("g2f_meta_columns"), out_dir / "g2f_meta_train.parquet")
        points, dropped = split_by_range(pts, ws["lat_range"], ws["lon_range"], ws.get("max_points"))
        if points.empty:
            raise SourceAccessError("no usable points for the weather subset (configure points)")
        result = SourceResult(
            source="weather", status=STATUS_OK, dropped=dropped,
            subset={"start_year": ws["start_year"], "end_year": ws["end_year"],
                    "variables": list(ws["variables"]), "n_points": int(len(points))})
        monthly: List[pd.DataFrame] = []
        first_error: Optional[str] = None
        log = run_record.get_logger() if run_record is not None else None
        retries = int(ws.get("retries", 5))  # noqa: param (fallback; value lives in configs/data_sources.yaml / log cadence)
        backoff = float(ws.get("backoff_s", 5.0))  # noqa: param (fallback; value lives in configs/data_sources.yaml / log cadence)
        n_total = len(points)
        for i, pt in enumerate(points.itertuples()):
            if log is not None and i % 50 == 0:  # noqa: param (fallback; value lives in configs/data_sources.yaml / log cadence)
                log.info("Daymet progress: %d/%d points", i, n_total)
            dest = raw_dir / "daymet" / f"{safe_id(pt.point_id)}_{ws['start_year']}_{ws['end_year']}.csv"
            try:
                if i and not dest.exists():
                    sleep_between(cfg)
                info = fetch_with_retry(self.request_url(ws, pt.lat, pt.lon), dest, session,
                                        run_record, timeout, retries, backoff)
                daily = parse_daymet_csv(dest.read_text(encoding="utf-8"))
            except AuthRefusedError:
                raise
            except (requests.RequestException, SourceAccessError) as exc:
                first_error = first_error or f"{type(exc).__name__}: {exc}"
                result.dropped.append({"point_id": pt.point_id, "reason": f"request failed: {exc}"})
                continue
            result.raw_files.append(raw_file_info(info))
            daily.insert(0, "point_id", pt.point_id)
            monthly.append(daily_to_monthly(daily, keys=["point_id"], yday_col="yday"))
        if not monthly:
            raise SourceAccessError(first_error or "no weather point could be fetched")
        if len(monthly) < n_total:
            result.reason = f"{n_total - len(monthly)} of {n_total} points not fetched (see dropped)"
        table = pd.concat(monthly, ignore_index=True)
        path = write_parquet(table, out_dir / "weather_monthly.parquet", run_record)
        result.outputs["weather_monthly"] = str(path)
        result.rows["weather_monthly"] = len(table)
        result.rows["points_fetched"] = len(monthly)
        return result
