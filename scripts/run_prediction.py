"""Objective 2: yield-prediction benchmark (WHAT).

Usage:
  python scripts/run_prediction.py --smoke   # DEMO fixture, outputs ILLUSTRATIVE under outputs/smoke/prediction/
  python scripts/run_prediction.py           # full run on the G2F training release (2014-2023)

The 2024 test labels are never read. A failed leakage check writes no metrics and exits non-zero.
Exports (with manifests) go to outputs/prediction/; record-level rows go to
outputs/prediction/restricted/ and are excluded from the showcase.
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
    ap.add_argument("--smoke", action="store_true", help="run on the DEMO fixture (ILLUSTRATIVE)")
    args = ap.parse_args(argv)
    os.chdir(ROOT)
    pred_cfg = load_config("prediction")
    clim_cfg = load_config("climate_gap")
    out_dir = ROOT / "outputs" / ("smoke/prediction" if args.smoke else "prediction")

    def run(record) -> None:
        from trialshift.prediction import data as D
        from trialshift.prediction.benchmark import clean, run_benchmark

        log = record.get_logger()

        def say(msg: str) -> None:
            print(msg, flush=True)
            log.info(msg)

        record.notes["args"] = {"smoke": args.smoke}
        if args.smoke:
            cfg = D.demo_config(pred_cfg)
            frame, geno, env_cols, info = D.build_demo_dataset(cfg, clim_cfg)
            decision_md = out_dir / "decision_log_smoke.md"
            source = "DEMO fixture (tests/fixtures/demo); invented values"
            record.notes["evidence_label"] = "ILLUSTRATIVE"
        else:
            cfg = pred_cfg
            frame, geno, env_cols, info = D.build_real_dataset(ROOT, cfg, clim_cfg)
            for path in D.input_paths(ROOT).values():
                record.add_input(path)
            decision_md = ROOT / "docs" / "decision_log.md"
            source = ("G2F GxE prediction competition training release 2014-2023 (data/processed/g2f_*_train.parquet), "
                      "Daymet V4 R1 monthly weather at trial points, G2F soil tests")
        record.config = {**record.config, "prediction": cfg}
        record.notes["data_info"] = clean(info)
        record.notes["env_feature_columns"] = list(env_cols)
        say(f"records: {len(frame)}; hybrids with genotype: {info.get('genotype_hybrids')}; "
            f"env features: {env_cols}")
        record.write()
        res = run_benchmark(frame, geno, env_cols, cfg, out_dir, record, demo=args.smoke,
                            decision_md=decision_md, data_info=info, say=say, source_note=source)
        say(f"wrote {len(res['written'])} exports under {out_dir}")

    cli_main(run, config={"script": "run_prediction", "smoke": args.smoke},
             seed=int(pred_cfg["seeds"]["model"]), output_dir=ROOT / "outputs")


if __name__ == "__main__":
    main()
