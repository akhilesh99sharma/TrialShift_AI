"""Phase 5 pilot zones for the 15 NY study counties (tasks 21.2 and 21.3), run through Phase3Run.

Inputs (all local, no new downloads): the CSB clip from ``phase5_pilot_extract.py``, the SSURGO
survey-area zips, the Census place boundaries and Gazetteer, and the county-point climate covariates of
the baseline window. Cell-level Daymet climate is NOT available (new Daymet cells need approval,
Requirement 42.5), so every field takes its county point's climate and zones inside a county are a
climate tie. Geometry stays in ``data/processed/phase5_ny/`` (gitignored). The Revision_Run exports
only county aggregates (no coordinates, no geometry).
"""
from __future__ import annotations

import glob
import io
import os
import sys
import zipfile
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pyogrio
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from phase5_ssurgo_summary import AREA_TO_FIPS, col_order, table  # noqa: E402

from trialshift.features.baseline import baseline_spec  # noqa: E402
from trialshift.gap import inputs, pipeline  # noqa: E402
from trialshift.gap.runner import _clean_weights  # noqa: E402
from trialshift.revision.compute_ledger import ComputePlan  # noqa: E402
from trialshift.revision.phase3_common import Phase3Run  # noqa: E402
from trialshift.siteselect.labels import NO_PLACE, label_zone  # noqa: E402
from trialshift.siteselect.params import phase5_param  # noqa: E402
from trialshift.siteselect.zones import CRS, ZoneSettings, assert_zone_identity, build_zones  # noqa: E402

OUT = ROOT / "data" / "processed" / "phase5_ny"
RAW = ROOT / "data" / "raw"
PLAN = next(ROOT.glob("outputs/revision/a9c487da-*/analysis_plan.md"))


def soil_for_fields(fields: gpd.GeoDataFrame) -> pd.DataFrame:
    pts = fields[["field_id", "geometry"]].copy()
    pts["geometry"] = pts.geometry.representative_point()
    out = []
    for f in sorted(glob.glob(str(RAW / "ssurgo" / "wss_SSA_*.zip"))):
        area = Path(f).name.split("_")[2]
        z = zipfile.ZipFile(f)
        mu = table(z, area, "mapunit", []); mu.columns = col_order(z, area, "mapunit")
        ag = table(z, area, "muaggatt", []); ag.columns = col_order(z, area, "muaggatt")
        attrs = mu[["mukey", "muname"]].merge(ag[["mukey", "aws0150wta", "drclassdcd"]], on="mukey", how="left")
        shp = "/vsizip/" + os.path.abspath(f).replace("\\", "/") + f"/{area}/spatial/soilmu_a_{area.lower()}.shp"
        poly = pyogrio.read_dataframe(shp, columns=["MUKEY"]).to_crs(CRS).rename(columns={"MUKEY": "mukey"})
        sub = pts[fields["fips"].values == AREA_TO_FIPS[area]]
        j = gpd.sjoin(sub, poly, how="left", predicate="within")
        j = j[~j.index.duplicated()].merge(attrs, on="mukey", how="left")
        out.append(j[["field_id", "mukey", "muname", "aws0150wta", "drclassdcd"]])
    s = pd.concat(out)
    return s.rename(columns={"muname": "soil_name", "aws0150wta": "aws_cm", "drclassdcd": "drainage"})


def county_climate(root: Path):
    gap = yaml.safe_load((root / "configs/climate_gap.yaml").read_text(encoding="utf-8"))
    spec = baseline_spec(gap)
    inp = inputs.load_real(root, (spec.start_year, spec.end_year))
    tables = pipeline.build_tables(inp, gap, with_scenarios=False)
    import json
    covs = json.loads((root / "outputs/climate_gap/summary_metrics.json").read_text(encoding="utf-8-sig"))["covariates"]
    hist = tables.hist.set_index("region_id")[covs]
    return hist, _clean_weights(inp.regions), (spec.start_year, spec.end_year), covs


def places() -> gpd.GeoDataFrame:
    pl = gpd.read_file(f"zip://{RAW / 'census' / 'cb_2021_36_place_500k.zip'}").to_crs(CRS)[["GEOID", "NAME", "geometry"]]
    gz = pd.read_csv(RAW / "census" / "2026_gaz_place_36.txt", sep="|", dtype={"GEOID": str})
    gz.columns = [c.strip() for c in gz.columns]
    gp = gpd.GeoSeries(gpd.points_from_xy(gz["INTPTLONG"], gz["INTPTLAT"]), crs="EPSG:4269").to_crs(CRS)
    ref = pd.Series(gp.values, index=gz["GEOID"])
    pl["ref_point"] = gpd.GeoSeries([ref.get(g, None) for g in pl["GEOID"]], crs=CRS)
    miss = pl["ref_point"].isna()
    pl.loc[miss, "ref_point"] = pl.loc[miss].geometry.representative_point()
    pl["ref_point_source"] = ["Gazetteer INTPT" if not m else "boundary representative point" for m in miss]
    return pl


