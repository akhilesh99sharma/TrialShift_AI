"""Run the Equal_Cost_Experiment into a new Revision_Run (Requirements 6.5-6.7).

Usage:
  python scripts/run_equal_cost.py [--smoke]

Writes equal_cost_comparison.csv, equal_cost_selection.csv, first_pick_beneficiaries.csv and
equal_cost_checks.json, each with a Manifest, to ``outputs/revision/{run_id}/allocation/``. Original
exports are not touched. ``--smoke`` uses the DEMO fixture, writes under ``outputs/smoke/revision/``
and every artifact is ILLUSTRATIVE.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true", help="DEMO fixture only; ILLUSTRATIVE outputs")
    args = ap.parse_args(argv)
    os.chdir(ROOT)
    from trialshift.allocation.revision_runner import run
    try:
        res = run(ROOT, args.smoke)
    except Exception as exc:  # noqa: BLE001 - the Run_Record already holds the failure
        print(f"Run failed: {exc}", file=sys.stderr)
        return 1
    print(f"Revision_Run {res['run_id']} written to {res['out_dir']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
