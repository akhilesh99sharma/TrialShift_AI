"""Build the machine-readable Data_Inventory (outputs/data_inventory.json) from configs/data_sources.yaml.

Usage: python scripts/build_data_inventory.py [--output PATH]

The inventory is derived, never hand-edited. It copies every per-source field and adds a summary block
(verified counts, gated sources). Checksums are measured from data/raw when files exist ("not computed" otherwise).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from trialshift.config import load_config  # noqa: E402

SCHEMA_VERSION = 2
CHECKSUM_PLACEHOLDER = "not computed (no data downloaded yet)"
RAW_DIR = ROOT / "data" / "raw"
CHECKSUM_FILE = ROOT / "outputs" / "raw_checksums.json"
# Raw sub-directories (relative to data/raw) that belong to each inventory source.
RAW_DIRS = {"weather": ["daymet"], "climate_projection": ["loca2"], "nass": ["nass"],
            "census_gazetteer": ["census"]}
# Raw files that sit in a source's folder but belong to no inventory source. The Census county boundary file
# (task 16.1, M5b) shares census/ with the Gazetteer; it is described in docs/data_catalog.md section 7.
BOUNDARY_RAW_FILES = {"census/cb_2021_us_county_20m.zip"}
# The soil source is delivered inside the G2F download; its files are listed under "soil", not "g2f".


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def raw_checksums(raw_dir: Path = RAW_DIR, cache_file: Path = CHECKSUM_FILE) -> dict:
    """sha256 and size of every file under ``raw_dir`` (``.part`` files skipped).

    Results are cached by (size, mtime) so a rerun only hashes new files.
    """
    cache = {}
    if cache_file.is_file():
        cache = json.loads(cache_file.read_text(encoding="utf-8")).get("files", {})
    out = {}
    if raw_dir.is_dir():
        for p in sorted(raw_dir.rglob("*")):
            if not p.is_file() or p.suffix == ".part" or p.name == ".gitkeep":
                continue
            rel = p.relative_to(raw_dir).as_posix()
            st = p.stat()
            old = cache.get(rel)
            if old and old.get("size_bytes") == st.st_size and old.get("mtime_ns") == st.st_mtime_ns:
                out[rel] = old
            else:
                out[rel] = {"sha256": _sha256(p), "size_bytes": st.st_size, "mtime_ns": st.st_mtime_ns}
    return out


def source_files(source_id: str, files: dict) -> dict:
    keep = {}
    for rel, info in files.items():
        top = rel.split("/", 1)[0]
        is_soil = top == "g2f" and "soil" in rel.lower()
        if source_id == "soil" and is_soil:
            keep[rel] = info
        elif source_id == "g2f" and top == "g2f" and not is_soil:
            keep[rel] = info
        elif top in RAW_DIRS.get(source_id, []) and rel not in BOUNDARY_RAW_FILES:
            keep[rel] = info
    return keep


def manifest_checksum(files: dict) -> str:
    h = hashlib.sha256()
    for rel in sorted(files):
        h.update(f"{rel}:{files[rel]['sha256']}\n".encode("utf-8"))
    return h.hexdigest()


def build(config_dir: Path | None = None, files: dict | None = None) -> dict:
    files = {} if files is None else files
    base = load_config("base", config_dir)
    cfg = load_config("data_sources", config_dir)
    threshold = base["storage_threshold_gb"]
    sources = []
    for name, meta in cfg["sources"].items():
        mine = source_files(name, files)
        entry = {"id": name, **meta, "checksum": CHECKSUM_PLACEHOLDER}
        if mine:
            entry["checksum"] = manifest_checksum(mine)
            entry["checksum_basis"] = "sha256 over sorted 'relative path:file sha256' lines; per-file values in outputs/raw_checksums.json"
            entry["acquired_files"] = len(mine)
            entry["acquired_bytes"] = int(sum(i["size_bytes"] for i in mine.values()))
            entry["acquired_gb"] = round(entry["acquired_bytes"] / 1e9, 3)
        size = meta.get("download_size_gb")
        entry["over_storage_threshold"] = size is None or size > threshold
        entry["gates"] = [
            gate
            for gate, hit in (
                ("registration", bool(meta.get("requires_registration"))),
                ("api_key", bool(meta.get("requires_api_key"))),
                ("size_over_threshold", entry["over_storage_threshold"]),
                ("unverified_source", meta["status"] != "verified"),
            )
            if hit
        ]
        sources.append(entry)
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_from": "configs/data_sources.yaml",
        "verification_date": max(
            (s["verification_date"] for s in sources if s.get("verification_date")), default=None
        ),
        "storage_threshold_gb": threshold,
        "size_fields_are_estimates": True,
        "acquired_fields": "acquired_files, acquired_bytes and checksum are measured from data/raw; other size fields remain planning estimates",
        "summary": {
            "verified": [s["id"] for s in sources if s["status"] == "verified"],
            "unverified": [s["id"] for s in sources if s["status"] != "verified"],
            "gated": {s["id"]: s["gates"] for s in sources if s["gates"]},
        },
        "sources": sources,
    }


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", default=str(ROOT / "outputs" / "data_inventory.json"))
    args = ap.parse_args(argv)
    files = raw_checksums()
    CHECKSUM_FILE.parent.mkdir(parents=True, exist_ok=True)
    CHECKSUM_FILE.write_text(json.dumps({"schema_version": 1, "files": files}, indent=1, sort_keys=True) + "\n",
                             encoding="utf-8", newline="\n")
    inv = build(files=files)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(inv, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