def main() -> None:
    fips = list(phase5_param("pilot_fips"))
    with Phase3Run.start(ROOT, "phase5-zones", PLAN) as pr:
        pr.run.record.config = {**pr.run.record.config, "phase": 5}
        pr.project(ComputePlan("phase5_zones", fits=0, overhead_seconds=900.0))
        with pr.measure("phase5_zones", 0):
            csb = gpd.read_parquet(OUT / "csb_15counties.parquet").rename(columns={"CSBID": "field_id"})
            s = ZoneSettings.from_config()
            fields = csb[csb["corn_years"] >= s.min_corn_years].copy()
            soil = soil_for_fields(fields)
            fields = fields.merge(soil, on="field_id", how="left")
            hist, weights, window, covs = county_climate(ROOT)
            cw = {c: float(weights[c]) for c in fips}
            res = build_zones(fields, hist.loc[fips], cw, s, climate_reference=hist)
            assert_zone_identity(res, list(hist.index), {c: float(weights[c]) for c in hist.index})
            pl = places()
            labs = [label_zone(g, pl, point_col="ref_point") for g in res.zones.geometry]
            z = res.zones.assign(place=[d["place"] for d in labs], label=[d["label"] for d in labs],
                                 label_distance_km=[d["distance_km"] for d in labs])
            z.to_parquet(OUT / "zones.parquet")
            zc = res.zone_county.merge(z[["zone_id", "climate_class", "soil_class", "place"]], on="zone_id")
            n_fields = fields.groupby("fips").size()
            agg = []
            for c in fips:
                sub = zc[zc.fips == c]
                agg.append({"fips": c, "eligible_fields": int(n_fields.get(c, 0)), "zones": int(sub.zone_id.nunique()),
                            "zones_wholly_in_county": int((z[z.zone_id.isin(sub.zone_id)].fips_list == c).sum()),
                            "zone_area_km2": round(float(sub.area_m2.sum() / 1e6), 2),
                            "climate_classes": int(sub.climate_class.nunique()),
                            "soil_classes": int(sub.soil_class.nunique()),
                            "zones_soil_unknown": int(sub[sub.soil_class == "unknown"].zone_id.nunique()),
                            "zones_with_place_label": int(sub.dropna(subset=["place"]).zone_id.nunique()),
                            "zones_no_useful_place": int(sub[sub.place.isna()].zone_id.nunique()),
                            "county_weight": cw[c], "zone_weight_sum": float(sub.w.sum())})
            agg = pd.DataFrame(agg)
            agg.to_csv(OUT / "zones_by_county.csv", index=False)
        common = dict(
            assumptions=(f"CSB 2016-2023 fields with corn in >= {s.min_corn_years} of 8 years; adjoining within "
                         f"{s.adjacency_gap_m:g} m; minimum zone area {s.min_zone_area_ha:g} ha; county-point climate "
                         f"{window[0]}-{window[1]} ({', '.join(covs)}), classes within {s.climate_tolerance_sd} SD of the "
                         "997-county spread; SSURGO aws0150wta bins and dominant drainage class; EPSG:5070."),
            limitations=("Climate unit is the county point: no Daymet cells were retrieved for fields (approval "
                         "needed), so all zones in a county share one climate and are a climate tie; LOCA2 (about 6 km) "
                         "cannot make projections field-specific. CSB fields are estimated boundaries and establish no "
                         "ownership, permission or availability. Labels are orientation aids; no pin at a town centre."))
        pr.write(agg, "zones_by_county.csv", ["OBSERVED"], units="counts; km2; production-weight share",
                 period="CSB 2016-2023; climate baseline window", **common)
        pr.write({"report": res.report, "label_reference": labs[0]["reference_text"] if labs else None,
                  "no_place_text": NO_PLACE, "pending": ["Daymet cell-level climate for fields (needs approval)"]},
                 "zones_report.json", ["OBSERVED"], sample_size=int(len(res.zones)), **common)
        pr.finish()
        print(pr.run_id)
        print(agg.to_string())
        print(res.report)


if __name__ == "__main__":
    main()
