"""Atomic, validated export writer (Requirements 15, 16).

Everything is validated before the filesystem is touched. Files are staged
next to their targets and moved into place with ``os.replace``; on any failure
no new artifact is left and earlier artifacts are restored.
"""
from __future__ import annotations

import csv
import io
import json
import os
import uuid
from dataclasses import replace
from pathlib import Path
from typing import Any, List, Optional, Sequence, Tuple, Union

from trialshift.export.evidence import EvidenceLabel
from trialshift.export.manifest import Manifest, validate_manifest
from trialshift.run_record import run_record_exists

ALLOWED_FORMATS = (".csv", ".json", ".geojson")
DEMO_MARK = "DEMO"
DEMO_LIMITATION = "This artifact is a demo built from a DEMO fixture and carries no research result."


class ExportError(Exception):
    """Export refused. ``errors`` lists every reason."""

    def __init__(self, errors: Union[str, Sequence[str]]):
        self.errors: List[str] = [errors] if isinstance(errors, str) else list(errors)
        super().__init__("; ".join(self.errors))


def _is_demo_source(source: Optional[Union[str, Path]]) -> bool:
    if source is None:
        return False
    p = Path(source)
    parts = [x.lower() for x in p.parts]
    for i in range(len(parts) - 1):
        if parts[i] == "fixtures" and parts[i + 1] == "demo":
            return True
    return DEMO_MARK in p.name.upper()


def _in_showcase(path: Path) -> bool:
    parts = [x.lower() for x in path.resolve().parts]
    return any(parts[i] == "outputs" and parts[i + 1] == "showcase" for i in range(len(parts) - 1))


def _to_records(data: Any) -> Any:
    """Normalize pandas DataFrames to a list of dicts; leave other data alone."""
    if hasattr(data, "to_dict") and hasattr(data, "columns"):
        return data.to_dict(orient="records")
    return data


def _validate_data(data: Any, suffix: str) -> List[str]:
    errs: List[str] = []
    if suffix == ".csv":
        if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
            errs.append("data: CSV payload must be a table (DataFrame or list of dicts)")
            return errs
        if data:
            cols = list(data[0].keys())
            for i, r in enumerate(data):
                if list(r.keys()) != cols:
                    errs.append(f"data: row {i} columns differ from header")
                    break
    elif suffix == ".geojson":
        if not isinstance(data, dict) or data.get("type") not in ("FeatureCollection", "Feature"):
            errs.append("data: GeoJSON payload must be a Feature or FeatureCollection object")
        elif data.get("type") == "FeatureCollection" and not isinstance(data.get("features"), list):
            errs.append("data.features: must be a list")
    if suffix in (".json", ".geojson"):
        try:
            json.dumps(data, allow_nan=False)
        except (TypeError, ValueError) as exc:
            errs.append(f"data: not JSON-serializable ({exc})")
    return errs


def _serialize(data: Any, suffix: str, compact: bool = False) -> bytes:
    if suffix == ".csv":
        buf = io.StringIO(newline="")
        if data:
            w = csv.DictWriter(buf, fieldnames=list(data[0].keys()), lineterminator="\n")
            w.writeheader()
            w.writerows(data)
        return buf.getvalue().encode("utf-8")
    if compact:
        return json.dumps(data, separators=(",", ":"), sort_keys=False, allow_nan=False).encode("utf-8")
    return json.dumps(data, indent=2, sort_keys=False, allow_nan=False).encode("utf-8")


class ExportWriter:
    def __init__(self, output_dir: Union[str, Path]):
        """``output_dir`` is the outputs root that holds ``run_records/``."""
        self.output_dir = Path(output_dir)

    def write(
        self,
        data: Any,
        manifest: Manifest,
        path: Union[str, Path],
        *,
        is_metric: bool = True,
        source_path: Optional[Union[str, Path]] = None,
        is_demo: bool = False,
        redistribution_restricted: bool = False,
        compact: bool = False,
    ) -> Tuple[Path, Path]:
        """Write ``data`` to ``path`` and a sibling ``<stem>.manifest.json``.

        Returns (data_path, manifest_path). Raises ExportError listing every
        problem, having written nothing. ``compact`` writes JSON/GeoJSON without indentation
        (large geometry files); the content is identical.
        """
        path = Path(path)
        errors: List[str] = []
        demo = is_demo or _is_demo_source(source_path)

        if redistribution_restricted:
            raise ExportError("artifact contains redistribution-restricted record-level data and is excluded")

        suffix = path.suffix.lower()
        if suffix not in ALLOWED_FORMATS:
            errors.append(f"path: format {suffix!r} not allowed; use one of {ALLOWED_FORMATS}")

        if demo:
            manifest = replace(manifest, evidence_type=EvidenceLabel.ILLUSTRATIVE.value)
            lim = manifest.limitations or ""
            if DEMO_LIMITATION not in lim:
                manifest = replace(manifest, limitations=(lim + " " + DEMO_LIMITATION).strip())
            if DEMO_MARK not in path.name.upper():
                path = path.with_name(f"{DEMO_MARK}_{path.name}")
            if _in_showcase(path):
                errors.append("path: DEMO artifacts must not be written under outputs/showcase/")

        if isinstance(manifest.evidence_type, EvidenceLabel):
            manifest = replace(manifest, evidence_type=manifest.evidence_type.value)
        errors.extend(validate_manifest(manifest))

        if is_metric and manifest.status != "computed" and data is not None:
            errors.append("status: metric payloads require status 'computed'; write no data otherwise")
        if is_metric and manifest.status == "computed" and data is None:
            errors.append("data: a computed metric export must carry data")
        if not run_record_exists(manifest.run_id, self.output_dir):
            errors.append(f"run_id: no Run_Record found for {manifest.run_id!r}")

        data = _to_records(data)
        if data is not None and suffix in ALLOWED_FORMATS:
            errors.extend(_validate_data(data, suffix))
        elif data is None:
            data = [] if suffix == ".csv" else {}
            if suffix == ".geojson":
                data = {"type": "FeatureCollection", "features": []}

        if errors:
            raise ExportError(errors)

        manifest_path = path.with_name(path.stem + ".manifest.json")
        payload = _serialize(data, suffix, compact)
        mpayload = (manifest.to_json() + "\n").encode("utf-8")
        self._commit([(path, payload), (manifest_path, mpayload)])
        return path, manifest_path

    @staticmethod
    def _commit(items: Sequence[Tuple[Path, bytes]]) -> None:
        staged: List[Tuple[Path, Path]] = []
        backups: List[Tuple[Path, Optional[Path]]] = []
        token = uuid.uuid4().hex[:8]
        try:
            for target, payload in items:
                target.parent.mkdir(parents=True, exist_ok=True)
                tmp = target.with_name(f".{target.name}.{token}.tmp")
                tmp.write_bytes(payload)
                staged.append((tmp, target))
            for tmp, target in staged:
                bak: Optional[Path] = None
                if target.exists():
                    bak = target.with_name(f".{target.name}.{token}.bak")
                    os.replace(target, bak)
                backups.append((target, bak))
                os.replace(tmp, target)
        except Exception:
            for target, bak in reversed(backups):
                if target.exists():
                    target.unlink()
                if bak is not None and bak.exists():
                    os.replace(bak, target)
            raise
        finally:
            for tmp, _ in staged:
                if tmp.exists():
                    tmp.unlink()
        for _, bak in backups:
            if bak is not None and bak.exists():
                bak.unlink()
