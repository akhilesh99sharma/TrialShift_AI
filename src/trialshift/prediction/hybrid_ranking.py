"""Hybrid-level ranking (tasks 19.24, 19.25; Requirement 33; analysis plan A7).

Unit: one row per (environment, hybrid) = the unadjusted mean of observed plot yields (rule 1).
Everything works from STORED held-out predictions (no new fits) and takes the partition name,
prediction file and training environments as inputs, so another split (A6) can reuse it.

Pre-registered rules (analysis_plan.md A7), as implemented:
  2. design-adjusted means only if block, replicate, range and pass are complete for every
     evaluated environment; otherwise unadjusted means labelled descriptive (``design_check``)
  3. an environment is ranked only with >= MIN_HYBRIDS (20) unique hybrids
  4. Spearman uses average ranks; top-k ties at the cut are broken by hybrid ID ascending and counted
  5. k = max(1, ceil(0.10 * n unique hybrids))
  6. hybrids with no genotype row stay in the primary ranking; a sensitivity excludes them
  7. baseline: training-partition hybrid mean, unseen hybrid gets the training grand mean
  8. chance precision: k / n per environment, averaged over eligible environments
Record-level inputs stay in memory. Nothing returned for export carries a hybrid ID.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, Iterable, Mapping, Optional, Sequence

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from trialshift.revision.compute_ledger import phase3_param

MIN_HYBRIDS = 20
TOP_FRACTION = 0.10
TARGET_COVERAGE = 0.80
CALIBRATION_TOLERANCE = 0.05  # empirical tolerance, not a statistical test
DESIGN_COLUMNS = ("Block", "Replicate", "Range", "Pass")
BASELINE = "train_hybrid_mean"
#: model column -> feature-set label. env_only/ridge use realized-season weather; genotype-only uses
#: no weather and its stored description reads "uses only information available before planting".
FEATURE_SETS: Dict[str, str] = {
    "pred_hgb": "realized_season",
    "pred_genomic_ridge": "realized_season",
    "pred_ridge": "realized_season",
    "pred_hgb_env_only": "realized_season",
    "pred_genomic_ridge_env_only": "realized_season",
    "pred_hgb_genotype_only": "genotype_only_preplant",
    "pred_genomic_ridge_genotype_only": "genotype_only_preplant",
}
PRIMARY_MODELS = ("pred_hgb", "pred_genomic_ridge", "pred_hgb_genotype_only", "pred_genomic_ridge_genotype_only")


# ------------------------------------------------------------------------------ unit of analysis
def seen_filter(pred: pd.DataFrame, train_hybrids: Iterable[str], *, anchor: str = "pred_hgb") -> pd.DataFrame:
    """Stored predictions with a prediction for ``anchor`` and a hybrid seen in training (observed-hybrid task)."""
    z = pred.dropna(subset=[anchor])
    return z[z["Hybrid"].isin(set(train_hybrids))]


def hybrid_env_means(plots: pd.DataFrame, pred_cols: Sequence[str]) -> pd.DataFrame:
    """One row per (Env, Hybrid): unadjusted mean of observed yield and of each prediction (rule 1)."""
    cols = ["y_true", *pred_cols]
    return plots.groupby(["Env", "Hybrid"], sort=True)[cols].mean().reset_index()


def train_hybrid_means(train: pd.DataFrame, *, hybrid: str = "Hybrid", target: str = "Yield_Mg_ha"):
    """(per-hybrid mean, grand mean) over training rows with an observed yield (rule 7)."""
    t = train.dropna(subset=[target])
    return t.groupby(hybrid)[target].mean(), float(t[target].mean())


# ------------------------------------------------------------------------------ ranking metrics
def _order(values: np.ndarray, ids: np.ndarray) -> np.ndarray:
    """Indices from highest to lowest value; ties by hybrid ID ascending (rule 4)."""
    return np.lexsort((ids, -values))


def top_k_size(n: int) -> int:
    return max(1, math.ceil(TOP_FRACTION * n - 1e-12))


def spearman_avg(y: np.ndarray, p: np.ndarray) -> float:
    if len(y) < 2 or np.ptp(y) == 0 or np.ptp(p) == 0:
        return float("nan")
    return float(spearmanr(y, p)[0])  # average ranks for ties


def top_k_precision(y: np.ndarray, p: np.ndarray, ids: np.ndarray) -> Dict[str, float]:
    n = len(y)
    k = top_k_size(n)
    po = _order(p, ids)
    true_top = set(_order(y, ids)[:k].tolist())
    pred_top = set(po[:k].tolist())
    cut = p[po[k - 1]]
    ties = int(np.sum(p == cut))
    tied_in = int(np.sum(p[po[:k]] == cut))
    return {"k": k, "overlap": len(true_top & pred_top), "precision": len(true_top & pred_top) / k,
            "ties_at_cut": ties if ties > tied_in else 0, "tied_at_cut_total": ties}


def rank_env(g: pd.DataFrame, pred_col: str) -> Dict[str, float]:
    """rho and top-k precision for one environment's hybrid means (assumes eligibility checked)."""
    y = g["y_true"].to_numpy(float)
    p = g[pred_col].to_numpy(float)
    ids = g["Hybrid"].to_numpy(str)
    out = top_k_precision(y, p, ids)
    out["rho"] = spearman_avg(y, p)
    out["n"] = len(g)
    out["chance"] = out["k"] / len(g)
    return out


