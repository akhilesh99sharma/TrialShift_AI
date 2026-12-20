"""Source adapters: all network access is faked; every file lives under tmp_path."""
from __future__ import annotations

import copy
import gzip
import io
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import requests

from trialshift.ingest import ADAPTERS
from trialshift.ingest import sources as S
from trialshift.ingest.g2f import G2FAdapter, apply_year_subset, logical_name
from trialshift.ingest.nass import NASSAdapter, discover_bulk_url, filter_quickstats
from trialshift.ingest.projection import (ProjectionAdapter, convert_units, county_temperature_to_degc,
                                          extract_points, file_year_range, region_fips, select_files)
from trialshift.ingest.raw_guard import RawWriteConflictError
from trialshift.ingest.soil import SoilAdapter
from trialshift.ingest.weather import WeatherAdapter, load_points, parse_daymet_csv
from trialshift.run_record import RunRecord


# ----------------------------------------------------------------------------- fakes
class FakeResponse:
    def __init__(self, body: bytes | str, status: int = 200):
        self.content = body.encode("utf-8") if isinstance(body, str) else body
        self.status_code = status

    @property
    def text(self) -> str:
        return self.content.decode("utf-8")

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} error", response=self)

    def iter_content(self, chunk_size: int = 1024):
        for i in range(0, len(self.content), chunk_size):
            yield self.content[i:i + chunk_size]

    def close(self) -> None:
        pass


class FakeSession:
    """Serves ``routes`` (full URL -> bytes/str). Unknown URLs return 404."""

    def __init__(self, routes: dict[str, bytes | str]):
        self.routes = routes
        self.calls: list[str] = []

    def get(self, url, stream=False, timeout=None, params=None):
        self.calls.append(url)
        if url in self.routes:
            return FakeResponse(self.routes[url])
        return FakeResponse("not found", 404)


def listing(*hrefs: str) -> str:
    return "<html><a href=\"../\">parent</a>" + "".join(f'<a href="{h}">{h}</a>' for h in hrefs) + "</html>"


@pytest.fixture(scope="module")
def real_cfg():
    return S.load_ingest_config()


@pytest.fixture
def cfg(real_cfg):
    return copy.deepcopy(real_cfg)


@pytest.fixture
def rr(tmp_path):
    rec = RunRecord(output_dir=str(tmp_path / "outputs"))
    yield rec
    rec.close_logger()


def csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


# ----------------------------------------------------------------------------- G2F
G2F_BASE = "https://data.cyverse.org/dav-anon/iplant/commons/cyverse_curated/GenomesToFields_GenotypeByEnvironment_PredictionCompetition_2025/"


def g2f_routes():
    trait = pd.DataFrame({"Year": [2012, 2015, 2016], "Env": ["a", "b", "c"], "Yield_Mg_ha": [1.0, 2.0, 3.0]})
    meta = pd.DataFrame({"Year": [2015, 2016], "Env": ["b", "c"],
                         "Weather_Station_Latitude (in decimal numbers NOT DMS)": [42.0, 43.0],
                         "Weather_Station_Longitude (in decimal numbers NOT DMS)": [-93.0, -92.0]})
    r = {
        G2F_BASE + "Training_data/": listing(
            "/x/Training_data/", "1_Training_Trait_Data_2014_2023.csv", "2_Training_Meta_Data_2014_2023.csv",
            "3_Training_Soil_Data_2015_2023.csv", "4_Training_Genotype.vcf"),
        G2F_BASE + "Testing_data/": listing(
            "2_Testing_Meta_Data_2024.csv", "7_Testing_Observed_Values.csv"),
        G2F_BASE + "Training_data/1_Training_Trait_Data_2014_2023.csv": csv_bytes(trait),
        G2F_BASE + "Training_data/2_Training_Meta_Data_2014_2023.csv": csv_bytes(meta),
        G2F_BASE + "Testing_data/2_Testing_Meta_Data_2024.csv": csv_bytes(meta),
        # The hidden-label URL is deliberately absent: requesting it would return 404.
    }
    return r


