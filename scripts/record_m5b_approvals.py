"""Record the Project_Owner's 2026-12-08 M5b approvals in the Decision_Log (task 16.1; one-off, idempotent).
Appends approved records to outputs/decision_log.jsonl and rows to docs/decision_log.md through
DecisionGate.record_outcome. Skips a gate id that already has an approved record.
"""
from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from trialshift.decision_gate import DecisionGate  # noqa: E402
RESPONSE_DATE = "2026-12-08"
OPTIONS = ["approve", "decline", "modify"]
ATTRIBUTION = "\u00a9 OpenStreetMap contributors \u00a9 CARTO"
APPROVALS = [
    (
        "m5b-basemap-carto-positron",
        "Showcase basemap: CARTO Positron (OpenStreetMap data), local demo only, no API key. Visible attribution "
        f"'{ATTRIBUTION}' on every map that uses it. The only allowed external hosts are the CARTO style host "
        "basemaps.cartocdn.com (style document https://basemaps.cartocdn.com/gl/positron-gl-style/style.json) and the "
        "CARTO tile host tiles.basemaps.cartocdn.com (vector tiles .../vectortiles/carto.streets/v2/{z}/{x}/{y}.mvt, "
        "sprite and glyph files under the same host). Read from the style document on 2026-12-08. The CARTO terms "
        "text was not read; use stays local with attribution. A blocked or failed request falls back to plain county "
        "shapes (Requirement 23.8). No other host, no push, no deployment.",
    ),
    (
        "m5b-census-county-boundary-download",
        "Download of the U.S. Census Bureau cartographic boundary file cb_2021_us_county_20m (shapefile zip, "
        "https://www2.census.gov/geo/tiger/GENZ2021/shp/cb_2021_us_county_20m.zip; HTTP 200, 914,474 bytes, "
        "application/zip, Last-Modified 2022-04-25, verified 2026-12-08). Stored once under data/raw/census/ through "
        "the ingest cache and raw guard (no overwrite, sha256 in outputs/raw_checksums.json). Used only for county "
        "shapes joined by FIPS to already exported county aggregates; no G2F record-level field is joined.",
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
