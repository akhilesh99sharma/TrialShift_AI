"""Record tables for the prediction benchmark: real G2F training data and the DEMO fixture.

Both builders return ``(frame, genotype, env_cols, info)``:

* ``frame``: one row per plot record with a non-missing yield, the column names named in
  ``configs/prediction.yaml`` (``split.columns`` and ``target``), plus environment feature
  columns (float32) joined by location-year;
* ``genotype``: hybrid x marker matrix (float32, index = hybrid id);
* ``env_cols``: the environment feature columns (never site code, latitude or longitude);
* ``info``: counts for the run record.

The 2024 test labels (``Testing_data/7_Testing_Observed_Values.csv``) are never read: only
the training release under ``data/processed/g2f_*_train.parquet`` is opened, and the
environment table is filtered to ``split == "train"``.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

import numpy as np
import pandas as pd

from trialshift.features.covariates import compute, covariate_settings
from trialshift.features.season_window import method_counts, resolve_windows

TRAIN_ONLY_FILES = {
    "trait": "g2f_trait_train.parquet",
    "environments": "g2f_environments.parquet",
    "genotype": "g2f_genotype_train.parquet",
    "soil": "soil.parquet",
    "point_map": "g2f_env_point_map.parquet",
    "weather": "weather_monthly.parquet",
}
LAST_TRAIN_YEAR = 2023


def input_paths(root: Path | str) -> dict[str, Path]:
    proc = Path(root) / "data" / "processed"
    return {k: proc / v for k, v in TRAIN_ONLY_FILES.items()}


def _weather_features(
    env: pd.DataFrame, pmap: pd.DataFrame, weather: pd.DataFrame, clim_cfg: Mapping[str, Any], prefix: str
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Daymet season covariates per Env through ``features.covariates.compute``."""
    trial_w = weather[weather["point_id"].astype(str).str.startswith("T_")]
    monthly = pmap.merge(trial_w, on="point_id", how="inner")
    keep = ["Env", "year", "month", "tmax_mean", "tmin_mean", "precip_total", "n_days"]
    monthly = monthly[keep]
    envs = env[env["Env"].isin(pmap["Env"])][["Env", "Year", "planting_date"]].rename(columns={"Year": "year"})
    windows = resolve_windows(envs, clim_cfg, year_col="year", planting_col="planting_date")
    windows["season_year"] = windows["year"].astype(int)
    st = covariate_settings(clim_cfg)
    res = compute(monthly, windows, keys=["Env"], covariates=st["covariates"],
                  base_temp_c=st["base_temp_c"], cap_temp_c=st["cap_temp_c"])
    feats = res.features.drop(columns=["season_year"])
    feats = feats.rename(columns={c: f"{prefix}{c}" for c in st["covariates"]})
    info = {
        "envs_with_point": int(envs["Env"].nunique()),
        "envs_with_covariates": int(feats["Env"].nunique()),
        "envs_excluded_incomplete_coverage": int(len(res.exclusions)),
        "window_method_counts": method_counts(windows),
        "covariates": st["covariates"],
    }
    return feats, info


def build_real_dataset(root: Path | str, pred_cfg: Mapping[str, Any], clim_cfg: Mapping[str, Any]
                       ) -> tuple[pd.DataFrame, pd.DataFrame, list[str], dict[str, Any]]:
    paths = input_paths(root)
    cols = pred_cfg["split"]["columns"]
    target = pred_cfg["target"]
    fcfg = pred_cfg["features"]
    prefix = fcfg["weather_prefix"]

    env = pd.read_parquet(paths["environments"])
    env = env[env["split"] == "train"].copy()
    trait = pd.read_parquet(paths["trait"], columns=[
        cols["location_year"], cols["year"], cols["location"], cols["plot"], cols["hybrid"], target])
    info: dict[str, Any] = {"trait_rows": int(len(trait))}
    trait = trait[trait[target].notna()].copy()
    info["rows_with_yield"] = int(len(trait))
    if trait[cols["year"]].max() > LAST_TRAIN_YEAR:
        raise RuntimeError("training table contains years after 2023; the 2024 test labels must stay excluded")
    if not trait[cols["location_year"]].isin(env["Env"]).all():
        raise RuntimeError("trait records reference environments outside the training environment table")
    trait["record_id"] = trait.index.astype(str)
    trait[cols["year"]] = trait[cols["year"]].astype(int)

    pmap = pd.read_parquet(paths["point_map"])
    weather = pd.read_parquet(paths["weather"])
    wfeat, winfo = _weather_features(env, pmap, weather, clim_cfg, prefix)
    info["weather"] = winfo
    info["envs_total"] = int(env["Env"].nunique())

    soil = pd.read_parquet(paths["soil"])
    soil_cols = fcfg["soil_columns"]
    soil_env = (soil.assign(**{k: pd.to_numeric(soil[v], errors="coerce") for k, v in soil_cols.items()})
                .groupby("Env", as_index=False)[list(soil_cols)].mean())
    info["envs_with_soil"] = int(soil_env["Env"].isin(env["Env"]).sum())

    env_tab = env[["Env"]].copy()
    if fcfg.get("include_planting_doy", True):
        env_tab["planting_doy"] = env["planting_date"].dt.dayofyear.to_numpy(dtype="float64")
    env_tab = env_tab.merge(wfeat, on="Env", how="left").merge(soil_env, on="Env", how="left")
    env_cols = [c for c in env_tab.columns if c != "Env"]
    env_tab[env_cols] = env_tab[env_cols].astype("float32")

    frame = trait.merge(env_tab, left_on=cols["location_year"], right_on="Env", how="left", suffixes=("", "_e"))
    if "Env_e" in frame.columns:
        frame = frame.drop(columns=["Env_e"])
    frame.index = trait.index  # keep the original row positions
    info["env_feature_missing_rows"] = {c: int(frame[c].isna().sum()) for c in env_cols}
    info["records_per_env_missing_weather"] = int(frame[f"{prefix}tmax_mean"].isna().sum())

    geno = pd.read_parquet(paths["genotype"]).set_index(cols["hybrid"])
    geno = geno.astype("float32")
    info["genotype_hybrids"] = int(geno.shape[0])
    info["genotype_snps"] = int(geno.shape[1])
    hy = frame[cols["hybrid"]]
    info["records_without_genotype"] = int((~hy.isin(geno.index)).sum())
    info["hybrids_without_genotype"] = int(hy[~hy.isin(geno.index)].nunique())
    info["hybrids_in_records"] = int(hy.nunique())
    info["input_files"] = {k: str(v) for k, v in paths.items()}
    return frame, geno, env_cols, info


