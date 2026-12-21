"""Climate distance against prediction error (tasks 19.18 and 19.19; Requirement 31; plan A5 and A8).

For each held-out location-year of a stored split:

* the climate covariates are standardized with the mean and standard deviation of the TRAINING
  environments only (training partition of that split; tune and test environments never enter),
* the climate distance is the Euclidean distance in standardized space to the nearest training
  environment, and the geographic distance is the great-circle distance in km to the nearest training
  location (comparator),
* both are related to the environment MAE and to the hybrid-level Spearman rho.

Associations carry a site-clustered bootstrap interval (resample sites, ``N_BOOT`` draws, fixed seed).
The paired difference of two models on environment MAE is clustered by site as well. The decision rules
are the pre-registered ones from ``analysis_plan.md`` A5. Nothing is fitted here: errors come from the
stored predictions of the original run. Evidence label: PREDICTED (retrospective).
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from trialshift.prediction import metrics as M
from trialshift.prediction.splits import SplitDefinition, load_split_definition

ROOT = Path(__file__).resolve().parents[3]

N_BOOT = 2000
BOOTSTRAP_SEED = 20261221
CI_LEVEL = 0.95
OVERHEAD_SECONDS = 300.0
TARGET_DECIMALS = 6
RHO_THRESHOLD = 0.3              # |rho| at least this, with an interval excluding 0 (plan A5)
EARTH_RADIUS_KM = 6371.0088
REPRODUCTION_TOL = 1e-6
MIN_HYBRIDS = M.MIN_GROUP_RECORDS  # hybrid-level rho needs at least this many unique hybrids
TASK = "observed_hybrid"

MODELS = ("ridge", "genomic_ridge", "genomic_ridge_env_only", "genomic_ridge_genotype_only",
          "hgb", "hgb_env_only", "hgb_genotype_only")
HEADLINE_MODEL = "genomic_ridge"
#: (model, reference) pairs; the first two are the pre-registered env-only comparisons (plan A5/A8),
#: the other two keep the 2023 "both full models beat ridge" result visible beside them.
PAIRS = (("genomic_ridge_env_only", "genomic_ridge"), ("genomic_ridge_env_only", "ridge"),
         ("genomic_ridge", "ridge"), ("hgb", "ridge"))
TARGET_ENV_ONLY_MAE = 2.386193
TARGET_RIDGE_MAE = 2.391982
PRED_DIR = Path("outputs") / "prediction"
RECORD_FILES = {"primary": "held_out_predictions_primary_record_level.csv",
                "future_like": "held_out_predictions_future_like_record_level.csv"}


# ----------------------------------------------------------------------------- distances
def standardize_train_only(train: np.ndarray, other: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Scale both arrays with the mean and std (ddof=0) of ``train``. A zero std becomes 1."""
    mu = train.mean(axis=0)
    sd = train.std(axis=0)
    sd = np.where(sd > 0, sd, 1.0)
    return (train - mu) / sd, (other - mu) / sd


def haversine_km(lat1: np.ndarray, lon1: np.ndarray, lat2: float, lon2: float) -> np.ndarray:
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dlat, dlon = p2 - p1, np.radians(lon2) - np.radians(lon1)
    a = np.sin(dlat / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(a))


def environment_table(frame: pd.DataFrame, env_cols: Sequence[str], coords: pd.DataFrame,
                      cols: Mapping[str, str]) -> pd.DataFrame:
    """One row per location-year: site, year, record count, covariates, coordinates."""
    ly, loc, yr = cols["location_year"], cols["location"], cols["year"]
    g = frame.groupby(ly)
    tab = g[list(env_cols)].first()
    tab.insert(0, "n_records", g.size())
    tab.insert(0, "year", g[yr].first())
    tab.insert(0, "site", g[loc].first())
    tab.index.name = "environment"
    c = coords.rename(columns={"Env": "environment"}).set_index("environment")[["lat", "lon"]]
    return tab.join(c, how="left")


