"""Phase 3 validation analyses: weighting comparison, selector separation, decision rule, ranking and
climate distance on new splits (tasks 19.23, 19.26, 19.27; Requirements 31, 32, 33; plan A5, A6, A7).

The split runners (``repeated_cv``, ``rolling_years``, ``leave_location_out``) fit the models. Their
``collect`` hook hands the out-of-fold predictions to an ``OOFStore`` that lives in memory only. Hybrid
ranking (A7) and climate distance against error (A5) then read the store with no new fits. Nothing in
the store is written; every export built here is environment level or coarser.

Decision rule (A6, pre-registered): a model "beats ridge" when its MAE is lower in more than 50% of the
units (repetitions, or held-out sites) AND the 95% t-interval of the mean paired MAE difference over those
units excludes 0 on the negative side. Otherwise the result is "no consistent difference". Plot-weighted and
equal-environment MAE are both tested and both printed.

Selector separation (A6, Requirement 32.3): the plan names a retrospective selector (realized evaluation
weather) and a prior-climate selector (prior climate only) compared on a fixed evaluator with matched
training budgets. The plan defines no prior-climate selector and the repository holds no prior-climate
covariates or selector output, so the comparison is recorded as "not executed" with the reason.
"""
from __future__ import annotations

import math
import time
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence

import numpy as np
import pandas as pd
from scipy import stats

from trialshift.prediction import climate_distance_error as CD
from trialshift.prediction import hybrid_ranking as HR

SECONDS_PER_MINUTE = 60.0
BASELINE_MODEL = "ridge"
MAIN_MODELS = ("ridge", "genomic_ridge", "hgb")
RANK_MODELS = ("pred_hgb", "pred_genomic_ridge", "pred_ridge", "pred_hgb_genotype_only",
               "pred_genomic_ridge_genotype_only")
SELECTOR_REASON = (
    "Not executed. Analysis plan A6 names a retrospective selector (uses realized evaluation weather) and a "
    "prior-climate selector (uses prior climate only) on a fixed evaluator with matched training budgets, but "
    "defines no prior-climate selector. The repository has no prior-climate covariates (every weather column is "
    "a realized growing-season Daymet covariate, prefix season_) and no stored prior-climate selector output, "
    "so a comparison would need an invented selector. Not run.")
BEATS = "beats ridge"
NO_DIFF = "no consistent difference"


# ------------------------------------------------------------------------------ in-memory predictions
class OOFStore:
    """Out-of-fold predictions per split tag, kept in memory. ``__call__`` is the runners' ``collect`` hook."""

    def __init__(self, frame: pd.DataFrame, cfg: Mapping[str, Any]):
        cols = cfg["split"]["columns"]
        self.frame, self.target = frame, cfg["target"]
        self.ly, self.hy = cols["location_year"], cols["hybrid"]
        self.items: Dict[str, Dict[str, Any]] = {}

    def __call__(self, tag: str, sd: Any, idx: pd.Index, model: str, pred: pd.Series, halfwidth: float) -> None:
        e = self.items.setdefault(tag, {"train_envs": sorted(sd.primary.train_groups), "idx": pd.Index(idx),
                                        "preds": {}, "half": {}})
        e["preds"][model] = np.asarray(pred.loc[e["idx"]], float)
        e["half"][model] = float(halfwidth)

    def tags(self, prefix: str) -> List[str]:
        return sorted(t for t in self.items if t.startswith(prefix))

    def plots(self, tag: str) -> pd.DataFrame:
        """Plot rows of one split's test set. In memory only; never exported."""
        e = self.items[tag]
        f = self.frame.loc[e["idx"]]
        out = pd.DataFrame({"Env": f[self.ly].to_numpy(), "Hybrid": f[self.hy].to_numpy(),
                            "y_true": f[self.target].to_numpy(float)})
        for m, p in e["preds"].items():
            out[f"pred_{m}"] = p
        return out

    def seen_hybrids(self, tag: str) -> set:
        f = self.frame[self.frame[self.ly].isin(set(self.items[tag]["train_envs"]))]
        return set(f[self.hy])


