"""Run the M0 audit: writes docs/m0_audit.md and evaluates the data readiness gate.

Usage: python scripts/run_audit.py [--root PATH] [--output PATH]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from trialshift.audit import AuditModule, DataReadinessGate  # noqa: E402
from trialshift.cli import cli_main  # noqa: E402
from trialshift.config import load_config  # noqa: E402
from trialshift.decision_gate import DecisionGate, GateHalted  # noqa: E402


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--output", default=None, help="audit markdown path (default <root>/docs/m0_audit.md)")
    args = ap.parse_args(argv)
    root = Path(args.root)
    base = load_config("base")

    def run(record) -> None:
        module = AuditModule(root)
        report = module.run()
        out = module.write(report, args.output)
        record.add_output(out)
        gate = DataReadinessGate(
            base["storage_threshold_gb"],
            DecisionGate(root / "docs" / "decision_log.md", root / "outputs" / "decision_log.jsonl"),
        )
        try:
            decision = gate.evaluate(report.candidates)
        except GateHalted as exc:
            print(f"Decision gate pending: {exc}", file=sys.stderr)
            raise
        print(decision.to_markdown())

    cli_main(run, config=base, output_dir=root / "outputs")


if __name__ == "__main__":
    main()
