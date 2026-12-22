"""Phase 5 limited weather pilot, Cayuga and Steuben (analysis plan A12, owner approval 2026-12-21).
Stages (run in order): ``plan`` (zones, representative points, cells, cache check; no download),
``download`` (missing cells only, existing single-pixel code path, raw guard, 100 MB stop) and ``analyze``
(covariates, metrics, one Revision_Run through Phase3Run). No model fit. Field coordinates stay in
``data/processed/phase5_ny/`` (gitignored) and are never exported.
"""
from __future__ import annotations
import glob
import json
import re
import sys
import time
from pathlib import Path
import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from trialshift.siteselect import weather_pilot as wp  # noqa: E402
from trialshift.siteselect.params import phase5_param  # noqa: E402

PRIV = ROOT / "data" / "processed" / "phase5_ny"
PLAN_JSON = PRIV / "weather_pilot_plan.json"
PLAN_TABLE = PRIV / "weather_pilot_zones.parquet"
CELLS_DIR = ROOT / "data" / "raw" / "daymet_cells"
RAW_DAYMET = ROOT / "data" / "raw" / "daymet"
PLAN = next(ROOT.glob("outputs/revision/a9c487da-*/analysis_plan.md"))
HEADER_XY = re.compile(r"Conic:\s+([-\d.]+)\s+([-\d.]+)")


def settings():
    return wp.PilotSettings.from_config()


def cached_cells(s) -> dict:
    """cell_id -> file for every cached Daymet file (county C_ and trial T_ points), by header X & Y."""
    out = {}
    for f in sorted(glob.glob(str(RAW_DAYMET / "*.csv")) + glob.glob(str(CELLS_DIR / "*.csv"))):
        with open(f, encoding="utf-8") as fh:
            head = [next(fh) for _ in range(3)]
        m = HEADER_XY.search(head[1])
        ix, iy = wp.cell_index(float(m.group(1)), float(m.group(2)), s.grid_offset_m)
        out.setdefault(wp.cell_id(int(ix), int(iy)), Path(f).name)
    return out


def build_plan() -> dict:
    import geopandas as gpd
    s = settings()
    fips = [str(f) for f in phase5_param("weather_pilot", "fips")]
    zones = gpd.read_parquet(PRIV / "zones.parquet")
    sel = zones[zones["fips_list"].apply(lambda v: any(c in str(v).split(";") for c in fips))].copy()
    by = {c: int(sel["fips_list"].apply(lambda v, c=c: c in str(v).split(";")).sum()) for c in fips}
    csb = gpd.read_parquet(PRIV / "csb_15counties.parquet").rename(columns={"CSBID": "field_id"})
    min_years = int(phase5_param("zones", "min_corn_years"))
    fl = csb[csb["corn_years"] >= min_years].copy()
    fl["fips"] = fl["fips"].astype(str)
    zf = wp.zone_fields(sel[["zone_id", "geometry"]], fl[["field_id", "geometry"]], float(phase5_param(
        "weather_pilot", "rep_field_min_share")))
    fl = fl.merge(zf[["field_id", "zone_id"]], on="field_id", how="inner")
    rows = []
    for zid, g in fl.groupby("zone_id"):
        fid, pt = wp.representative_point(g, s.rep_field_min_share)
        inside = bool(g.loc[g["field_id"] == fid, "geometry"].iloc[0].covers(pt))
        allrp = g.geometry.representative_point()
        pxy = np.c_[allrp.x.values, allrp.y.values]
        lx, ly = wp.to_lcc(pxy[:, 0], pxy[:, 1], s.lcc)
        het = wp.heterogeneity(pxy, np.c_[lx, ly], s)
        rx, ry = wp.to_lcc([pt.x], [pt.y], s.lcc)
        ix, iy = wp.cell_index(rx, ry, s.grid_offset_m)
        area_by = g.groupby("fips")["area_m2"].sum()
        rows.append({"zone_id": zid, "county": area_by.idxmax(), "n_fields": len(g),
                     "field_area_ha": float(g["area_m2"].sum() / 1e4), "rep_field_id": fid, "rep_inside": inside,
                     "rep_x": pt.x, "rep_y": pt.y, "cell_id": wp.cell_id(int(ix[0]), int(iy[0])),
                     "ix": int(ix[0]), "iy": int(iy[0]), **het})
    tab = pd.DataFrame(rows).merge(sel[["zone_id", "n_fields", "area_ha", "fips_list", "climate_class",
                                        "soil_class", "production_weight"]].rename(
        columns={"n_fields": "zone_n_fields", "area_ha": "zone_area_ha"}), on="zone_id", how="right")
    tab.to_parquet(PLAN_TABLE)
    cache = cached_cells(s)
    cells = sorted(tab["cell_id"].dropna().unique())
    pl = wp.plan_files(cells, cache, int(phase5_param("weather_pilot", "est_bytes_per_file")))
    info = {"zones": int(len(sel)), "zones_by_county_touching": by, "expected_zones": int(
        phase5_param("weather_pilot", "expected_zones")), "zones_with_fields_found": int(len(rows)),
        "fields_assigned": int(len(fl)), "fields_expected": int(sel["n_fields"].sum()),
        "rep_points_inside_field": int(tab["rep_inside"].sum()),
        "flagged": int(tab["flag"].sum()), "cached_files_indexed": len(cache), **pl,
        "within_limit": bool(pl["planned_bytes"] <= int(phase5_param("weather_pilot", "max_download_bytes")))}
    PLAN_JSON.write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8")
    return info