def test_g2f_excludes_hidden_labels_and_subsets(cfg, rr, tmp_path):
    cfg["data_sources"]["ingest"]["g2f"]["year_column"] = "Year"
    sess = FakeSession(g2f_routes())
    res = G2FAdapter().fetch(cfg, tmp_path / "raw", rr, session=sess, processed=tmp_path / "proc")
    assert res.ok, res.reason
    assert not any("7_Testing_Observed_Values" in c for c in sess.calls[2:])
    assert not (tmp_path / "raw" / "g2f" / "Testing_data" / "7_Testing_Observed_Values.csv").exists()
    skips = rr.notes["hidden_label_skips"]
    assert any(s["path"].endswith("7_Testing_Observed_Values.csv") for s in skips)
    assert set(res.outputs) == {"trait_train", "meta_train", "meta_test", "environments"}   # soil and vcf excluded
    trait = pd.read_parquet(res.outputs["trait_train"])
    assert sorted(trait["Year"]) == [2015, 2016]                            # 2012 outside subset
    assert res.dropped[0]["rows"] == 1
    assert rr.notes["sources"]["g2f"]["status"] == "ok"


def test_g2f_helpers():
    assert logical_name("Testing_data/2_Testing_Meta_Data_2024.csv", {"meta": "(?i)meta"}) == "meta_test"
    df = pd.DataFrame({"Year": [2010, None, 2020]})
    kept, dropped = apply_year_subset(df, "Year", 2014, 2023)
    assert dropped == 1 and len(kept) == 2   # NaN year kept, 2010 dropped
    same, d0 = apply_year_subset(df, "Missing", 2014, 2023)
    assert d0 == 0 and len(same) == 3


def test_g2f_http_error_gives_blocked(cfg, rr, tmp_path):
    res = G2FAdapter().fetch(cfg, tmp_path / "raw", rr, session=FakeSession({}), processed=tmp_path / "p")
    assert res.status == S.STATUS_BLOCKED and "404" in res.reason
    assert rr.notes["sources"]["g2f"]["status"] == "blocked"


# ----------------------------------------------------------------------------- soil
def test_soil_adapter_writes_parquet(cfg, rr, tmp_path):
    soil = pd.DataFrame({"Env": ["b"], "pH": [6.5]})
    files = cfg["data_sources"]["ingest"]["soil"]["files"]
    sess = FakeSession({G2F_BASE + f: csv_bytes(soil) for f in files})
    res = SoilAdapter().fetch(cfg, tmp_path / "raw", rr, session=sess, processed=tmp_path / "p")
    assert res.ok and res.rows["soil"] == 2
    out = pd.read_parquet(res.outputs["soil"])
    assert set(out["source_file"]) == {Path(f).name for f in files}


# ----------------------------------------------------------------------------- weather
DAYMET_HEADER = "Latitude: 42.0 Longitude: -93.0\nElevation: 300 meters\nThe Daymet Software Version 4.0\n\n"


def daymet_text(year: int, n_days: int = 365, tmax: float = 20.0) -> str:
    days = np.arange(1, n_days + 1)
    df = pd.DataFrame({"year": year, "yday": days, "prcp (mm/day)": 2.0, "srad (W/m^2)": 200.0,
                       "tmax (deg c)": tmax, "tmin (deg c)": tmax - 10.0, "vp (Pa)": 1000.0})
    return DAYMET_HEADER + df.to_csv(index=False)


def weather_cfg(cfg, points):
    w = cfg["data_sources"]["ingest"]["weather"]
    w.update({"start_year": 2020, "end_year": 2020, "points": points, "points_file": None,
              "max_points": 10})
    return cfg


def test_parse_daymet_csv():
    df = parse_daymet_csv(daymet_text(2019, 3))
    assert list(df.columns[:2]) == ["year", "yday"] and {"tmax", "tmin", "prcp"} <= set(df.columns)
    with pytest.raises(S.SourceAccessError):
        parse_daymet_csv("no header here")


