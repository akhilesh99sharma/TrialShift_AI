"""Season windows: planting date or fixed calendar, method counts and +/- day shifts.

A window is a closed date interval ``[start, end]`` inside one calendar year. The
fallback calendar and the shift size come from ``configs/climate_gap.yaml``
(``season_window.fallback_start_mmdd``, ``fallback_end_mmdd``, ``shift_days``).
"""
from __future__ import annotations

import calendar
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Iterable, Mapping

import pandas as pd

METHOD_PLANTING = "planting_date"
METHOD_CALENDAR = "regional_calendar"


@dataclass(frozen=True)
class SeasonWindow:
    start: date
    end: date
    method: str  # METHOD_PLANTING or METHOD_CALENDAR

    def __post_init__(self) -> None:
        if self.end < self.start:
            raise ValueError(f"season window end {self.end} precedes start {self.start}")

    @property
    def n_days(self) -> int:
        return (self.end - self.start).days + 1


def _mmdd(year: int, mmdd: str) -> date:
    month, day = (int(x) for x in mmdd.split("-"))
    day = min(day, calendar.monthrange(year, month)[1])  # 02-29 in non-leap years
    return date(year, month, day)


def fallback_window(year: int, start_mmdd: str, end_mmdd: str) -> SeasonWindow:
    """Fixed regional calendar window for ``year``."""
    return SeasonWindow(_mmdd(year, start_mmdd), _mmdd(year, end_mmdd), METHOD_CALENDAR)


def _valid_planting(planting: Any, year: int, fb_start: date, fb_end: date) -> date | None:
    if planting is None or (not isinstance(planting, (date, str)) and pd.isna(planting)):
        return None
    try:
        ts = pd.Timestamp(planting)
    except (ValueError, TypeError):
        return None
    if pd.isna(ts):
        return None
    d = ts.date()
    # Valid only inside the study year and before the fallback season end.
    if d.year != year or d >= fb_end:
        return None
    return d


def resolve_window(
    year: int,
    planting_date: Any,
    *,
    method: str,
    fallback_start_mmdd: str,
    fallback_end_mmdd: str,
) -> SeasonWindow:
    """Window from a recorded planting date when valid and ``method`` is planting_date.

    The end is the fallback season end, so the window length varies with planting date.
    Otherwise the fixed calendar window is returned.
    """
    if method not in (METHOD_PLANTING, METHOD_CALENDAR):
        raise ValueError(f"unknown season window method: {method!r}")
    fb = fallback_window(year, fallback_start_mmdd, fallback_end_mmdd)
    if method == METHOD_PLANTING:
        planted = _valid_planting(planting_date, year, fb.start, fb.end)
        if planted is not None:
            return SeasonWindow(planted, fb.end, METHOD_PLANTING)
    return fb


def resolve_windows(records: pd.DataFrame, cfg: Mapping[str, Any], *, year_col: str = "year",
                    planting_col: str = "planting_date") -> pd.DataFrame:
    """Add ``window_start``, ``window_end`` and ``window_method`` columns to ``records``."""
    sw = cfg["season_window"]
    out = records.copy()
    wins = [
        resolve_window(
            int(row[year_col]),
            row[planting_col] if planting_col in out.columns else None,
            method=sw["method"],
            fallback_start_mmdd=sw["fallback_start_mmdd"],
            fallback_end_mmdd=sw["fallback_end_mmdd"],
        )
        for _, row in out.iterrows()
    ]
    out["window_start"] = [pd.Timestamp(w.start) for w in wins]
    out["window_end"] = [pd.Timestamp(w.end) for w in wins]
    out["window_method"] = [w.method for w in wins]
    return out


def method_counts(windows: Iterable[SeasonWindow] | pd.DataFrame) -> dict[str, int]:
    """Number of windows per derivation method (for the run record)."""
    if isinstance(windows, pd.DataFrame):
        counts = Counter(windows["window_method"])
    else:
        counts = Counter(w.method for w in windows)
    return {METHOD_PLANTING: counts.get(METHOD_PLANTING, 0),
            METHOD_CALENDAR: counts.get(METHOD_CALENDAR, 0)}


def shift_window(window: SeasonWindow, days: int) -> SeasonWindow:
    """Shift both ends by ``days`` (negative is earlier)."""
    delta = timedelta(days=days)
    return SeasonWindow(window.start + delta, window.end + delta, window.method)


def shifted_windows(window: SeasonWindow, shift_days: int) -> dict[int, SeasonWindow]:
    """Sensitivity set: earlier by ``shift_days``, unshifted, later by ``shift_days``."""
    return {-shift_days: shift_window(window, -shift_days),
            0: window,
            shift_days: shift_window(window, shift_days)}


def shift_windows_frame(windows: pd.DataFrame, days: int) -> pd.DataFrame:
    """Shift ``window_start`` and ``window_end`` of a windows frame by ``days``."""
    out = windows.copy()
    out["window_start"] = out["window_start"] + pd.Timedelta(days=days)
    out["window_end"] = out["window_end"] + pd.Timedelta(days=days)
    return out