def download() -> dict:
    import requests
    from trialshift.ingest.cache import checksum_info
    from trialshift.ingest.raw_guard import RawWriteConflictError
    from trialshift.ingest.weather import WeatherAdapter, fetch_with_retry, parse_daymet_csv
    s = settings()
    info = json.loads(PLAN_JSON.read_text(encoding="utf-8"))
    cap = int(phase5_param("weather_pilot", "max_download_bytes"))
    if not info["within_limit"]:
        raise SystemExit("STOP: planned bytes exceed the cap; nothing downloaded")
    cfg = yaml.safe_load((ROOT / "configs" / "data_sources.yaml").read_text(encoding="utf-8"))
    ws = cfg["ingest"]["weather"]
    delay = float(phase5_param("weather_pilot", "request_delay_s"))
    cache = cached_cells(s)
    todo = [c for c in info["to_download"] if c not in cache]
    ad = WeatherAdapter()
    total, done = 0, []
    for k, cid in enumerate(todo):
        ix, iy = (int(v) for v in cid.split("_")[1:])
        cx, cy = wp.cell_centre_xy(ix, iy, s.grid_offset_m)
        lon, lat = wp.lcc_to_lonlat([cx], [cy], s.lcc)
        dest = CELLS_DIR / f"{cid}_{ws['start_year']}_{ws['end_year']}.csv"
        if total + int(phase5_param("weather_pilot", "est_bytes_per_file")) > cap:
            print("STOP: next file could pass the cap", total)
            break
        try:
            res = fetch_with_retry(ad.request_url(ws, float(lat[0]), float(lon[0])), dest, requests, None, 60.0)
        except RawWriteConflictError:
            print("exists, skipped", dest.name)
            continue
        total += int(res["size_bytes"])
        daily = parse_daymet_csv(dest.read_text(encoding="utf-8"))
        with open(dest, encoding="utf-8") as fh:
            head = [next(fh) for _ in range(3)]
        m = HEADER_XY.search(head[1])
        hx, hy = wp.cell_index(float(m.group(1)), float(m.group(2)), s.grid_offset_m)
        ok = (int(hx), int(hy)) == (ix, iy)
        done.append({"cell_id": cid, "bytes": int(res["size_bytes"]), "rows": int(len(daily)), "cell_ok": ok})
        if not ok:
            print("WARNING: returned cell differs from the planned one", cid)
        if total > cap:
            print("STOP: cap reached", total)
            break
        time.sleep(delay)
        if k % 25 == 0:
            print(k, len(todo), total, flush=True)
    from build_data_inventory import CHECKSUM_FILE, raw_checksums
    files = raw_checksums()
    CHECKSUM_FILE.write_text(json.dumps({"files": files, "schema_version": 1}, indent=1, sort_keys=True) + "\n",
                             encoding="utf-8")
    out = {"requested": len(todo), "downloaded": len(done), "bytes": int(total),
           "all_cells_ok": all(d["cell_ok"] for d in done), "files": done}
    (PRIV / "weather_pilot_download.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return {k: v for k, v in out.items() if k != "files"}


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "plan"
    if mode == "plan":
        print(json.dumps(build_plan(), indent=1))
    elif mode == "download":
        print(json.dumps(download(), indent=1))
    elif mode == "analyze":
        from phase5_weather_pilot_analyze import analyze  # noqa: E402
        analyze()
