"""Run record, seeding and logging (Requirement 6).

A RunRecord is persisted to ``outputs/run_records/{run_id}.json`` and its log to
``outputs/logs/{run_id}.log``. On failure a record with ``status="failed"`` is
still written and the traceback goes to the log.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import platform
import random
import subprocess
import sys
import traceback
import uuid
from dataclasses import asdict, dataclass, field
from importlib import metadata
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Union

PathLike = Union[str, Path]

STATUS_RUNNING = "running"
STATUS_COMPLETED = "completed"
STATUS_FAILED = "failed"

DEFAULT_OUTPUT_DIR = Path("outputs")


def sha256_file(path: PathLike, chunk_size: int = 1 << 20) -> str:
    """Return the hex sha256 of a file's content."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def installed_packages() -> Dict[str, str]:
    """Return {name: version} of every installed distribution."""
    pkgs: Dict[str, str] = {}
    for dist in metadata.distributions():
        name = dist.metadata["Name"]
        if name:
            pkgs[name.lower()] = dist.version
    return dict(sorted(pkgs.items()))


def _git_describe() -> Optional[str]:
    try:
        out = subprocess.run(
            ["git", "describe", "--always", "--dirty"],
            capture_output=True, text=True, timeout=5,
        )
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def new_run_id() -> str:
    """UUID4 plus short git-describe suffix when available."""
    rid = str(uuid.uuid4())
    g = _git_describe()
    if g:
        safe = "".join(c for c in g if c.isalnum() or c in "-._")
        rid = f"{rid}-{safe}"
    return rid


def seed_everything(seed: int) -> Dict[str, int]:
    """Seed python, PYTHONHASHSEED env, numpy (if present); return seeds used."""
    seeds: Dict[str, int] = {"global": int(seed)}
    random.seed(seed)
    seeds["python_random"] = int(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)
    seeds["pythonhashseed"] = int(seed)
    try:
        import numpy as np

        np.random.seed(seed % (2**32))  # noqa: param (32-bit RNG seed modulus)
        seeds["numpy"] = int(seed % (2**32))  # noqa: param (32-bit RNG seed modulus)
    except ImportError:  # pragma: no cover
        pass
    return seeds


@dataclass
class RunRecord:
    run_id: str = field(default_factory=new_run_id)
    config: Dict[str, Any] = field(default_factory=dict)
    seeds: Dict[str, int] = field(default_factory=dict)
    python_version: str = field(default_factory=lambda: platform.python_version())
    packages: Dict[str, str] = field(default_factory=installed_packages)
    hashes: Dict[str, str] = field(default_factory=dict)
    inputs: List[str] = field(default_factory=list)
    outputs: List[str] = field(default_factory=list)
    status: str = STATUS_RUNNING
    log_path: str = ""
    error: Optional[str] = None
    notes: Dict[str, Any] = field(default_factory=dict)
    output_dir: str = field(default=str(DEFAULT_OUTPUT_DIR), repr=False)

    def __post_init__(self) -> None:
        if not self.log_path:
            self.log_path = str(Path(self.output_dir) / "logs" / f"{self.run_id}.log")

    # -- paths ---------------------------------------------------------
    @property
    def record_path(self) -> Path:
        return Path(self.output_dir) / "run_records" / f"{self.run_id}.json"

    # -- hashing -------------------------------------------------------
    def _add_hash(self, path: PathLike) -> None:
        key = str(path)
        self.hashes[key] = sha256_file(path)

    def add_input(self, path: PathLike) -> str:
        key = str(path)
        if key not in self.inputs:
            self.inputs.append(key)
        self._add_hash(path)
        return self.hashes[key]

    def add_output(self, path: PathLike) -> str:
        key = str(path)
        if key not in self.outputs:
            self.outputs.append(key)
        self._add_hash(path)
        return self.hashes[key]

    def rehash(self) -> None:
        """Recompute hashes for all registered files that still exist."""
        for p in list(self.inputs) + list(self.outputs):
            if Path(p).is_file():
                self.hashes[p] = sha256_file(p)

    # -- logging -------------------------------------------------------
    def get_logger(self) -> logging.Logger:
        Path(self.log_path).parent.mkdir(parents=True, exist_ok=True)
        logger = logging.getLogger(f"trialshift.run.{self.run_id}")
        logger.setLevel(logging.INFO)
        logger.propagate = False
        target = str(Path(self.log_path).resolve())
        if not any(
            isinstance(h, logging.FileHandler) and h.baseFilename == target
            for h in logger.handlers
        ):
            fh = logging.FileHandler(self.log_path, encoding="utf-8")
            fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
            logger.addHandler(fh)
        return logger

    def close_logger(self) -> None:
        logger = logging.getLogger(f"trialshift.run.{self.run_id}")
        for h in list(logger.handlers):
            h.close()
            logger.removeHandler(h)

    # -- persistence ---------------------------------------------------
    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d.pop("output_dir", None)
        return d

    def write(self) -> Path:
        self.rehash()
        path = self.record_path
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(self.to_dict(), indent=2, sort_keys=True, default=str),
            encoding="utf-8",
        )
        os.replace(tmp, path)
        return path

    def complete(self) -> Path:
        self.status = STATUS_COMPLETED
        return self.write()

    def fail(self, exc: BaseException) -> Path:
        """Mark failed, log the traceback, persist the record."""
        self.status = STATUS_FAILED
        self.error = f"{type(exc).__name__}: {exc}"
        tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
        logger = self.get_logger()
        logger.error("Run %s failed:\n%s", self.run_id, tb)
        for h in logger.handlers:
            h.flush()
        return self.write()

    @classmethod
    def load(cls, path: PathLike) -> "RunRecord":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        rec = cls(**{**data, "output_dir": str(Path(path).parent.parent)})
        return rec


def run_record_exists(run_id: str, output_dir: PathLike = DEFAULT_OUTPUT_DIR) -> bool:
    return (Path(output_dir) / "run_records" / f"{run_id}.json").is_file()