def test_weather_adapter_monthly_and_drops(cfg, rr, tmp_path):
    pts = [{"point_id": "A", "lat": 42.0, "lon": -93.0}, {"point_id": "B", "lat": 41.0, "lon": -92.0},
           {"point_id": "OFF", "lat": 60.0, "lon": -93.0},    # outside Daymet extent
           {"point_id": "BAD", "lat": 40.0, "lon": -90.0}]    # request fails
    weather_cfg(cfg, pts)
    adapter = WeatherAdapter()
    ws = cfg["data_sources"]["ingest"]["weather"]
    routes = {adapter.request_url(ws, 42.0, -93.0): daymet_text(2020),
              adapter.request_url(ws, 41.0, -92.0): daymet_text(2020, tmax=22.0)}
    res = adapter.fetch(cfg, tmp_path / "raw", rr, session=FakeSession(routes), processed=tmp_path / "p")
    assert res.ok and res.rows["points_fetched"] == 2
    reasons = {d["point_id"]: d["reason"] for d in res.dropped}
    assert reasons["OFF"] == "outside Daymet extent" and reasons["BAD"].startswith("request failed")
    m = pd.read_parquet(res.outputs["weather_monthly"])
    a = m[m.point_id == "A"]
    assert len(a) == 12 and set(a.columns) >= {"tmax_mean", "tmin_mean", "precip_total", "n_days"}
    assert a.loc[a.month == 1, "precip_total"].iloc[0] == pytest.approx(62.0)
    assert (tmp_path / "raw" / "daymet" / "A_2020_2020.csv").is_file()


def test_weather_existing_raw_is_reused_not_overwritten(cfg, rr, tmp_path):
    weather_cfg(cfg, [{"point_id": "A", "lat": 42.0, "lon": -93.0}])
    raw = tmp_path / "raw" / "daymet" / "A_2020_2020.csv"
    raw.parent.mkdir(parents=True)
    raw.write_text(daymet_text(2020), encoding="utf-8")
    before = raw.read_bytes()
    sess = FakeSession({})
    res = WeatherAdapter().fetch(cfg, tmp_path / "raw", rr, session=sess, processed=tmp_path / "p")
    assert res.ok and sess.calls == [] and raw.read_bytes() == before


def test_weather_all_requests_fail_is_blocked(cfg, rr, tmp_path):
    weather_cfg(cfg, [{"point_id": "A", "lat": 42.0, "lon": -93.0}])
    res = WeatherAdapter().fetch(cfg, tmp_path / "raw", rr, session=FakeSession({}), processed=tmp_path / "p")
    assert res.status == S.STATUS_BLOCKED and "404" in res.reason


def test_load_points_dedup_and_points_file(tmp_path):
    f = tmp_path / "pts.csv"
    pd.DataFrame({"point_id": ["A", "C"], "lat": [1.0, "x"], "lon": [2.0, 3.0]}).to_csv(f, index=False)
    pts = load_points({"points": [{"point_id": "A", "lat": 5, "lon": 6}], "points_file": str(f)})
    assert list(pts.point_id) == ["A"] and pts.lat.iloc[0] == 5
    assert pts.attrs["dropped"][0]["point_id"] == "C"


# ----------------------------------------------------------------------------- projection
LOCA = "https://cirrus.ucsd.edu/~pierce/LOCA2/NAmer/"


def write_nc(path: Path, var: str, times, value: float, units: str, lon0: float = 260.0):
    import xarray as xr

    lat = np.array([40.0, 40.0625, 40.125])
    lon = lon0 + np.array([0.0, 0.0625, 0.125])
    data = np.full((len(times), 3, 3), value, dtype="float32")
    ds = xr.Dataset({var: (("time", "lat", "lon"), data, {"units": units})},
                    coords={"time": times, "lat": lat, "lon": lon})
    ds.to_netcdf(path, engine="netcdf4")


