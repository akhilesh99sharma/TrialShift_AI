"""Manifest dataclass and schema validation (Requirement 16)."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import jsonschema

SCHEMA_PATH = Path(__file__).resolve().parents[3] / "configs" / "schema" / "manifest_schema.json"

STATUSES = ("computed", "not evaluated", "blocked")
EVIDENCE_TYPES = ("OBSERVED", "PROJECTED", "PREDICTED", "SIMULATED", "ILLUSTRATIVE")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class Manifest:
    run_id: str
    generated_at: str
    source: Optional[str]
    data_version: Optional[str]
    evidence_type: str
    units: Optional[str]
    scenario: Optional[str]
    period: Optional[str]
    split: Optional[str]
    sample_size: Optional[int]
    assumptions: Optional[str]
    limitations: Optional[str]
    status: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, sort_keys=True)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Manifest":
        names = [f.name for f in fields(cls)]
        missing = [n for n in names if n not in d]
        if missing:
            raise ValueError(f"manifest missing fields: {missing}")
        return cls(**{n: d[n] for n in names})

    @classmethod
    def from_json(cls, text: str) -> "Manifest":
        return cls.from_dict(json.loads(text))


def load_schema(path: Path = SCHEMA_PATH) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate_manifest(manifest: Any, schema: Optional[Dict[str, Any]] = None) -> List[str]:
    """Return a list of 'field: reason' errors (empty when valid)."""
    d = manifest.to_dict() if isinstance(manifest, Manifest) else manifest
    validator = jsonschema.Draft7Validator(schema or load_schema())
    errors: List[str] = []
    for err in sorted(validator.iter_errors(d), key=lambda e: list(e.path)):
        if err.path:
            name = ".".join(str(p) for p in err.path)
        elif err.validator == "required":
            name = err.message.split("'")[1] if "'" in err.message else "<root>"
        elif err.validator == "additionalProperties":
            name = "<additional>"
        else:
            name = "<root>"
        errors.append(f"{name}: {err.message}")
    return errors
