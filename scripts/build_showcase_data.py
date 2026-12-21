"""Build the Showcase data folder ``web/public/data/`` from cleared exports (task 14.1; Decision_Log D-022).

Reads ``outputs/exports_index.json``, re-validates every entry's manifest against
``configs/schema/manifest_schema.json`` and copies only cleared aggregate files. Nothing is copied unless
every entry passes. Any violation prints a message and exits with code 1.

Violations (exit 1): restricted/smoke/raw/hidden-label paths in the index, a missing or invalid manifest,
an index/manifest mismatch, a missing listed file, or a table header with record-level columns.
Excluded without failing (reported): DEMO artifacts and the location-year tables listed in
``EXCLUDED_BY_POLICY``.

Usage: python scripts/build_showcase_data.py [--root DIR] [--out DIR]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from trialshift.export.manifest import load_schema, validate_manifest  # noqa: E402
from trialshift.allocation.export_contract import ExportContractError, validate_result_table  # noqa: E402
import check_public_data as cpd  # noqa: E402

INDEX_NAME = "showcase_index.json"
G2F_GATE_ID = "g2f-record-level-redistribution"

# Location-year rows of a redistribution-restricted source (Requirement 15.9); stay in outputs/.
EXCLUDED_BY_POLICY = {
    "outputs/prediction/env_level_predictions.csv":
        "location-year rows of a redistribution-restricted source (Requirement 15.9); not cleared",
    "outputs/prediction/env_level_failure_cases.csv":
        "location-year rows of a redistribution-restricted source (Requirement 15.9); not cleared",
}
BLOCKED_DIRS = {"restricted", "smoke", "raw", "raw_data", "hidden", "hidden_labels"}
BLOCKED_NAME_PARTS = ("record_level", "observed_values", "hidden_label", "7_testing")
RECORD_LEVEL_COLUMNS = {"plot", "plot_id", "record_id", "row_id", "sample_id", "hybrid", "hybrid_id",
                        "genotype", "y_true", "y_pred", "field_location_plot"}


def _rel(p: str) -> str:
    return p.replace("\\", "/").lstrip("/")


def _blocked_reason(rel: str) -> str | None:
    parts = [x.lower() for x in rel.split("/")]
    for d in parts[:-1]:
        if d in BLOCKED_DIRS:
            return f"path is under a blocked folder ({d})"
    name = parts[-1]
    for frag in BLOCKED_NAME_PARTS:
        if frag in name:
            return f"file name matches a blocked pattern ({frag})"
    if ".." in parts:
        return "path escapes the outputs folder"
    return None


def _is_demo(rel: str, manifest: Dict[str, Any], entry: Dict[str, Any]) -> bool:
    if "demo" in rel.lower():
        return True
    ev = str(manifest.get("evidence_type", entry.get("evidence_type", ""))).upper()
    text = f"{manifest.get('status', '')} {manifest.get('limitations', '') or ''}".lower()
    return ev == "ILLUSTRATIVE" or "demo" in str(manifest.get("status", "")).lower() or "is a demo" in text


def _csv_header(path: Path) -> List[str]:
    with path.open("r", encoding="utf-8", newline="") as fh:
        return next(csv.reader(fh), [])


# County-boundary exports (task 16.1, M5b): re-validated here before they are copied.
COUNTY_PREFIXES = ("county_gap_", "county_selection_")
COUNTY_BOUNDARY_ID = "cb_2021_us_county_20m"
COUNTY_GATE_IDS = ("m5b-census-county-boundary-download", "m5b-basemap-carto-positron")
COUNTY_EVIDENCE = {"county_gap_observed": "OBSERVED", "county_gap_ssp245": "PROJECTED",
                   "county_gap_ssp585": "PROJECTED", "county_selection": "SIMULATED"}
COUNTY_GEOMETRIES = ("Polygon", "MultiPolygon")
COUNTY_FIPS_WIDTH = 5
COUNTY_SIZE_WARN_BYTES = 3_000_000  # aim for the browser; reported, not a violation
FORBIDDEN_PROPERTY_NAMES = RECORD_LEVEL_COLUMNS | {"hybrid", "plot", "yield", "replicate", "block", "range", "pass",
                                                   "env", "env_id", "genotype", "stand_count", "date_planted"}


def _is_county_export(rel: str) -> bool:
    name = Path(rel).name
    return name.startswith(COUNTY_PREFIXES) and name.endswith(".geojson")


def _county_violations(root: Path, key: str, rel: str, manifest: Dict[str, Any]) -> List[str]:
    """Contract for a county-boundary export: polygons by FIPS, manifest source and evidence, no record-level field."""
    problems: List[str] = []
    try:
        data = json.loads((root / rel).read_text(encoding="utf-8"))
    except ValueError as exc:
        return [f"{key}: {rel}: not valid JSON ({exc})"]
    feats = data.get("features") if isinstance(data, dict) else None
    if not isinstance(data, dict) or data.get("type") != "FeatureCollection" or not isinstance(feats, list) or not feats:
        return [f"{key}: {rel}: not a non-empty FeatureCollection"]
    ids = [str((f.get("properties") or {}).get("region_id", "")) for f in feats]
    if any(len(i) != COUNTY_FIPS_WIDTH or not i.isdigit() for i in ids) or len(set(ids)) != len(ids):
        problems.append(f"{key}: {rel}: region_id must be a unique 5-digit FIPS on every feature")
    bad_geom = sorted({(f.get("geometry") or {}).get("type", "none") for f in feats} - set(COUNTY_GEOMETRIES))
    if bad_geom:
        problems.append(f"{key}: {rel}: geometry types {bad_geom} are not county polygons")
    if manifest.get("sample_size") != len(feats):
        problems.append(f"{key}: {rel}: manifest sample_size {manifest.get('sample_size')!r} != {len(feats)} features")
    names = {k.lower() for f in feats for k in (f.get("properties") or {})}
    leaked = sorted(names & FORBIDDEN_PROPERTY_NAMES)
    if leaked:
        problems.append(f"{key}: {rel}: record-level property names {leaked}")
    if COUNTY_BOUNDARY_ID not in str(manifest.get("source") or ""):
        problems.append(f"{key}: manifest source must cite the boundary file {COUNTY_BOUNDARY_ID}")
    stem = Path(rel).stem
    expected = COUNTY_EVIDENCE.get(stem) or COUNTY_EVIDENCE.get(stem.rsplit("_", 1)[0])
    if expected and manifest.get("evidence_type") != expected:
        problems.append(f"{key}: evidence_type {manifest.get('evidence_type')!r} != {expected!r} for {stem}")
    if manifest.get("status") != "computed":
        problems.append(f"{key}: status {manifest.get('status')!r} is not computed")
    return problems


# Full-US outline exports (task 20.1, M5d): outlines carry ids and flags only, never data fields.
OUTLINE_FILES = ("us_counties.json", "us_states.json")
OUTLINE_GATE_ID = "m5d-professional-redesign-us-counties"
OUTLINE_COUNTY_PROPS = {"region_id", "fips", "name", "state_fips", "state_abbr", "in_analysis"}
OUTLINE_STATE_PROPS = {"state_fips", "state_abbr", "name"}
OUTLINE_SIZE_BUDGET_BYTES = 2_000_000  # combined browser payload; reported, not a violation
BOUNDARY_LICENCE = ("U.S. Census Bureau cartographic boundary files are free to use with acknowledgement of the "
                    "U.S. Census Bureau as the source")


def _is_outline_export(rel: str) -> bool:
    return Path(rel).name in OUTLINE_FILES and "/exports/" in "/" + rel


def _outline_violations(root: Path, key: str, rel: str, manifest: Dict[str, Any]) -> List[str]:
    """Contract for us_counties.json / us_states.json: geometry plus ids and flags only, no record-level field."""
    try:
        data = json.loads((root / rel).read_text(encoding="utf-8"))
    except ValueError as exc:
        return [f"{key}: {rel}: not valid JSON ({exc})"]
    feats = data.get("features") if isinstance(data, dict) else None
    if not isinstance(data, dict) or data.get("type") != "FeatureCollection" or not isinstance(feats, list) or not feats:
        return [f"{key}: {rel}: not a non-empty FeatureCollection"]
    problems: List[str] = []
    counties = Path(rel).name == "us_counties.json"
    allowed = OUTLINE_COUNTY_PROPS if counties else OUTLINE_STATE_PROPS
    geoms = set(COUNTY_GEOMETRIES) if counties else {"MultiLineString", "LineString"}
    id_field, width = ("fips", COUNTY_FIPS_WIDTH) if counties else ("state_fips", 2)
    ids = [str((f.get("properties") or {}).get(id_field, "")) for f in feats]
    if any(len(i) != width or not i.isdigit() for i in ids) or len(set(ids)) != len(ids):
        problems.append(f"{key}: {rel}: {id_field} must be a unique {width}-digit code on every feature")
    bad_geom = sorted({(f.get("geometry") or {}).get("type", "none") for f in feats} - geoms)
    if bad_geom:
        problems.append(f"{key}: {rel}: geometry types {bad_geom} not allowed")
    names = {k for f in feats for k in (f.get("properties") or {})}
    if names - allowed:
        problems.append(f"{key}: {rel}: property names {sorted(names - allowed)} are not allowed (outline files "
                        f"carry {sorted(allowed)} only)")
    if {k.lower() for k in names} & FORBIDDEN_PROPERTY_NAMES:
        problems.append(f"{key}: {rel}: record-level property names in an outline file")
    if counties and any(not isinstance(f["properties"].get("in_analysis"), bool) for f in feats):
        problems.append(f"{key}: {rel}: in_analysis must be a boolean on every county")
    if manifest.get("sample_size") != len(feats):
        problems.append(f"{key}: {rel}: manifest sample_size {manifest.get('sample_size')!r} != {len(feats)} features")
    if COUNTY_BOUNDARY_ID not in str(manifest.get("source") or ""):
        problems.append(f"{key}: manifest source must cite the boundary file {COUNTY_BOUNDARY_ID}")
    if manifest.get("evidence_type") != "OBSERVED" or manifest.get("status") != "computed":
        problems.append(f"{key}: outline manifest must be OBSERVED and computed")
    return problems


def _outline_meta(root: Path, files: List[str]) -> Dict[str, Any]:
    meta: Dict[str, Any] = {"boundary_source": COUNTY_BOUNDARY_ID, "boundary_licence": BOUNDARY_LICENCE, "files": {}}
    for f in files:
        if not _is_outline_export(f):
            continue
        data = json.loads((root / f).read_text(encoding="utf-8"))
        feats = data["features"]
        item: Dict[str, Any] = {"sha256": hashlib.sha256((root / f).read_bytes()).hexdigest(),
                                "bytes": (root / f).stat().st_size, "feature_count": len(feats)}
        if Path(f).name == "us_counties.json":
            item["in_analysis_count"] = sum(1 for x in feats if x["properties"]["in_analysis"])
        meta["files"][f] = item
    return meta


# County climate profile and production exports (task 26.1, M5g): aggregate county tables, one row per county.
PROFILE_FILES = {
    "county_climate_profile.csv": {
        "columns": ["fips", "county_name", "state", "tmax_mean", "tmin_mean", "precip_total", "gdd_monthly_approx",
                    "delta_tmax_mean_ssp245", "delta_tmin_mean_ssp245", "delta_precip_total_ssp245",
                    "delta_gdd_monthly_approx_ssp245", "delta_tmax_mean_ssp585", "delta_tmin_mean_ssp585",
                    "delta_precip_total_ssp585", "delta_gdd_monthly_approx_ssp585", "n_models_ssp245",
                    "n_models_ssp585", "evidence_observed", "evidence_change", "evidence_label", "status"],
        "units": ("degC", "mm", "degC-days"),
    },
    "county_production.csv": {
        "columns": ["fips", "county_name", "state", "production_bu_mean_annual", "n_years_published",
                    "production_weight_normalized", "status"],
        "units": ("bushels",),
    },
}
PROFILE_GATE_ID = "m5g-product-features-real-data"
PROFILE_EXPECTED_ROWS = 997
PROFILE_SIZE_BUDGET_BYTES = 600_000  # combined browser payload of the two exports; reported, not a violation


def _is_profile_export(rel: str) -> bool:
    return Path(rel).name in PROFILE_FILES and "/climate_gap/" in "/" + rel


def _profile_violations(root: Path, key: str, rel: str, manifest: Dict[str, Any],
                        expected_rows: int = PROFILE_EXPECTED_ROWS) -> List[str]:
    """Contract for the county profile tables: fixed columns, one unique 5-digit FIPS per county, units in the
    manifest, no record-level column, no NaN text, evidence and status as the manifest says."""
    spec = PROFILE_FILES[Path(rel).name]
    problems: List[str] = []
    with (root / rel).open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    header, body = (rows[0], rows[1:]) if rows else ([], [])
    if header != spec["columns"]:
        problems.append(f"{key}: {rel}: columns {header} != expected {spec['columns']}")
        return problems
    if len(body) != expected_rows:
        problems.append(f"{key}: {rel}: {len(body)} rows != {expected_rows} analysis counties")
    ids = [r[0] for r in body]
    if any(len(i) != COUNTY_FIPS_WIDTH or not i.isdigit() for i in ids) or len(set(ids)) != len(ids):
        problems.append(f"{key}: {rel}: fips must be a unique 5-digit code on every row")
    if manifest.get("sample_size") != len(body):
        problems.append(f"{key}: {rel}: manifest sample_size {manifest.get('sample_size')!r} != {len(body)} rows")
    if {c.lower() for c in header} & FORBIDDEN_PROPERTY_NAMES:
        problems.append(f"{key}: {rel}: record-level column names in a county table")
    bad_cells = sum(1 for r in body for v in r[3:] if v.strip().lower() in ("nan", "inf", "-inf", "none", "null"))
    if bad_cells:
        problems.append(f"{key}: {rel}: {bad_cells} cells hold NaN or inf text (a missing value must be empty)")
    units = str(manifest.get("units") or "")
    missing_units = [u for u in spec["units"] if u not in units]
    if missing_units:
        problems.append(f"{key}: manifest units must name {missing_units}")
    if manifest.get("status") != "computed":
        problems.append(f"{key}: status {manifest.get('status')!r} is not computed")
    if Path(rel).name == "county_production.csv" and manifest.get("evidence_type") != "OBSERVED":
        problems.append(f"{key}: evidence_type {manifest.get('evidence_type')!r} != 'OBSERVED'")
    if Path(rel).name == "county_climate_profile.csv" and manifest.get("evidence_type") not in ("OBSERVED", "PROJECTED"):
        problems.append(f"{key}: evidence_type {manifest.get('evidence_type')!r} must be OBSERVED or PROJECTED")
    return problems


def _gate_approved(root: Path, gate_id: str = G2F_GATE_ID) -> bool:
    log = root / "outputs" / "decision_log.jsonl"
    if not log.exists():
        return False
    latest = None
    for line in log.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if rec.get("gate_id") == gate_id:
            latest = rec
    return bool(latest and latest.get("outcome") == "approved")


def _plan_originals(root: Path) -> Tuple[List[Dict[str, Any]], List[Dict[str, str]], List[str]]:
    """Validate exports_index.json. Returns (cleared entries, excluded entries, violations)."""
    violations: List[str] = []
    cleared: List[Dict[str, Any]] = []
    excluded: List[Dict[str, str]] = []
    index_path = root / "outputs" / "exports_index.json"
    if not index_path.exists():
        return [], [], [f"missing {index_path.as_posix()}"]
    if not _gate_approved(root):
        violations.append(f"Decision_Log has no approved record for {G2F_GATE_ID}")
    try:
        entries = json.loads(index_path.read_text(encoding="utf-8"))["entries"]
    except (ValueError, KeyError) as exc:
        return [], [], [f"exports_index.json unreadable: {exc}"]
    schema = load_schema(root / "configs" / "schema" / "manifest_schema.json")

    for entry in entries:
        key = _rel(str(entry.get("path", "")))
        files = [_rel(f) for f in entry.get("files", [key])] or [key]
        manifest_rel = _rel(str(entry.get("manifest", "")))
        before = len(violations)

        for rel in files + [manifest_rel]:
            why = _blocked_reason(rel) if rel else "empty path"
            if why:
                violations.append(f"{key}: {rel}: {why}")
        if len(violations) > before:
            continue

        mpath = root / manifest_rel
        if not mpath.is_file():
            violations.append(f"{key}: manifest missing ({manifest_rel})")
            continue
        try:
            manifest = json.loads(mpath.read_text(encoding="utf-8"))
        except ValueError as exc:
            violations.append(f"{key}: manifest unreadable ({exc})")
            continue
        errs = validate_manifest(manifest, schema)
        if errs:
            violations.append(f"{key}: manifest violates schema: {'; '.join(errs)}")
            continue
        for field in ("run_id", "evidence_type", "status"):
            if field in entry and entry[field] != manifest.get(field):
                violations.append(f"{key}: index {field} {entry[field]!r} != manifest {manifest.get(field)!r}")

        missing = [f for f in files if not (root / f).is_file()]
        if missing:
            violations.append(f"{key}: listed file(s) missing: {', '.join(missing)}")
        if len(violations) > before:
            continue

        if _is_demo(key, manifest, entry):
            excluded.append({"path": key, "reason": "DEMO artifact"})
            continue
        if key in EXCLUDED_BY_POLICY:
            excluded.append({"path": key, "reason": EXCLUDED_BY_POLICY[key]})
            continue
        for f in files:
            if f.lower().endswith(".csv"):
                bad = sorted({c.strip().lower() for c in _csv_header(root / f)} & RECORD_LEVEL_COLUMNS)
                if bad:
                    violations.append(f"{key}: {f}: record-level columns {bad}")
            elif _is_county_export(f):
                if not _gate_approved(root, COUNTY_GATE_IDS[0]):
                    violations.append(f"{key}: Decision_Log has no approved record for {COUNTY_GATE_IDS[0]}")
                violations.extend(_county_violations(root, key, f, manifest))
            elif _is_outline_export(f):
                if not _gate_approved(root, OUTLINE_GATE_ID):
                    violations.append(f"{key}: Decision_Log has no approved record for {OUTLINE_GATE_ID}")
                violations.extend(_outline_violations(root, key, f, manifest))
            if _is_profile_export(f):
                if not _gate_approved(root, PROFILE_GATE_ID):
                    violations.append(f"{key}: Decision_Log has no approved record for {PROFILE_GATE_ID}")
                violations.extend(_profile_violations(root, key, f, manifest))
        if len(violations) > before:
            continue

        cleared.append({"path": key, "files": files, "manifest": manifest_rel,
                        "evidence_type": manifest["evidence_type"], "status": manifest["status"],
                        "run_id": manifest["run_id"], "generated_at": manifest["generated_at"],
                        "objective": entry.get("objective"),
                        **({"outline": _outline_meta(root, files)} if any(_is_outline_export(f) for f in files)
                           else {})})
    return cleared, excluded, violations


def _dest(out: Path, rel: str) -> Path:
    return out / (rel[len("outputs/"):] if rel.startswith("outputs/") else rel)


# Revision exports (task 4.10, W1.25; design C14): optional, published under their stable publish_as slug.
REVISION_INDEX = Path("outputs") / "revision" / "revision_index.json"
REVISION_COMPARISON = "allocation/equal_cost_comparison.csv"
REVISION_KEYS = ["pathway", "cost_assumption", "k", "strategy"]
REVISION_COST_UNIT = "unit"
REVISION_MODE = "count"
def _publish_manifest_as(publish_as: str) -> str:
    stem = publish_as.rsplit(".", 1)[0] if "." in Path(publish_as).name else publish_as
    return stem + ".manifest.json"
def _revision_violations(root: Path, key: str, entry: Dict[str, Any], files: List[str], manifest_rel: str,
                         manifest: Dict[str, Any]) -> List[str]:
    """Contract checks for one revision entry (the manifest schema check has already passed)."""
    problems: List[str] = []
    for f in files:
        if f.lower().endswith(".csv"):
            bad = sorted({c.strip().lower() for c in _csv_header(root / f)} & RECORD_LEVEL_COLUMNS)
            if bad:
                problems.append(f"{key}: {f}: record-level columns {bad}")
        if entry.get("publish_as") == REVISION_COMPARISON:
            import pandas as pd
            pathways = {p.strip() for p in str(manifest.get("scenario") or "").split(",") if p.strip()}
            try:
                validate_result_table(pd.read_csv(root / f), manifest, mode=REVISION_MODE, key_cols=REVISION_KEYS,
                                      declared_pathways=pathways, declared_costs={REVISION_COST_UNIT})
            except ExportContractError as exc:
                problems.append(f"{key}: {f}: {exc}")
    sites = cpd.load_fixture_sites(root / "tests" / "fixtures" / "pilot")
    for f in files + [manifest_rel]:
        problems.extend(f"{key}: {v}" for v in cpd.check_file(root / f, sites, root))
    return problems
def _plan_revision(root: Path, schema: Dict[str, Any], taken: Dict[str, str]
                   ) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Read the optional revision index. A missing index means no revision exports."""
    path = root / REVISION_INDEX
    if not path.is_file():
        return [], []
    try:
        entries = json.loads(path.read_text(encoding="utf-8"))["entries"]
    except (ValueError, KeyError) as exc:
        return [], [f"revision_index.json unreadable: {exc}"]
    cleared: List[Dict[str, Any]] = []
    violations: List[str] = []
    for entry in entries:
        key = _rel(str(entry.get("path", "")))
        files = [_rel(f) for f in entry.get("files", [key])] or [key]
        manifest_rel = _rel(str(entry.get("manifest", "")))
        publish_as = _rel(str(entry.get("publish_as", "")))
        before = len(violations)
        if not publish_as or ".." in publish_as.split("/") or ":" in publish_as or len(files) != 1:
            violations.append(f"{key}: invalid publish_as {entry.get('publish_as')!r} or file list")
            continue
        for rel in files + [manifest_rel]:
            why = _blocked_reason(rel) if rel else "empty path"
            if why:
                violations.append(f"{key}: {rel}: {why}")
        dests = [publish_as, _publish_manifest_as(publish_as)]
        for d in dests:
            if d in taken:
                violations.append(f"{key}: publish_as destination {d} collides with {taken[d]}")
        if len(violations) > before:
            continue
        mpath = root / manifest_rel
        if not mpath.is_file():
            violations.append(f"{key}: manifest missing ({manifest_rel})")
            continue
        try:
            manifest = json.loads(mpath.read_text(encoding="utf-8"))
        except ValueError as exc:
            violations.append(f"{key}: manifest unreadable ({exc})")
            continue
        errs = validate_manifest(manifest, schema)
        if errs:
            violations.append(f"{key}: manifest violates schema: {'; '.join(errs)}")
            continue
        for field in ("run_id", "evidence_type", "status"):
            if field in entry and entry[field] != manifest.get(field):
                violations.append(f"{key}: index {field} {entry[field]!r} != manifest {manifest.get(field)!r}")
        missing = [f for f in files if not (root / f).is_file()]
        if missing:
            violations.append(f"{key}: listed file(s) missing: {', '.join(missing)}")
        if len(violations) > before:
            continue
        violations.extend(_revision_violations(root, key, {**entry, "publish_as": publish_as}, files,
                                               manifest_rel, manifest))
        if len(violations) > before:
            continue
        for d in dests:
            taken[d] = f"revision entry {key}"
        cleared.append({"path": key, "files": files, "manifest": manifest_rel, "publish_as": publish_as,
                        "evidence_type": manifest["evidence_type"], "status": manifest["status"],
                        "run_id": manifest["run_id"], "generated_at": manifest["generated_at"],
                        "objective": entry.get("objective")})
    return cleared, violations