def projection_setup(cfg, tmp_path, drop_var=None):
    p = cfg["data_sources"]["ingest"]["projection"]
    p["points"] = [{"point_id": "C_19153", "lat": 40.05, "lon": -99.95},   # -99.95 == 260.05 in 0-360
                   {"point_id": "T_40.0000_-100.0000", "lat": 40.0, "lon": -100.0}]  # trial: no projection
    p["historical_years"] = [2013, 2014]
    p["points_file"] = None
    sc = cfg["climate_gap"]["scenarios"]
    sc.update({"climate_models": ["M1"], "pathways": ["ssp245"], "model_runs": {"M1": "r1i1p1f1"},
               "period_start_year": 2043, "period_end_year": 2046})
    nc = tmp_path / "nc"
    nc.mkdir(exist_ok=True)
    spec = {  # (scenario, chunk) -> times
        ("historical", "1950-2014"): pd.date_range("2013-01-01", periods=24, freq="MS") + pd.Timedelta(days=14),
        ("ssp245", "2015-2044"): pd.date_range("2043-01-01", periods=24, freq="MS") + pd.Timedelta(days=14),
        ("ssp245", "2045-2074"): pd.date_range("2045-01-01", periods=24, freq="MS") + pd.Timedelta(days=14),
    }
    units = {"tasmax": ("K", 300.0), "tasmin": ("K", 290.0), "pr": ("kg m-2 s-1", 1e-5)}
    routes = {}
    for var, (u, val) in units.items():
        if var == drop_var:
            continue
        county = var in ("tasmax", "tasmin")   # temperature: county-average files; pr: full grid
        for (scen, chunk), times in spec.items():
            if county:
                fn = f"{var}.M1.{scen}.r1i1p1f1.{chunk}.LOCA_16thdeg_v1.monthly.US_county_avg.nc"
                write_county_nc(nc / fn, var, times, val)
            else:
                fn = f"{var}.M1.{scen}.r1i1p1f1.{chunk}.LOCA_16thdeg_v1.monthly.nc"
                write_nc(nc / fn, var, times, val, u)
            routes[f"{LOCA}M1/0p0625deg/r1i1p1f1/{scen}/{var}/{fn}"] = (nc / fn).read_bytes()
        # decoys: the file kind that is not used for this variable, and a daily file
        for scen, _ in spec:
            d = f"{LOCA}M1/0p0625deg/r1i1p1f1/{scen}/{var}/"
            names = [n.rsplit("/", 1)[-1] for n in routes if n.startswith(d)]
            other = (f"{var}.M1.{scen}.r1i1p1f1.2015-2044.LOCA.monthly.nc" if county
                     else f"{var}.M1.{scen}.r1i1p1f1.2015-2044.LOCA.monthly.US_county_avg.nc")
            routes[d] = listing(*names, other, f"{var}.M1.{scen}.r1i1p1f1.2015-2044.LOCA.daily.nc")
    return routes


def write_county_nc(path: Path, var: str, times, kelvin: float):
    """County-average file as published by LOCA2: region axis, units '1', Kelvin per history."""
    import xarray as xr

    names = ["US19153 IA Polk", "US01001 AL Autauga"]
    chars = np.array([list(n.ljust(20)) for n in names], dtype="S1")
    data = np.full((len(times), 2), kelvin, dtype="float32")
    ds = xr.Dataset(
        {f"{var}_tavg": (("time", "region"), data,
                         {"units": "1", "history": f"processed as {var[:3]}max@degK"}),
         "region_name": (("region", "nchar"), chars)},
        coords={"time": times, "region": np.array([1.0, 2.0], dtype="float32")})
    ds.to_netcdf(path, engine="netcdf4")


def test_projection_helpers():
    assert file_year_range("tasmax.M.ssp245.r1.2015-2044.LOCA.monthly.nc") == (2015, 2044)
    names = ["a.2015-2044.monthly.nc", "a.2045-2074.monthly.nc", "a.2075-2100.monthly.nc",
             "a.2015-2044.monthly.US_county_avg.nc", "a.2015-2044.daily.nc"]
    got = select_files(names, r"\.monthly\.nc$", "county_avg", (2041, 2060))
    assert got == ["a.2015-2044.monthly.nc", "a.2045-2074.monthly.nc"]
    assert convert_units(np.array([300.0]), "tasmax", "K", np.array([31.0]))[0] == pytest.approx(26.85)
    assert convert_units(np.array([1e-5]), "pr", "kg m-2 s-1", np.array([31.0]))[0] == pytest.approx(26.784)
    with pytest.raises(S.SourceAccessError):
        convert_units(np.array([1.0]), "pr", "furlongs", np.array([30.0]))


