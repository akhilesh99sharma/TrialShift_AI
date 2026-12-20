"""Unit tests for season windows, covariates and baseline alignment (task 6.1)."""
from __future__ import annotations

import pandas as pd
import pytest

from trialshift.config import load_config
from trialshift.features import baseline, covariates, season_window as sw

CFG = {"season_window": {"method": "planting_date", "fallback_start_mmdd": "05-01",
                         "fallback_end_mmdd": "09-30", "shift_days": 14}}


def test_window_planting_vs_calendar():
    w = sw.resolve_window(2010, "2010-05-12", method="planting_date",
                          fallback_start_mmdd="05-01", fallback_end_mmdd="09-30")
    assert (w.start.isoformat(), w.method) == ("2010-05-12", sw.METHOD_PLANTING)
    for bad in (None, float("nan"), "2009-05-12", "2010-10-05", "garbage"):
        w = sw.resolve_window(2010, bad, method="planting_date",
                              fallback_start_mmdd="05-01", fallback_end_mmdd="09-30")
        assert w.method == sw.METHOD_CALENDAR and w.start.isoformat() == "2010-05-01"


def test_method_counts_and_shifts():
    recs = pd.DataFrame({"year": [2010, 2010, 2011],
                         "planting_date": ["2010-05-10", None, "2011-05-20"]})
    out = sw.resolve_windows(recs, CFG)
    assert sw.method_counts(out) == {"planting_date": 2, "regional_calendar": 1}
    w = sw.fallback_window(2010, "05-01", "09-30")
    s = sw.shifted_windows(w, 14)
    assert s[-14].start.isoformat() == "2010-04-17" and s[14].end.isoformat() == "2010-10-14"
    assert s[0] == w


def _monthly(tmax=30.0, tmin=16.0, p=100.0, months=range(5, 10), year=2010, ent="A"):
    return pd.DataFrame({"entity_id": ent, "year": year, "month": list(months),
                         "tmax_mean": tmax, "tmin_mean": tmin, "precip_total": p})


def _win(start, end, year=2010, ent="A"):
    return pd.DataFrame({"entity_id": [ent], "season_year": [year],
                         "window_start": [pd.Timestamp(start)], "window_end": [pd.Timestamp(end)]})


def test_compute_gdd_and_means_full_months():
    res = covariates.compute(_monthly(), _win("2010-05-01", "2010-09-30"), keys=["entity_id"],
                             base_temp_c=10, cap_temp_c=30)
    f = res.features.iloc[0]
    # Tmean = 23; days May..Sep = 31+30+31+31+30 = 153
    assert f["gdd_monthly_approx"] == pytest.approx(153 * 13)
    assert f["tmax_mean"] == pytest.approx(30.0) and f["tmin_mean"] == pytest.approx(16.0)
    assert f["precip_total"] == pytest.approx(500.0)
    assert res.exclusions.empty


def test_gdd_clipping_and_partial_month():
    hot = _monthly(tmax=45.0, tmin=25.0)  # Tmean 35 -> capped at 30 -> 20/day
    res = covariates.compute(hot, _win("2010-05-16", "2010-05-31"), keys=["entity_id"],
                             base_temp_c=10, cap_temp_c=30)
    assert res.features.iloc[0]["gdd_monthly_approx"] == pytest.approx(16 * 20)
    assert res.features.iloc[0]["precip_total"] == pytest.approx(100.0 * 16 / 31)
    cold = _monthly(tmax=8.0, tmin=0.0)
    r2 = covariates.compute(cold, _win("2010-05-01", "2010-05-31"), keys=["entity_id"],
                            base_temp_c=10, cap_temp_c=30)
    assert r2.features.iloc[0]["gdd_monthly_approx"] == 0.0


def test_coverage_exclusions_and_csv(tmp_path):
    m = _monthly(months=[5, 6, 8, 9])  # July missing
    m.loc[0, "tmax_mean"] = float("nan")
    res = covariates.compute(m, _win("2010-05-01", "2010-09-30"), keys=["entity_id"],
                             base_temp_c=10, cap_temp_c=30)
    assert res.features.empty and len(res.exclusions) == 1
    assert "null value" in res.exclusions.iloc[0]["reason"]
    p = tmp_path / "out" / "coverage_exclusions.csv"
    covariates.write_coverage_exclusions(res.exclusions, p)
    assert len(pd.read_csv(p)) == 1


