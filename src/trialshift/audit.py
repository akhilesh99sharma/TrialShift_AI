"""M0 audit module and data readiness gate (Requirements 1 and 2).

``AuditModule.run`` inspects the repository, Python environment, compute,
existing datasets, documentation and candidate datasets, and
``AuditReport.to_markdown`` renders ``docs/m0_audit.md`` with exactly six
sections. ``DataReadinessGate.evaluate`` rates the three objectives and halts
at a Decision_Gate before any download over the storage threshold (unknown
sizes count as over the threshold).

Candidate sizes are declared, not measured: they come from optional metadata
fields in ``configs/data_sources.yaml`` (``download_size_gb``,
``on_disk_size_gb``, ``cpu_hours``, ``peak_ram_gb``, ``objectives``,
``variables``, ``missing``). An absent field is "unknown".
"""

from __future__ import annotations

import importlib.metadata as importlib_metadata
import importlib.util
import os
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from trialshift.config import load_config
from trialshift.decision_gate import DecisionGate, GateHalted, download_allowed

OBJECTIVES = ("WHERE", "WHAT", "WHAT_NEXT")
RATINGS = ("sufficient", "partially_sufficient", "insufficient")
EXCLUDED_DIRS = frozenset(
    {".git", ".venv", "venv", "__pycache__", ".pytest_cache", ".hypothesis",
     ".mypy_cache", "node_modules", ".ruff_cache"}
)
# Top-level locations the pipeline builds on are "reused"; everything else is "not modified".
REUSED_PREFIXES = ("src/", "configs/", "scripts/", "tests/", "pyproject.toml", "requirements.lock.txt")
AUDIT_DOC = "docs/m0_audit.md"
READINESS_GATE_ID = "data_readiness_download"
EXCEEDS_STORAGE = "exceeds available storage"
GB = 1024 ** 3


# --------------------------------------------------------------------- data
@dataclass
class CandidateDataset:
    name: str
    status: str = "unverified"
    download_size_gb: float | None = None
    on_disk_size_gb: float | None = None
    cpu_hours: float | None = None
    peak_ram_gb: float | None = None
    objectives: list[str] = field(default_factory=list)
    variables: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    full_archive_override: bool = False
    verification_url: str | None = None
    verification_date: str | None = None
    exceeds_storage: bool = False

    @property
    def size_unknown(self) -> bool:
        return self.download_size_gb is None

    @property
    def verified(self) -> bool:
        return self.status == "verified"


@dataclass
class AuditReport:
    files: list[tuple[str, str]]  # (relative path, "reused" | "not modified")
    python_version: str | None
    python_executable: str | None
    packages: dict[str, str]
    cpu_count: int | None
    ram_gb: float | None
    free_disk_gb: float
    gpu: bool
    datasets: list[str]
    docs: list[str]
    candidates: list[CandidateDataset]

    def to_markdown(self) -> str:
        return render_markdown(self)


@dataclass
class ObjectiveRating:
    objective: str
    rating: str
    supporting_sources: list[str]
    variables: list[str]
    missing: list[str]
    verification: dict[str, str]  # source -> "verified (url)" | "unverified"


@dataclass
class ReadinessDecision:
    ratings: dict[str, ObjectiveRating]
    gated_sources: list[str]  # sources over the threshold or of unknown size, not approved

    def to_markdown(self) -> str:
        lines = ["## Data readiness decision", ""]
        for obj in OBJECTIVES:
            r = self.ratings[obj]
            lines += [
                f"### {obj}: {r.rating}",
                f"- Supporting sources: {', '.join(r.supporting_sources) or 'none'}",
                f"- Variables: {', '.join(r.variables) or 'none'}",
                f"- Missing: {', '.join(r.missing) or 'none'}",
                "- Availability statements: "
                + ("; ".join(f"{k}: {v}" for k, v in r.verification.items()) or "none"),
                "",
            ]
        lines.append(f"Downloads held at the gate: {', '.join(self.gated_sources) or 'none'}")
        return "\n".join(lines) + "\n"


# ------------------------------------------------------------------- probes
def _detect_gpu() -> bool:
    exe = shutil.which("nvidia-smi")
    if exe:
        try:
            res = subprocess.run([exe, "-L"], capture_output=True, text=True, timeout=10)
            if res.returncode == 0 and "GPU" in res.stdout:
                return True
        except (OSError, subprocess.SubprocessError):
            pass
    try:
        if importlib.util.find_spec("torch") is not None:
            import torch  # type: ignore

            return bool(torch.cuda.is_available())
    except Exception:  # noqa: BLE001 - best effort
        pass
    return False


