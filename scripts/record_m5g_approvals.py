"""Record the Project_Owner's M5g approval in the Decision_Log (task 26.1; one-off, idempotent).
Appends to outputs/decision_log.jsonl and docs/decision_log.md through DecisionGate.record_outcome.
"""
from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from trialshift.decision_gate import DecisionGate  # noqa: E402
RESPONSE_DATE = "2026-12-18"
GATE_ID = "m5g-product-features-real-data"
CONTEXT = (
    "Product features and real-data layers for the Showcase (Requirement 28, M5g), requested by the Project_Owner "
    "after reviewing the finished M5f Showcase: a plain count of new trial sites as the lead cost view (cost "
    "multipliers stay an optional hypothetical what-if view), a 'Where U.S. maize is grown' layer, a county climate "
    "profile, compare two counties, a one-page county report, a first-visit guided tour, loading skeletons, a print "
    "stylesheet, and a short FAQ and About. Data scope: aggregate county-level values only, built from tables the "
    "pipeline already computed (observed and projected season climate in data/processed, NASS county corn "
    "production, the Production_Weight of the climate-gap run) and exported as county_climate_profile and "
    "county_production through ExportWriter. No new download, no new external host, no G2F record-level data. No real "
    "or proxy cost data: the NASS land-rent proxy was NOT approved and needs a separate owner approval, and no dollar "
    "or ROI text is added anywhere. Local only, no push or deployment."
)
def main() -> None:
    gate = DecisionGate(ROOT / "docs" / "decision_log.md", ROOT / "outputs" / "decision_log.jsonl")
    latest = gate.latest(GATE_ID)
    if latest is not None and latest.outcome == "approved":
        print(f"skip {GATE_ID}: already approved")
        return
    gate.record_outcome(GATE_ID, "approved", RESPONSE_DATE, options=["approve", "decline", "modify"], context=CONTEXT)
    print(f"recorded {GATE_ID}: approved")
if __name__ == "__main__":
    main()
