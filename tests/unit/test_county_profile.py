"""Tests for the county climate profile and production exports (task 26.1, M5g; Requirements 28.3, 28.4, 28.13, 28.14)."""
from __future__ import annotations

import csv
import importlib.util
import json
import re
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from trialshift.config import load_config
from trialshift.export import county_profile as cp
from trialshift.export.manifest import load_schema, validate_manifest

REPO = Path(__file__).resolve().parents[2]
GAP = REPO / "outputs" / "climate_gap"
PROFILE = GAP / "county_climate_profile.csv"
PRODUCTION = GAP / "county_production.csv"
WEB_DATA = REPO / "web" / "public" / "data"

_spec = importlib.util.spec_from_file_location("build_showcase_data", REPO / "scripts" / "build_showcase_data.py")
bsd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bsd)

needs_outputs = pytest.mark.skipif(not (PROFILE.is_file() and PRODUCTION.is_file()),
                                   reason="county profile exports not built")


# ---------------------------------------------------------------- pure logic on a small fixture
def _clim(rows):
    return pd.DataFrame(rows, columns=["region_id", *cp.COVARIATES])


HIST = _clim([("01001", 30.0, 15.0, 500.0, 1800.0), ("01003", 28.0, 14.0, 600.0, 1700.0),
              ("01005", 26.0, 12.0, 700.0, 1500.0)])
GFDL = _clim([("01001", 32.0, 17.0, 550.0, 2000.0), ("01003", 29.0, 15.0, 580.0, 1750.0)])
ACCESS = _clim([("01001", 33.0, 17.5, 530.0, 2100.0), ("01003", 30.0, 16.0, 640.0, 1800.0),
                ("01005", 28.0, 14.0, 720.0, 1600.0)])


def test_ensemble_delta_is_the_mean_of_per_model_differences():
    d = cp.ensemble_delta(HIST, {"GFDL": GFDL, "ACCESS": ACCESS}, "ssp245").set_index("region_id")
    assert d.loc["01001", "tmax_mean"] == pytest.approx(((32 - 30) + (33 - 30)) / 2)
    assert d.loc["01003", "precip_total"] == pytest.approx(((580 - 600) + (640 - 600)) / 2)
    assert d.loc["01001", "n_models"] == 2


def test_ensemble_delta_uses_available_models_and_never_invents_zero():
    d = cp.ensemble_delta(HIST, {"GFDL": GFDL, "ACCESS": ACCESS}, "ssp245").set_index("region_id")
    assert d.loc["01005", "n_models"] == 1  # only ACCESS covers this county
    assert d.loc["01005", "tmax_mean"] == pytest.approx(28 - 26)
    none = cp.ensemble_delta(HIST, {"GFDL": GFDL}, "ssp245").set_index("region_id")
    assert none.loc["01005", "n_models"] == 0
    assert none.loc[["01005"], list(cp.COVARIATES)].isna().all().all()


def test_profile_frame_columns_status_and_null_stays_null():
    regions = pd.DataFrame({"region_id": ["01001", "01003", "01005", "01007"],
                            "region_name": ["A County", "B County", "C County", "D County"],
                            "state": ["AL"] * 4})
    scen = {"ssp245": {"GFDL": GFDL, "ACCESS": ACCESS}, "ssp585": {"ACCESS": ACCESS}}
    f = cp.profile_frame(regions, HIST, scen).set_index("fips")
    assert list(f.reset_index().columns) == cp.profile_columns()
    assert f.loc["01001", "status"] == cp.STATUS_COMPLETE
    assert f.loc["01001", "evidence_label"] == "PROJECTED" and f.loc["01001", "evidence_observed"] == "OBSERVED"
    assert f.loc["01007", "status"] == cp.NOT_EVALUATED  # no observed climate, no change
    assert f.loc[["01007"], ["tmax_mean", "delta_tmax_mean_ssp245"]].isna().all().all()
    rec = {r["fips"]: r for r in cp.to_records(f.reset_index())}
    assert rec["01007"]["tmax_mean"] is None and rec["01007"]["evidence_label"] is None
    assert f.loc["01001", "n_models_ssp585"] == 1