def _ram_gb() -> float | None:
    try:
        import psutil

        return round(psutil.virtual_memory().total / GB, 2)
    except Exception:  # noqa: BLE001
        return None


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if value == value and value >= 0 else None


def _str_list(value: Any) -> list[str]:
    if isinstance(value, (list, tuple)):
        return [str(v) for v in value]
    return []


def candidates_from_config(sources: Mapping[str, Mapping[str, Any]], free_disk_gb: float) -> list[CandidateDataset]:
    out: list[CandidateDataset] = []
    for name, meta in sources.items():
        on_disk = _num(meta.get("on_disk_size_gb"))
        out.append(
            CandidateDataset(
                name=name,
                status=str(meta.get("status", "unverified")),
                download_size_gb=_num(meta.get("download_size_gb")),
                on_disk_size_gb=on_disk,
                cpu_hours=_num(meta.get("cpu_hours")),
                peak_ram_gb=_num(meta.get("peak_ram_gb")),
                objectives=[str(o).upper() for o in _str_list(meta.get("objectives"))],
                variables=_str_list(meta.get("variables")),
                missing=_str_list(meta.get("missing")),
                full_archive_override=bool(meta.get("full_archive_override", False)),
                verification_url=meta.get("verification_url"),
                verification_date=meta.get("verification_date"),
                exceeds_storage=on_disk is not None and on_disk > free_disk_gb,
            )
        )
    return out


# -------------------------------------------------------------- audit module
class AuditModule:
    def __init__(
        self,
        root: str | Path,
        sources: Mapping[str, Mapping[str, Any]] | None = None,
        config_dir: str | Path | None = None,
        reused_prefixes: Sequence[str] = REUSED_PREFIXES,
        python_executable: str | None = None,
        free_disk_gb: float | None = None,
    ):
        self.root = Path(root)
        self._sources = sources
        self._config_dir = config_dir
        self.reused_prefixes = tuple(reused_prefixes)
        self._python_executable = sys.executable if python_executable is None else python_executable
        self._free_disk_gb = free_disk_gb

    def _sources_meta(self) -> Mapping[str, Mapping[str, Any]]:
        if self._sources is not None:
            return self._sources
        return load_config("data_sources", self._config_dir)["sources"]

    def _walk(self) -> list[str]:
        files: list[str] = []
        for dirpath, dirnames, filenames in os.walk(self.root):
            dirnames[:] = sorted(d for d in dirnames if d not in EXCLUDED_DIRS)
            for fn in sorted(filenames):
                rel = (Path(dirpath) / fn).relative_to(self.root).as_posix()
                if rel != AUDIT_DOC:
                    files.append(rel)
        return files

    def _classify(self, rel: str) -> str:
        return "reused" if rel.startswith(self.reused_prefixes) else "not modified"

    def _python(self) -> tuple[str | None, str | None, dict[str, str]]:
        if not self._python_executable:
            return None, None, {}
        pkgs: dict[str, str] = {}
        for dist in importlib_metadata.distributions():
            name = dist.metadata["Name"]
            if name:
                pkgs[name.lower()] = dist.version
        return platform.python_version(), self._python_executable, dict(sorted(pkgs.items()))

    def run(self) -> AuditReport:
        files = [(rel, self._classify(rel)) for rel in self._walk()]
        version, exe, pkgs = self._python()
        free = (
            self._free_disk_gb
            if self._free_disk_gb is not None
            else round(shutil.disk_usage(self.root).free / GB, 2)
        )
        datasets = [rel for rel, _ in files if rel.startswith("data/") and not rel.endswith(".gitkeep")]
        docs = [rel for rel, _ in files if rel.startswith("docs/") or rel.lower().endswith(".md")]
        return AuditReport(
            files=files,
            python_version=version,
            python_executable=exe,
            packages=pkgs,
            cpu_count=os.cpu_count(),
            ram_gb=_ram_gb(),
            free_disk_gb=free,
            gpu=_detect_gpu(),
            datasets=datasets,
            docs=docs,
            candidates=candidates_from_config(self._sources_meta(), free),
        )

    def write(self, report: AuditReport, path: str | Path | None = None) -> Path:
        target = Path(path) if path is not None else self.root / AUDIT_DOC
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(report.to_markdown())
        return target


# ----------------------------------------------------------------- rendering
def _fmt(value: float | None) -> str:
    return "unknown" if value is None else f"{value:g}"