def trait_from_frame(frame: pd.DataFrame, cfg: Mapping[str, Any]) -> pd.DataFrame:
    """Trait table (Env, Year, Field_Location, Hybrid, Yield_Mg_ha) from a prediction frame (DEMO and tests)."""
    c = cfg["split"]["columns"]
    return pd.DataFrame({"Env": frame[c["location_year"]].to_numpy(), "Year": frame[c["year"]].to_numpy(),
                         "Field_Location": frame[c["location"]].to_numpy(), "Hybrid": frame[c["hybrid"]].to_numpy(),
                         "Yield_Mg_ha": frame[cfg["target"]].to_numpy(float)})


# ------------------------------------------------------------------------------ weighting comparison
LONG_COLUMNS = ["analysis", "unit", "model", "n_envs", "mae_plot_weighted", "mae_equal_environment",
                "wins_vs_ridge", "n_envs_compared"]


def env_long(env_mae: pd.DataFrame, analysis: str, unit: str, model_col: str = "model", env_col: str = "environment",
             n_col: str = "n_records", mae_col: str = "mae") -> pd.DataFrame:
    """Long rows (one per model) from an environment-level MAE table: both weightings and wins against ridge."""
    base = env_mae[env_mae[model_col] == BASELINE_MODEL].set_index(env_col)[mae_col]
    rows = []
    for m, g in env_mae.groupby(model_col, sort=True):
        n = g[n_col].to_numpy(float)
        mae = g[mae_col].to_numpy(float)
        wins = cmp = None
        if m != BASELINE_MODEL:
            j = g.set_index(env_col)[mae_col].to_frame("m").join(base.rename("b"), how="inner")
            cmp, wins = int(len(j)), int((j["m"] < j["b"]).sum())
        rows.append({"analysis": analysis, "unit": unit, "model": m, "n_envs": int(len(g)),
                     "mae_plot_weighted": float((mae * n).sum() / n.sum()),
                     "mae_equal_environment": float(mae.mean()), "wins_vs_ridge": wins, "n_envs_compared": cmp})
    return pd.DataFrame(rows, columns=LONG_COLUMNS)


def weighting_table(long: pd.DataFrame) -> pd.DataFrame:
    """Side by side plot-weighted and equal-environment MAE with the difference to ridge for each.
    ``weightings_disagree`` is True when the sign of (model minus ridge) differs between the two weightings."""
    out = []
    for (_a, _u), g in long.groupby(["analysis", "unit"], sort=False):
        ref = g[g["model"] == BASELINE_MODEL]
        r_pw = float(ref["mae_plot_weighted"].iloc[0]) if len(ref) else float("nan")
        r_eq = float(ref["mae_equal_environment"].iloc[0]) if len(ref) else float("nan")
        for r in g.itertuples(index=False):
            d_pw, d_eq = r.mae_plot_weighted - r_pw, r.mae_equal_environment - r_eq
            is_ref = r.model == BASELINE_MODEL
            out.append({**r._asdict(), "diff_vs_ridge_plot_weighted": None if is_ref else d_pw,
                        "diff_vs_ridge_equal_environment": None if is_ref else d_eq,
                        "weightings_disagree": None if is_ref else bool(np.sign(d_pw) != np.sign(d_eq)),
                        "wins_text": None if r.wins_vs_ridge is None or pd.isna(r.wins_vs_ridge)
                        else f"{int(r.wins_vs_ridge)}/{int(r.n_envs_compared)}"})
    return pd.DataFrame(out)


def mean_over_units(long: pd.DataFrame, analysis: str, label: str) -> pd.DataFrame:
    """One summary row per model: mean of the per-unit values (units are repetitions)."""
    g = long[long["analysis"] == analysis].groupby("model", sort=True)
    m = g[["n_envs", "mae_plot_weighted", "mae_equal_environment", "wins_vs_ridge", "n_envs_compared"]].mean().reset_index()
    m.insert(0, "unit", label)
    m.insert(0, "analysis", analysis)
    return m[LONG_COLUMNS]


def original_reference(env_preds: pd.DataFrame) -> pd.DataFrame:
    """Original-split long rows (primary, and future_like = the 2023 holdout) from the stored environment table."""
    d = env_preds[env_preds["task"] == CD.TASK]
    names = {"primary": "original_primary", "future_like": "original_future_like_2023"}
    rows = [env_long(d[d["partition"] == p], "original_split", names[p]) for p in names if (d["partition"] == p).any()]
    return pd.concat(rows, ignore_index=True)


