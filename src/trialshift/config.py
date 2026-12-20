"""Config loader: reads configs/<name>.yaml and validates it against the JSON schema.

Every analysis module obtains parameters through ``load_config``. Any missing or
invalid value raises ``ConfigError`` naming the offending key, before analysis starts.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft7Validator

CONFIG_DIR = Path(__file__).resolve().parents[2] / "configs"
SCHEMA_FILENAME = "config_schema.json"
PROJECTION_PERIOD_YEARS = 20  # Req 7.10: one 20-year scenario period
MIN_BASELINE_YEARS = 20  # Req 7.10: Baseline_Period of at least 20 years


class ConfigError(Exception):
    """Raised when a config file is missing, unreadable or invalid.

    ``key`` is the dotted path of the offending key ("" when the whole file is at fault).
    """

    def __init__(self, message: str, key: str = "") -> None:
        super().__init__(message)
        self.key = key


def _dotted(parts: list[Any]) -> str:
    out = ""
    for p in parts:
        out += f"[{p}]" if isinstance(p, int) else (f".{p}" if out else str(p))
    return out


def _error_key(err: Any) -> str:
    path = list(err.absolute_path)
    if err.validator == "required":
        # message looks like "'foo' is a required property"
        m = re.match(r"'(.+?)' is a required property", err.message)
        if m:
            path.append(m.group(1))
    elif err.validator == "additionalProperties":
        m = re.search(r"\('(.+?)' ", err.message)
        if m:
            path.append(m.group(1))
    return _dotted(path)


def _load_schema(config_dir: Path) -> dict:
    schema_path = config_dir / "schema" / SCHEMA_FILENAME
    try:
        return json.loads(schema_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(f"cannot read config schema {schema_path}: {exc}") from exc


def _semantic_checks(name: str, cfg: dict) -> None:
    """Cross-field rules that JSON Schema cannot express."""
    if name == "base":
        try:
            re.compile(cfg["hidden_label_filename_pattern"])
        except re.error as exc:
            raise ConfigError(
                f"config 'base': key 'hidden_label_filename_pattern' is not a valid regex: {exc}",
                "hidden_label_filename_pattern",
            ) from exc
    elif name == "climate_gap":
        sc = cfg["scenarios"]
        if sc["period_end_year"] - sc["period_start_year"] + 1 != PROJECTION_PERIOD_YEARS:
            raise ConfigError(
                "config 'climate_gap': key 'scenarios.period_end_year' must give a 20-year "
                "period (period_end_year - period_start_year + 1 == 20)",
                "scenarios.period_end_year",
            )
        bl = cfg["baseline"]
        if bl["method"] == "baseline_period_overlap":
            for k in ("period_start_year", "period_end_year"):
                if k not in bl:
                    raise ConfigError(
                        f"config 'climate_gap': key 'baseline.{k}' is required when "
                        "baseline.method is 'baseline_period_overlap'",
                        f"baseline.{k}",
                    )
            if bl["period_end_year"] - bl["period_start_year"] + 1 < MIN_BASELINE_YEARS:
                raise ConfigError(
                    "config 'climate_gap': key 'baseline.period_end_year' must give a Baseline_Period "
                    "of at least 20 years",
                    "baseline.period_end_year",
                )
    elif name == "prediction":
        sp = cfg["split"]
        total = sp["train_fraction"] + sp["tune_fraction"] + sp["test_fraction"]
        if not math.isclose(total, 1.0, abs_tol=1e-9):
            raise ConfigError(
                f"config 'prediction': key 'split' fractions must sum to 1.0 (got {total})",
                "split",
            )


def load_config(name: str, config_dir: Path | str | None = None) -> dict:
    """Load ``configs/<name>.yaml`` and validate it. Raises ``ConfigError`` naming the bad key."""
    cdir = Path(config_dir) if config_dir is not None else CONFIG_DIR
    schema = _load_schema(cdir)
    if name not in schema.get("definitions", {}) or name in ("seed", "positive_number"):
        raise ConfigError(f"unknown config name '{name}'")

    path = cdir / f"{name}.yaml"
    if not path.is_file():
        raise ConfigError(f"config file not found: {path}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigError(f"cannot parse config file {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"config '{name}': top level must be a mapping")

    sub_schema = {"$ref": f"#/definitions/{name}", "definitions": schema["definitions"]}
    errors = sorted(Draft7Validator(sub_schema).iter_errors(data), key=lambda e: list(map(str, e.absolute_path)))
    if errors:
        err = errors[0]
        key = _error_key(err)
        raise ConfigError(f"config '{name}': key '{key}': {err.message}", key)

    _semantic_checks(name, data)
    return data