def add_baseline(means: pd.DataFrame, per_hybrid: pd.Series, grand: float) -> pd.DataFrame:
    out = means.copy()
    out[BASELINE] = out["Hybrid"].map(per_hybrid).fillna(grand).astype(float)
    return out


# ------------------------------------------------------------------------------ design check
def design_check(trait: pd.DataFrame, envs: Iterable[str], *, env_col: str = "Env") -> Dict[str, Any]:
    """Rule 2: are Block, Replicate, Range, Pass present and complete for every evaluated environment?"""
    sub = trait[trait[env_col].isin(set(envs))]
    present = [c for c in DESIGN_COLUMNS if c in sub.columns]
    missing_share = {c.lower() + '_missing_share': (float(sub[c].isna().mean()) if c in sub.columns else None) for c in DESIGN_COLUMNS}
    envs_incomplete = int(sum(sub.groupby(env_col)[c].apply(lambda s: s.isna().any()).sum() for c in present))
    complete = len(present) == len(DESIGN_COLUMNS) and all(v == 0.0 for v in missing_share.values())
    return {"design_columns_present": present, "n_plots_checked": int(len(sub)),
            "missing_share_by_design_column": missing_share, "env_column_pairs_with_any_missing": envs_incomplete,
            "complete_for_all_envs": bool(complete),
            "means_used": "design_adjusted" if complete else "unadjusted",
            "label": None if complete else "descriptive, unequal replication (about 1.5 plots per hybrid-environment pair)"}