def test_rejects_dropped_covariates():
    for name in ("vpd", "solar_radiation_mean", "extreme_heat_days", "dry_spell"):
        with pytest.raises(ValueError):
            covariates.compute(_monthly(), _win("2010-05-01", "2010-09-30"), keys=["entity_id"],
                               covariates=[name], base_temp_c=10, cap_temp_c=30)
    assert covariates.unavailable_covariates({"vpd": {"trial": True, "loca2": False},
                                              "tmax_mean": {"trial": True, "loca2": True}}) == ["vpd"]


def test_daily_and_monthly_paths_agree():
    """Daily Daymet aggregated to monthly feeds the same function as LOCA2 monthly data."""
    days = pd.date_range("2010-05-01", "2010-09-30")
    daily = pd.DataFrame({"entity_id": "A", "date": days, "tmax": 30.0, "tmin": 16.0, "prcp": 1.0})
    m = covariates.daily_to_monthly(daily, keys=["entity_id"])
    a = covariates.compute(m, _win("2010-05-01", "2010-09-30"), keys=["entity_id"],
                           base_temp_c=10, cap_temp_c=30).features.iloc[0]
    b = covariates.compute(_monthly(p=None).assign(precip_total=m["precip_total"].values),
                           _win("2010-05-01", "2010-09-30"), keys=["entity_id"],
                           base_temp_c=10, cap_temp_c=30).features.iloc[0]
    assert a["gdd_monthly_approx"] == pytest.approx(b["gdd_monthly_approx"])
    assert a["precip_total"] == pytest.approx(153.0)


def test_daymet_yday_year_end():
    # Leap year 2012: Daymet yday 365 is Dec 30 and Dec 31 is absent.
    d = covariates.daymet_dates([2012, 2012, 2011], [60, 365, 365])
    assert [x.strftime("%m-%d") for x in d] == ["02-29", "12-30", "12-31"]
    rows = [{"entity_id": "A", "year": 2012, "yday": yd, "tmax": 10.0, "tmin": 0.0, "prcp": 1.0}
            for yd in range(335, 366)]  # Dec 1..Dec 30 -> yday 336..365 in leap year; 335 is Nov 30
    m = covariates.daily_to_monthly(pd.DataFrame(rows), keys=["entity_id"], yday_col="yday")
    dec = m[m["month"] == 12].iloc[0]
    assert dec["n_days"] == 30
    # a window through Dec 31 is still complete (Daymet has no Dec 31 in leap years)
    res = covariates.compute(m, _win("2012-12-01", "2012-12-31", year=2012), keys=["entity_id"],
                             base_temp_c=10, cap_temp_c=30)
    assert len(res.features) == 1


def test_baseline_spec_from_config_and_alignment():
    cfg = load_config("climate_gap")
    spec = baseline.baseline_spec(cfg)
    assert (spec.start_year, spec.end_year, len(spec.years)) == (1995, 2014, 20)
    short = {"baseline": {"method": "baseline_period_overlap", "period_start_year": 2000,
                          "period_end_year": 2010, "justification": "x"}}
    with pytest.raises(baseline.BaselineError):
        baseline.baseline_spec(short)
    short["baseline"]["method"] = "delta_correction"
    assert baseline.baseline_spec(short).method == "delta_correction"
    df = pd.DataFrame({"entity_id": "A", "season_year": [1994, 1995, 1996, 2014, 2015]})
    assert sorted(baseline.restrict_to_baseline(df, spec)["season_year"]) == [1995, 1996, 2014]
    miss = baseline.missing_baseline_years(df, spec, entity_cols=["entity_id"])
    assert len(miss) == 17


def test_config_covariates_and_settings():
    cfg = load_config("climate_gap")
    s = covariates.covariate_settings(cfg)
    assert s["covariates"] == list(covariates.SUPPORTED_COVARIATES)
    assert (s["base_temp_c"], s["cap_temp_c"]) == (10.0, 30.0)
    assert cfg["season_window"]["shift_days"] == 14
    assert "not soil water status" in covariates.LIMITATION_PRECIP