def test_production_frame_mean_over_baseline_years_and_null_for_unpublished():
    regions = pd.DataFrame({"region_id": ["01001", "01003"], "region_name": ["A", "B"], "state": ["AL", "AL"]})
    nass = pd.DataFrame({"fips": ["01001"] * 4, "year": [1994, 1995, 1996, 2014],
                         "production_bu": [999.0, 100.0, np.nan, 300.0]})
    w = pd.DataFrame({"region_id": ["01001", "01003"], "production_weight_normalized": [0.4, np.nan]})
    f = cp.production_frame(regions, nass, w, 1995, 2014).set_index("fips")
    assert f.loc["01001", "production_bu_mean_annual"] == pytest.approx(200.0)  # 1994 and the NaN year left out
    assert f.loc["01001", "n_years_published"] == 2 and f.loc["01001", "status"] == cp.STATUS_COMPLETE
    assert pd.isna(f.loc["01003", "production_bu_mean_annual"]) and f.loc["01003", "n_years_published"] == 0
    assert f.loc["01003", "status"] == cp.NOT_EVALUATED


def test_record_level_column_names_are_refused():
    with pytest.raises(cp.CountyProfileError):
        cp.check_no_record_level(["fips", "hybrid"], "t")
    cp.check_no_record_level(cp.profile_columns(), "county_climate_profile")
    cp.check_no_record_level(cp.PRODUCTION_COLUMNS, "county_production")


# ---------------------------------------------------------------- the real exports
def _read(path):
    return pd.read_csv(path, dtype={"fips": str})


@needs_outputs
@pytest.mark.parametrize("path", [PROFILE, PRODUCTION])
def test_all_997_fips_present_unique_and_five_digits(path):
    df = _read(path)
    assert len(df) == 997 and df["fips"].is_unique
    assert df["fips"].str.fullmatch(r"\d{5}").all()
    obs = pd.read_csv(GAP / "coverage_observed.csv", dtype={"region_id": str})
    assert set(df["fips"]) == set(obs["region_id"])


@needs_outputs
@pytest.mark.parametrize("path,units", [(PROFILE, ["degC", "mm per season", "degC-days per season"]),
                                         (PRODUCTION, ["bushels per year"])])
