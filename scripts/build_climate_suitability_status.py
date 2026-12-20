"""Write the climate-suitability status of every candidate environment.

Candidates are the union of ``outputs/climate_gap/candidate_regions.csv`` and
``outputs/allocation/selected_counties.csv``. Status is one of ``verified``,
``unverified`` or ``not assessed``. It is ``not assessed`` unless
``docs/climate_suitability_evidence.csv`` (columns: region_id, status,
evidence_source, evidence_date) holds a row for the region. No evidence file
exists at the time of writing, so every candidate is ``not assessed``.

Reads results only from ``outputs/``; writes ``docs/climate_suitability_status.csv``.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = {"verified", "unverified", "not assessed"}
DEFAULT_STATUS = "not assessed"


def build() -> pd.DataFrame:
    gap = pd.read_csv(ROOT / "outputs/climate_gap/candidate_regions.csv", dtype={"region_id": str})
    alloc = pd.read_csv(ROOT / "outputs/allocation/selected_counties.csv", dtype={"region_id": str})
    gap_ids = set(gap["region_id"])
    alloc_ids = set(alloc["region_id"])
    names = pd.concat(
        [gap[["region_id", "region_name", "state"]], alloc[["region_id", "region_name", "state"]]]
    ).drop_duplicates("region_id")
    names = names.sort_values("region_id").reset_index(drop=True)
    names["in_climate_gap_candidates"] = names["region_id"].isin(gap_ids)
    names["in_allocation_selection"] = names["region_id"].isin(alloc_ids)

    evidence_path = ROOT / "docs/climate_suitability_evidence.csv"
    status = {}
    if evidence_path.exists():
        ev = pd.read_csv(evidence_path, dtype=str)
        for row in ev.itertuples(index=False):
            if row.status not in ALLOWED:
                raise ValueError(f"invalid status {row.status!r} for region {row.region_id}")
            if row.status == "verified" and not (isinstance(row.evidence_source, str) and row.evidence_source):
                raise ValueError(f"verified status needs an evidence_source: {row.region_id}")
            status[row.region_id] = (row.status, row.evidence_source)
    names["climate_suitability_status"] = [status.get(r, (DEFAULT_STATUS, ""))[0] for r in names["region_id"]]
    names["evidence_source"] = [status.get(r, (DEFAULT_STATUS, ""))[1] for r in names["region_id"]]
    return names


def main() -> int:
    df = build()
    out = ROOT / "docs/climate_suitability_status.csv"
    df.to_csv(out, index=False, encoding="utf-8")
    counts = df["climate_suitability_status"].value_counts().to_dict()
    print(f"wrote {out} rows={len(df)} status_counts={counts}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