# ------------------------------------------------------------------------------ decision rule
def paired_rule(diff: Sequence[float], level: float = 0.95) -> Dict[str, Any]:
    """Pre-registered A6 rule on paired MAE differences (model minus ridge), one per unit."""
    d = np.asarray([x for x in diff if np.isfinite(x)], float)
    n = int(len(d))
    if n < 2:
        return {"n_units": n, "frac_lower": float("nan"), "mean_diff": float("nan"), "ci_low": float("nan"),
                "ci_high": float("nan"), "verdict": NO_DIFF, "note": "fewer than 2 units"}
    mean, se = float(d.mean()), float(d.std(ddof=1) / math.sqrt(n))
    half = float(stats.t.ppf(0.5 + level / 2, n - 1) * se)
    lo, hi = mean - half, mean + half
    frac = float((d < 0).mean())
    beats = frac > 0.5 and hi < 0
    note = ""
    if not beats and lo > 0:
        note = "ridge has lower MAE (interval above 0); still no model beats ridge under the rule"
    return {"n_units": n, "frac_lower": frac, "mean_diff": mean, "ci_low": lo, "ci_high": hi,
            "verdict": BEATS if beats else NO_DIFF, "note": note}


def decision_rows(analysis: str, unit_kind: str, per_unit: pd.DataFrame) -> pd.DataFrame:
    """Apply the rule per model and weighting. ``per_unit``: columns unit, model, mae_plot_weighted,
    mae_equal_environment (one row per unit and model, units = repetitions or held-out sites)."""
    rows = []
    wide = {w: per_unit.pivot(index="unit", columns="model", values=c)
            for w, c in (("plot_weighted", "mae_plot_weighted"), ("equal_environment", "mae_equal_environment"))}
    for w, tab in wide.items():
        for m in [c for c in tab.columns if c != BASELINE_MODEL]:
            r = paired_rule((tab[m] - tab[BASELINE_MODEL]).to_numpy(float))
            rows.append({"analysis": analysis, "unit_kind": unit_kind, "weighting": w, "model": m, **r})
    return pd.DataFrame(rows)


def rolling_rows(metrics: pd.DataFrame) -> pd.DataFrame:
    """Rolling years: each year shown, no pooled verdict (three years, never merged)."""
    rows = []
    for (y, m), g in metrics.groupby(["test_year", "model"]):
        if m == BASELINE_MODEL:
            continue
        ref = metrics[(metrics["test_year"] == y) & (metrics["model"] == BASELINE_MODEL)].iloc[0]
        r = g.iloc[0]
        rows.append({"analysis": "rolling_years", "unit_kind": "year", "test_year": int(y), "model": m,
                     "diff_plot_weighted": float(r.mae_plot_weighted - ref.mae_plot_weighted),
                     "diff_equal_environment": float(r.mae_equal_environment - ref.mae_equal_environment),
                     "wins_vs_ridge": r.wins_vs_baseline, "n_envs_compared": r.n_envs_compared,
                     "verdict": "single year, shown alone; the repetition rule is not applied to 3 years"})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------ selector separation
def selector_separation() -> pd.DataFrame:
    return pd.DataFrame([{
        "comparison": "retrospective selector (realized evaluation weather) vs prior-climate selector",
        "evaluator": "fixed evaluator with matched training budgets (as named in plan A6)",
        "status": "not executed", "reason": SELECTOR_REASON,
        "retrospective_selector_result": None, "prior_climate_selector_result": None}])


# ------------------------------------------------------------------------------ hybrid ranking on stores
def coverage_rows(plots: pd.DataFrame, pred_cols: Sequence[str], partition: str,
                  env_year: Mapping[str, int]) -> pd.DataFrame:
    """80% interval width and empirical coverage by environment and year. ``plots`` carries ``hw_<model>``."""
    rows = []
    for col in pred_cols:
        z = plots.dropna(subset=[col]).copy()
        z["inside"] = (z["y_true"] - z[col]).abs() <= z["hw_" + col]
        z["year"] = z["Env"].map(env_year).astype(int)
        for level, key in (("environment", "Env"), ("year", "year")):
            for name, g in z.groupby(key, sort=True):
                cov = float(g["inside"].mean())
                rows.append({"partition": partition, "level": level, "group": str(name),
                             "year": int(name) if level == "year" else int(env_year[name]),
                             "model": col.replace("pred_", ""), "n_plots": int(len(g)),
                             "interval_width": float(2 * g["hw_" + col].mean()), "empirical_coverage": cov,
                             "target_coverage": HR.TARGET_COVERAGE,
                             "within_5pp_tolerance": bool(abs(cov - HR.TARGET_COVERAGE) <= HR.CALIBRATION_TOLERANCE + 1e-12)})
    return pd.DataFrame(rows)


