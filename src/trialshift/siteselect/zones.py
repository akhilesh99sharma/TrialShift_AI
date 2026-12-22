"""Task 21.2: agricultural zones (Requirements 43.1 to 43.3, 43.7, 44.4, 46.4).

``build_zones`` groups adjoining cropland with similar historical climate and soil:

1. Eligible fields are CSB fields with corn as the majority crop in at least ``min_corn_years`` of the
   eight CSB years (2016 to 2023). CSB fields are estimated boundaries, not ownership or permission.
2. Fields whose soil map unit is water, urban land or another non-soil unit are screened out and counted.
   Fields with no soil rating stay in the pool with soil class ``unknown`` (needs review), never imputed.
3. Each field takes a climate class from its climate unit. When no cell-level climate is supplied, the
   climate unit is the county point (one Daymet point per county). Every field in a county then shares
   that county's climate, so zones inside one county differ only by soil and contiguity, and two zones
   with the same climate class are a climate tie (Requirement 46.4). Counties whose climates lie within
   ``climate_tolerance_sd`` share a class, so a zone may cross a county line.
4. Fields with the same (climate class, soil class) that lie within ``adjacency_gap_m`` of each other are
   joined into connected components. A component below ``min_zone_area_ha`` of field area is screened out.
5. Zone IDs are ``Z-<climate>-<soil>-<n>`` strings and never equal a county FIPS. A zone's production
   weight is the county weight times the zone's share of that county's eligible field area, summed over
   the counties the zone touches, so the zone weights of a county sum to at most the county weight.

All areas and distances are computed in EPSG:5070 (area-preserving CONUS Albers).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence

import numpy as np
import pandas as pd

CRS = "EPSG:5070"
M2_PER_HA = 1e4
CLIMATE_UNIT_COUNTY = "county point (one Daymet point per county; Daymet grid about 1 km, not sampled per field)"


@dataclass
class ZoneSettings:
    min_corn_years: int
    adjacency_gap_m: float
    min_zone_area_ha: float
    climate_tolerance_sd: float
    aws_bins_cm: Sequence[float]
    drainage_groups: Mapping[str, Sequence[str]]
    excluded_soil_names: Sequence[str]

    @classmethod
    def from_config(cls) -> "ZoneSettings":
        from trialshift.siteselect.params import phase5_param
        z = phase5_param("zones")
        return cls(int(z["min_corn_years"]), float(z["adjacency_gap_m"]), float(z["min_zone_area_ha"]),
                   float(z["climate_tolerance_sd"]), list(z["aws_bins_cm"]), dict(z["drainage_groups"]),
                   list(z["excluded_soil_names"]))


@dataclass
class ZoneResult:
    zones: Any                       # GeoDataFrame, one row per zone (EPSG:5070)
    field_zone: pd.Series            # field_id -> zone_id for fields kept in a zone
    zone_county: pd.DataFrame        # zone_id, fips, area_m2, w (the county-weight share of each zone part)
    report: Dict[str, Any] = field(default_factory=dict)


def climate_classes(county_climate: pd.DataFrame, tolerance_sd: float,
                    reference: Optional[pd.DataFrame] = None) -> pd.Series:
    """Group climate units whose standardized climate distance is within ``tolerance_sd``.

    ``county_climate`` is indexed by climate-unit ID with one column per covariate. Standardization uses
    ``reference`` (for example the 997 study counties) when given, else the units themselves. Single-linkage
    grouping: units chained by distances within the tolerance share a class.
    """
    from scipy.cluster.hierarchy import fcluster, linkage
    ref = county_climate if reference is None else reference
    mu, sd = ref.mean(), ref.std(ddof=0).replace(0, 1.0)
    z = ((county_climate - mu) / sd).to_numpy(float)
    if len(z) == 1:
        return pd.Series(["C1"], index=county_climate.index)
    lab = fcluster(linkage(z, method="single"), t=tolerance_sd, criterion="distance")
    order = {v: i + 1 for i, v in enumerate(pd.unique(lab))}
    return pd.Series([f"C{order[v]}" for v in lab], index=county_climate.index)


def soil_class(aws_cm: pd.Series, drainage: pd.Series, s: ZoneSettings) -> pd.Series:
    """AWS bin (low, mid, high) x drainage group (well, poor); missing values give ``unknown``."""
    names = ["awsL", "awsM", "awsH"][: len(s.aws_bins_cm) - 1]
    b = pd.cut(pd.to_numeric(aws_cm, errors="coerce"), bins=list(s.aws_bins_cm), labels=names, right=False)
    grp = pd.Series(pd.NA, index=drainage.index, dtype="object")
    for g, vals in s.drainage_groups.items():
        grp[drainage.isin(list(vals))] = g
    out = b.astype("object").str.cat(grp.astype("object"), sep="-")
    return out.where(b.notna() & grp.notna(), "unknown")


def _components(geoms, gap: float) -> np.ndarray:
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    import shapely
    tree = shapely.STRtree(geoms)
    left, right = tree.query(geoms, predicate="dwithin", distance=gap)
    n = len(geoms)
    g = coo_matrix((np.ones(len(left)), (left, right)), shape=(n, n))
    return connected_components(g, directed=False)[1]


def build_zones(fields, county_climate: pd.DataFrame, county_weight: Mapping[str, float],
                settings: Optional[ZoneSettings] = None, *, cell_climate: Optional[pd.DataFrame] = None,
                climate_reference: Optional[pd.DataFrame] = None) -> ZoneResult:
    """Build zones from CSB fields.

    ``fields``: GeoDataFrame with ``field_id``, ``fips``, ``corn_years``, ``aws_cm``, ``drainage``,
    ``soil_name`` and polygon geometry. ``county_climate``: covariates indexed by FIPS.
    ``county_weight``: production weight per FIPS. ``cell_climate`` (optional): covariates indexed by a
    ``climate_cell`` column on ``fields``; when absent the county point is the climate unit.
    """
    import geopandas as gpd
    s = settings or ZoneSettings.from_config()
    f = fields.to_crs(CRS).copy()
    f["fips"] = f["fips"].astype(str)
    n_all = len(f)
    elig = f[f["corn_years"] >= s.min_corn_years].copy()
    name = elig["soil_name"].fillna("").str.lower()
    excl_mask = pd.Series(False, index=elig.index)
    for token in s.excluded_soil_names:
        excl_mask |= name.str.contains(token, regex=False)
    excluded_soil = elig[excl_mask]
    elig = elig[~excl_mask].copy()
    elig["area_m2"] = elig.geometry.area
    if cell_climate is not None:
        unit_col, unit_desc = "climate_cell", "climate cell supplied by caller"
        classes = climate_classes(cell_climate, s.climate_tolerance_sd, climate_reference)
    else:
        unit_col, unit_desc = "fips", CLIMATE_UNIT_COUNTY
        classes = climate_classes(county_climate, s.climate_tolerance_sd, climate_reference)
    elig["climate_class"] = elig[unit_col].map(classes)
    no_clim = elig["climate_class"].isna()
    elig = elig[~no_clim].copy()
    elig["soil_class"] = soil_class(elig["aws_cm"], elig["drainage"], s)

    parts: List[pd.DataFrame] = []
    for (cc, sc), grp in elig.groupby(["climate_class", "soil_class"], sort=True):
        comp = _components(grp.geometry.values, s.adjacency_gap_m)
        parts.append(pd.DataFrame({"field_id": grp["field_id"].values, "fips": grp["fips"].values,
                                   "area_m2": grp["area_m2"].values, "climate_class": cc, "soil_class": sc,
                                   "comp": comp}, index=grp.index))
    cols = ["field_id", "fips", "area_m2", "climate_class", "soil_class", "comp"]
    tab = pd.concat(parts) if parts else pd.DataFrame(columns=cols)
    key = tab[["climate_class", "soil_class", "comp"]].astype(str).agg("|".join, axis=1) if len(tab) else pd.Series(dtype=str)
    tab["key"] = key
    area = tab.groupby("key")["area_m2"].sum()
    keep = area[area >= s.min_zone_area_ha * M2_PER_HA].index
    small = tab[~tab["key"].isin(keep)]
    tab = tab[tab["key"].isin(keep)].copy()

    # stable, county-independent zone IDs
    first = tab.groupby("key")["field_id"].min().sort_values()
    seq: Dict[str, str] = {}
    counter: Dict[tuple, int] = {}
    for k in first.index:
        cc, sc, _ = k.split("|")
        counter[(cc, sc)] = counter.get((cc, sc), 0) + 1
        seq[k] = f"Z-{cc}-{sc}-{counter[(cc, sc)]:04d}"
    tab["zone_id"] = tab["key"].map(seq)

    # weights: county weight x zone share of the county's eligible (kept-in-pool) field area
    county_pool = elig.groupby("fips")["area_m2"].sum()
    by = tab.groupby(["zone_id", "fips"])["area_m2"].sum().reset_index()
    by["w"] = [float(county_weight.get(c, 0.0)) * a / county_pool[c] for c, a in zip(by.fips, by.area_m2)]
    zw = by.groupby("zone_id")["w"].sum()
    zf = by.groupby("zone_id")["fips"].agg(lambda x: ";".join(sorted(set(x))))

    if len(tab):
        geo = elig.loc[tab.index, ["geometry"]].assign(zone_id=tab["zone_id"].values)
        zg = geo.dissolve(by="zone_id")
    else:
        zg = gpd.GeoDataFrame({"zone_id": []}, geometry=[], crs=CRS).set_index("zone_id")
    agg = tab.groupby("zone_id").agg(n_fields=("field_id", "size"), area_ha=("area_m2", lambda a: a.sum() / M2_PER_HA),
                                     climate_class=("climate_class", "first"), soil_class=("soil_class", "first"))
    zones = zg.join(agg).join(zw.rename("production_weight")).join(zf.rename("fips_list")).reset_index()
    zones["evidence_level"] = "agricultural zone"
    zones["climate_unit"] = unit_desc
    n_classes = zones.groupby("climate_class")["zone_id"].nunique() if len(zones) else pd.Series(dtype=int)
    zones["climate_tie_group"] = zones["climate_class"]
    zones["climate_tie_size"] = zones["climate_class"].map(n_classes)
    report = {
        "fields_in": int(n_all), "fields_eligible_corn": int((f["corn_years"] >= s.min_corn_years).sum()),
        "fields_excluded_water_urban_nonsoil": int(len(excluded_soil)),
        "fields_no_climate": int(no_clim.sum()),
        "fields_soil_unknown_needs_review": int((elig["soil_class"] == "unknown").sum()),
        "fields_in_small_components": int(len(small)),
        "area_ha_small_components": float(small["area_m2"].sum() / M2_PER_HA) if len(small) else 0.0,
        "zones": int(len(zones)), "climate_unit": unit_desc,
        "settings": {k: (list(v) if isinstance(v, (list, tuple)) else v) for k, v in vars(s).items()
                     if k != "drainage_groups"},
        "crs": CRS,
    }
    return ZoneResult(zones, tab.set_index("field_id")["zone_id"], by, report)


def assert_zone_identity(result: ZoneResult, county_ids: Sequence[str], county_weight: Mapping[str, float],
                         tol: float = 1e-9) -> None:
    """Property 31: no zone ID equals a county ID, and a county's zone weights sum to at most its weight."""
    ids = set(map(str, county_ids))
    clash = sorted(set(result.zones["zone_id"].astype(str)) & ids)
    if clash:
        raise AssertionError(f"zone IDs equal county IDs: {clash}")
    per = result.zone_county.groupby("fips")["w"].sum()
    over = [c for c, w in per.items() if w > float(county_weight.get(c, 0.0)) + tol]
    if over:
        raise AssertionError(f"county weight copied to zones: {over}")
    if abs(result.zone_county.groupby("zone_id")["w"].sum().sum() - result.zones["production_weight"].sum()) > tol:
        raise AssertionError("zone weights do not equal the sum of their county parts")