def render_markdown(r: AuditReport) -> str:
    L: list[str] = ["# M0 Audit", ""]
    L += ["## 1. Repository file tree", ""]
    if r.files:
        L += ["| File | Status |", "| --- | --- |"] + [f"| {p} | {s} |" for p, s in r.files]
    else:
        L.append("No existing files.")
    L += ["", "## 2. Python environment", ""]
    if r.python_version is None:
        L.append("Python environment: not found")
    else:
        L += [f"- Python version: {r.python_version}", f"- Interpreter: {r.python_executable}", "- Packages:"]
        L += [f"  - {n}=={v}" for n, v in r.packages.items()]
    L += [
        "",
        "## 3. Available compute",
        "",
        f"- CPU cores: {r.cpu_count if r.cpu_count is not None else 'unknown'}",
        f"- RAM (GB): {_fmt(r.ram_gb)}",
        f"- Free disk (GB): {r.free_disk_gb:g}",
        f"- GPU: {'yes' if r.gpu else 'no'}",
        "",
        "## 4. Existing datasets",
        "",
    ]
    L += [f"- {d}" for d in r.datasets] or ["No existing datasets."]
    L += ["", "## 5. Existing documentation", ""]
    L += [f"- {d}" for d in r.docs] or ["No existing documentation."]
    L += [
        "",
        "## 6. Candidate datasets",
        "",
        "Sizes are declared in configs/data_sources.yaml; unknown is treated as over the storage threshold.",
        "",
        "| Dataset | Availability | Download GB | On-disk GB | CPU hours | Peak RAM GB | Flag |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for c in r.candidates:
        avail = "verified" + (f" ({c.verification_url}, {c.verification_date})" if c.verification_url else "") if c.verified else "unverified"
        flag = EXCEEDS_STORAGE if c.exceeds_storage else ""
        L.append(
            f"| {c.name} | {avail} | {_fmt(c.download_size_gb)} | {_fmt(c.on_disk_size_gb)} | "
            f"{_fmt(c.cpu_hours)} | {_fmt(c.peak_ram_gb)} | {flag} |"
        )
    return "\n".join(L) + "\n"


# ------------------------------------------------------------ readiness gate
class DataReadinessGate:
    def __init__(self, threshold_gb: float, gate: DecisionGate | None = None):
        self.threshold_gb = threshold_gb
        self.gate = gate if gate is not None else DecisionGate()

    def _approved(self) -> bool:
        rec = self.gate.latest(READINESS_GATE_ID)
        return rec is not None and rec.outcome in ("approved", "modified")

    def download_ok(self, c: CandidateDataset) -> bool:
        return download_allowed(
            c.download_size_gb, self.threshold_gb, c.full_archive_override or self._approved()
        )

    def rate(self, candidates: Sequence[CandidateDataset]) -> dict[str, ObjectiveRating]:
        ratings: dict[str, ObjectiveRating] = {}
        for obj in OBJECTIVES:
            sup = [c for c in candidates if obj in c.objectives]
            usable = [c for c in sup if c.verified and self.download_ok(c)]
            missing: list[str] = []
            for c in sup:
                missing += [f"{c.name}: {m}" for m in c.missing]
                if not c.verified:
                    missing.append(f"{c.name}: unverified source")
                if not self.download_ok(c):
                    missing.append(f"{c.name}: download not approved")
            if not sup:
                missing.append("no candidate source declared")
            if not usable:
                rating = "insufficient"
            elif len(usable) == len(sup) and not missing:
                rating = "sufficient"
            else:
                rating = "partially_sufficient"
            ratings[obj] = ObjectiveRating(
                objective=obj,
                rating=rating,
                supporting_sources=[c.name for c in usable],
                variables=sorted({v for c in usable for v in c.variables}),
                missing=missing,
                verification={
                    c.name: (f"verified ({c.verification_url})" if c.verified else "unverified") for c in sup
                },
            )
        return ratings

    def evaluate(self, candidates: Iterable[CandidateDataset]) -> ReadinessDecision:
        """Rate the objectives; halt at a Decision_Gate if any download is held.

        The decision is attached to the raised ``GateHalted`` as ``.decision``.
        A declined gate does not halt: the archives simply stay undownloaded.
        """
        cands = list(candidates)
        decision = ReadinessDecision(
            ratings=self.rate(cands),
            gated_sources=[c.name for c in cands if not self.download_ok(c)],
        )
        if not decision.gated_sources:
            return decision
        rec = self.gate.latest(READINESS_GATE_ID)
        if rec is not None and rec.outcome == "declined":
            return decision
        details = ", ".join(
            f"{c.name} ({'size unknown' if c.size_unknown else f'{c.download_size_gb:g} GB'})"
            for c in cands
            if c.name in decision.gated_sources
        )
        try:
            self.gate.halt(
                READINESS_GATE_ID,
                ["approve download", "decline download", "modify scope"],
                f"Over {self.threshold_gb:g} GB threshold or unknown size: {details}",
            )
        except GateHalted as exc:
            exc.decision = decision  # type: ignore[attr-defined]
            raise
        return decision  # pragma: no cover - halt always raises
