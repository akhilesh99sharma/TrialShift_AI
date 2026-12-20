"""Raw-data guards (Requirements 4.1, 4.6, 4.7, 4.9).

* ``write_raw`` is the only sanctioned way to create a file under ``data/raw/``.
  It refuses to touch an existing path.
* ``require_full_archive_override`` blocks full-archive downloads unless the
  source entry in ``configs/data_sources.yaml`` sets ``full_archive_override: true``.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Mapping, Union

PathLike = Union[str, Path]


class RawWriteConflictError(Exception):
    """Raised when a write targets a path that already exists."""

    def __init__(self, path: PathLike):
        self.path = str(path)
        super().__init__(f"Refusing to overwrite existing raw file: {self.path}")


class FullArchiveNotAllowedError(Exception):
    """Raised when a full-archive download is requested without an override."""

    def __init__(self, source: str):
        self.source = source
        super().__init__(
            f"Full-archive download for source '{source}' requires "
            f"'full_archive_override: true' in configs/data_sources.yaml"
        )


def write_raw(path: PathLike, content: Union[bytes, str]) -> Path:
    """Create ``path`` with ``content``; never overwrite.

    Uses exclusive creation (``xb``) so the check and the create are atomic.
    The existing file is never opened for writing.
    """
    p = Path(path)
    if p.exists():
        raise RawWriteConflictError(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    data = content.encode("utf-8") if isinstance(content, str) else content
    try:
        with open(p, "xb") as fh:
            fh.write(data)
    except FileExistsError:
        raise RawWriteConflictError(p) from None
    return p


def reserve_raw(path: PathLike) -> Path:
    """Fail early if ``path`` exists; create parent directories otherwise."""
    p = Path(path)
    if p.exists():
        raise RawWriteConflictError(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def require_full_archive_override(
    source: str, data_sources: Mapping[str, Any], full_archive: bool
) -> None:
    """Allow a full-archive download only with an explicit per-source override.

    ``data_sources`` is the loaded ``data_sources.yaml`` (with or without the
    top-level ``sources`` key). A missing source or missing flag means no override.
    """
    if not full_archive:
        return
    sources = data_sources.get("sources", data_sources) if data_sources else {}
    entry = sources.get(source) if isinstance(sources, Mapping) else None
    if not isinstance(entry, Mapping) or entry.get("full_archive_override") is not True:
        raise FullArchiveNotAllowedError(source)


__all__ = [
    "RawWriteConflictError",
    "FullArchiveNotAllowedError",
    "write_raw",
    "reserve_raw",
    "require_full_archive_override",
]
