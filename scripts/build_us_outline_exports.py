"""Build the full-US county outline and state-border exports (task 20.1, M5d; Requirement 25.7).

Reads the Census file already stored at data/raw/census/cb_2021_us_county_20m.zip (no download, never written)
and writes through ExportWriter, with manifests and one Run_Record:
  outputs/exports/us_counties.json   every county, with an in_analysis flag
  outputs/exports/us_states.json     simplified state border lines derived from the county rings
Requires the Decision_Log gate m5d-professional-redesign-us-counties (run scripts/record_m5d_approvals.py).
Run scripts/build_exports_index.py afterwards, then scripts/build_showcase_data.py.
Usage: python scripts/build_us_outline_exports.py [--output-dir outputs] [--raw-dir data/raw]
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
from trialshift.export.county_geo import CountyGeoError, boundary_dest, build_us_outline_exports  # noqa: E402
from trialshift.run_record import RunRecord  # noqa: E402

GATE_ID = "m5d-professional-redesign-us-counties"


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
    zip_path = boundary_dest(cfg, raw)
    if not zip_path.is_file():
        print(f"FAILED: {zip_path} is missing; this task does not download it", file=sys.stderr)
        return 1
    rec = RunRecord(output_dir=str(out))
    rec.config = {"county_boundaries": cfg}
    rec.notes["task"] = "20.1 full-US county outline and state border exports"
    rec.write()
    try:
        summary = build_us_outline_exports(out, zip_path, cfg, rec)
        rec.complete()
    except (CountyGeoError, OSError, ValueError) as exc:
        rec.fail(exc)
        print(f"FAILED: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"run_id": rec.run_id, **summary}, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
