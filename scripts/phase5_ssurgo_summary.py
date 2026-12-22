"""Phase 5 pilot: SSURGO tabular summary for the 15 NY study counties (no geospatial library needed).

Reads the Web Soil Survey survey-area zips under data/raw/ssurgo/ (one survey area per county; Niagara 36063 is
survey area NY664). Map-unit acreage comes from `mapunit.muacres`; the soil properties come from `muaggatt`
(map-unit aggregated attributes: available water storage 0-150 cm weighted average, dominant drainage class,
dominant flooding frequency). Shares are acre-weighted. "Missing" means map units whose attribute is null
(water, urban land and other non-soil map units, or components without a rating).
Writes data/processed/phase5_ny/ssurgo_county_summary.csv (data/ is gitignored).
"""
from __future__ import annotations

import csv
import glob
import io
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed" / "phase5_ny"
AREA_TO_FIPS = {"NY011": "36011", "NY051": "36051", "NY069": "36069", "NY073": "36073", "NY117": "36117",
                "NY037": "36037", "NY664": "36063", "NY067": "36067", "NY099": "36099", "NY055": "36055",
                "NY065": "36065", "NY101": "36101", "NY121": "36121", "NY045": "36045", "NY053": "36053"}


def table(z: zipfile.ZipFile, area: str, name: str, cols: list[str]) -> pd.DataFrame:
    raw = z.read(f"{area}/tabular/{name}.txt").decode("latin1")
    df = pd.read_csv(io.StringIO(raw), sep="|", header=None, quotechar='"', dtype=str, keep_default_na=False)
    return df


def col_order(z: zipfile.ZipFile, area: str, tab: str) -> list[str]:
    rows = []
    text = z.read(f"{area}/tabular/mstabcol.txt").decode("latin1")
    for p in csv.reader(io.StringIO(text, newline=""), delimiter="|", quotechar='"'):
        if len(p) > 2 and p[0] == tab:
            rows.append((int(p[1]), p[2]))
    return [c for _, c in sorted(rows)]


def share(series: pd.Series, weight: pd.Series, missing_mask: pd.Series) -> float:
    return float(weight[missing_mask].sum() / weight.sum()) if weight.sum() else float("nan")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    out = []
    for f in sorted(glob.glob(str(ROOT / "data/raw/ssurgo/wss_SSA_*.zip"))):
        z = zipfile.ZipFile(f)
        area = Path(f).name.split("_")[2]
        mu = table(z, area, "mapunit", []);  mu.columns = col_order(z, area, "mapunit")
        ag = table(z, area, "muaggatt", []); ag.columns = col_order(z, area, "muaggatt")
        d = mu[["mukey", "muname", "muacres"]].merge(
            ag[["mukey", "aws0150wta", "drclassdcd", "flodfreqdcd"]], on="mukey", how="left")
        d["acres"] = pd.to_numeric(d["muacres"], errors="coerce").fillna(0.0)
        d["aws"] = pd.to_numeric(d["aws0150wta"], errors="coerce")
        for c in ("drclassdcd", "flodfreqdcd"):
            d[c] = d[c].fillna("").str.strip()
        tot = d["acres"].sum()
        have = d["aws"].notna()
        rec = {"fips": AREA_TO_FIPS[area], "ssurgo_area": area, "n_mapunits": len(d),
               "mapunit_acres": round(tot, 1),
               "aws0150_cm_acre_weighted_mean": float((d.loc[have, "aws"] * d.loc[have, "acres"]).sum()
                                                        / d.loc[have, "acres"].sum()),
               "aws0150_missing_share": share(d["aws"], d["acres"], ~have),
               "drainage_missing_share": share(d, d["acres"], d["drclassdcd"] == ""),
               "flooding_missing_share": share(d, d["acres"], d["flodfreqdcd"] == "")}
        for label, c in (("drain", "drclassdcd"), ("flood", "flodfreqdcd")):
            g = d[d[c] != ""].groupby(c)["acres"].sum().sort_values(ascending=False)
            rec[f"{label}_top_class"] = g.index[0] if len(g) else ""
            rec[f"{label}_top_class_share_of_rated"] = float(g.iloc[0] / g.sum()) if len(g) else float("nan")
        fl = d[d["flodfreqdcd"] != ""].groupby("flodfreqdcd")["acres"].sum()
        rated = fl.sum()
        rec["flooding_not_none_share_of_rated"] = float(fl[~fl.index.isin(["None"])].sum() / rated) if rated else float("nan")
        out.append(rec)
    df = pd.DataFrame(out).sort_values("fips")
    df.to_csv(OUT / "ssurgo_county_summary.csv", index=False, float_format="%.4f")
    print(df.to_string())


if __name__ == "__main__":
    main()
