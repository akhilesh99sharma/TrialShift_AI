"""Join validation, attrition accounting and the ingestion report (Requirement 5.3-5.9).

Nothing here imputes values or creates absent fields. Learned preprocessing
(5.7) is owned by ``trialshift.prediction``; :func:`fit_on_training` is a small
helper that enforces "fit on the training partition only".
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import pandas as pd

UNIT_MISMATCH = "unit_mismatch"


class AttritionError(ValueError):
    """Input count minus dropped count does not equal output count."""


@dataclass
class CheckResult:
    name: str
    passed: bool
    affected: int
    detail: str = ""


@dataclass
class AttritionRecord:
    join: str
    input_count: int
    output_count: int
    dropped: Dict[str, int]
    dropped_total: int = 0
    attrition_pct: float = 0.0


def attrition(join: str, input_count: int, output_count: int,
              dropped: Mapping[str, int]) -> AttritionRecord:
    """Assert ``input - sum(dropped) == output`` and compute attrition percent."""
    if input_count < 0 or output_count < 0 or any(v < 0 for v in dropped.values()):
        raise AttritionError(f"{join}: negative count")
    total = int(sum(dropped.values()))
    if input_count - total != output_count:
        raise AttritionError(
            f"{join}: input {input_count} - dropped {total} != output {output_count}")
    pct = 0.0 if input_count == 0 else 100.0 * total / input_count
    return AttritionRecord(join, int(input_count), int(output_count),
                           {k: int(v) for k, v in dropped.items()}, total, pct)


def apply_unit_policy(df: pd.DataFrame, yield_col: str, unit_col: str,
                      declared_unit: str, conversions: Mapping[str, float]
                      ) -> Tuple[pd.DataFrame, int]:
    """Convert units that have a defined factor; exclude the rest.

    Returns (kept frame, number excluded as unit mismatch). Missing yield values
    are left empty (not imputed).
    """
    units = df[unit_col]
    same = units == declared_unit
    convertible = units.isin(list(conversions)) & ~same
    keep = same | convertible
    out = df[keep].copy()
    if convertible.any():
        factors = out[unit_col].map(conversions)
        mask = out[unit_col] != declared_unit
        out.loc[mask, yield_col] = out.loc[mask, yield_col] * factors[mask]
        out.loc[mask, unit_col] = declared_unit
    return out, int((~keep).sum())


class JoinValidator:
    """Runs the six join checks of Requirement 5.3."""

    def __init__(self, crs: str, yield_unit: str,
                 yield_unit_conversions: Optional[Mapping[str, float]] = None) -> None:
        self.crs = crs
        self.yield_unit = yield_unit
        self.conversions = dict(yield_unit_conversions or {})

    @classmethod
    def from_config(cls, config: Optional[Mapping[str, Any]] = None) -> "JoinValidator":
        if config is None:
            from trialshift.config import load_config
            config = load_config("base")
        return cls(config["crs"], config["yield_unit"],
                   config.get("yield_unit_conversions", {}))

    def check(
        self,
        records: pd.DataFrame,
        *,
        crs: Optional[str] = None,
        key_cols: Sequence[str] = (),
        required_fields: Optional[Sequence[str]] = None,
        yield_unit_col: Optional[str] = None,
        genotype_col: Optional[str] = None,
        genotype_reference: Optional[Iterable[Any]] = None,
        env_col: Optional[str] = None,
        environment_ids: Optional[Iterable[Any]] = None,
    ) -> List[CheckResult]:
        """Return six CheckResults (pass/fail and affected record counts).

        A check whose inputs are not supplied fails (affected = 0) with a reason
        rather than silently passing.
        """
        n = len(records)
        res: List[CheckResult] = []

        # 1. CRS
        if crs is None:
            res.append(CheckResult("crs", False, n, "CRS not declared on the data"))
        else:
            ok = str(crs).strip().upper() == self.crs.strip().upper()
            res.append(CheckResult("crs", ok, 0 if ok else n,
                                   f"expected {self.crs}, got {crs}"))

        # 2. duplicate keys
        if key_cols:
            dup = int(records.duplicated(subset=list(key_cols), keep=False).sum())
            res.append(CheckResult("duplicate_keys", dup == 0, dup,
                                   f"key columns: {list(key_cols)}"))
        else:
            res.append(CheckResult("duplicate_keys", False, 0, "no key columns supplied"))

        # 3. missing values per field (reported only; never imputed)
        fields = list(required_fields) if required_fields is not None else list(records.columns)
        missing: Dict[str, int] = {}
        absent: List[str] = []
        for f in fields:
            if f not in records.columns:
                absent.append(f)
            else:
                c = int(records[f].isna().sum())
                if c:
                    missing[f] = c
        total_missing = sum(missing.values()) + (n * len(absent))
        detail = json.dumps({"missing_per_field": missing, "absent_fields": absent}, sort_keys=True)
        res.append(CheckResult("missing_values", total_missing == 0, total_missing, detail))

        # 4. yield-unit consistency
        if yield_unit_col is None or yield_unit_col not in records.columns:
            res.append(CheckResult("yield_unit", False, 0, "no yield unit column"))
        else:
            bad = int((records[yield_unit_col] != self.yield_unit).sum())
            res.append(CheckResult("yield_unit", bad == 0, bad,
                                   f"declared unit {self.yield_unit}"))

        # 5. genotype ids in reference
        if genotype_col is None or genotype_reference is None or genotype_col not in records.columns:
            res.append(CheckResult("genotype_integrity", False, 0,
                                   "genotype column or reference not supplied"))
        else:
            bad = int((~records[genotype_col].isin(set(genotype_reference))).sum())
            res.append(CheckResult("genotype_integrity", bad == 0, bad,
                                   "records whose genotype id is absent from the reference"))

        # 6. environment record existence
        if env_col is None or environment_ids is None or env_col not in records.columns:
            res.append(CheckResult("environment_record", False, 0,
                                   "environment column or table not supplied"))
        else:
            bad = int((~records[env_col].isin(set(environment_ids))).sum())
            res.append(CheckResult("environment_record", bad == 0, bad,
                                   "records without a matching environment record"))
        return res


def fit_on_training(fit: Callable[[Any], Any], train: Any,
                    *apply_to: Any, apply: Callable[[Any, Any], Any]) -> Tuple[Any, List[Any]]:
    """Fit preprocessing on ``train`` only, then apply the fitted object unchanged
    to the other partitions. (Requirement 5.7; prediction/ owns real use.)"""
    fitted = fit(train)
    return fitted, [apply(fitted, part) for part in apply_to]


@dataclass
class IngestionReport:
    run_id: str
    checks: List[CheckResult] = field(default_factory=list)
    attritions: List[AttritionRecord] = field(default_factory=list)
    missing_fields: Dict[str, int] = field(default_factory=dict)
    aborted: bool = False
    abort_reason: str = ""
    sections: Dict[str, Any] = field(default_factory=dict)   # free-form facts (sources, counts)

    @property
    def status(self) -> str:
        if self.aborted or any(not c.passed for c in self.checks):
            return "failed"
        return "passed"

    def exit_code(self) -> int:
        return 0 if self.status == "passed" else 1

    def to_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "status": self.status,
            "aborted": self.aborted,
            "abort_reason": self.abort_reason,
            "checks": [asdict(c) for c in self.checks],
            "attritions": [asdict(a) for a in self.attritions],
            "missing_fields": self.missing_fields,
            "sections": self.sections,
        }

    def to_markdown(self) -> str:
        d = self.to_dict()
        lines = [f"# Ingestion report", "", f"- run_id: `{self.run_id}`",
                 f"- status: **{self.status}**"]
        if self.aborted:
            lines.append(f"- aborted: {self.abort_reason}")
        lines += ["", "## Join checks", "", "| check | result | affected records | detail |",
                  "|---|---|---|---|"]
        for c in self.checks:
            lines.append(f"| {c.name} | {'pass' if c.passed else 'FAIL'} | {c.affected} | "
                         f"{c.detail.replace('|', '/')} |")
        lines += ["", "## Attrition", "",
                  "| join | input | output | dropped | attrition % | reasons |",
                  "|---|---|---|---|---|---|"]
        for a in self.attritions:
            lines.append(f"| {a.join} | {a.input_count} | {a.output_count} | {a.dropped_total} | "
                         f"{a.attrition_pct:.2f} | {json.dumps(a.dropped, sort_keys=True)} |")
        lines += ["", "## Missing required fields (not imputed)", ""]
        if self.missing_fields:
            lines += [f"- {k}: {v}" for k, v in sorted(self.missing_fields.items())]
        else:
            lines.append("- none")
        for title, body in self.sections.items():
            lines += ["", f"## {title}", "", "```json",
                      json.dumps(body, indent=2, sort_keys=True, default=str), "```"]
        return "\n".join(lines) + "\n"

    def write(self, outputs_dir: os.PathLike | str) -> Tuple[Path, Path]:
        """Write ``ingestion_report.json`` and ``.md`` (UTF-8) under ``outputs_dir``.

        Written even for failed or aborted runs; caller should ``sys.exit(report.exit_code())``.
        """
        out = Path(outputs_dir)
        out.mkdir(parents=True, exist_ok=True)
        jp, mp = out / "ingestion_report.json", out / "ingestion_report.md"
        jp.write_text(json.dumps(self.to_dict(), indent=2, sort_keys=True), encoding="utf-8")
        mp.write_text(self.to_markdown(), encoding="utf-8")
        return jp, mp


def write_ingestion_report(outputs_dir: os.PathLike | str, run_id: str,
                           checks: Sequence[CheckResult] = (),
                           attritions: Sequence[AttritionRecord] = (),
                           missing_fields: Optional[Mapping[str, int]] = None,
                           aborted: bool = False, abort_reason: str = "",
                           sections: Optional[Mapping[str, Any]] = None
                           ) -> Tuple[IngestionReport, Path, Path]:
    rep = IngestionReport(run_id, list(checks), list(attritions),
                          dict(missing_fields or {}), aborted, abort_reason, dict(sections or {}))
    jp, mp = rep.write(outputs_dir)
    return rep, jp, mp
