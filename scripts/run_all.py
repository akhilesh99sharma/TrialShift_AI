"""Run the three objectives in order: climate gap (WHERE), prediction (WHAT), allocation (WHAT NEXT).

Usage:
  python scripts/run_all.py [--smoke]

Convenience wrapper only. Each objective is still a separate process with its own Run_Record. The
sequence stops at the first non-zero exit code. ``--smoke`` is forwarded to every script (DEMO
fixture, ILLUSTRATIVE outputs, not evidence). Ingest and audit are not run here.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = ("run_climate_gap.py", "run_prediction.py", "run_allocation.py")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true", help="forward --smoke to every objective")
    args = ap.parse_args(argv)
    for name in STEPS:
        cmd = [sys.executable, str(ROOT / "scripts" / name)] + (["--smoke"] if args.smoke else [])
        print(f"[run_all] {' '.join(cmd)}", flush=True)
        code = subprocess.call(cmd, cwd=str(ROOT))
        if code != 0:
            print(f"[run_all] {name} exited with {code}; stopping.", flush=True)
            return code
    print("[run_all] all objectives finished.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
