"""Covariates from monthly climate tables (one pure function for all three groups).

Trial location-years, historical regions and projected regions all pass through
``compute``. Input is a *monthly* table (daily data, e.g. Daymet, is first reduced with
``daily_to_monthly``; LOCA2 monthly files are used as they are). Covariates, approved
2026-11-30: ``tmax_mean``, ``tmin_mean``, ``precip_total`` and ``gdd_monthly_approx``.
Solar radiation and VPD are dropped for all groups; extreme heat days and dry spells are
out of scope (they need daily LOCA2 data).

Monthly input columns: ``keys`` + ``year``, ``month``, ``tmax_mean`` (degC),
``tmin_mean`` (degC), ``precip_total`` (mm per month) and optionally ``n_days`` (days of
data in the month; defaults to the calendar length).
"""
from __future__ import annotations

import calendar
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

import pandas as pd

DEFAULT_GDD_BASE_C = 10  # fallback only; configs/climate_gap.yaml notes set the values used
DEFAULT_GDD_CAP_C = 30
MAX_DAY_OF_YEAR = 365
SUPPORTED_COVARIATES = ("tmax_mean", "tmin_mean", "precip_total", "gdd_monthly_approx")

LIMITATION_PRECIP = ("Seasonal precipitation is not soil water status: it ignores soil "
                     "storage, runoff, irrigation and evapotranspiration.")
LIMITATION_GDD = ("gdd_monthly_approx uses monthly mean temperatures without daily "
                  "clipping at the 10/30 degC thresholds; it underestimates daily-method "
                  "GDD. The bias is shared by all groups but not removed.")
LIMITATIONS = (LIMITATION_PRECIP, LIMITATION_GDD)

_MONTHLY_VARS = ("tmax_mean", "tmin_mean", "precip_total")


@dataclass(frozen=True)
class CovariateResult:
    features: pd.DataFrame      # one row per entity-season with full-window coverage
    exclusions: pd.DataFrame    # rows dropped for incomplete coverage, with a reason


def covariate_settings(cfg: Mapping[str, Any]) -> dict[str, Any]:
    """Covariate names and GDD thresholds from the climate_gap config."""
    names = list(cfg["covariates"])
    notes = cfg.get("covariate_notes", {}).get("gdd_monthly_approx", {})
    return {"covariates": names,
            "base_temp_c": float(notes.get("base_temp_c", DEFAULT_GDD_BASE_C)),
            "cap_temp_c": float(notes.get("cap_temp_c", DEFAULT_GDD_CAP_C))}


def daymet_dates(year: Any, yday: Any) -> pd.Series:
    """Calendar dates from Daymet ``year`` and ``yday``.

    Daymet uses a 365-day calendar: in leap years Dec 31 is dropped, so yday 365 is
    Dec 30. Building dates from ``yday`` (not from a 366-day assumption) keeps the last
    days of the year in the right month.
    """
    y = pd.Series(year).astype(int).reset_index(drop=True)
    yd = pd.Series(yday).astype(int).reset_index(drop=True)
    if ((yd < 1) | (yd > MAX_DAY_OF_YEAR)).any():
        raise ValueError("Daymet yday must be in 1..365")
    return pd.to_datetime(y.astype(str) + "-01-01") + pd.to_timedelta(yd - 1, unit="D")


def daily_to_monthly(daily: pd.DataFrame, *, keys: Sequence[str],
                     tmax: str = "tmax", tmin: str = "tmin", prcp: str = "prcp",
                     date_col: str = "date", yday_col: str | None = None,
                     year_col: str = "year") -> pd.DataFrame:
    """Aggregate daily data to the monthly schema used by ``compute``.

    tmax/tmin become monthly means, precipitation a monthly total. With ``yday_col``
    (Daymet) dates are rebuilt from ``year`` and ``yday``. ``n_days`` counts days present.
    """
    df = daily.copy()
    if yday_col is not None:
        df["_date"] = daymet_dates(df[year_col], df[yday_col]).values
    else:
        df["_date"] = pd.to_datetime(df[date_col])
    df["year"] = df["_date"].dt.year
    df["month"] = df["_date"].dt.month
    grp = df.groupby([*keys, "year", "month"], as_index=False)
    out = grp.agg(tmax_mean=(tmax, "mean"), tmin_mean=(tmin, "mean"),
                  precip_total=(prcp, "sum"), n_days=("_date", "nunique"))
    return out


def _month_overlap_days(start: pd.Timestamp, end: pd.Timestamp) -> list[tuple[int, int, int]]:
    """(year, month, days of [start, end] inside that month)."""
    out = []
    cur = pd.Timestamp(start.year, start.month, 1)
    while cur <= end:
        dim = calendar.monthrange(cur.year, cur.month)[1]
        m_start, m_end = cur, cur + pd.Timedelta(days=dim - 1)
        lo, hi = max(start, m_start), min(end, m_end)
        out.append((cur.year, cur.month, (hi - lo).days + 1))
        cur = m_end + pd.Timedelta(days=1)
    return out