def plan(root: Path) -> Tuple[List[Dict[str, Any]], List[Dict[str, str]], List[str]]:
    """Validate both indexes. Returns (cleared entries, excluded entries, violations)."""
    cleared, excluded, violations = _plan_originals(root)
    if not (root / "outputs" / "exports_index.json").exists():
        return cleared, excluded, violations
    taken = {_dest(Path(), r).as_posix(): f"original export {e['path']}"
             for e in cleared for r in e["files"] + [e["manifest"]]}
    schema = load_schema(root / "configs" / "schema" / "manifest_schema.json")
    rev, rev_violations = _plan_revision(root, schema, taken)
    return cleared + rev, excluded, violations + rev_violations
def _published(e: Dict[str, Any]) -> Tuple[List[str], str]:
    """Destination paths (relative to the data folder) of an entry's files and manifest."""
    if e.get("publish_as"):
        return [e["publish_as"]], _publish_manifest_as(e["publish_as"])
    return [_dest(Path(), f).as_posix() for f in e["files"]], _dest(Path(), e["manifest"]).as_posix()
def _copy_pairs(e: Dict[str, Any], out: Path) -> List[Tuple[str, Path]]:
    files, manifest = _published(e)
    return list(zip(e["files"], [out / f for f in files])) + [(e["manifest"], out / manifest)]