# ------------------------------------------------------------------------------ per environment
def rank_table(means: pd.DataFrame, pred_cols: Sequence[str], *, partition: str,
               env_year: Mapping[str, int], env_site: Mapping[str, str],
               no_genotype: Optional[set] = None) -> pd.DataFrame:
    """Environment-level rows, one per (environment, model incl. baseline). No hybrid IDs."""
    rows = []
    cols = [*pred_cols, BASELINE]
    for env, g in means.groupby("Env", sort=True):
        n = len(g)
        eligible = n >= MIN_HYBRIDS
        gs = g
        if no_genotype is not None:
            gs = g[~g["Hybrid"].isin(no_genotype)]
        n_s = len(gs)
        elig_s = n_s >= MIN_HYBRIDS
        base = rank_env(g, BASELINE) if eligible else None
        base_s = rank_env(gs, BASELINE) if elig_s else None
        for c in cols:
            r = rank_env(g, c) if eligible else None
            s = rank_env(gs, c) if elig_s else None
            rows.append({
                "partition": partition, "environment": env, "year": int(env_year[env]), "site": env_site[env],
                "model": c.replace("pred_", ""), "feature_set": FEATURE_SETS.get(c, "training_only_baseline"),
                "n_unique_hybrids": n, "eligible": bool(eligible),
                "k": r["k"] if r else np.nan, "chance_precision": r["chance"] if r else np.nan,
                "rho": r["rho"] if r else np.nan, "topk_precision": r["precision"] if r else np.nan,
                "ties_at_cut": r["ties_at_cut"] if r else np.nan,
                "baseline_rho": base["rho"] if base else np.nan,
                "baseline_topk_precision": base["precision"] if base else np.nan,
                "n_unique_hybrids_with_genotype": n_s, "eligible_with_genotype": bool(elig_s),
                "rho_with_genotype_only": s["rho"] if s else np.nan,
                "topk_precision_with_genotype_only": s["precision"] if s else np.nan,
                "baseline_rho_with_genotype_only": base_s["rho"] if base_s else np.nan,
            })
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------ site-clustered interval
def cluster_bootstrap_mean(values: np.ndarray, clusters: np.ndarray, *, n_boot: int = 4000, seed: int = 20261221,
                           level: float = 0.95) -> Dict[str, Any]:
    """Mean of ``values`` with a percentile interval from resampling whole site clusters."""
    ok = ~np.isnan(values)
    v, c = values[ok], clusters[ok]
    if len(v) == 0:
        return {"mean": float("nan"), "lo": float("nan"), "hi": float("nan"), "n_envs": 0, "n_clusters": 0}
    uniq = np.unique(c)
    sums = np.array([v[c == u].sum() for u in uniq])
    cnts = np.array([(c == u).sum() for u in uniq])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(uniq), size=(n_boot, len(uniq)))
    boot = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    a = (1 - level) / 2
    return {"mean": float(v.mean()), "lo": float(np.quantile(boot, a)), "hi": float(np.quantile(boot, 1 - a)),
            "n_envs": int(len(v)), "n_clusters": int(len(uniq))}


def _wide(tab: pd.DataFrame, col: str) -> pd.DataFrame:
    return tab[tab["eligible"]].pivot(index="environment", columns="model", values=col)


def summarize(tab: pd.DataFrame, *, partition: str, n_boot: int = 4000, seed: int = 20261221) -> pd.DataFrame:
    """Per model: mean rho, top-k precision, chance, baseline contrast with site-clustered interval, decision."""
    t = tab[tab["partition"] == partition]
    site = t.drop_duplicates("environment").set_index("environment")["site"]
    rho, prec, chance = _wide(t, "rho"), _wide(t, "topk_precision"), _wide(t, "chance_precision")
    rows = []
    for m in [c for c in rho.columns if c != BASELINE] + [BASELINE]:
        d = (rho[m] - rho[BASELINE]).to_numpy(float)
        ci = cluster_bootstrap_mean(d, site.loc[rho.index].to_numpy(str), n_boot=n_boot, seed=seed)
        m_prec, m_chance = float(prec[m].mean()), float(chance[m].mean())
        if m == BASELINE:
            decision = "reference"
        elif ci["lo"] > 0 and m_prec > m_chance:
            decision = "ranks hybrids better than the training-only hybrid-mean baseline"
        else:
            decision = "does not rank better than the training-only hybrid-mean baseline"
        rows.append({
            "partition": partition, "contrast": f"{m} minus {BASELINE}", "model": m,
            "feature_set": FEATURE_SETS.get("pred_" + m, "training_only_baseline"),
            "n_eligible_envs": int(rho[m].notna().sum()), "n_envs_total": int(t["environment"].nunique()),
            "n_site_clusters": ci["n_clusters"], "mean_rho": float(rho[m].mean()),
            "mean_topk_precision": m_prec, "mean_chance_precision": m_chance,
            "expected_precision_random_ranking": m_chance,
            "pooled_topk_precision": float((prec[m] * t[t.model == m].set_index("environment")["k"]
                                            .reindex(prec.index)).sum() / t[t.model == m].set_index("environment")["k"]
                                           .reindex(prec.index).sum()),
            "mean_rho_minus_baseline": ci["mean"], "ci95_lo": ci["lo"], "ci95_hi": ci["hi"],
            "envs_better_than_baseline": int((d > 0).sum()), "n_envs_in_contrast": ci["n_envs"],
            "decision": decision})
    return pd.DataFrame(rows)