def test_manifest_valid_has_units_and_no_money_wording(path, units):
    m = json.loads(path.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert validate_manifest(m, load_schema()) == []
    assert all(u in m["units"] for u in units) and m["status"] == "computed" and m["sample_size"] == 997
    text = " ".join(str(v) for v in m.values())
    assert not re.search(r"\$|\bUSD\b|\bdollar|\bROI\b|return on investment", text, flags=re.IGNORECASE)
    index = json.loads((REPO / "outputs" / "exports_index.json").read_text(encoding="utf-8"))
    e = next(x for x in index["entries"] if x["path"].endswith(path.name))
    assert e["run_id"] == m["run_id"] and e["evidence_type"] == m["evidence_type"]
    assert (REPO / "outputs" / "run_records" / f"{m['run_id']}.json").is_file()


@needs_outputs
def test_no_record_level_field_names_in_either_export():
    for path in (PROFILE, PRODUCTION):
        header = [h.lower() for h in next(csv.reader(path.open(encoding="utf-8")))]
        assert not set(header) & (set(cp.FORBIDDEN_COLUMN_NAMES) | set(bsd.RECORD_LEVEL_COLUMNS))
    text = PROFILE.read_text(encoding="utf-8") + PRODUCTION.read_text(encoding="utf-8")
    assert not re.search(r"\bnan\b|\binf\b", text, flags=re.IGNORECASE)


@needs_outputs
def test_production_equals_source_tables():
    prod = _read(PRODUCTION).set_index("fips")
    obs = pd.read_csv(GAP / "coverage_observed.csv", dtype={"region_id": str}).set_index("region_id")
    nass = pd.read_parquet(REPO / "data" / "processed" / "nass_county_corn.parquet")
    b = nass[nass["year"].between(1995, 2014)].dropna(subset=["production_bu"])
    mean = b.groupby("fips")["production_bu"].mean()
    n = b.groupby("fips")["production_bu"].size()
    for fips in prod.index[::37]:  # sample of counties
        assert prod.loc[fips, "production_weight_normalized"] == pytest.approx(obs.loc[fips, "production_weight_normalized"])
        assert prod.loc[fips, "county_name"] == obs.loc[fips, "region_name"]
        assert prod.loc[fips, "production_bu_mean_annual"] == pytest.approx(mean[fips], abs=0.01)
        assert prod.loc[fips, "n_years_published"] == n[fips]
    assert prod["production_weight_normalized"].sum() == pytest.approx(1.0, abs=1e-4)


@pytest.fixture(scope="module")
def rebuilt():
    cfg = load_config("climate_gap")
    _, inp, tables = cp.load_processed(REPO, cfg)
    scen = {}
    for (path, model), t in tables.scenarios.items():
        scen.setdefault(path, {})[model] = t
    return cp.profile_frame(inp.regions, tables.hist, scen), tables


@needs_outputs
def test_climate_profile_equals_the_pipeline_tables_rebuilt_from_processed_data(rebuilt):
    frame, tables = rebuilt
    got = _read(PROFILE).set_index("fips")
    exp = frame.set_index("fips")
    assert set(got.index) == set(exp.index)
    num = [c for c in cp.profile_columns() if c not in ("fips", "county_name", "state", "evidence_observed",
                                                         "evidence_change", "evidence_label", "status")]
    pd.testing.assert_frame_equal(got.loc[exp.index, num].astype(float), exp[num].astype(float),
                                  check_exact=False, atol=1e-4, rtol=0)
    # the rebuilt baseline is the pipeline's: it reproduces the exported coverage distance inputs
    hist = tables.hist.set_index("region_id")
    sample = got.index[::50]
    for c in cp.COVARIATES:
        assert np.allclose(got.loc[sample, c].to_numpy(float), hist.loc[sample, c].to_numpy(float), atol=1e-4)


@needs_outputs
def test_delta_is_projected_minus_baseline_averaged_over_both_models(rebuilt):
    _, tables = rebuilt
    got = _read(PROFILE).set_index("fips")
    hist = tables.hist.set_index("region_id")
    fips = got.index[123]
    for path in cp.PATHWAYS:
        models = [t.set_index("region_id") for (p, _m), t in tables.scenarios.items() if p == path]
        assert len(models) == 2 and got.loc[fips, f"n_models_{path}"] == 2
        for c in cp.COVARIATES:
            want = np.mean([m.loc[fips, c] - hist.loc[fips, c] for m in models])
            assert got.loc[fips, cp.delta_column(c, path)] == pytest.approx(want, abs=1e-4)


# ---------------------------------------------------------------- showcase validation and copy
def _copy_repo_slice(tmp_path, names=("county_climate_profile", "county_production")):
    for sub in ("configs/schema",):
        (tmp_path / sub).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(REPO / "configs" / "schema" / "manifest_schema.json", tmp_path / "configs/schema/manifest_schema.json")
    (tmp_path / "outputs" / "climate_gap").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(REPO / "outputs" / "decision_log.jsonl", tmp_path / "outputs" / "decision_log.jsonl")
    entries = []
    for n in names:
        for ext in (".csv", ".manifest.json"):
            shutil.copyfile(GAP / f"{n}{ext}", tmp_path / "outputs" / "climate_gap" / f"{n}{ext}")
        m = json.loads((GAP / f"{n}.manifest.json").read_text(encoding="utf-8"))
        entries.append({"path": f"outputs/climate_gap/{n}.csv", "files": [f"outputs/climate_gap/{n}.csv"],
                        "manifest": f"outputs/climate_gap/{n}.manifest.json", "evidence_type": m["evidence_type"],
                        "status": m["status"], "run_id": m["run_id"]})
    (tmp_path / "outputs" / "exports_index.json").write_text(json.dumps({"entries": entries}), encoding="utf-8")
    return tmp_path


@needs_outputs
def test_showcase_validation_accepts_and_copies_both_exports(tmp_path):
    root = _copy_repo_slice(tmp_path)
    assert bsd.main(["--root", str(root), "--out", str(root / "web" / "public" / "data")]) == 0
    for n in ("county_climate_profile", "county_production"):
        assert (root / "web/public/data/climate_gap" / f"{n}.csv").read_bytes() == (GAP / f"{n}.csv").read_bytes()
        assert (root / "web/public/data/climate_gap" / f"{n}.manifest.json").is_file()


@needs_outputs
@pytest.mark.parametrize("mutate", ["nan_text", "duplicate_fips", "record_level_column", "missing_units",
                                     "run_id_mismatch", "short_table"])
def test_showcase_validation_rejects_a_bad_export(tmp_path, mutate):
    root = _copy_repo_slice(tmp_path, ("county_climate_profile",))
    csv_path = root / "outputs/climate_gap/county_climate_profile.csv"
    mpath = root / "outputs/climate_gap/county_climate_profile.manifest.json"
    lines = csv_path.read_text(encoding="utf-8").split("\n")
    m = json.loads(mpath.read_text(encoding="utf-8"))
    if mutate == "nan_text":
        parts = lines[1].split(","); parts[3] = "nan"; lines[1] = ",".join(parts)
    elif mutate == "duplicate_fips":
        lines[2] = lines[1]
    elif mutate == "record_level_column":
        lines[0] = lines[0].replace("county_name", "hybrid")
    elif mutate == "short_table":
        lines = lines[:-3] + [""]
    elif mutate == "missing_units":
        m["units"] = "none"
    else:
        idx = json.loads((root / "outputs/exports_index.json").read_text(encoding="utf-8"))
        idx["entries"][0]["run_id"] = "someone-else"
        (root / "outputs/exports_index.json").write_text(json.dumps(idx), encoding="utf-8")
    csv_path.write_text("\n".join(lines), encoding="utf-8")
    mpath.write_text(json.dumps(m), encoding="utf-8")
    assert bsd.main(["--root", str(root), "--out", str(root / "web" / "public" / "data")]) == 1
    assert not (root / "web").exists()


@needs_outputs
def test_real_index_lists_both_exports_and_the_copies_are_within_the_size_budget():
    cleared, _excluded, violations = bsd.plan(REPO)
    assert violations == []
    got = {Path(e["path"]).name for e in cleared}
    assert {"county_climate_profile.csv", "county_production.csv"} <= got
    size = sum((REPO / f).stat().st_size for e in cleared for f in e["files"] if bsd._is_profile_export(f))
    assert 0 < size < bsd.PROFILE_SIZE_BUDGET_BYTES
    if (WEB_DATA / "showcase_index.json").is_file():
        copied = {Path(e["path"]).name: e for e in json.loads((WEB_DATA / "showcase_index.json").read_text())["entries"]}
        for name in ("county_climate_profile.csv", "county_production.csv"):
            if name in copied:
                assert (WEB_DATA / "climate_gap" / name).read_bytes() == (GAP / name).read_bytes()


def test_web_slugs_for_both_exports_are_registered():
    ts = (REPO / "web" / "src" / "data" / "exports.ts").read_text(encoding="utf-8")
    assert 'countyClimateProfile: "climate_gap/county_climate_profile.csv"' in ts
    assert 'countyProduction: "climate_gap/county_production.csv"' in ts
