"""Build outputs/revision/revision_index.json (task 4.9, W1.24; Requirements 6.7; design C14).

Scans ``outputs/revision/*/`` for completed runs: Run_Record status "completed" and
``originals_guard.json`` verdict "ok". Each published file gets one entry with a stable
``publish_as`` slug. When several runs qualify, the latest by manifest ``generated_at``
(ties broken by run_id) is used, and the choice is recorded under ``selection``.
Reads only the run folders. Writes only the index.

Usage: python scripts/build_revision_index.py [--root DIR]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]

# The only published files, each with its stable slug (publish_as == path under the run folder).
PUBLISHED = (
    "allocation/equal_cost_comparison.csv",
    "allocation/equal_cost_selection.csv",
    "allocation/first_pick_beneficiaries.csv",
)


def _load(path: Path) -> Optional[dict]:
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def _manifest_path(data: Path) -> Path:
    return data.with_name(data.stem + ".manifest.json")


def inspect_run(run_dir: Path, rev: Path) -> Tuple[Optional[dict], str]:
    """Return (run info, "") for a completed, guard-ok run with all files; else (None, reason)."""
    run_id = run_dir.name
    rec = _load(run_dir / "run_records" / f"{run_id}.json")
    if rec is None:
        return None, "no readable Run_Record"
    if rec.get("status") != "completed":
        return None, f"status {rec.get('status')!r}"
    guard = _load(run_dir / "originals_guard.json")
    if guard is None:
        return None, "no readable originals_guard.json"
    if guard.get("verdict") != "ok":
        return None, f"guard verdict {guard.get('verdict')!r}"
    entries: List[Dict[str, Any]] = []
    for slug in PUBLISHED:
        data = run_dir / slug
        man = _manifest_path(data)
        m = _load(man)
        if not data.is_file() or m is None:
            return None, f"missing file or manifest for {slug}"
        entries.append({
            "path": data.relative_to(rev.parent.parent).as_posix(),
            "files": [data.relative_to(rev.parent.parent).as_posix()],
            "manifest": man.relative_to(rev.parent.parent).as_posix(),
            "publish_as": slug,
            "evidence_type": m.get("evidence_type"),
            "status": m.get("status"),
            "run_id": m.get("run_id", run_id),
            "generated_at": m.get("generated_at"),
        })
    stamps = [str(e["generated_at"]) for e in entries if e["generated_at"]]
    return {"run_id": run_id, "generated_at": max(stamps) if stamps else "", "entries": entries}, ""


def build_index(root: Path) -> dict:
    rev = Path(root) / "outputs" / "revision"
    good: List[dict] = []
    skipped: Dict[str, str] = {}
    if rev.is_dir():
        for d in sorted(p for p in rev.iterdir() if p.is_dir()):
            info, why = inspect_run(d, rev)
            if info is None:
                skipped[d.name] = why
            else:
                good.append(info)
    good.sort(key=lambda r: (r["generated_at"], r["run_id"]))
    chosen = good[-1] if good else None
    return {
        "entries": chosen["entries"] if chosen else [],
        "selection": {
            "rule": "latest generated_at among completed runs with guard verdict ok; ties by run_id",
            "chosen_run_id": chosen["run_id"] if chosen else None,
            "candidates": [{"run_id": r["run_id"], "generated_at": r["generated_at"]} for r in good],
            "skipped": dict(sorted(skipped.items())),
        },
    }


def write_index(root: Path) -> Path:
    index = build_index(root)
    out = Path(root) / "outputs" / "revision" / "revision_index.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes((json.dumps(index, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(ROOT))
    args = ap.parse_args(argv)
    out = write_index(Path(args.root))
    idx = json.loads(out.read_text(encoding="utf-8"))
    print(f"wrote {out}: {len(idx['entries'])} entries, run {idx['selection']['chosen_run_id']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
