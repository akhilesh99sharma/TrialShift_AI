"""Download the Census county boundary file once and build the county GeoJSON exports (task 16.1, M5b).

Requires the Decision_Log gates m5b-census-county-boundary-download (approved 2026-12-08). The zip goes to
data/raw/census/ through the ingest cache and raw guard (never overwritten; an existing file is reused) and its
sha256 is added to outputs/raw_checksums.json. Writes through ExportWriter, with manifests and one Run_Record:
  outputs/climate_gap/county_gap_{observed,ssp245,ssp585}.geojson
  outputs/allocation/county_selection_{ssp245,ssp585}.geojson
Run scripts/build_exports_index.py afterwards to list them, then scripts/build_showcase_data.py.
Usage: python scripts/build_county_boundary_exports.py [--output-dir outputs] [--raw-dir data/raw]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from trialshift.config import load_config  # noqa: E402
from trialshift.decision_gate import DecisionGate  # noqa: E402
from trialshift.export.county_geo import (  # noqa: E402
    CountyGeoError, acquire_boundary_zip, boundary_dest, build_county_exports, register_raw_checksum)
from trialshift.run_record import RunRecord  # noqa: E402

GATE_ID = "m5b-census-county-boundary-download"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--output-dir", type=Path, default=ROOT / "outputs")
    ap.add_argument("--raw-dir", type=Path, default=ROOT / "data" / "raw")
    ap.add_argument("--config-dir", type=Path, default=None)
    args = ap.parse_args(argv)
    out, raw = args.output_dir.resolve(), args.raw_dir.resolve()

    gate = DecisionGate(ROOT / "docs" / "decision_log.md", out / "decision_log.jsonl").latest(GATE_ID)
    if gate is None or gate.outcome != "approved":
        print(f"FAILED: Decision_Log has no approved record for {GATE_ID}", file=sys.stderr)
        return 1
    cfg = load_config("county_boundaries", args.config_dir)
    rec = RunRecord(output_dir=str(out))
    rec.config = {"county_boundaries": cfg}
    rec.notes["task"] = "16.1 county-boundary export"
    rec.write()
    try:
        info = acquire_boundary_zip(cfg, raw, rec)
        dest = boundary_dest(cfg, raw)
        reg = register_raw_checksum(dest, raw, out / "raw_checksums.json")
        summary = build_county_exports(out, dest, cfg, rec)
        rec.notes["boundary_sha256"] = reg["sha256"]
        rec.complete()
    except (CountyGeoError, OSError, ValueError) as exc:
        rec.fail(exc)
        print(f"FAILED: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"run_id": rec.run_id, "boundary": {**info, "registered": reg}, **summary}, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
