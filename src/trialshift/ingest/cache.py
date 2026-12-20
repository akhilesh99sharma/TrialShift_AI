"""Checksum-based cache reuse and chunked streaming download (Requirements 4.1, 4.6, 5.1).

Checksums: sha256 for files up to 1 GB; above that the checksum is
"not computed" with a stated reason.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Mapping, Optional, Union

from .raw_guard import RawWriteConflictError, reserve_raw

PathLike = Union[str, Path]

CHECKSUM_LIMIT_BYTES = 1024 ** 3  # 1 GB
NOT_COMPUTED = "not computed"
NOT_COMPUTED_REASON = "file larger than 1 GB"
CHUNK_SIZE = 1 << 20


def checksum_info(path: PathLike, chunk_size: int = CHUNK_SIZE) -> dict:
    """Return {"sha256", "size_bytes", "reason"}; sha256 is "not computed" above 1 GB."""
    p = Path(path)
    size = p.stat().st_size
    if size > CHECKSUM_LIMIT_BYTES:
        return {"sha256": NOT_COMPUTED, "size_bytes": size, "reason": NOT_COMPUTED_REASON}
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            h.update(chunk)
    return {"sha256": h.hexdigest(), "size_bytes": size, "reason": None}


def cache_valid(path: PathLike, expected_sha256: Optional[str]) -> bool:
    """True if ``path`` exists and its sha256 equals ``expected_sha256``.

    Without an expected checksum (or for files too large to hash) reuse is not
    provable, so the cache is not considered valid.
    """
    p = Path(path)
    if not p.is_file() or not expected_sha256 or expected_sha256 == NOT_COMPUTED:
        return False
    info = checksum_info(p)
    return info["sha256"] == expected_sha256


def download(
    url: str,
    dest: PathLike,
    expected_sha256: Optional[str] = None,
    session: Any = None,
    chunk_size: int = CHUNK_SIZE,
    timeout: float = 60.0,
    run_record: Any = None,
) -> dict:
    """Stream ``url`` to ``dest`` in chunks, reusing a cached copy when the checksum matches.

    * Existing ``dest`` whose sha256 equals ``expected_sha256`` is reused (no request).
    * Existing ``dest`` otherwise raises ``RawWriteConflictError`` (never overwritten).
    * A new download is written to a temporary ``.part`` file and renamed on success;
      a checksum mismatch removes the part file and raises ``ValueError``.

    Returns {"path", "sha256", "size_bytes", "reason", "reused"}.
    """
    dest = Path(dest)
    if dest.exists():
        if cache_valid(dest, expected_sha256):
            info = checksum_info(dest)
            if run_record is not None:
                run_record.get_logger().info("Cache reuse for %s (sha256 match)", dest)
            return {"path": str(dest), "reused": True, **info}
        raise RawWriteConflictError(dest)

    reserve_raw(dest)
    if session is None:
        import requests as _requests

        session = _requests
    part = dest.with_name(dest.name + ".part")
    if part.exists():
        part.unlink()
    h = hashlib.sha256()
    size = 0
    resp = session.get(url, stream=True, timeout=timeout)
    try:
        resp.raise_for_status()
        with open(part, "xb") as fh:
            for chunk in resp.iter_content(chunk_size=chunk_size):
                if not chunk:
                    continue
                fh.write(chunk)
                size += len(chunk)
                if size <= CHECKSUM_LIMIT_BYTES:
                    h.update(chunk)
    except BaseException:
        if part.exists():
            part.unlink()
        raise
    finally:
        close = getattr(resp, "close", None)
        if close:
            close()

    if size > CHECKSUM_LIMIT_BYTES:
        digest, reason = NOT_COMPUTED, NOT_COMPUTED_REASON
    else:
        digest, reason = h.hexdigest(), None
        if expected_sha256 and expected_sha256 != digest:
            part.unlink()
            raise ValueError(
                f"Checksum mismatch for {url}: expected {expected_sha256}, got {digest}"
            )
    if dest.exists():  # appeared during download
        part.unlink()
        raise RawWriteConflictError(dest)
    part.replace(dest)
    if run_record is not None:
        run_record.get_logger().info("Downloaded %s -> %s (%d bytes)", url, dest, size)
    return {
        "path": str(dest), "sha256": digest, "size_bytes": size, "reason": reason, "reused": False,
    }


__all__ = [
    "CHECKSUM_LIMIT_BYTES", "NOT_COMPUTED", "NOT_COMPUTED_REASON",
    "checksum_info", "cache_valid", "download",
]