def test_projection_adapter_end_to_end(cfg, rr, tmp_path):
    routes = projection_setup(cfg, tmp_path)
    sess = FakeSession(routes)
    res = ProjectionAdapter().fetch(cfg, tmp_path / "raw", rr, session=sess, processed=tmp_path / "proc")
    assert res.ok, res.reason
    t = pd.read_parquet(res.outputs["projection_monthly"])
    assert set(t.scenario) == {"historical", "ssp245"} and set(t.model) == {"M1"}
    assert t[t.scenario == "historical"].year.min() == 2013 and t.year.max() == 2046
    assert len(t[t.scenario == "ssp245"]) == 4 * 12                     # chunks stitched, 4 years
    jan = t[(t.scenario == "ssp245") & (t.year == 2043) & (t.month == 1)].iloc[0]
    assert jan.tmax_mean == pytest.approx(26.85, abs=1e-3) and jan.tmin_mean == pytest.approx(16.85, abs=1e-3)
    assert jan.precip_total == pytest.approx(1e-5 * 86400 * 31, rel=1e-4)
    assert set(t.point_id) == {"C_19153"}                                # trial point not projected
    assert any("trial locations" in str(d.get("reason", "")) for d in res.dropped)
    # decoys were never requested: daily files, full-grid temperature, county-average pr
    assert not any(".daily." in c for c in sess.calls)
    assert not any(("tasmax." in c or "tasmin." in c) and c.endswith(".monthly.nc") for c in sess.calls)
    assert not any("/pr/" in c and "county_avg" in c for c in sess.calls)


def test_county_helpers():
    assert region_fips(["US01001 AL Autauga", "US19153 IA Polk", "bogus"]) == ["01001", "19153", None]
    hist = "ncunary ... tmax@degK ..."
    out = county_temperature_to_degc(np.array([300.0, 1e20]), "1", hist)
    assert out[0] == pytest.approx(26.85) and np.isnan(out[1])
    with pytest.raises(S.SourceAccessError):                 # no Kelvin marker: unit unknown
        county_temperature_to_degc(np.array([300.0]), "1", "")
    with pytest.raises(S.SourceAccessError):                 # marker present but values not Kelvin-like
        county_temperature_to_degc(np.array([20.0]), "1", hist)


def test_projection_incomplete_variable_set_is_dropped(cfg, rr, tmp_path):
    routes = projection_setup(cfg, tmp_path, drop_var="tasmin")
    for scen in ("historical", "ssp245"):
        routes[f"{LOCA}M1/0p0625deg/r1i1p1f1/{scen}/tasmin/"] = listing()
    res = ProjectionAdapter().fetch(cfg, tmp_path / "raw", rr, session=FakeSession(routes),
                                    processed=tmp_path / "proc")
    assert res.status == S.STATUS_BLOCKED and "no LOCA2" in res.reason


def test_projection_gate_without_approval_is_blocked(cfg, rr, tmp_path):
    del cfg["data_sources"]["sources"]["climate_projection"]["gate_approval"]
    res = ProjectionAdapter().fetch(cfg, tmp_path / "raw", rr, session=FakeSession({}))
    assert res.status == S.STATUS_BLOCKED and "storage_threshold_gb" in res.reason


def test_extract_points_blocks_and_far_points(tmp_path):
    times = pd.date_range("2000-01-01", periods=30, freq="MS") + pd.Timedelta(days=14)
    f = tmp_path / "x.nc"
    write_nc(f, "tasmax", times, 280.0, "K")
    pts = pd.DataFrame({"point_id": ["near", "far"], "lat": [40.0, 10.0], "lon": [-100.0, -100.0]})
    a = extract_points(f, "tasmax", pts, (2000, 2002), block=4)
    b = extract_points(f, "tasmax", pts, (2000, 2002), block=1000)
    pd.testing.assert_frame_equal(a, b)
    assert set(a.point_id) == {"near"} and len(a) == 30 and a.attrs["far_points"] == ["far"]
    assert a.value.iloc[0] == pytest.approx(6.85, abs=1e-3)


