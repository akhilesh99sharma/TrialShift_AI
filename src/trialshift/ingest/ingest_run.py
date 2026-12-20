"""Orchestration of the real ingest (task 4.4): stages, state file and the ingestion report.

Stages run in the order g2f, soil, nass, regions, weather, projection. Results of each stage
are merged into ``outputs/ingest/source_results.json`` so stages can run in separate (and
resumed) invocations. Raw files that already exist are reused by the adapters.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import pandas as pd

from ..config import load_config
from ..decision_gate import DecisionGate, GateHalted
from .sources import SourceResult, default_session, load_ingest_config
from .validate import JoinValidator, attrition, write_ingestion_report
from . import ADAPTERS

ROOT = Path(__file__).resolve().parents[3]
ORDER = ("g2f", "soil", "nass", "regions", "weather", "projection")
RAW_LIST_LIMIT = 40


def _slim(result: SourceResult) -> Dict[str, Any]:
    d = result.to_dict()
    raw = d.pop("raw_files")
    d["raw_file_count"] = len(raw)
    d["raw_bytes"] = int(sum(int(r.get("size_bytes") or 0) for r in raw))
    if len(raw) <= RAW_LIST_LIMIT:
        d["raw_files"] = [{k: r.get(k) for k in ("path", "sha256", "size_bytes", "reason")} for r in raw]
    if len(d["dropped"]) > RAW_LIST_LIMIT:
        d["dropped_total"] = len(d["dropped"])
        d["dropped"] = d["dropped"][:RAW_LIST_LIMIT]
    return d


def _load_state(path: Path) -> Dict[str, Any]:
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"sources": {}, "regions": None}


def _save_state(path: Path, state: Dict[str, Any]) -> None:
    path.write_text(json.dumps(state, indent=2, sort_keys=True, default=str), encoding="utf-8")


def _gate_if_auth_refused(result: SourceResult, source: str, root: Path) -> None:
    text = result.reason or ""
    if any(code in text for code in ("401", "403")) and result.status != "ok":
        DecisionGate(root / "docs" / "decision_log.md", root / "outputs" / "decision_log.jsonl").halt(
            f"{source}-auth-required",
            ["approve Earthdata Login registration", "decline and run in reduced-coverage mode",
             "modify (use another weather source)"],
            f"{source} refused unauthenticated requests: {text[:200]}")


def run(record: Any, only: Sequence[str], out_dir: Path, root: Path = ROOT) -> None:
    cfg = load_ingest_config()
    raw_dir, processed = root / "data" / "raw", root / "data" / "processed"
    state_path = out_dir / "source_results.json"
    state = _load_state(state_path)
    log = record.get_logger()
    session = default_session()
    for stage in ORDER:
        if stage not in only:
            continue
        log.info("Stage %s", stage)
        if stage == "regions":
            from .regions import build_regions

            state["regions"] = build_regions(cfg, raw_dir, processed, session, record)
        else:
            result = ADAPTERS[stage]().fetch(cfg, raw_dir, record, session=session,
                                             processed=processed)
            state["sources"][stage] = _slim(result)
            _save_state(state_path, state)
            _gate_if_auth_refused(result, stage, root)
    _save_state(state_path, state)
    record.add_output(state_path)
    report_inputs(cfg, record, out_dir, processed, state)


def report_inputs(cfg: Dict[str, Any], record: Any, out_dir: Path, processed: Path,
                  state: Dict[str, Any]) -> None:
    """Join checks and attrition on whatever has been ingested; writes the ingestion report."""
    base = load_config("base")
    checks, atts, missing = [], [], {}
    sections: Dict[str, Any] = {"sources": state.get("sources", {}), "regions": state.get("regions")}
    notes = ["CRS: G2F coordinates are decimal degrees with no stated datum; treated as WGS84 "
             "(datum differences are far below the 1 km Daymet pixel)."]
    trait_p = processed / "g2f_trait_train.parquet"
    if trait_p.is_file():
        trait = pd.read_parquet(trait_p)
        envs = pd.read_parquet(processed / "g2f_environments.parquet")
        geno = pd.read_parquet(processed / "g2f_genotype_train.parquet", columns=["Hybrid"])
        trait["yield_unit"] = base["yield_unit"]    # unit is carried in the column name Yield_Mg_ha
        keys = [c for c in ("Env", "Experiment", "Replicate", "Block", "Plot", "Range", "Pass")
                if c in trait.columns]
        checks += JoinValidator.from_config(base).check(
            trait, crs=base["crs"], key_cols=keys, required_fields=["Env", "Year", "Hybrid"],
            yield_unit_col="yield_unit", genotype_col="Hybrid",
            genotype_reference=geno["Hybrid"], env_col="Env",
            environment_ids=envs["Env"])
        missing["trait.Yield_Mg_ha"] = int(trait["Yield_Mg_ha"].isna().sum())
        missing["trait.Date_Planted"] = int(trait["Date_Planted"].isna().sum())
        missing["environments.lat_lon"] = int(envs[["lat", "lon"]].isna().any(axis=1).sum())
        missing["environments.planting_date"] = int(envs["planting_date"].isna().sum())
        n = len(trait)
        no_y = missing["trait.Yield_Mg_ha"]
        atts.append(attrition("trait rows -> rows with a yield", n, n - no_y, {"missing_yield": no_y}))
        ne, nc = len(envs), int(envs[["lat", "lon"]].notna().all(axis=1).sum())
        atts.append(attrition("environments -> environments with coordinates", ne, nc,
                              {"no_coordinates": ne - nc}))
        sections["g2f_counts"] = {
            "trait_rows": n, "yield_rows": n - no_y, "hybrids_in_trait": int(trait["Hybrid"].nunique()),
            "environments_train": int((envs["split"] == "train").sum()),
            "environments_test": int((envs["split"] == "test").sum()),
            "years_train": sorted(int(y) for y in trait["Year"].dropna().unique()),
            "hybrids_with_genotype": int(len(geno)),
        }
    nass_p = processed / "nass_county_corn.parquet"
    if nass_p.is_file():
        nass = pd.read_parquet(nass_p)
        counts = state.get("sources", {}).get("nass", {}).get("subset", {}).get("counts")
        sections["nass_counts"] = {
            "county_year_rows": int(len(nass)), "counties": int(nass["fips"].nunique()),
            "years": [int(nass["year"].min()), int(nass["year"].max())],
            "rows_with_production": int(nass["production_bu"].notna().sum()),
            "rows_with_harvested_area": int(nass["harvested_acres"].notna().sum()),
            "filter_counts": counts}
    reg = state.get("regions") or {}
    if reg:
        atts.append(attrition("counties with a published NASS production -> selected counties",
                              int(reg["counties_considered"]), int(reg["counties_selected"]),
                              {"below_coverage_cutoff": int(reg["counties_considered"]) - int(reg["counties_selected"])}))
        atts.append(attrition("trial locations -> weather points inside the Daymet extent",
                              int(reg["trial_locations"]),
                              int(reg["trial_locations"]) - len(reg["trial_points_outside_daymet_extent"]),
                              {"outside_daymet_extent": len(reg["trial_points_outside_daymet_extent"])}))
    weather_p = processed / "weather_monthly.parquet"
    if weather_p.is_file():
        w = pd.read_parquet(weather_p)
        sections["weather_counts"] = {
            "rows": int(len(w)), "points": int(w["point_id"].nunique()),
            "trial_points": int(w.loc[w["point_id"].str.startswith("T_"), "point_id"].nunique()),
            "county_points": int(w.loc[w["point_id"].str.startswith("C_"), "point_id"].nunique()),
            "years": [int(w["year"].min()), int(w["year"].max())],
            "missing_values": {c: int(w[c].isna().sum()) for c in ("tmax_mean", "tmin_mean", "precip_total")}}
    proj_p = processed / "projection_monthly.parquet"
    if proj_p.is_file():
        pj = pd.read_parquet(proj_p)
        sections["projection_counts"] = {
            "rows": int(len(pj)), "county_points": int(pj["point_id"].nunique()),
            "models": sorted(pj["model"].unique().tolist()),
            "years_by_scenario": {s: [int(g["year"].min()), int(g["year"].max())]
                                  for s, g in pj.groupby("scenario")},
            "rows_by_model_scenario": {f"{m}/{s}": int(len(g)) for (m, s), g in pj.groupby(["model", "scenario"])},
            "missing_values": {c: int(pj[c].isna().sum()) for c in ("tmax_mean", "tmin_mean", "precip_total")}}
    notes += [
        "Genotype integrity FAIL is a property of the data, not an ingest error: 265 hybrids in the trait file "
        "(3,834 plot rows, 1,895 with a yield) have no row in the genotype file. Nothing was dropped or imputed; "
        "the prediction stage must decide how to treat them.",
        "16 training environments have no coordinates (no weather-station position and no field corners); they have "
        "8,021 plot rows (7,505 with a yield) and no weather point. They are listed in regions.trial_envs_without_coordinates.",
        "LOCA2 temperature is a county average; precipitation is the value of the 1/16-degree cell nearest the county "
        "centroid. Both are compared with Daymet at the centroid pixel, so baseline or delta treatment is required.",
    ]
    sections["notes"] = notes
    rep, jp, mp = write_ingestion_report(out_dir, record.run_id, checks, atts, missing,
                                         sections=sections)
    record.add_output(jp)
    record.add_output(mp)
    record.notes["ingestion_status"] = rep.status
