"""Build the county climate profile and county production exports for the Showcase (task 26.1, M5g; Requirement 28.3, 28.4).

Aggregate county values only, from tables the pipeline already computed; no download and no new analysis. Reads
data/processed (monthly Daymet and LOCA2 tables, NASS county corn, study counties) with the climate-gap pipeline's own
loaders and outputs/climate_gap/coverage_observed.csv (county names and Production_Weight). Writes through
ExportWriter, with manifests and one Run_Record:
  outputs/climate_gap/county_climate_profile.csv
  outputs/climate_gap/county_production.csv
A processed table that is missing is reported, and the part that needs it is not written.
Requires the Decision_Log gate m5g-product-features-real-data (run scripts/record_m5g_approvals.py).
Run scripts/build_exports_index.py afterwards, then scripts/build_showcase_data.py.
Usage: python scripts/build_county_profile_exports.py [--output-dir outputs]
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
from trialshift.export.county_profile import CountyProfileError, build_profile_exports  # noqa: E402
from trialshift.run_record import RunRecord  # noqa: E402

GATE_ID = "m5g-product-features-real-data"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--output-dir", type=Path, default=ROOT / "outputs")
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--config-dir", type=Path, default=None)
    args = ap.parse_args(argv)
    out, root = args.output_dir.resolve(), args.root.resolve()

    gate = DecisionGate(ROOT / "docs" / "decision_log.md", out / "decision_log.jsonl").latest(GATE_ID)
    if gate is None or gate.outcome != "approved":
        print(f"FAILED: Decision_Log has no approved record for {GATE_ID}", file=sys.stderr)
        return 1
    cfg = load_config("climate_gap", args.config_dir)
    rec = RunRecord(output_dir=str(out))
    rec.config = {"climate_gap": cfg}
    rec.notes["task"] = "26.1 county climate profile and production exports"
    rec.write()
    try:
        summary = build_profile_exports(root, out, rec, cfg)
        rec.complete()
    except (CountyProfileError, OSError, ValueError, FileNotFoundError) as exc:
        rec.fail(exc)
        print(f"FAILED: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"run_id": rec.run_id, **summary}, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