def compute(monthly: pd.DataFrame, windows: pd.DataFrame, *, keys: Sequence[str],
            covariates: Sequence[str] = SUPPORTED_COVARIATES,
            base_temp_c: float, cap_temp_c: float,
            season_year_col: str = "season_year") -> CovariateResult:
    """Season covariates for every row of ``windows``.

    ``windows`` has ``keys`` + ``season_year``, ``window_start``, ``window_end``. Each
    month overlapping a window contributes in proportion to the days covered: temperature
    means are day-weighted, precipitation is prorated by covered days / days in month,
    and GDD_m = covered_days * max(0, min(Tmean_m, cap) - base) with
    Tmean_m = (tmax_mean_m + tmin_mean_m) / 2. A window needs every overlapped month
    present, non-null, and with enough days of data; otherwise the row goes to
    ``exclusions`` (no imputation).
    """
    bad = [c for c in covariates if c not in SUPPORTED_COVARIATES]
    if bad:
        raise ValueError(f"unsupported covariates {bad}; supported: {SUPPORTED_COVARIATES}")
    if cap_temp_c <= base_temp_c:
        raise ValueError("cap_temp_c must exceed base_temp_c")
    keys = list(keys)
    missing_cols = [c for c in (*keys, "year", "month", *_MONTHLY_VARS) if c not in monthly.columns]
    if missing_cols:
        raise ValueError(f"monthly table lacks columns {missing_cols}")

    m = monthly.copy()
    m["_dim"] = [calendar.monthrange(int(y), int(mo))[1] for y, mo in zip(m["year"], m["month"])]
    if "n_days" not in m.columns:
        m["n_days"] = m["_dim"]
    index = m.set_index([*keys, "year", "month"])
    if index.index.has_duplicates:
        raise ValueError("monthly table has duplicate entity-month rows")
    lookup = index[[*_MONTHLY_VARS, "n_days", "_dim"]].to_dict("index")

    rows, excl = [], []
    for _, w in windows.iterrows():
        key = tuple(w[k] for k in keys)
        start, end = pd.Timestamp(w["window_start"]), pd.Timestamp(w["window_end"])
        reason = None
        tmax_sum = tmin_sum = precip = gdd = 0.0
        total_days = 0
        for yr, mo, days in _month_overlap_days(start, end):
            rec = lookup.get((*key, yr, mo))
            if rec is None:
                reason = f"missing month {yr}-{mo:02d}"
                break
            if any(pd.isna(rec[v]) for v in _MONTHLY_VARS):
                reason = f"null value in month {yr}-{mo:02d}"
                break
            # Daymet drops Dec 31 in leap years, so the data may hold one day fewer.
            if rec["n_days"] < min(days, rec["_dim"]) - (1 if (mo == 12 and rec["n_days"] == 30) else 0):  # noqa: param (calendar constants (December, 30-day month))
                reason = f"incomplete month {yr}-{mo:02d}"
                break
            used = min(days, int(rec["n_days"]))
            tmean = (rec["tmax_mean"] + rec["tmin_mean"]) / 2.0
            tmax_sum += rec["tmax_mean"] * used
            tmin_sum += rec["tmin_mean"] * used
            precip += rec["precip_total"] * used / rec["n_days"]
            gdd += used * max(0.0, min(tmean, cap_temp_c) - base_temp_c)
            total_days += used
        base = {**{k: w[k] for k in keys}, season_year_col: w[season_year_col]}
        if reason is not None or total_days == 0:
            excl.append({**base, "window_start": start, "window_end": end,
                         "reason": reason or "empty window"})
            continue
        vals = {"tmax_mean": tmax_sum / total_days, "tmin_mean": tmin_sum / total_days,
                "precip_total": precip, "gdd_monthly_approx": gdd}
        rows.append({**base, **{c: vals[c] for c in covariates}})

    feat_cols = [*keys, season_year_col, *covariates]
    features = pd.DataFrame(rows, columns=feat_cols)
    exclusions = pd.DataFrame(excl, columns=[*keys, season_year_col, "window_start",
                                             "window_end", "reason"])
    return CovariateResult(features, exclusions)


def write_coverage_exclusions(exclusions: pd.DataFrame, path: Any) -> None:
    """Write dropped rows to ``coverage_exclusions.csv`` (UTF-8, header always present)."""
    from pathlib import Path

    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    exclusions.to_csv(p, index=False, encoding="utf-8")


def unavailable_covariates(availability: Mapping[str, Mapping[str, bool]]) -> list[str]:
    """Covariates whose inputs are missing for any group (omit for all groups).

    ``availability`` maps covariate -> {group: bool}.
    """
    return sorted(c for c, groups in availability.items() if not all(groups.values()))