def test_extract_points_noleap_calendar_days_in_month(tmp_path):
    import xarray as xr

    times = xr.date_range("2001-01-01", periods=12, freq="MS", calendar="noleap", use_cftime=True)
    f = tmp_path / "pr.nc"
    write_nc(f, "pr", times, 1e-5, "kg m-2 s-1", lon0=260.0)
    pts = pd.DataFrame({"point_id": ["p"], "lat": [40.0], "lon": [-100.0]})
    out = extract_points(f, "pr", pts, (2001, 2001))
    feb = out[out.month == 2].value.iloc[0]
    assert feb == pytest.approx(1e-5 * 86400 * 28, rel=1e-4)


# ----------------------------------------------------------------------------- NASS
QS_COLS = ["SOURCE_DESC", "COMMODITY_DESC", "UTIL_PRACTICE_DESC", "AGG_LEVEL_DESC", "SHORT_DESC",
           "YEAR", "STATE_FIPS_CODE", "STATE_ALPHA", "COUNTY_CODE", "COUNTY_NAME", "VALUE", "EXTRA"]
AC, BU = "CORN, GRAIN - ACRES HARVESTED", "CORN, GRAIN - PRODUCTION, MEASURED IN BU"


def qs_row(short, year, value, county="001", name="ADAMS", src="SURVEY", agg="COUNTY", state="19"):
    return ["SURVEY" if src == "SURVEY" else src, "CORN", "GRAIN", agg, short, str(year), state,
            "IA", county, name, value, "x"]


def qs_gz() -> bytes:
    rows = [
        qs_row(AC, 2020, "1,000"), qs_row(BU, 2020, "180,000"),
        qs_row(AC, 2020, "(D)", county="003", name="ALLAMAKEE"),             # suppressed -> missing
        qs_row(BU, 2020, "5,000", county="003", name="ALLAMAKEE"),
        qs_row(AC, 2020, "50", county="998", name="OTHER (COMBINED) COUNTIES"),
        qs_row(AC, 2020, "9", name="X", src="CENSUS"),                      # wrong source
        qs_row(AC, 2020, "9", agg="STATE"),                                 # wrong level
        qs_row("CORN, GRAIN, IRRIGATED - ACRES HARVESTED", 2020, "9"),      # wrong statistic
        qs_row(AC, 1990, "9"),                                              # outside years
        qs_row(AC, 2020, "1,000"),                                          # duplicate
    ]
    text = "\t".join(QS_COLS) + "\n" + "\n".join("\t".join(r) for r in rows) + "\n"
    return gzip.compress(text.encode("utf-8"))


NASS_URL = "https://www.nass.usda.gov/sites/default/files/datasets/qs.crops_20261128.txt.gz"


def test_nass_filter_and_conversion(cfg, rr, tmp_path):
    url = cfg["data_sources"]["ingest"]["nass"]["bulk_url"]
    res = NASSAdapter().fetch(cfg, tmp_path / "raw", rr, session=FakeSession({url: qs_gz()}),
                              processed=tmp_path / "p")
    assert res.ok, res.reason
    t = pd.read_parquet(res.outputs["nass_county_corn"]).set_index("fips")
    assert list(t.index) == ["19001", "19003"]
    assert t.loc["19001", "harvested_acres"] == 1000 and t.loc["19001", "production_bu"] == 180000
    assert t.loc["19001", "harvested_ha"] == pytest.approx(404.68564, rel=1e-5)
    assert t.loc["19001", "production_mg"] == pytest.approx(4572.211, rel=1e-5)
    assert np.isnan(t.loc["19003", "harvested_acres"]) and t.loc["19003", "production_bu"] == 5000
    c = res.subset["counts"]
    assert c["suppressed_values"] == 1 and c["other_counties_dropped"] == 1 and c["duplicates_dropped"] == 1
    assert res.raw_files[0]["sha256"] and (tmp_path / "raw" / "nass" / url.rsplit("/", 1)[-1]).is_file()


def test_nass_missing_columns_and_discovery(cfg, tmp_path):
    bad = tmp_path / "bad.txt"
    bad.write_text("A\tB\n1\t2\n", encoding="utf-8")
    with pytest.raises(S.SourceAccessError):
        filter_quickstats(bad, cfg["data_sources"]["ingest"]["nass"])
    page = '<a href="/sites/default/files/datasets/qs.crops_20250101.txt.gz">a</a>' \
           '<a href="/sites/default/files/datasets/qs.crops_20261128.txt.gz">b</a>'
    sess = FakeSession({"https://www.nass.usda.gov/datasets": page})
    assert discover_bulk_url(sess, "https://www.nass.usda.gov/datasets") == NASS_URL


