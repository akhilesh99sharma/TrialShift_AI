"""Source adapter framework (Requirements 4.2, 4.5, 5.1, 5.2, 7.5, 11.14, 15.8).

Every adapter exposes ``fetch(cfg, raw_dir, run_record, ...)`` and ``describe()``.
``cfg`` is a mapping with the loaded configs: ``base``, ``data_sources`` and
``climate_gap`` (see :func:`load_ingest_config`). Adapters

* restrict themselves to the regional and temporal subset in ``data_sources.ingest``,
* write raw files only through ``cache.download`` / ``raw_guard.write_raw``,
* write Parquet to ``data/processed/`` with :func:`write_parquet`, and
* return a :class:`SourceResult`. A source that is gated (unverified, key or
  registration missing, over the storage threshold without approval) or unreachable
  returns status ``blocked`` with the exact reason; nothing is fabricated.

:func:`coverage_decision` turns the per-source results into a run mode per analysis:
``full``, ``reduced_coverage`` (optional inputs blocked, dropped inputs logged) or
``blocked`` (a required input is blocked).
"""
from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Union

import pandas as pd

from ..decision_gate import download_allowed
from .hidden_labels import filter_from_config

PathLike = Union[str, Path]

STATUS_OK = "ok"
STATUS_BLOCKED = "blocked"

MODE_FULL = "full"
MODE_REDUCED = "reduced_coverage"
MODE_BLOCKED = "blocked"

# Required and optional source inputs per objective. Optional inputs may be dropped in
# reduced-coverage mode; the affected outputs then carry status "not evaluated".
DEPENDENCIES: Dict[str, Dict[str, Sequence[str]]] = {
    "WHERE": {"required": ("g2f", "weather"), "optional": ("projection", "nass")},
    "WHAT": {"required": ("g2f",), "optional": ("weather", "soil")},
    "WHAT_NEXT": {"required": ("g2f", "weather"), "optional": ("projection", "nass")},
}


class SourceAccessError(Exception):
    """A source cannot be reached or parsed; ``fetch`` converts it to a blocked result."""


@dataclass
class SourceResult:
    source: str
    status: str
    reason: str = ""
    outputs: Dict[str, str] = field(default_factory=dict)   # logical name -> Parquet path
    raw_files: List[Dict[str, Any]] = field(default_factory=list)  # path, sha256, size_bytes
    rows: Dict[str, int] = field(default_factory=dict)
    subset: Dict[str, Any] = field(default_factory=dict)
    dropped: List[Dict[str, Any]] = field(default_factory=list)  # inputs skipped inside the source

    @property
    def ok(self) -> bool:
        return self.status == STATUS_OK

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source": self.source, "status": self.status, "reason": self.reason,
            "outputs": dict(self.outputs), "raw_files": list(self.raw_files),
            "rows": dict(self.rows), "subset": dict(self.subset), "dropped": list(self.dropped),
        }


@dataclass
class CoverageDecision:
    analysis: str
    mode: str
    dropped_inputs: List[str]
    blocked_required: List[str]
    reasons: Dict[str, str]


# ---------------------------------------------------------------- config helpers
def load_ingest_config() -> Dict[str, Any]:
    """Load base, data_sources and climate_gap configs into one mapping."""
    from ..config import load_config

    return {name: load_config(name) for name in ("base", "data_sources", "climate_gap")}


def source_entry(cfg: Mapping[str, Any], key: str) -> Mapping[str, Any]:
    ds = cfg.get("data_sources", {})
    entry = ds.get("sources", {}).get(key)
    if entry is None:
        raise SourceAccessError(f"source '{key}' is not listed in data_sources.sources")
    return entry


def ingest_settings(cfg: Mapping[str, Any], name: Optional[str] = None) -> Mapping[str, Any]:
    ing = cfg.get("data_sources", {}).get("ingest", {})
    return ing if name is None else ing.get(name, {})


def processed_dir(cfg: Mapping[str, Any], override: Optional[PathLike] = None) -> Path:
    if override is not None:
        return Path(override)
    return Path(ingest_settings(cfg).get("processed_dir", "data/processed"))


# ---------------------------------------------------------------- Parquet writer
def write_parquet(df: pd.DataFrame, path: PathLike, run_record: Any = None) -> Path:
    """Write ``df`` to Parquet (pyarrow) atomically. Processed files may be rewritten.

    Mixed-type object columns are stored as strings rather than failing.
    """
    import pyarrow as pa

    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    try:
        try:
            df.to_parquet(tmp, engine="pyarrow", index=False)
        except (pa.ArrowInvalid, pa.ArrowTypeError):
            fixed = df.copy()
            for col in fixed.columns[fixed.dtypes == object]:
                fixed[col] = fixed[col].map(lambda v: None if pd.isna(v) else str(v)).astype("string")
            fixed.to_parquet(tmp, engine="pyarrow", index=False)
        os.replace(tmp, p)
    finally:
        if tmp.exists():
            tmp.unlink()
    if run_record is not None:
        run_record.add_output(p)
    return p


