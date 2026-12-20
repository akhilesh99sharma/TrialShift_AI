"""Hidden-label filtering (Requirement 4.9).

A file is hidden if it is on the explicit ``hidden_label_files`` list (primary
control) or its name matches ``hidden_label_filename_pattern``. Hidden files are
removed from the list before any reader sees them, and every skip is logged to
the RunRecord. Files are never partially processed.
"""
from __future__ import annotations

import re
from pathlib import PurePosixPath
from typing import Any, Iterable, List, Mapping, Optional, Sequence, Tuple


def _norm(p: Any) -> str:
    return str(p).replace("\\", "/").strip("/").lower()


def is_hidden_label(
    path: Any,
    hidden_files: Sequence[str] = (),
    pattern: Optional[str] = None,
) -> Tuple[bool, Optional[str]]:
    """Return (hidden, reason). The explicit list wins over the pattern."""
    norm = _norm(path)
    name = PurePosixPath(norm).name
    for entry in hidden_files:
        e = _norm(entry)
        if norm == e or norm.endswith("/" + e) or name == e:
            return True, f"explicit hidden_label_files entry '{entry}'"
    if pattern and re.search(pattern, name):
        return True, f"hidden_label_filename_pattern '{pattern}'"
    return False, None


def filter_hidden_labels(
    paths: Iterable[Any],
    hidden_files: Sequence[str] = (),
    pattern: Optional[str] = None,
    run_record: Any = None,
    source: str = "",
) -> List[Any]:
    """Return ``paths`` minus hidden-label files; log each skip to ``run_record``."""
    kept: List[Any] = []
    skipped: List[Mapping[str, str]] = []
    for p in paths:
        hidden, reason = is_hidden_label(p, hidden_files, pattern)
        if hidden:
            skipped.append({"path": str(p), "reason": reason or "", "source": source})
        else:
            kept.append(p)
    if run_record is not None and skipped:
        logger = run_record.get_logger()
        for s in skipped:
            logger.warning("Skipped hidden-label file %s (%s)", s["path"], s["reason"])
        run_record.notes.setdefault("hidden_label_skips", []).extend(skipped)
    return kept


def filter_from_config(
    paths: Iterable[Any],
    base_config: Mapping[str, Any],
    source_entry: Optional[Mapping[str, Any]] = None,
    run_record: Any = None,
    source: str = "",
) -> List[Any]:
    """Filter using base.yaml lists plus any per-source ``hidden_label_files``."""
    files = list(base_config.get("hidden_label_files") or [])
    if source_entry:
        files += [f for f in (source_entry.get("hidden_label_files") or []) if f not in files]
    return filter_hidden_labels(
        paths, files, base_config.get("hidden_label_filename_pattern"), run_record, source
    )


__all__ = ["is_hidden_label", "filter_hidden_labels", "filter_from_config"]