def test_nass_http_401_is_blocked(cfg, rr, tmp_path):
    res = NASSAdapter().fetch(cfg, tmp_path / "raw", rr, session=FakeSession({}), processed=tmp_path / "p")
    assert res.status == S.STATUS_BLOCKED and not list((tmp_path / "raw" / "nass").glob("qs.crops_*.txt.gz"))


# ----------------------------------------------------------------------------- gating and modes
def test_unverified_source_is_blocked_without_network(cfg, rr, tmp_path):
    cfg["data_sources"]["sources"]["nass"]["status"] = "unverified"
    sess = FakeSession({})
    res = NASSAdapter().fetch(cfg, tmp_path / "raw", rr, session=sess)
    assert res.status == S.STATUS_BLOCKED and "not verified" in res.reason and sess.calls == []


def test_registration_gate_needs_key(cfg, rr, tmp_path, monkeypatch):
    entry = cfg["data_sources"]["sources"]["nass"]
    entry.update({"requires_api_key": True, "api_key_env": "TS_TEST_KEY"})
    monkeypatch.delenv("TS_TEST_KEY", raising=False)
    assert NASSAdapter().fetch(cfg, tmp_path / "raw", rr, session=FakeSession({})).status == "blocked"
    monkeypatch.setenv("TS_TEST_KEY", "k")
    assert NASSAdapter().gate_reason(cfg) == ""


def test_coverage_decision_modes(rr):
    ok = lambda n: S.SourceResult(n, S.STATUS_OK)  # noqa: E731
    blocked = lambda n: S.blocked_result(n, "gated", rr)  # noqa: E731
    full = {n: ok(n) for n in ADAPTERS}
    assert S.coverage_decision("WHERE", full).mode == S.MODE_FULL
    red = dict(full, projection=blocked("projection"), nass=blocked("nass"))
    d = S.coverage_decision("WHERE", red, rr)
    assert d.mode == S.MODE_REDUCED and d.dropped_inputs == ["projection", "nass"]
    assert rr.notes["coverage_mode"]["WHERE"]["dropped_inputs"] == ["projection", "nass"]
    no_weather = dict(full, weather=blocked("weather"))
    d2 = S.coverage_decision("WHERE", no_weather)
    assert d2.mode == S.MODE_BLOCKED and d2.blocked_required == ["weather"]
    assert S.coverage_decision("WHAT", {"g2f": ok("g2f")}).mode == S.MODE_REDUCED   # soil/weather absent


def test_run_all_continues_after_blocked_source(cfg, rr, tmp_path):
    out = S.run_all(cfg, tmp_path / "raw", rr, only=["nass", "soil"], session=FakeSession({}),
                    processed=tmp_path / "p")
    assert set(out) == {"nass", "soil"} and all(r.status == "blocked" for r in out.values())


def test_describe_and_registry():
    assert set(ADAPTERS) == {"g2f", "soil", "weather", "projection", "nass"}
    for name, cls in ADAPTERS.items():
        d = cls().describe()
        assert d["adapter"] == name and d["outputs"] and d["description"]


def test_write_parquet_handles_mixed_object_column(tmp_path, rr):
    df = pd.DataFrame({"a": [1, "x", None], "b": [1.0, 2.0, 3.0]})
    p = S.write_parquet(df, tmp_path / "t.parquet", rr)
    back = pd.read_parquet(p)
    assert list(back["a"].astype(object).where(back["a"].notna(), None)) == ["1", "x", None]
    assert str(p) in rr.outputs and not list(tmp_path.glob("*.tmp"))


def test_cache_download_still_refuses_overwrite(tmp_path):
    from trialshift.ingest.cache import download

    dest = tmp_path / "f.bin"
    dest.write_bytes(b"x")
    with pytest.raises(RawWriteConflictError):
        download("http://u/f", dest, session=FakeSession({"http://u/f": b"y"}))
