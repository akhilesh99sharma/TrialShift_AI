"""Integration smoke test of the climate-gap run on the DEMO fixture (task 6.4)."""
import csv
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from trialshift.cli import run_with_record
from trialshift.export.manifest import Manifest, validate_manifest
from trialshift.gap import inputs as gi
from trialshift.gap import pipeline as pl
from trialshift.gap.runner import run as run_gap
from trialshift.config import load_config

pytestmark = pytest.mark.smoke
ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def smoke_out(tmp_path_factory):
    base = tmp_path_factory.mktemp("outputs")
    out = base / "smoke" / "climate_gap"
    code = run_with_record(lambda rec: run_gap(rec, root=ROOT, out_dir=out, smoke=True),
                           config={"seeds": {"global": 1}}, output_dir=base)
    assert code == 0
    return out


def test_every_export_has_valid_demo_manifest(smoke_out):
    manifests = list(smoke_out.rglob("*.manifest.json"))
    assert len(manifests) >= 15
    for m in manifests:
        man = Manifest.from_json(m.read_text(encoding="utf-8"))
        assert validate_manifest(man) == []
        assert man.evidence_type == "ILLUSTRATIVE"
        assert "demo" in man.limitations.lower()
        assert man.status == "computed"
        assert m.name.startswith("DEMO_")
    assert "showcase" not in {p.lower() for p in smoke_out.parts}


def test_figures_have_svg_and_300dpi_png(smoke_out):
    figs = smoke_out / "figures"
    for stem in ("DEMO_trial_map", "DEMO_gap_map_observed", "DEMO_gap_map_ssp245",
                 "DEMO_gap_map_ssp585", "DEMO_climate_space_explanatory"):
        assert (figs / f"{stem}.svg").is_file()
        png = figs / f"{stem}.png"
        assert png.is_file()
        # PNG pHYs chunk: 300 dpi = 11811 pixels per metre
        raw = png.read_bytes()
        i = raw.index(b"pHYs")
        assert abs(int.from_bytes(raw[i + 4:i + 8], "big") - 11811) <= 1


def test_candidates_labeled_and_no_record_level_fields(smoke_out):
    with open(smoke_out / "DEMO_candidate_regions.csv", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert rows and all(r["label"] == "climate_suitability" and r["operational_status"] == "not assessed" for r in rows)
    trial = json.loads((smoke_out / "DEMO_trial_map.geojson").read_text(encoding="utf-8"))
    for f in trial["features"]:
        assert set(f["properties"]) == {"location_id", "n_years"}
    checks = json.loads((smoke_out / "DEMO_checks.json").read_text(encoding="utf-8"))["checks"]
    assert all(c["result"] == "pass" for c in checks)


def test_pca_only_in_explanatory_file(smoke_out):
    names = {p.name for p in smoke_out.glob("*.csv")}
    assert "DEMO_climate_space_explanatory.csv" in names
    for p in smoke_out.glob("*.csv"):
        if "explanatory" not in p.name:
            assert "pc1" not in p.read_text(encoding="utf-8").splitlines()[0]


def test_summary_has_observed_and_each_scenario_and_uncertainty(smoke_out):
    s = json.loads((smoke_out / "DEMO_summary_metrics.json").read_text(encoding="utf-8"))
    assert s["observed_baseline"]["share_above_weighted"] is not None
    assert set(s["scenario_ensembles"]) == {"ssp245", "ssp585"}
    assert len(s["scenario_models"]) == 4
    assert isinstance(s["uncertainty_range"]["share_above_weighted"]["across_scenario_model"], list)
    sens = json.loads((smoke_out / "DEMO_sensitivity.json").read_text(encoding="utf-8"))
    factors = {d["factor"] for d in sens["deltas"]}
    assert {"threshold_percentile", "covariate_subset", "weighting", "climate_model_subset", "scenario_subset"} <= factors
    assert {d["alternative"] for d in sens["window_shift_deltas"]} == {"-14d", "+14d"}


def test_delta_adjust_additive_temperature_and_ratio_precip():
    months = [1, 2]
    base = pd.DataFrame({"region_id": "r", "year": 2000, "month": months, "tmax_mean": [10.0, 12.0],
                         "tmin_mean": [0.0, 2.0], "precip_total": [100.0, 0.5], "n_days": [31, 28]})
    hist = pd.DataFrame({"region_id": "r", "year": 2000, "month": months, "tmax_mean": [8.0, 9.0],
                         "tmin_mean": [-2.0, -1.0], "precip_total": [50.0, 0.2]})
    fut = hist.assign(tmax_mean=[10.0, 11.0], tmin_mean=[0.0, 1.0], precip_total=[75.0, 0.9])
    out, n_fb = pl.delta_adjust(base, hist, fut, min_ref_precip_mm=1.0)
    assert out["tmax_mean"].tolist() == [12.0, 14.0]
    assert out["tmin_mean"].tolist() == [2.0, 4.0]
    assert out["precip_total"].iloc[0] == pytest.approx(150.0)          # ratio 1.5
    assert out["precip_total"].iloc[1] == pytest.approx(0.5 + 0.7)      # additive fallback
    assert n_fb == 1


def test_gap_score_and_threshold_use_historical_only():
    cfg = load_config("climate_gap")
    inp = gi.load_demo()
    t = pl.build_tables(inp, cfg)
    w = {r: (None if pd.isna(p) else float(p)) for r, p in zip(inp.regions["region_id"], inp.regions["production_mg"])}
    a = pl.analyse(t, w, cfg)
    sc = a.observed.frame
    assert sc["weight"].sum() == pytest.approx(1.0)
    expected = np.sum(np.maximum(0, sc["coverage_distance"] - a.threshold) / a.threshold * sc["weight"].fillna(0))
    assert a.observed.summary["gap_score_weighted"] == pytest.approx(expected)
    assert "DEMO-R7" in a.excluded_regions["without_production_weight"]
    # threshold unchanged when projected tables are removed (historical-only calibration)
    t2 = pl.Tables(t.trial, t.hist, {}, t.exclusions, t.window_counts)
    assert pl.analyse(t2, w, cfg).threshold == a.threshold
