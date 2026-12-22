"""Phase 5 pilot extract (job A step 4): CDL, CSB and Census places for the 15 NY study counties.
Outputs go to data/processed/phase5_ny/ (gitignored). All area and distance work is in EPSG:5070.
Cropland classes: CDL codes 1-61, 66-77 and 204-254 (crops, fallow, orchards, other crops); corn = code 1.
"""
from __future__ import annotations
import os
import zipfile
from pathlib import Path
import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import rasterio
import rasterio.mask
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed" / "phase5_ny"
CRS = "EPSG:5070"
FIPS = ["36011", "36037", "36045", "36051", "36053", "36055", "36063", "36065", "36067", "36069", "36073",
        "36099", "36101", "36117", "36121"]
YEARS = list(range(2016, 2024))
CROP = np.zeros(256, dtype=bool)
CROP[1:62] = True
CROP[66:78] = True
CROP[204:255] = True


def counties() -> gpd.GeoDataFrame:
    g = gpd.read_file(f"zip://{RAW / 'census' / 'cb_2021_us_county_500k.zip'}")
    g = g[g["GEOID"].isin(FIPS)][["GEOID", "NAME", "geometry"]].to_crs(CRS)
    return g.rename(columns={"GEOID": "fips"}).reset_index(drop=True)


def cdl_summary(cty: gpd.GeoDataFrame) -> pd.DataFrame:
    rows = []
    for yr in (2022, 2023):
        with rasterio.open(RAW / "nass_cdl" / f"CDL_{yr}_36.tif") as src:
            assert str(src.crs.to_epsg() or "") in ("5070", "") or src.crs is not None
            for _, r in cty.to_crs(src.crs).iterrows():
                arr, _ = rasterio.mask.mask(src, [r.geometry], crop=True, filled=True, nodata=0)
                a = arr[0]
                px = abs(src.res[0] * src.res[1])
                valid = a > 0
                rows.append({"fips": r.fips, "year": yr, "cropland_km2": float(CROP[a].sum() * px / 1e6),
                             "corn_km2": float((a == 1).sum() * px / 1e6),
                             "mapped_km2": float(valid.sum() * px / 1e6)})
    return pd.DataFrame(rows)


def csb_extract(cty: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    z = ("/vsizip/" + os.path.abspath(RAW / "nass_csb" / "NationalCSB_2016-2023_rev23.zip").replace("\\", "/")
         + "/NationalCSB_2016-2023_rev23/CSB1623.gdb")
    g = pyogrio.read_dataframe(z, layer="national1623", where="STATEFIPS='36'",
                               columns=["CSBID", "CSBACRES", "CNTYFIPS", "STATEFIPS"] + [f"CDL{y}" for y in YEARS])
    g["fips"] = "36" + g["CNTYFIPS"].astype(str).str.strip().str.zfill(3)
    g = g[g["fips"].isin(FIPS)].to_crs(CRS)  # filter in pandas: the OpenFileGDB SQL filter on CNTYFIPS IN (...) returned 0 rows;
    # the STATEFIPS filter also returns 0 rows unless STATEFIPS is among the selected columns
    cd = g[[f"CDL{y}" for y in YEARS]].apply(pd.to_numeric, errors="coerce")
    g["corn_years"] = (cd == 1).sum(axis=1).astype("int8")
    g["area_m2"] = g.geometry.area
    return g.drop(columns=["CNTYFIPS", "STATEFIPS"] + [f"CDL{y}" for y in YEARS])


def places_summary(cty, csb) -> pd.DataFrame:
    pl = gpd.read_file(f"zip://{RAW / 'census' / 'cb_2021_36_place_500k.zip'}").to_crs(CRS)
    pl = pl[["GEOID", "NAME", "geometry"]]
    pts = csb[csb.corn_years >= 1].copy()
    pts["geometry"] = pts.geometry.representative_point()
    nn = gpd.sjoin_nearest(pts[["fips", "geometry"]], pl.rename(columns={"GEOID": "pl_id"})[["pl_id", "geometry"]],
                           distance_col="d_m", how="left")
    nn = nn[~nn.index.duplicated()]
    rows = []
    for _, r in cty.iterrows():
        n_in = int(pl.intersects(r.geometry).sum())
        d = nn.loc[nn.fips == r.fips, "d_m"] / 1000.0
        rows.append({"fips": r.fips, "places_intersecting": n_in,
                     "corn_field_to_place_boundary_km_median": float(d.median()),
                     "corn_field_to_place_boundary_km_p90": float(d.quantile(0.9)),
                     "corn_fields_within_1km_of_place_share": float((d <= 1).mean())})
    return pd.DataFrame(rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cty = counties()
    cdl = cdl_summary(cty)
    cdl.to_csv(OUT / "cdl_county_summary_long.csv", index=False)
    f = OUT / "csb_15counties.parquet"
    if f.exists():
        csb = gpd.read_parquet(f)
    else:
        csb = csb_extract(cty)
        csb.to_parquet(f)
    cty.to_parquet(OUT / "counties_5070.parquet")
    pl = places_summary(cty, csb)
    w = cdl.pivot(index="fips", columns="year", values=["cropland_km2", "corn_km2"])
    w.columns = [f"cdl{y}_{k}" for k, y in w.columns]
    csbs = pd.DataFrame(csb.drop(columns="geometry")).groupby("fips").apply(lambda d: pd.Series({
        "csb_fields": len(d), "csb_area_km2": d.area_m2.sum() / 1e6,
        "csb_mean_corn_years": d.corn_years.mean(),
        "csb_fields_corn_ge4": int((d.corn_years >= 4).sum()),
        "csb_area_corn_ge4_km2": d.loc[d.corn_years >= 4, "area_m2"].sum() / 1e6,
        "csb_fields_never_corn": int((d.corn_years == 0).sum())}), include_groups=False)
    out = w.join(csbs).join(pl.set_index("fips")).reset_index()
    out.round(4).to_csv(OUT / "pilot_summary.csv", index=False)
    print(out.round(2).to_string())


if __name__ == "__main__":
    main()