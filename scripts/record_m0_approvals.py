"""Record the Project_Owner's 2026-11-30 approvals in the Decision_Log (one-off, idempotent).

Appends approved records to outputs/decision_log.jsonl and rows to docs/decision_log.md
through DecisionGate.record_outcome. Skips a gate id that already has an approved record.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from trialshift.decision_gate import DecisionGate  # noqa: E402

RESPONSE_DATE = "2026-11-30"
OPTIONS = ["approve", "decline", "modify"]

APPROVALS = [
    (
        "data_readiness_download",
        "LOCA2 download of about 7.6 GB (over the 5 GB threshold): monthly files, models GFDL-ESM4 and "
        "ACCESS-CM2 (r1i1p1f1), scenarios ssp245 and ssp585, period 2041-2060, historical baseline 1995-2014. "
        "Covers the LOCA2 pull only; the download itself runs in task 4.4.",
    ),
    (
        "nass_access",
        "NASS: try the registration-free Quick Stats bulk files first; if not reachable, raise a pending "
        "API-key gate and run production weighting as blocked (unweighted metrics still computed). "
        "Probe 2026-11-30: ftp.nass.usda.gov does not resolve; https://www.nass.usda.gov/datasets is reachable "
        "(qs.crops_20261128.txt.gz, 1.06 GiB). No API key gate needed.",
    ),
    (
        "cfg-covariates",
        "Covariates: growing-season tmax_mean, tmin_mean, precip_total and monthly-approximation GDD "
        "(gdd_monthly_approx, 10/30 degC). Drop solar_radiation_mean and VPD for all groups (no LOCA2 "
        "counterpart; logged). Extreme heat days and dry spells out of scope (daily files over 100 GB; logged "
        "as limitations).",
    ),
    (
        "cfg-scenarios",
        "Scenarios: ssp245 and ssp585, 2041-2060, models GFDL-ESM4 and ACCESS-CM2 (r1i1p1f1), monthly files.",
    ),
    (
        "cfg-baseline-method",
        "Baseline: historical overlap 1995-2014 (baseline_period_overlap).",
    ),
    (
        "cfg-hidden-pattern",
        "Hidden labels: Testing_data/7_Testing_Observed_Values.csv excluded from all training, tuning and "
        "evaluation via explicit base.hidden_label_files and an extended filename pattern (observed_values).",
    ),
    (
        "g2f-record-level-redistribution",
        "G2F record-level data must never be published; marked redistribution_restricted in "
        "configs/data_sources.yaml and docs/IP_REGISTER.md.",
    ),
]


def main() -> None:
    gate = DecisionGate(ROOT / "docs" / "decision_log.md", ROOT / "outputs" / "decision_log.jsonl")
    for gate_id, context in APPROVALS:
        latest = gate.latest(gate_id)
        if latest is not None and latest.outcome == "approved":
            print(f"skip {gate_id}: already approved")
            continue
        gate.record_outcome(gate_id, "approved", RESPONSE_DATE, options=OPTIONS, context=context)
        print(f"recorded {gate_id}: approved")


if __name__ == "__main__":
    main()