def _index_entry(e: Dict[str, Any]) -> Dict[str, Any]:
    files, manifest = _published(e)
    return {**e, "files": files, "manifest": manifest}
def build(root: Path, out: Path) -> int:
    cleared, excluded, violations = plan(root)
    if violations:
        print(f"FAILED: {len(violations)} violation(s); nothing copied", file=sys.stderr)
        for v in violations:
            print(f"  - {v}", file=sys.stderr)
        return 1

    prev = out / INDEX_NAME  # remove only what an earlier run copied
    if prev.exists():
        try:
            old = json.loads(prev.read_text(encoding="utf-8"))
            for e in old.get("entries", []):
                for rel in e["files"] + [e["manifest"]]:
                    _dest(out, rel).unlink(missing_ok=True)
        except (ValueError, KeyError):
            pass
    out.mkdir(parents=True, exist_ok=True)
    n_files = 0
    for e in cleared:
        for rel, dst in _copy_pairs(e, out):
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / rel, dst)
            n_files += 1
    index = {"entries": [_index_entry(e) for e in cleared],
             "excluded": excluded}
    (out / INDEX_NAME).write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    county_bytes = sum((root / f).stat().st_size for e in cleared for f in e["files"] if _is_county_export(f))
    print(f"copied {len(cleared)} exports ({n_files} files) to {out.as_posix()}; excluded {len(excluded)}")
    if county_bytes:
        note = " (above the browser budget)" if county_bytes > COUNTY_SIZE_WARN_BYTES else ""
        print(f"county-boundary exports: {county_bytes} bytes{note}")
    outline_bytes = sum((root / f).stat().st_size for e in cleared for f in e["files"] if _is_outline_export(f))
    if outline_bytes:
        note = " (above the browser budget)" if outline_bytes > OUTLINE_SIZE_BUDGET_BYTES else ""
        print(f"us outline exports: {outline_bytes} bytes{note}")
    profile_bytes = sum((root / f).stat().st_size for e in cleared for f in e["files"] if _is_profile_export(f))
    if profile_bytes:
        note = " (above the browser budget)" if profile_bytes > PROFILE_SIZE_BUDGET_BYTES else ""
        print(f"county profile exports: {profile_bytes} bytes{note}")
    for x in excluded:
        print(f"  excluded {x['path']}: {x['reason']}")
    return 0


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)
    root = args.root.resolve()
    return build(root, (args.out or root / "web" / "public" / "data").resolve())


if __name__ == "__main__":
    sys.exit(main())