# ---------------------------------------------------------------- listings
def list_links(session: Any, url: str, timeout: float = 60.0) -> List[str]:
    """Return the href targets of an HTML or WebDAV directory listing (no parent links)."""
    resp = session.get(url, timeout=timeout)
    resp.raise_for_status()
    from urllib.parse import unquote

    hrefs = re.findall(r'href="([^"]+)"', resp.text, flags=re.IGNORECASE)
    own = unquote(url.split("?")[0]).rstrip("/").rsplit("/", 1)[-1]
    out: List[str] = []
    for h in hrefs:
        h = unquote(h.split("?")[0].split("#")[0])
        if not h or h.startswith("mailto:"):
            continue
        last = h.rstrip("/").rsplit("/", 1)[-1]
        name = last + ("/" if h.endswith("/") else "")
        if last in ("", "..", ".") or last == own:
            continue
        out.append(name)
    return list(dict.fromkeys(out))


def default_session() -> Any:
    import requests

    return requests.Session()


# ---------------------------------------------------------------- base adapter
class SourceAdapter:
    """Template: gate check, then ``_fetch``. Subclasses set ``name`` and ``config_key``."""

    name: str = ""
    config_key: str = ""           # key under data_sources.sources
    description: str = ""

    # -- public interface ------------------------------------------------
    def describe(self) -> Dict[str, Any]:
        """Static description of what the adapter reads and writes (no network)."""
        return {"adapter": self.name, "source_key": self.config_key,
                "description": self.description, "outputs": list(self.outputs())}

    def outputs(self) -> Sequence[str]:  # pragma: no cover - overridden
        return ()

    def fetch(self, cfg: Mapping[str, Any], raw_dir: PathLike, run_record: Any,
              session: Any = None, processed: Optional[PathLike] = None) -> SourceResult:
        """Acquire the configured subset, write Parquet, return a :class:`SourceResult`."""
        import requests

        blocked = self.gate_reason(cfg)
        if blocked:
            return blocked_result(self.name, blocked, run_record)
        sess = session if session is not None else default_session()
        try:
            result = self._fetch(cfg, Path(raw_dir), run_record, sess, processed_dir(cfg, processed))
        except (SourceAccessError, requests.RequestException) as exc:
            return blocked_result(self.name, f"access failed: {type(exc).__name__}: {exc}", run_record)
        _record(run_record, result)
        return result

    # -- gating ----------------------------------------------------------
    def gate_reason(self, cfg: Mapping[str, Any]) -> str:
        """Reason this source may not be fetched now, or '' when it may."""
        try:
            entry = source_entry(cfg, self.config_key)
        except SourceAccessError as exc:
            return str(exc)
        if entry.get("status") != "verified":
            return "source is not verified in data_sources.yaml"
        pending = entry.get("gate_status")
        if pending == "pending":
            return "decision gate pending for this source"
        if entry.get("requires_api_key") or entry.get("requires_registration"):
            env = entry.get("api_key_env")
            if not (env and os.environ.get(env)):
                return "source needs an API key or registration and none is available"
        base = cfg.get("base", {})
        threshold = base.get("storage_threshold_gb")
        size = entry.get("download_size_gb")
        if threshold is not None:
            approved = bool(entry.get("gate_approval"))
            if not download_allowed(size, float(threshold), approved):
                return (f"estimated download {size} GB exceeds storage_threshold_gb {threshold} "
                        "without an approved decision gate")
        return ""

    def _fetch(self, cfg: Mapping[str, Any], raw_dir: Path, run_record: Any, session: Any,
               out_dir: Path) -> SourceResult:  # pragma: no cover - overridden
        raise NotImplementedError


def _record(run_record: Any, result: SourceResult) -> None:
    if run_record is None:
        return
    run_record.notes.setdefault("sources", {})[result.source] = {
        "status": result.status, "reason": result.reason, "rows": result.rows,
        "subset": result.subset, "dropped": result.dropped,
    }
    run_record.get_logger().info("Source %s: %s %s", result.source, result.status, result.reason)
    for item in result.raw_files:
        p = item.get("path")
        if p and Path(p).is_file():
            run_record.add_input(p)


def blocked_result(source: str, reason: str, run_record: Any = None) -> SourceResult:
    """Record ``source`` as blocked (gated or unreachable) with the exact reason."""
    res = SourceResult(source=source, status=STATUS_BLOCKED, reason=reason)
    if run_record is not None:
        _record(run_record, res)
        run_record.get_logger().warning("Source %s blocked: %s", source, reason)
    return res


