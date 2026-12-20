"""Tests for scripts/build_static_fallback.py (task 14.5; Requirements 21.6, 21.7)."""
import importlib.util
import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("build_static_fallback", REPO / "scripts" / "build_static_fallback.py")
bsf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bsf)

MANIFEST = {
    "run_id": "run-xyz", "generated_at": "2026-01-02T03:04:05Z", "source": "unit-test source",
    "data_version": "v", "evidence_type": "PROJECTED", "units": "ratio", "scenario": "ssp245",
    "period": "2041-2060", "split": None, "sample_size": 3, "assumptions": "a", "limitations": "lim text",
    "status": "computed",
}


def _fig(data, stem, objective="objective_1_climate_gap", **mf):
    (data / stem).parent.mkdir(parents=True, exist_ok=True)
    (data / f"{stem}.png").write_bytes(b"\x89PNG")
    (data / f"{stem}.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8")
    (data / f"{stem}.manifest.json").write_text(json.dumps({**MANIFEST, **mf}), encoding="utf-8")
    return {"path": f"outputs/{stem}.png", "files": [f"{stem}.png", f"{stem}.svg"],
            "manifest": f"{stem}.manifest.json", "objective": objective}


def _index(data, entries):
    (data / "showcase_index.json").write_text(json.dumps({"entries": entries, "excluded": []}), encoding="utf-8")


def _build(tmp_path, entries):
    data, out = tmp_path / "data", tmp_path / "out"
    data.mkdir(exist_ok=True)
    _index(data, entries)
    assert bsf.main(["--data", str(data), "--out", str(out)]) == 0
    return (out / "index.html").read_text(encoding="utf-8"), out


def test_figure_shows_manifest_fields_and_landing_text(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    page, out = _build(tmp_path, [_fig(data, "climate_gap/figures/gap_map_ssp245")])
    assert "Research project | U.S. maize case study" in page
    for s in ("Where to test", "What to select", "What to test next", "Methods and evidence", "Limitations"):
        assert s in page
    for v in ("PROJECTED", "run-xyz", "2026-01-02T03:04:05Z", "unit-test source", "ssp245", "lim text"):
        assert v in page
    assert 'alt="' in page and (out / "data" / "climate_gap/figures/gap_map_ssp245.png").is_file()


def test_missing_and_non_computed_items_render_not_evaluated(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    entries = [_fig(data, "prediction/figures/model_comparison", "objective_2_prediction", status="not evaluated"),
               _fig(data, "prediction/figures/calibration", "objective_2_prediction", evidence_type="BOGUS")]
    page, _ = _build(tmp_path, entries)
    assert page.count(bsf.NOT_EVALUATED) >= 5  # both bad items, plus never-exported expected figures
    assert "evidence label missing" in page


def test_no_index_renders_not_evaluated_everywhere(tmp_path):
    out = tmp_path / "out"
    assert bsf.main(["--data", str(tmp_path / "nothing"), "--out", str(out)]) == 0
    page = (out / "index.html").read_text(encoding="utf-8")
    assert page.count(bsf.NOT_EVALUATED) >= 4


def test_demo_and_excluded_items_never_appear(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    demo = _fig(data, "climate_gap/figures/demo_map")
    restricted = _fig(data, "prediction/restricted/secret_fig", "objective_2_prediction")
    env = _fig(data, "prediction/env_level_predictions", "objective_2_prediction")
    page, out = _build(tmp_path, [demo, restricted, env])
    for needle in ("demo_map", "Demo map", "secret_fig", "env_level", "Env level"):
        assert needle not in page
    assert not (out / "data" / "prediction" / "restricted").exists()
    assert not list((out / "data").rglob("*demo*"))


def test_no_external_urls_or_money_text(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    page, out = _build(tmp_path, [_fig(data, "climate_gap/figures/trial_map")])
    css = (out / "styles.css").read_text(encoding="utf-8")
    for text in (page, css):
        assert not re.search(r"(src|href)=\"(https?:)?//", text)
        assert "@import" not in text and "url(http" not in text
    assert not re.search(r"\bROI\b|\$|dollar|USD", page, re.I)


@pytest.mark.skipif(not (REPO / "web" / "public" / "data" / "showcase_index.json").is_file(),
                    reason="Showcase data folder not built")
def test_real_data_page_is_clean(tmp_path):
    out = tmp_path / "out"
    assert bsf.main(["--out", str(out)]) == 0
    page = (out / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"(src|href)=\"(https?:)?//", page)
    assert not re.search(r"\bROI\b|\$|dollar|\bUSD\b", page, re.I)
    assert not re.search(r"(src|href)=\"data/[^\"]*(env_level|restricted|smoke|demo)", page, re.I)
    assert "ILLUSTRATIVE" not in page
    assert "Research project | U.S. maize case study" in page
