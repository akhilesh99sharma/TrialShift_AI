"""Repository contract tests over committed outputs (task 12.3; Req 6, 16, 17).

Every manifest under outputs/ (except outputs/smoke/ and restricted/) must validate against
configs/schema/manifest_schema.json. Tests skip when no outputs exist.
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import jsonschema
import pytest

from trialshift.export.evidence import _ROI_PATTERNS
from trialshift.gap.outputs import FORBIDDEN_RECORD_FIELDS

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs"
SCHEMA = json.loads((ROOT / "configs" / "schema" / "manifest_schema.json").read_text(encoding="utf-8"))
EXCLUDED = {"smoke", "restricted"}
TEXT_EXPORTS = {".csv", ".json", ".geojson", ".md", ".svg", ".txt"}


def _rel_parts(p: Path):
    return p.relative_to(OUT).parts


def _manifests():
    if not OUT.is_dir():
        return []
    return sorted(p for p in OUT.rglob("*.manifest.json") if _rel_parts(p)[0] not in EXCLUDED)


def _export_for(manifest: Path):
    stem = manifest.name[: -len(".manifest.json")]
    return [s for s in manifest.parent.glob(stem + ".*") if not s.name.endswith(".manifest.json")]


MANIFESTS = _manifests()
needs_outputs = pytest.mark.skipif(not MANIFESTS, reason="no manifested outputs present")


def _id(p):
    return p.relative_to(OUT).as_posix()


@needs_outputs
@pytest.mark.parametrize("path", MANIFESTS, ids=_id)
def test_manifest_validates_against_schema(path):
    jsonschema.validate(json.loads(path.read_text(encoding="utf-8")), SCHEMA)


@needs_outputs
@pytest.mark.parametrize("path", MANIFESTS, ids=_id)
def test_demo_artifacts_never_under_showcase(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    is_demo = path.name.startswith("DEMO_") or "demo" in (data.get("limitations") or "").lower() \
        and data.get("evidence_type") == "ILLUSTRATIVE"
    if "showcase" in _rel_parts(path)[:-1]:
        assert not is_demo, f"DEMO artifact under outputs/showcase: {path}"
        assert not path.name.startswith("DEMO_")


@needs_outputs
def test_no_demo_files_under_showcase():
    show = OUT / "showcase"
    if show.is_dir():
        assert not [p for p in show.rglob("*") if p.name.startswith("DEMO_")]


def _strip_negations(text: str) -> str:
    # Disclaimers such as "No return-on-investment or monetary claim is made" are allowed.
    return re.sub(r"(?i)\bno\b[^.\n]{0,60}?(return[- ]on[- ]investment|roi|dollar\w*|monetary)[^.\n]*", " ", text)


@needs_outputs
@pytest.mark.parametrize("path", MANIFESTS, ids=_id)
def test_no_roi_or_dollar_text_in_exports_and_captions(path):
    files = [path] + [f for f in _export_for(path) if f.suffix.lower() in TEXT_EXPORTS]
    for f in files:
        text = _strip_negations(f.read_text(encoding="utf-8", errors="replace"))
        for pat in _ROI_PATTERNS:
            m = re.search(pat, text, flags=re.IGNORECASE)
            assert not m, f"{f.relative_to(ROOT)} contains ROI/dollar text: {m.group(0)!r}"


def _columns(f: Path):
    if f.suffix == ".csv":
        with f.open(encoding="utf-8", newline="") as fh:
            return next(csv.reader(fh), [])
    if f.suffix == ".geojson":
        feats = json.loads(f.read_text(encoding="utf-8")).get("features", [])
        return sorted({k for ft in feats for k in (ft.get("properties") or {})})
    return []


@needs_outputs
@pytest.mark.parametrize("path", MANIFESTS, ids=_id)
def test_no_g2f_record_level_columns_in_manifested_exports(path):
    forbidden = {c.lower() for c in FORBIDDEN_RECORD_FIELDS}
    for f in _export_for(path):
        bad = [c for c in _columns(f) if c.lower() in forbidden]
        assert not bad, f"{f.relative_to(ROOT)} exports record-level G2F columns {bad}"