def distance_table(env_tab: pd.DataFrame, train_envs: Iterable[str], test_envs: Iterable[str],
                   climate_cols: Sequence[str]) -> pd.DataFrame:
    """Climate and geographic distance of each test environment to the TRAINING environments only.

    Training environments with missing weather are left out of the climate reference; test
    environments with missing weather get no climate distance and an explicit exclusion reason.
    """
    train = env_tab.loc[[e for e in train_envs if e in env_tab.index]]
    test = env_tab.loc[[e for e in test_envs if e in env_tab.index]]
    ok = train[list(climate_cols)].notna().all(axis=1)
    ref = train.loc[ok]
    ref_z, _ = standardize_train_only(ref[list(climate_cols)].to_numpy(float),
                                      ref[list(climate_cols)].to_numpy(float))
    mu = ref[list(climate_cols)].to_numpy(float).mean(axis=0)
    sd = ref[list(climate_cols)].to_numpy(float).std(axis=0)
    sd = np.where(sd > 0, sd, 1.0)
    train_sites = train.groupby("site")[["lat", "lon"]].mean().dropna()  # sites without coordinates cannot be nearest
    rows: List[Dict[str, Any]] = []
    for env, r in test.iterrows():
        x = r[list(climate_cols)].to_numpy(float)
        missing = bool(np.isnan(x).any())
        cd, nearest_env = float("nan"), ""
        if not missing and len(ref_z):
            d = np.sqrt((((x - mu) / sd - ref_z) ** 2).sum(axis=1))
            i = int(np.argmin(d))
            cd, nearest_env = float(d[i]), str(ref.index[i])
        gd, nearest_site = float("nan"), ""
        if len(train_sites) and not (pd.isna(r["lat"]) or pd.isna(r["lon"])):
            dist = haversine_km(train_sites["lat"].to_numpy(float), train_sites["lon"].to_numpy(float),
                                float(r["lat"]), float(r["lon"]))
            j = int(np.argmin(dist))
            gd, nearest_site = float(dist[j]), str(train_sites.index[j])
        rows.append({"environment": env, "site": r["site"], "year": int(r["year"]),
                     "n_records": int(r["n_records"]),
                     "repeated_site": bool(r["site"] in train_sites.index),
                     "weather_missing": missing,
                     "exclusion_reason": "; ".join(
                         ([] if not missing else ["no weather covariates"])
                         + ([] if not (pd.isna(r["lat"]) or pd.isna(r["lon"])) else ["no coordinates"])),
                     "climate_distance": cd, "nearest_train_environment": nearest_env,
                     "geo_distance_km": gd, "nearest_train_site": nearest_site,
                     "n_train_environments": int(len(train)), "n_train_with_weather": int(ok.sum())})
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- errors
def hybrid_rho(records: pd.DataFrame, models: Sequence[str] = MODELS) -> pd.DataFrame:
    """Hybrid-level Spearman per environment and model, from stored held-out predictions.

    One row per (environment, hybrid): the unadjusted mean of plot yields and of plot predictions.
    Needs at least ``MIN_HYBRIDS`` unique hybrids; a constant prediction gives NaN.
    """
    pcols = [f"pred_{m}" for m in models if f"pred_{m}" in records.columns]
    hm = records.groupby(["Env", "Hybrid"], as_index=False)[["y_true"] + pcols].mean()
    out: List[Dict[str, Any]] = []
    for env, g in hm.groupby("Env"):
        row: Dict[str, Any] = {"environment": env, "n_hybrids": int(len(g))}
        for m in models:
            col = f"pred_{m}"
            val = float("nan")
            if col in g.columns:
                res = M.rank_and_topk(g.rename(columns={col: "y_pred"}), "y_true", "y_pred")
                val = float("nan") if res is None else res["spearman"]
            row[f"rho_{m}"] = val
        out.append(row)
    return pd.DataFrame(out)


def env_mae_wide(env_preds: pd.DataFrame, partition: str) -> pd.DataFrame:
    d = env_preds[(env_preds["partition"] == partition) & (env_preds["task"] == TASK)]
    wide = d.pivot(index="environment", columns="model", values="mae")
    wide.columns = [f"mae_{c}" for c in wide.columns]
    return wide.reset_index()