def paired_contrast(tab: pd.DataFrame, *, partition: str, a: str, b: str, n_boot: int = 4000,
                    seed: int = 20261221) -> Dict[str, Any]:
    """Mean rho of model ``a`` minus ``b`` over eligible environments with a site-clustered interval,
    and the pre-registered wording for genotype-only versus the full model."""
    t = tab[tab["partition"] == partition]
    site = t.drop_duplicates("environment").set_index("environment")["site"]
    rho = _wide(t, "rho")
    d = (rho[a] - rho[b]).to_numpy(float)
    ci = cluster_bootstrap_mean(d, site.loc[rho.index].to_numpy(str), n_boot=n_boot, seed=seed)
    excl = bool(ci["lo"] > 0 or ci["hi"] < 0)
    return {"partition": partition, "a": a, "b": b, "mean_rho_a": float(rho[a].mean()), "mean_rho_b": float(rho[b].mean()),
            "mean_difference": ci["mean"], "ci95_lo": ci["lo"], "ci95_hi": ci["hi"], "n_site_clusters": ci["n_clusters"],
            "interval_excludes_zero": excl,
            "wording": ("difference reported as ranking noise from G by E terms (interval excludes 0)" if excl
                        else "no clear difference (interval includes 0)")}


# ------------------------------------------------------------------------------ interval width and coverage
def coverage_width(plots: pd.DataFrame, halfwidths: Mapping[str, float], *, partition: str,
                   env_year: Mapping[str, int]) -> pd.DataFrame:
    """80% split-conformal interval (stored half-width) width and empirical coverage by environment and by year."""
    rows = []
    for col, hw in halfwidths.items():
        z = plots.dropna(subset=[col]).copy()
        z["inside"] = (z["y_true"] - z[col]).abs() <= hw
        z["year"] = z["Env"].map(env_year).astype(int)
        for level, key in (("environment", "Env"), ("year", "year")):
            for name, g in z.groupby(key, sort=True):
                cov = float(g["inside"].mean())
                rows.append({"partition": partition, "level": level, "group": str(name),
                             "year": int(name) if level == "year" else int(env_year[name]),
                             "model": col.replace("pred_", ""), "n_plots": int(len(g)),
                             "interval_width": 2 * float(hw), "empirical_coverage": cov,
                             "target_coverage": TARGET_COVERAGE,
                             "within_5pp_tolerance": bool(abs(cov - TARGET_COVERAGE) <= CALIBRATION_TOLERANCE + 1e-12)})
    return pd.DataFrame(rows)


