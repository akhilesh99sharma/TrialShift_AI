"""Run the budget-aware trial allocation study (Objective 3, WHAT NEXT).

Usage:
  python scripts/run_allocation.py [--smoke] [--out-dir PATH]

Full run: forward allocation study (SIMULATED; county centroids as candidate site-years under the
projected 2041-2060 ensemble climate, hypothetical costs) and the retrospective experiment on the
G2F training release (OBSERVED outcomes, SIMULATED selection). Exports, Manifests, figures and checks
go to ``outputs/allocation/``. ``--smoke`` uses the DEMO fixture, writes to
``outputs/smoke/allocation`` (never ``outputs/showcase``), and every artifact is ILLUSTRATIVE.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from trialshift.cli import cli_main  # noqa: E402
from trialshift.config import load_config  # noqa: E402


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true", help="DEMO fixture only; ILLUSTRATIVE outputs")
    ap.add_argument("--out-dir", default=None, help="override the export directory")
    args = ap.parse_args(argv)
    os.chdir(ROOT)
    from trialshift.allocation.runner import run

    out_dir = Path(args.out_dir) if args.out_dir else ROOT / "outputs" / (
        "smoke/allocation" if args.smoke else "allocation")
    base = load_config("base")
    alloc = load_config("allocation")
    cfg = {"base": base, "allocation": alloc, "seeds": {**base["seeds"], **alloc["seeds"]},
           "args": {"smoke": args.smoke, "out_dir": str(out_dir)}}

    def go(record) -> None:
        run(record, root=ROOT, out_dir=out_dir, smoke=args.smoke)

    cli_main(go, config=cfg, output_dir=ROOT / "outputs")


if __name__ == "__main__":
    main()