def check_reproduction(env_preds: pd.DataFrame, partition: str = "primary") -> Dict[str, Any]:
    """Plot-weighted pooled MAE of the stored environment table against the published figures."""
    d = env_preds[(env_preds["partition"] == partition) & (env_preds["task"] == TASK)].copy()
    d["t"] = d["mae"] * d["n_records"]
    pooled = d.groupby("model")["t"].sum() / d.groupby("model")["n_records"].sum()
    got = {"genomic_ridge_env_only": float(pooled["genomic_ridge_env_only"]), "ridge": float(pooled["ridge"])}
    want = {"genomic_ridge_env_only": TARGET_ENV_ONLY_MAE, "ridge": TARGET_RIDGE_MAE}
    ok = all(abs(round(got[k], TARGET_DECIMALS) - want[k]) <= REPRODUCTION_TOL for k in got)
    return {"partition": partition, "pooled_mae": got, "target": want, "reproduced": bool(ok),
            "pooled_mae_all_models": {k: float(v) for k, v in pooled.items()}}


# ----------------------------------------------------------------------------- bootstrap
def site_draws(sites: Sequence[Any], n_boot: int = N_BOOT, seed: int = BOOTSTRAP_SEED) -> List[np.ndarray]:
    """Row-index arrays for ``n_boot`` draws that resample whole sites with replacement."""
    s = np.asarray(sites)
    uniq = pd.unique(s)
    members = {u: np.flatnonzero(s == u) for u in uniq}
    rng = np.random.RandomState(seed)
    return [np.concatenate([members[uniq[k]] for k in rng.randint(0, len(uniq), size=len(uniq))])
            for _ in range(n_boot)]


def spearman(x: np.ndarray, y: np.ndarray) -> float:
    if len(x) < MIN_HYBRIDS or np.ptp(x) == 0 or np.ptp(y) == 0:
        return float("nan")
    return float(spearmanr(x, y)[0])


def percentile_ci(vals: Iterable[float], level: float = CI_LEVEL) -> Tuple[float, float, int]:
    a = np.asarray([v for v in vals if np.isfinite(v)], float)
    if len(a) == 0:
        return float("nan"), float("nan"), 0
    lo, hi = np.percentile(a, [100 * (1 - level) / 2, 100 * (1 + level) / 2])
    return float(lo), float(hi), int(len(a))


def association(x: np.ndarray, y: np.ndarray, draws: List[np.ndarray]) -> Dict[str, Any]:
    est = spearman(x, y)
    lo, hi, n_ok = percentile_ci(spearman(x[i], y[i]) for i in draws)
    return {"spearman": est, "ci_low": lo, "ci_high": hi, "n_envs": int(len(x)), "n_valid_draws": n_ok}


def association_verdict(a: Mapping[str, Any]) -> str:
    """Plan A5: supported only if the 95% interval excludes 0 and |rho| >= 0.3."""
    r, lo, hi = a["spearman"], a["ci_low"], a["ci_high"]
    if not all(np.isfinite([r, lo, hi])):
        return "not estimable"
    excludes = lo > 0 or hi < 0
    return "supported" if (excludes and abs(r) >= RHO_THRESHOLD) else "weak or not supported"


def associations(dist: pd.DataFrame, metrics: pd.DataFrame,
                 headline: str = HEADLINE_MODEL, seed: int = BOOTSTRAP_SEED, n_boot: int = N_BOOT
                 ) -> Dict[str, Any]:
    """Spearman of climate and geographic distance against MAE and rho, with verdicts.

    ``dist`` has one row per held-out environment; ``metrics`` has ``mae_<model>`` and ``rho_<model>``.
    """
    df = dist.merge(metrics, on="environment", how="left")
    # one common set of environments for both distances, so the comparison is like for like
    use = df[df["climate_distance"].notna() & df["geo_distance_km"].notna()].reset_index(drop=True)
    draws = site_draws(use["site"].to_numpy(), n_boot, seed)
    out: Dict[str, Any] = {"n_envs_total": int(len(df)), "n_envs_used": int(len(use)),
                           "n_sites_used": int(use["site"].nunique()), "rows": []}
    for kind in ("mae", "rho"):
        for m in MODELS:
            col = f"{kind}_{m}"
            if col not in use.columns:
                continue
            y = use[col].to_numpy(float)
            ok = np.isfinite(y)
            if ok.sum() < MIN_HYBRIDS:
                continue
            for dname, dcol in (("climate_distance", "climate_distance"), ("geo_distance_km", "geo_distance_km")):
                x = use[dcol].to_numpy(float)
                # NaN rho rows are dropped by bootstrapping on the subset with its own site draws
                sub = use.loc[ok].reset_index(drop=True)
                sub_draws = draws if ok.all() else site_draws(sub["site"].to_numpy(), n_boot, seed)
                a = association(sub[dcol].to_numpy(float), sub[col].to_numpy(float), sub_draws)
                a.update({"metric": kind, "model": m, "distance": dname, "verdict": association_verdict(a),
                          "headline": bool(m == headline)})
                out["rows"].append(a)
    # climate vs geographic on MAE (headline model): |rho| larger and paired clustered difference excludes 0
    col = f"mae_{headline}"
    if col in use.columns and use[col].notna().all():
        xc, xg, y = use["climate_distance"].to_numpy(float), use["geo_distance_km"].to_numpy(float), use[col].to_numpy(float)
        rc, rg = spearman(xc, y), spearman(xg, y)
        diffs = [abs(spearman(xc[i], y[i])) - abs(spearman(xg[i], y[i])) for i in draws]
        lo, hi, n_ok = percentile_ci(diffs)
        better = bool(abs(rc) > abs(rg) and (lo > 0 or hi < 0))
        out["climate_vs_geographic_mae"] = {
            "model": headline, "abs_rho_climate": abs(rc), "abs_rho_geographic": abs(rg),
            "abs_rho_difference": abs(rc) - abs(rg), "ci_low": lo, "ci_high": hi, "n_valid_draws": n_ok,
            "verdict": ("climate distance better than geographic distance" if better
                        else "climate distance not shown better than geographic distance")}
    return out