def coverage_decision(analysis: str, results: Mapping[str, SourceResult],
                      run_record: Any = None,
                      dependencies: Optional[Mapping[str, Mapping[str, Sequence[str]]]] = None
                      ) -> CoverageDecision:
    """Decide whether ``analysis`` runs in full, reduced-coverage mode or not at all.

    A source missing from ``results`` counts as blocked ("not fetched"). Dropped optional
    inputs are logged to the RunRecord so downstream outputs can be marked "not evaluated".
    """
    deps = (dependencies or DEPENDENCIES)[analysis]

    def state(src: str) -> tuple[bool, str]:
        r = results.get(src)
        if r is None:
            return False, "not fetched"
        return r.ok, r.reason

    reasons: Dict[str, str] = {}
    req_blocked, dropped = [], []
    for src in deps["required"]:
        ok, why = state(src)
        if not ok:
            req_blocked.append(src)
            reasons[src] = why
    for src in deps["optional"]:
        ok, why = state(src)
        if not ok:
            dropped.append(src)
            reasons[src] = why
    mode = MODE_BLOCKED if req_blocked else (MODE_REDUCED if dropped else MODE_FULL)
    decision = CoverageDecision(analysis, mode, dropped, req_blocked, reasons)
    if run_record is not None:
        run_record.notes.setdefault("coverage_mode", {})[analysis] = {
            "mode": mode, "dropped_inputs": dropped, "blocked_required": req_blocked,
            "reasons": reasons,
        }
        if mode != MODE_FULL:
            run_record.get_logger().warning(
                "Analysis %s runs in mode %s; dropped inputs %s; blocked required %s",
                analysis, mode, dropped, req_blocked)
    return decision


# ---------------------------------------------------------------- shared helpers
def filter_listing(names: Iterable[str], include: Sequence[str], exclude: Sequence[str]) -> List[str]:
    inc = [re.compile(p) for p in include]
    exc = [re.compile(p) for p in exclude]
    return [n for n in names
            if (not inc or any(r.search(n) for r in inc)) and not any(r.search(n) for r in exc)]


def read_csv_robust(path: PathLike, **kwargs: Any) -> pd.DataFrame:
    """Read a CSV as UTF-8, falling back to latin-1 for legacy exports."""
    try:
        return pd.read_csv(path, low_memory=False, **kwargs)
    except UnicodeDecodeError:
        return pd.read_csv(path, low_memory=False, encoding="latin-1", **kwargs)


def sleep_between(cfg: Mapping[str, Any]) -> None:
    delay = float(ingest_settings(cfg).get("request_delay_s", 0) or 0)
    if delay > 0:
        time.sleep(delay)


def raw_file_info(download_info: Mapping[str, Any]) -> Dict[str, Any]:
    return {k: download_info.get(k) for k in ("path", "sha256", "size_bytes", "reason", "reused")}


def fetch_to_raw(url: str, dest: Path, session: Any, run_record: Any, timeout: float) -> Dict[str, Any]:
    """Download ``url`` to ``dest`` unless it exists already (an existing raw file is reused)."""
    from .cache import checksum_info, download

    if dest.exists():
        if run_record is not None:
            run_record.get_logger().info("Reusing existing raw file %s", dest)
        return {"path": str(dest), "reused": True, **checksum_info(dest)}
    return download(url, dest, session=session, timeout=timeout, run_record=run_record)


def run_all(cfg: Mapping[str, Any], raw_dir: PathLike, run_record: Any,
            only: Optional[Sequence[str]] = None, session: Any = None,
            processed: Optional[PathLike] = None) -> Dict[str, SourceResult]:
    """Fetch every adapter (or ``only`` those named); a blocked source does not stop the others."""
    from . import ADAPTERS

    results: Dict[str, SourceResult] = {}
    for name, cls in ADAPTERS.items():
        if only is not None and name not in only:
            continue
        results[name] = cls().fetch(cfg, raw_dir, run_record, session=session, processed=processed)
    return results


def hidden_filtered(names: Iterable[str], cfg: Mapping[str, Any], run_record: Any,
                    source: str, entry: Optional[Mapping[str, Any]] = None) -> List[str]:
    return filter_from_config(list(names), cfg.get("base", {}), entry, run_record, source)


__all__ = [
    "STATUS_OK", "STATUS_BLOCKED", "MODE_FULL", "MODE_REDUCED", "MODE_BLOCKED", "DEPENDENCIES",
    "SourceAccessError", "SourceResult", "CoverageDecision", "SourceAdapter",
    "load_ingest_config", "source_entry", "ingest_settings", "processed_dir", "write_parquet",
    "list_links", "default_session", "blocked_result", "coverage_decision", "filter_listing",
    "fetch_to_raw", "run_all", "hidden_filtered", "read_csv_robust", "sleep_between",
    "raw_file_info",
]