def rank_group(name: str, tags: Sequence[str], store: OOFStore, trait: pd.DataFrame, genotype_index: Iterable[str],
               *, n_boot: int = 4000, models: Sequence[str] = RANK_MODELS) -> Dict[str, Any]:
    """Hybrid-level ranking (A7) for the folds in ``tags`` pooled under one partition name. No new fits."""
    geno = set(genotype_index)
    env_year = trait.drop_duplicates("Env").set_index("Env")["Year"].astype(int).to_dict()
    env_site = trait.drop_duplicates("Env").set_index("Env")["Field_Location"].astype(str).to_dict()
    tabs, covs, kept = [], [], []
    n_pairs = n_records = 0
    for tag in tags:
        e = store.items[tag]
        cols = [c for c in models if c[5:] in e["preds"]]
        if "pred_hgb" not in cols:
            raise ValueError("the hgb predictions are the filter anchor and must be in the store")
        plots = store.plots(tag)
        train = trait[trait["Env"].isin(set(e["train_envs"]))]
        per_h, grand = HR.train_hybrid_means(train)
        pl = HR.seen_filter(plots, per_h.index)
        means = HR.add_baseline(HR.hybrid_env_means(pl, cols), per_h, grand)
        no_geno = set(means["Hybrid"]) - geno
        tabs.append(HR.rank_table(means, cols, partition=name, env_year=env_year, env_site=env_site, no_genotype=no_geno))
        for c in cols:
            pl["hw_" + c] = e["half"][c[5:]]
        covs.append(coverage_rows(pl, cols, name, env_year))
        kept.append(cols)
        n_pairs += int(len(means))
        n_records += int(len(pl))
    tab = pd.concat(tabs, ignore_index=True)
    # one coverage table per group: pool the per-fold rows by recomputing from per-row inside flags is not
    # possible after aggregation, so per-fold environment rows are kept and year rows are re-pooled by weight.
    cov = pool_coverage(pd.concat(covs, ignore_index=True))
    summary = HR.summarize(tab, partition=name, n_boot=n_boot)
    pair = None
    if "hgb_genotype_only" in set(tab["model"]) and "hgb" in set(tab["model"]):
        pair = HR.paired_contrast(tab, partition=name, a="hgb_genotype_only", b="hgb", n_boot=n_boot)
    return {"by_env": tab, "summary": summary, "coverage": cov, "genotype_only_vs_full": pair,
            "counts": {"folds": len(tags), "unique_hybrid_env_pairs": n_pairs, "plot_records": n_records,
                       "envs": int(tab["environment"].nunique()),
                       "eligible_envs": int(tab[tab["model"] == "hgb"]["eligible"].sum())}}


def pool_coverage(cov: pd.DataFrame) -> pd.DataFrame:
    """Combine per-fold coverage rows: environment rows are unique already; year rows pool by plot count."""
    env = cov[cov["level"] == "environment"]
    yr = cov[cov["level"] == "year"].copy()
    if len(yr):
        yr["w_cov"] = yr["empirical_coverage"] * yr["n_plots"]
        yr["w_width"] = yr["interval_width"] * yr["n_plots"]
        g = yr.groupby(["partition", "level", "group", "year", "model", "target_coverage"], sort=True, as_index=False)
        yr = g.agg(n_plots=("n_plots", "sum"), w_cov=("w_cov", "sum"), w_width=("w_width", "sum"))
        yr["empirical_coverage"] = yr["w_cov"] / yr["n_plots"]
        yr["interval_width"] = yr["w_width"] / yr["n_plots"]
        yr["within_5pp_tolerance"] = (yr["empirical_coverage"] - HR.TARGET_COVERAGE).abs() <= HR.CALIBRATION_TOLERANCE + 1e-12
        yr = yr.drop(columns=["w_cov", "w_width"])
    return pd.concat([env, yr], ignore_index=True)[list(cov.columns)]