def paired_differences(df: pd.DataFrame, pairs: Sequence[Tuple[str, str]] = PAIRS, n_boot: int = N_BOOT,
                       seed: int = BOOTSTRAP_SEED) -> pd.DataFrame:
    """Paired difference (model minus reference) of environment MAE, bootstrapped over sites.

    ``df`` has ``site``, ``n_records`` and ``mae_<model>`` per environment. Two weightings are reported:
    plot-weighted pooled (reproduces the published MAE figures) and equal weight per environment.
    The verdict rule: the difference is "within noise" when its clustered 95% interval includes 0.
    """
    df = df.reset_index(drop=True)
    draws = site_draws(df["site"].to_numpy(), n_boot, seed)
    n = df["n_records"].to_numpy(float)
    rows: List[Dict[str, Any]] = []
    for model, ref in pairs:
        if f"mae_{model}" not in df.columns or f"mae_{ref}" not in df.columns:
            continue
        diff = df[f"mae_{model}"].to_numpy(float) - df[f"mae_{ref}"].to_numpy(float)
        for weighting in ("plot_weighted", "equal_environment"):
            w = n if weighting == "plot_weighted" else np.ones_like(n)
            est = float((w * diff).sum() / w.sum())
            lo, hi, n_ok = percentile_ci(float((w[i] * diff[i]).sum() / w[i].sum()) for i in draws)
            rows.append({
                "model": model, "reference": ref, "weighting": weighting,
                "mae_model": float((w * df[f"mae_{model}"].to_numpy(float)).sum() / w.sum()),
                "mae_reference": float((w * df[f"mae_{ref}"].to_numpy(float)).sum() / w.sum()),
                "mean_difference": est, "ci_low": lo, "ci_high": hi, "n_envs": int(len(df)),
                "n_sites": int(df["site"].nunique()), "n_envs_model_better": int((diff < 0).sum()),
                "n_valid_draws": n_ok,
                "verdict": ("within noise (interval includes 0)" if lo <= 0 <= hi
                            else ("model lower MAE (interval excludes 0)" if est < 0
                                  else "model higher MAE (interval excludes 0)"))})
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- one split
def analyse_partition(env_tab: pd.DataFrame, sd: SplitDefinition, partition: str, climate_cols: Sequence[str],
                      env_preds: pd.DataFrame, records: pd.DataFrame, n_boot: int = N_BOOT,
                      seed: int = BOOTSTRAP_SEED) -> Dict[str, Any]:
    """Distances, errors, associations and paired differences for one partition of a split."""
    spec = sd.spec(partition)
    dist = distance_table(env_tab, spec.train_groups, spec.test_groups, climate_cols)
    mae = env_mae_wide(env_preds, partition)
    rho = hybrid_rho(records)
    # Stored env-level MAE must agree with MAE recomputed from the stored record-level predictions.
    if "y_true" in records.columns:
        for m in MODELS:
            col = f"pred_{m}"
            if col in records.columns:
                re = (records[col] - records["y_true"]).abs().groupby(records["Env"]).mean()
                st = mae.set_index("environment")[f"mae_{m}"]
                if (re.reindex(st.index) - st).abs().max() > REPRODUCTION_TOL:
                    raise ValueError(f"{partition}/{m}: stored environment MAE disagrees with record-level predictions")
    # n_records of the stored environment table (observed-hybrid task) is the MAE weight;
    # the count of all held-out plots in the environment is kept as n_records_all_test.
    n_task = (env_preds[(env_preds["partition"] == partition) & (env_preds["task"] == TASK)
                        & (env_preds["model"] == "ridge")].set_index("environment")["n_records"])
    dist = dist.rename(columns={"n_records": "n_records_all_test"})
    dist.insert(dist.columns.get_loc("n_records_all_test"), "n_records", dist["environment"].map(n_task))
    table = dist.merge(mae, on="environment", how="left").merge(rho, on="environment", how="left")
    table.insert(0, "partition", partition)
    assoc = associations(dist, table[["environment"] + [c for c in table.columns if c.startswith(("mae_", "rho_"))]],
                         n_boot=n_boot, seed=seed)
    paired = paired_differences(table, n_boot=n_boot, seed=seed)
    if partition == "primary":
        w = paired[(paired["weighting"] == "plot_weighted") & (paired["model"] == "genomic_ridge_env_only")
                   & (paired["reference"] == "ridge")].iloc[0]
        if (abs(round(w["mae_model"], TARGET_DECIMALS) - TARGET_ENV_ONLY_MAE) > REPRODUCTION_TOL
                or abs(round(w["mae_reference"], TARGET_DECIMALS) - TARGET_RIDGE_MAE) > REPRODUCTION_TOL):
            raise ValueError(f"paired table does not reproduce 2.386193 vs 2.391982: {dict(w)}")
    paired.insert(0, "partition", partition)
    return {"table": table, "associations": assoc, "paired": paired}


