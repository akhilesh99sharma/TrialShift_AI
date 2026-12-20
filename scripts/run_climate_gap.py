"""Run the climate-gap assessment (Objective 1, WHERE).

Usage:
  python scripts/run_climate_gap.py [--smoke] [--out-dir PATH]

Full run: reads data/processed (Daymet, LOCA2, NASS, G2F environments) and writes exports,
Manifests, figures and checks to ``outputs/climate_gap/``. ``--smoke`` uses the DEMO fixture,
writes to ``outputs/smoke/climate_gap/`` (never ``outputs/showcase``), and every artifact is
labeled ILLUSTRATIVE.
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
    from trialshift.gap.runner import run

    out_dir = Path(args.out_dir) if args.out_dir else ROOT / "outputs" / (
        "smoke/climate_gap" if args.smoke else "climate_gap")
    base = load_config("base")
    cfg = {"base": base, "climate_gap": load_config("climate_gap"), "seeds": base["seeds"],
           "args": {"smoke": args.smoke, "out_dir": str(out_dir)}}

    def go(record) -> None:
        run(record, root=ROOT, out_dir=out_dir, smoke=args.smoke)

    cli_main(go, config=cfg, output_dir=ROOT / "outputs")


if __name__ == "__main__":
    main()