def rules_json(design: Mapping[str, Any], extra: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    out = {
        "plan": "analysis_plan.md A7 (pre-registered 2026-12-21)",
        "unit": "one row per (environment, hybrid): unadjusted mean of observed plot yields",
        "design_adjusted_means": dict(design),
        "eligibility_min_unique_hybrids": MIN_HYBRIDS,
        "ties": "Spearman average ranks; top-k cut ties broken by hybrid ID ascending; ties at the cut reported",
        "top_k": "k = max(1, ceil(0.10 * n unique hybrids))",
        "missing_genotype": "kept in primary ranking; sensitivity columns exclude hybrids with no genotype row",
        "baseline": "training-partition hybrid mean; unseen hybrid gets the training grand mean",
        "chance_precision": "k / n per environment, averaged over eligible environments; equals the expected "
                            "precision under random ranking",
        "interval": "site-clustered percentile bootstrap (resampling site clusters) of the mean paired rho difference",
        "coverage_tolerance_pp": phase3_param("hybrid_coverage_tolerance_pp"), "coverage_tolerance_note": "empirical tolerance, not a statistical test",
        "preplant": "feature set labelled preplant only if it uses no weather after planting; see feature_sets",
        "feature_sets": {"realized_season": "uses growing-season weather (not available at planting)",
                         "genotype_only_preplant": "genotype components only; stored description reads "
                                                   "'uses only information available before planting'"},
        "descriptive_note": "hybrid-mean ranking is descriptive and does not recommend hybrids",
        "label": "PREDICTED (retrospective); 2024 labels excluded",
    }
    if extra:
        out.update(extra)
    return out


# ------------------------------------------------------------------------------ driver
def run_partitions(partitions: Mapping[str, Dict[str, Any]], *, trait: pd.DataFrame, genotype_index: Iterable[str],
                   halfwidths: Mapping[str, Mapping[str, float]], plot_mae: Optional[pd.DataFrame] = None,
                   pred_cols: Sequence[str] = PRIMARY_MODELS, n_boot: int = 4000) -> Dict[str, Any]:
    """partitions: name -> {"predictions": path to the stored record-level CSV (read only), "train_groups": [Env]}.
    ``trait`` holds Env, Year, Field_Location, Hybrid, Yield_Mg_ha and the design columns."""
    geno = set(genotype_index)
    env_year = trait.drop_duplicates("Env").set_index("Env")["Year"].astype(int).to_dict()
    env_site = trait.drop_duplicates("Env").set_index("Env")["Field_Location"].astype(str).to_dict()
    tabs, sums, covs, pairs, counts, designs = [], [], [], [], {}, {}
    for name, spec in partitions.items():
        pred = spec["predictions"] if isinstance(spec["predictions"], pd.DataFrame) else pd.read_csv(spec["predictions"])
        train = trait[trait["Env"].isin(set(spec["train_groups"]))]
        per_h, grand = train_hybrid_means(train)
        plots = seen_filter(pred, per_h.index)
        means = add_baseline(hybrid_env_means(plots, pred_cols), per_h, grand)
        no_geno = set(means["Hybrid"]) - geno
        tab = rank_table(means, pred_cols, partition=name, env_year=env_year, env_site=env_site, no_genotype=no_geno)
        if plot_mae is not None:
            m = plot_mae[plot_mae["partition"] == name][["environment", "model", "mae"]]
            m = m.rename(columns={"mae": "plot_level_mae_stored"})
            tab = tab.merge(m, on=["environment", "model"], how="left")
        tabs.append(tab)
        sums.append(summarize(tab, partition=name, n_boot=n_boot))
        covs.append(coverage_width(plots, {c: halfwidths[name][c] for c in pred_cols}, partition=name, env_year=env_year))
        pairs.append(paired_contrast(tab, partition=name, a="hgb_genotype_only", b="hgb", n_boot=n_boot))
        miss = plots[~plots["Hybrid"].isin(geno)]
        counts[name] = {"plot_records": int(len(plots)), "unique_hybrid_env_pairs": int(len(means)),
                        "eligible_envs": int(tab[tab.model == "hgb"]["eligible"].sum()),
                        "envs": int(tab["environment"].nunique()),
                        "hybrids_without_genotype": int(miss["Hybrid"].nunique()),
                        "records_without_genotype": int(len(miss))}
        designs[name] = design_check(trait, plots["Env"].unique())
    return {"by_env": pd.concat(tabs, ignore_index=True), "summary": pd.concat(sums, ignore_index=True),
            "coverage": pd.concat(covs, ignore_index=True), "genotype_only_vs_full": pairs, "counts": counts,
            "design": designs}


def stored_halfwidths(metrics: pd.DataFrame, pred_cols: Sequence[str]) -> Dict[str, Dict[str, float]]:
    out: Dict[str, Dict[str, float]] = {}
    for part, g in metrics.groupby("partition"):
        s = g.set_index("model")["conformal_halfwidth"]
        out[part] = {c: float(s[c.replace("pred_", "")]) for c in pred_cols}
    return out


def run_hybrid_ranking(root: Optional[Path] = None, plan: Optional[Path] = None, *, split_definition: Optional[Path] = None,
                       prediction_files: Optional[Mapping[str, Path]] = None):
    """Run A7 through Phase3Run into a new Revision_Run (original split by default). Returns (run_id, result)."""
    import json
    from trialshift.revision.compute_ledger import ComputePlan
    from trialshift.revision.phase3_common import Phase3Run, assert_no_2024

    root = Path(root) if root else Path(__file__).resolve().parents[3]
    if plan is None:
        plan = next(root.glob("outputs/revision/a9c487da-*/analysis_plan.md"))
    pdir = root / "outputs" / "prediction"
    sd = json.loads((split_definition or pdir / "split_definition.json").read_text(encoding="utf-8"))
    files = dict(prediction_files or {p: pdir / "restricted" / f"held_out_predictions_{p}_record_level.csv"
                                      for p in ("primary", "future_like")})
    parts = {p: {"predictions": files[p], "train_groups": sd[p]["train_groups"]} for p in files}
    with Phase3Run.start(root, "phase3-hybrid-ranking", plan) as pr:
        pr.project(ComputePlan("hybrid_ranking", fits=0, overhead_seconds=phase3_param("hybrid_overhead_seconds")))
        with pr.measure("hybrid_ranking", 0):
            trait = pd.read_parquet(root / "data" / "processed" / "g2f_trait_train.parquet",
                                    columns=["Env", "Year", "Field_Location", "Hybrid", "Yield_Mg_ha", *DESIGN_COLUMNS])
            assert_no_2024(trait, "Year")
            _, geno, _, _, _ = pr.load_prediction_inputs()
            metrics = pd.read_csv(pdir / "metrics.csv")
            mae = pd.read_csv(pdir / "env_level_predictions.csv")
            res = run_partitions(parts, trait=trait, genotype_index=geno.index, plot_mae=mae,
                                 halfwidths=stored_halfwidths(metrics, PRIMARY_MODELS))
        design = res["design"]
        any_design = any(d["complete_for_all_envs"] for d in design.values())
        common = dict(
            assumptions=("Stored held-out predictions of the original split, no new fits. Unit is the unadjusted mean "
                         "of plot yields per environment and hybrid, descriptive with unequal replication "
                         "(about 1.5 plots per hybrid-environment pair). Rules fixed in analysis plan A7."),
            limitations=("Retrospective ranking within environments; the hybrid-mean ranking is descriptive and "
                         "does not recommend hybrids. 2024 labels excluded. Coverage tolerance of 5 percentage "
                         "points is an empirical tolerance."))
        pr.write(res["by_env"], "hybrid_ranking_by_env.csv", ["PREDICTED"], units="Spearman rho, precision (fraction), Mg/ha",
                 split="original", **common)
        pr.write(res["summary"], "hybrid_ranking_summary.csv", ["PREDICTED"], units="Spearman rho, precision (fraction)",
                 split="original", **common)
        pr.write(res["coverage"], "coverage_width_by_env_year.csv", ["PREDICTED"], units="Mg/ha width; coverage fraction",
                 split="original", **common)
        rules = rules_json({"by_partition": design, "design_adjusted_used": any_design},
                           {"counts": res["counts"], "genotype_only_vs_full": res["genotype_only_vs_full"]})
        pr.write(rules, "hybrid_ranking_rules.json", ["PREDICTED"], sample_size=len(parts), split="original", **common)
        pr.finish()
        return pr.run_id, res


if __name__ == "__main__":
    rid, r = run_hybrid_ranking()
    print(rid)
    print(r["counts"])
    print(r["genotype_only_vs_full"])
    print(r["summary"].round(decimals=4).to_string())
    print({k: (v["complete_for_all_envs"], v["missing_share_by_design_column"]) for k, v in r["design"].items()})