def decision_summary(results: Mapping[str, Dict[str, Any]]) -> Dict[str, Any]:
    """The recorded verdicts for the headline model, per partition."""
    out: Dict[str, Any] = {}
    for part, res in results.items():
        rows = {(r["metric"], r["model"], r["distance"]): r for r in res["associations"]["rows"]}
        v: Dict[str, Any] = {}
        for kind in ("mae", "rho"):
            for dn in ("climate_distance", "geo_distance_km"):
                r = rows.get((kind, HEADLINE_MODEL, dn))
                v[f"{dn}_vs_{kind}"] = None if r is None else {
                    "spearman": r["spearman"], "ci": [r["ci_low"], r["ci_high"]], "verdict": r["verdict"]}
        v["climate_vs_geographic"] = res["associations"].get("climate_vs_geographic_mae")
        p = res["paired"]
        p = p[(p["model"] == "genomic_ridge_env_only") & (p["weighting"] == "plot_weighted")]
        v["env_only_paired"] = [
            {"reference": r.reference, "difference": r.mean_difference, "ci": [r.ci_low, r.ci_high], "verdict": r.verdict}
            for r in p.itertuples()]
        out[part] = v
    return out


# ----------------------------------------------------------------------------- Phase3Run entry
def run_a5(root: Optional[Path] = None, plan: Optional[Path] = None):
    """Run plan A5/A8 for the ORIGINAL split through Phase3Run into a new Revision_Run."""
    from trialshift.prediction import data as D
    from trialshift.prediction.tasks import observed_hybrid_task
    from trialshift.revision.compute_ledger import ComputePlan
    from trialshift.revision.phase3_common import Phase3Run
    root = Path(root) if root else ROOT
    if plan is None:
        plan = next(root.glob("outputs/revision/a9c487da-*/analysis_plan.md"))
    with Phase3Run.start(root, "phase3-climate-distance", plan) as pr:
        pr.project(ComputePlan("climate_distance_error", fits=0, overhead_seconds=OVERHEAD_SECONDS))
        with pr.measure("climate_distance_error", 0):
            frame, _geno, env_cols, info, pred_cfg = pr.load_prediction_inputs()
            cols = pred_cfg["split"]["columns"]
            prefix = pred_cfg["features"]["weather_prefix"]
            climate_cols = [c for c in env_cols if c.startswith(prefix)]
            coords = pd.read_parquet(D.input_paths(root)["environments"], columns=["Env", "lat", "lon"])
            env_tab = environment_table(frame, env_cols, coords, cols)
            sd = load_split_definition(root / PRED_DIR)
            env_preds = pd.read_csv(root / PRED_DIR / "env_level_predictions.csv")
            repro = check_reproduction(env_preds, "primary")
            if not repro["reproduced"]:
                raise ValueError(f"2.386193 vs 2.391982 not reproduced: {repro}")
            results: Dict[str, Dict[str, Any]] = {}
            parts = ["primary"] + (["future_like"] if sd.future_like is not None else [])
            for part in parts:
                pr.check_split(sd, frame, part, label=f"climate_distance_{part}")
                records = pd.read_csv(root / PRED_DIR / "restricted" / RECORD_FILES[part])
                # the stored environment table covers the observed-hybrid task only
                keep = set(observed_hybrid_task(frame, sd, part).test_index)
                records = records[records["record_position"].isin(keep)]
                results[part] = analyse_partition(env_tab, sd, part, climate_cols, env_preds, records)
        table = pd.concat([results[p]["table"] for p in parts], ignore_index=True)
        paired = pd.concat([results[p]["paired"] for p in parts], ignore_index=True)
        all_env_missing = int(info["envs_total"] - info["weather"]["envs_with_covariates"])
        summary = {
            "task": "19.18 and 19.19 (plan A5, A8)", "split_id": sd.split_id, "split_seed": sd.seed,
            "partitions": {p: {"n_test_environments": int(len(results[p]["table"])),
                               "n_weather_missing": int(results[p]["table"]["weather_missing"].sum()),
                               "n_repeated_site": int(results[p]["table"]["repeated_site"].sum()),
                               "n_train_environments": int(results[p]["table"]["n_train_environments"].iloc[0]),
                               "n_train_with_weather": int(results[p]["table"]["n_train_with_weather"].iloc[0])}
                           for p in parts},
            "climate_columns": climate_cols,
            "standardization": "mean and std of training-partition environments with complete weather only",
            "distance": "Euclidean in standardized covariate space to the nearest training environment",
            "geographic_distance": "great-circle km to the nearest training site centroid",
            "hybrid_rho": f"Spearman of per-hybrid mean yield and mean prediction within environment, at least {MIN_HYBRIDS} hybrids",
            "bootstrap": {"unit": "site (Field_Location)", "draws": N_BOOT, "seed": BOOTSTRAP_SEED,
                          "interval": "percentile 95%"},
            "environments_total_without_weather_covariates": all_env_missing,
            "environments_total": int(info["envs_total"]),
            "reproduction": repro,
            "headline_model": HEADLINE_MODEL,
            "decision_rules": {"association": f"supported only if the clustered 95% interval excludes 0 and |rho| >= {RHO_THRESHOLD}",
                               "climate_vs_geographic": "climate better only if |rho| with MAE is larger and the paired clustered difference excludes 0",
                               "env_only_vs_ridge": "within noise when the clustered interval includes 0"},
            "verdicts": decision_summary(results),
            "associations": {p: results[p]["associations"] for p in parts},
        }
        common = dict(
            split=sd.split_id, period="2014-2023 location-years",
            assumptions=("Original split only; stored predictions, no new fits. Standardization uses training "
                         "environments only. Bootstrap resamples sites."),
            limitations=("Environment-level association across few sites; a weak association is reported as weak. "
                         "Realized-season weather covariates. No sentence here says greater climate distance causes worse prediction."))
        pr.write(table.drop(columns=["nearest_train_environment"]), "climate_distance_vs_error.csv", ["PREDICTED"],
                 units="Mg/ha (MAE); standardized units (climate distance); km (geographic distance)", **common)
        pr.write(summary, "climate_distance_association.json", ["PREDICTED"], sample_size=int(len(table)), **common)
        pr.write(paired, "paired_uncertainty_site_clustered.csv", ["PREDICTED"], units="Mg/ha", **common)
        pr.finish()
        return pr.run_id, summary


if __name__ == "__main__":
    import json
    rid, s = run_a5()
    print(rid)
    print(json.dumps(s["verdicts"], indent=1, default=str))
