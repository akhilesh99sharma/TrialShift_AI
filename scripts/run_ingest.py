"""Run the ingest: acquire the approved source subsets and write the ingestion report.

Usage:
  python scripts/run_ingest.py [--only g2f soil regions weather projection nass] [--smoke]

Stages (in dependency order): g2f, soil, nass, regions (county centroids + selection + point
files), weather, projection. ``--only`` runs the named stages; raw files already present are
reused, so an interrupted run resumes. ``--smoke`` uses the DEMO fixture only (no network) and
writes to ``outputs/ingest_smoke/``; everything it reports is ILLUSTRATIVE.
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from trialshift.cli import cli_main  # noqa: E402
from trialshift.config import load_config  # noqa: E402

STAGES = ("g2f", "soil", "nass", "regions", "weather", "projection")


def smoke(record, out_dir: Path) -> None:
    from trialshift.ingest.demo import write_demo_parquet, load_demo
    from trialshift.ingest.validate import JoinValidator, attrition, write_ingestion_report

    log = record.get_logger()
    demo = load_demo()
    with tempfile.TemporaryDirectory() as tmp:
        write_demo_parquet(tmp, run_record=None)
    trials, envs = demo["trials"], demo["environments"]
    joined = trials.merge(envs, left_on="location", right_on="location_year", how="inner") \
        if "location_year" in trials.columns or "location" in trials.columns else trials
    log.info("DEMO smoke: %d trial rows, %d environments", len(trials), len(envs))
    base = load_config("base")
    checks = JoinValidator.from_config(base).check(
        trials, crs=base["crs"], key_cols=[c for c in ("hybrid", "location", "year") if c in trials],
        required_fields=list(trials.columns))
    att = [attrition("DEMO trials x environments", len(trials), len(joined),
                     {"no_environment_match": len(trials) - len(joined)})]
    rep, jp, mp = write_ingestion_report(out_dir, record.run_id, checks, att)
    record.add_output(jp)
    record.add_output(mp)
    record.notes["evidence_label"] = "ILLUSTRATIVE"


def full(record, only, out_dir: Path) -> None:
    from trialshift.ingest import ingest_run

    ingest_run.run(record, only, out_dir)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="+", choices=STAGES, default=list(STAGES))
    ap.add_argument("--smoke", action="store_true")
    args = ap.parse_args(argv)
    os.chdir(ROOT)   # config paths (points files, data/raw) are relative to the project root
    base = load_config("base")
    out_dir = ROOT / "outputs" / ("ingest_smoke" if args.smoke else "ingest")
    out_dir.mkdir(parents=True, exist_ok=True)

    def run(record) -> None:
        record.notes["args"] = {"only": args.only, "smoke": args.smoke}
        if args.smoke:
            smoke(record, out_dir)
        else:
            full(record, args.only, out_dir)

    cli_main(run, config=base, output_dir=ROOT / "outputs")


if __name__ == "__main__":
    main()
