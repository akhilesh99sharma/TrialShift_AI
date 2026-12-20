"""Record the Project_Owner's 2026-12-16 M5e approval in the Decision_Log (task 22.1; one-off, idempotent).
Appends to outputs/decision_log.jsonl and docs/decision_log.md through DecisionGate.record_outcome.
"""
from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from trialshift.decision_gate import DecisionGate  # noqa: E402
RESPONSE_DATE = "2026-12-16"
GATE_ID = "m5e-showcase-refinement"
CONTEXT = (
    "Showcase refinement (Requirement 26, M5e), requested by the Project_Owner after reviewing the M5d Showcase: "
    "a shorter Trial Planner split into section tabs (Ranked locations, Coverage gain, Hypothetical costs, Table and "
    "download) with a sticky sub-navigation, a baseline map that opens on coverage distance with a '0 = covered' "
    "legend entry, a taller map frame and a collapsible legend at 375 px, an offline CARTO stub for browser tests, "
    "screenshot baselines and a full screenshot review. Presentation and tests only: no export, model or analysis "
    "change, and every number still comes from exports or manifests. No new external host. Local only, no push or "
    "deployment."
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