# ------------------------------------------------------------------------------ climate distance on stores
def a5_group(name: str, tags: Sequence[str], store: OOFStore, env_tab: pd.DataFrame, climate_cols: Sequence[str],
             *, n_boot: int = CD.N_BOOT) -> Dict[str, Any]:
    """Plan A5 on out-of-fold environments of the folds in ``tags``, pooled under ``name``.
    Standardization and the reference set are the TRAINING environments of each fold only
    (``distance_table``). Errors come from the in-memory predictions of the same fold. No new fits."""
    dists, maes, rhos = [], [], []
    for tag in tags:
        e = store.items[tag]
        pl = store.plots(tag)
        pl = pl[pl["Hybrid"].isin(store.seen_hybrids(tag))]
        models = [m for m in CD.MODELS if m in e["preds"]]
        rec = pl.copy()
        mae = pd.DataFrame({m: (rec[f"pred_{m}"] - rec["y_true"]).abs() for m in models}).groupby(rec["Env"]).mean()
        mae.columns = [f"mae_{m}" for m in models]
        n_task = rec.groupby("Env").size().rename("n_records")
        dist = CD.distance_table(env_tab, e["train_envs"], list(mae.index), climate_cols)
        dist = dist.rename(columns={"n_records": "n_records_all_test"})
        dist.insert(dist.columns.get_loc("n_records_all_test"), "n_records", dist["environment"].map(n_task))
        rho = CD.hybrid_rho(rec, models)
        dists.append(dist.assign(fold=tag))
        maes.append(mae.reset_index().rename(columns={"Env": "environment"}))
        rhos.append(rho)
    dist = pd.concat(dists, ignore_index=True)
    mae = pd.concat(maes, ignore_index=True)
    rho = pd.concat(rhos, ignore_index=True)
    table = dist.merge(mae, on="environment", how="left").merge(rho, on="environment", how="left")
    table.insert(0, "partition", name)
    if table["environment"].duplicated().any():
        raise ValueError(f"{name}: an environment appears in more than one fold")
    metric_cols = ["environment"] + [c for c in table.columns if c.startswith(("mae_", "rho_"))]
    assoc = CD.associations(dist.drop(columns=["fold"]), table[metric_cols], n_boot=n_boot)
    paired = CD.paired_differences(table, n_boot=n_boot)
    paired.insert(0, "partition", name)
    return {"table": table, "associations": assoc, "paired": paired}


def association_rows(results: Mapping[str, Dict[str, Any]]) -> pd.DataFrame:
    rows = []
    for part, r in results.items():
        for a in r["associations"]["rows"]:
            rows.append({"partition": part, "n_envs_used": r["associations"]["n_envs_used"], **a})
    return pd.DataFrame(rows)


def summarise_a5(results: Mapping[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Per-split verdicts for the headline model and the count of splits that support the association."""
    verdicts = CD.decision_summary(results)
    sup = {"climate_distance_vs_mae": 0, "geo_distance_km_vs_mae": 0}
    rhos: Dict[str, List[float]] = {"climate_distance_vs_mae": [], "geo_distance_km_vs_mae": []}
    better = 0
    for v in verdicts.values():
        for k in sup:
            r = v.get(k)
            if r:
                rhos[k].append(r["spearman"])
                sup[k] += int(r["verdict"] == "supported")
        cg = v.get("climate_vs_geographic")
        better += int(bool(cg) and cg["verdict"].startswith("climate distance better"))
    return {"n_splits": len(verdicts), "n_splits_association_supported": sup,
            "mean_spearman": {k: (float(np.mean(v)) if v else None) for k, v in rhos.items()},
            "n_splits_climate_better_than_geographic": better, "verdicts": verdicts}


def log_say(pr: Any) -> Callable[[str], None]:
    """Progress lines into the run log, with elapsed minutes."""
    t0 = time.perf_counter()
    logger = pr.run.record.get_logger()

    def say(msg: str) -> None:
        logger.info("%s (elapsed %.1f min)", msg, (time.perf_counter() - t0) / SECONDS_PER_MINUTE)
    return say
