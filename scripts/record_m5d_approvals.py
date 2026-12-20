"""Record the Project_Owner's 2026-12-15 M5d approval in the Decision_Log (task 20.1; one-off, idempotent).
Appends to outputs/decision_log.jsonl and docs/decision_log.md through DecisionGate.record_outcome.
"""
from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from trialshift.decision_gate import DecisionGate  # noqa: E402
RESPONSE_DATE = "2026-12-15"
GATE_ID = "m5d-professional-redesign-us-counties"
CONTEXT = (
    "Professional product redesign of the Showcase (Requirement 25: forest and gold theme, four pages, methods moved "
    "to docs/showcase_methods.md) and drawing all US counties as outlines with state borders from the "
    "already-downloaded U.S. Census Bureau file data/raw/census/cb_2021_us_county_20m.zip (sha256 in "
    "outputs/raw_checksums.json). No new download and no overwrite of the file. Outlines are exported as "
    "outputs/exports/us_counties.json and us_states.json with manifests and an in_analysis flag; counties outside the "
    "analysis carry no data. VulneraSafe AI is a layout reference only; no code or asset is copied. Local only, no "
    "push or deployment."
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