# ---------------------------------------------------------------------------- DEMO fixture

DEMO_COLUMNS = {
    "hybrid": "hybrid", "location": "location", "year": "year", "plot": "plot",
    "location_year": "location_year", "record_id": "record_id", "aggregate_source": "source_record_id",
}
DEMO_SOIL = {"soil_sand": "sand_pct", "soil_clay": "clay_pct", "soil_om": "om_pct"}


def demo_config(pred_cfg: Mapping[str, Any]) -> dict[str, Any]:
    """Copy of the prediction config with DEMO column names and a DEMO-sized genotype reduction."""
    import copy

    cfg = copy.deepcopy(dict(pred_cfg))
    cfg["split"]["columns"] = dict(DEMO_COLUMNS)
    cfg["target"] = "yield_mg_ha"
    cfg["features"]["soil_columns"] = dict(DEMO_SOIL)
    cfg["models"]["genotype_reduction"]["n_components"] = 4  # noqa: param (smoke-mode override of reduction size)
    return cfg


def build_demo_dataset(pred_cfg: Mapping[str, Any], clim_cfg: Mapping[str, Any], demo_path: Path | str | None = None
                       ) -> tuple[pd.DataFrame, pd.DataFrame, list[str], dict[str, Any]]:
    from trialshift.ingest.demo import load_demo

    demo = load_demo(demo_path)
    prefix = pred_cfg["features"]["weather_prefix"]
    trials, envs = demo["trials"].copy(), demo["environments"].copy()
    envs["planting_date"] = pd.to_datetime(envs["planting_date"])
    windows = resolve_windows(envs, clim_cfg, year_col="year", planting_col="planting_date")
    windows["season_year"] = windows["year"].astype(int)
    st = covariate_settings(clim_cfg)
    res = compute(demo["climate_trials"], windows, keys=["location"], covariates=st["covariates"],
                  base_temp_c=st["base_temp_c"], cap_temp_c=st["cap_temp_c"])
    w = res.features.rename(columns={"season_year": "year", **{c: f"{prefix}{c}" for c in st["covariates"]}})
    tab = envs[["location_year", "location", "year"]].copy()
    tab["planting_doy"] = envs["planting_date"].dt.dayofyear.astype("float64")
    tab = tab.merge(w, on=["location", "year"], how="left")
    soil = demo["soil"].rename(columns={v: k for k, v in DEMO_SOIL.items()})
    tab = tab.merge(soil[["location", *DEMO_SOIL]], on="location", how="left")
    env_cols = [c for c in tab.columns if c not in ("location_year", "location", "year")]
    tab[env_cols] = tab[env_cols].astype("float32")
    frame = trials.merge(tab.drop(columns=["location", "year"]), on="location_year", how="left")
    geno = demo["genotype_pcs"].set_index("hybrid").astype("float32")
    info = {"envs_total": int(envs["location_year"].nunique()), "trait_rows": int(len(trials)), "rows_with_yield": int(frame["yield_mg_ha"].notna().sum()),
            "genotype_hybrids": int(geno.shape[0]), "genotype_snps": int(geno.shape[1]),
            "records_without_genotype": int((~frame["hybrid"].isin(geno.index)).sum()),
            "hybrids_in_records": int(frame["hybrid"].nunique()),
            "weather": {"envs_with_covariates": int(res.features.shape[0]),
                        "envs_excluded_incomplete_coverage": int(len(res.exclusions))}}
    return frame, geno, env_cols, info
