"""Yield-prediction benchmark runner (task 8.5; Requirements 6.4, 6.5, 9.9, 9.10, 11.9-11.13).

Order of work (nothing adaptive happens after a test partition is read):

1. write the Split_Definition and the task definitions (before any metric);
2. build the models, write the genotype-reduction and protocol records to the Decision_Log;
3. per partition (primary grouped location-year, future-like most recent year) and per model:
   fit on train -> calibrate the conformal half-width on tune -> freeze tuning ->
   read the test partition once (``TestPartitionGuard``) -> run every leakage check
   (a failure raises ``LeakageCheckFailed``: no metric is written, the run exits non-zero);
4. compute metrics per task (observed-hybrid, new-hybrid), then export with Manifests.

Record-level rows (held-out predictions, failure cases) are G2F plot records. They are
written only to ``<out>/restricted/`` and never manifested for the showcase; the exported
tables are aggregated to environment level. No hybrid ranking is exported.
"""
from __future__ import annotations

import copy
import json
import math
import re
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping

import numpy as np
import pandas as pd

from trialshift.export.evidence import enforce_wording
from trialshift.export.manifest import Manifest
from trialshift.export.writer import ExportWriter
from trialshift.prediction import metrics as M
from trialshift.prediction.leakage_checks import TestPartitionGuard, run_all
from trialshift.prediction.models import YieldModel, build_models, genotype_reduction_record
from trialshift.prediction.splits import (
    ECHO_FILENAME,
    SPLIT_FILENAME,
    TASKS_FILENAME,
    assign_partitions,
    make_grouped_split,
    require_definitions,
)
from trialshift.prediction.tasks import build_tasks

CONSTANT_PRED_TOL = 1e-6  # Mg/ha

RESTRICTED_NOTE = (
    "Record-level G2F plot rows (held-out predictions and failure cases). Redistribution-restricted: "
    "never copy to outputs/showcase/ or any public location. Aggregated environment-level tables are "
    "exported with manifests in the parent directory."
)


# ---------------------------------------------------------------------------- helpers

def clean(x: Any) -> Any:
    """JSON-safe copy: numpy scalars to python, NaN/inf to None."""
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, np.ndarray):
        return [clean(v) for v in x.tolist()]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        v = float(x)
        return v if math.isfinite(v) else None
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, (pd.Timestamp, datetime, date)):
        return x.isoformat()
    return x


def append_decision(md_path: Path, choice: str, alternatives: str, rationale: str, status: str,
                    stamp: str | None = None) -> str:
    """Append a row to the 'Decisions and assumptions' table (creates a small file if absent)."""
    md_path = Path(md_path)
    stamp = stamp or date.today().isoformat()
    cell = lambda s: " ".join(str(s).split()).replace("|", "\\|")  # noqa: E731
    text = md_path.read_text(encoding="utf-8") if md_path.exists() else (
        "# Decision log (smoke run)\n\n## Decisions and assumptions\n\n"
        "| id | date | choice | alternatives considered | rationale | review status |\n"
        "|----|------|--------|-------------------------|-----------|---------------|\n")
    lines = text.split("\n")
    ids = [int(m.group(1)) for l in lines if (m := re.match(r"\| D-(\d+) ", l))]
    new_id = f"D-{(max(ids) if ids else 0) + 1:03d}"
    row = f"| {new_id} | {stamp} | {cell(choice)} | {cell(alternatives)} | {cell(rationale)} | {cell(status)} |"
    last = max((i for i, l in enumerate(lines) if re.match(r"\| D-\d+ ", l)), default=None)
    if last is None:
        sep = next(i for i, l in enumerate(lines) if l.startswith("|---") or l.startswith("|----"))
        last = sep
    lines.insert(last + 1, row)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    return new_id


def _check_text(text: str) -> str:
    return enforce_wording(text, "PREDICTED", retrospective=True)


def _fitted_params(m: YieldModel, f: pd.DataFrame, g: pd.DataFrame | None, train_index: pd.Index) -> dict[str, np.ndarray]:
    """Numeric fitted state used by the invariance check (a dict is flattened by run_all)."""
    d: dict[str, np.ndarray] = {}
    if hasattr(m, "_env_mean"):
        d.update(env_mean=m._env_mean, env_std=m._env_std, env_median=m._env_median)
    if hasattr(m, "reducer_"):
        d.update(geno_mean=m.reducer_.mean_, svd_components=m.reducer_.svd_.components_)
    if m.kind == "ridge" and hasattr(m, "est_"):
        d.update(coef=m.est_.coef_, intercept=np.atleast_1d(m.est_.intercept_))
    d["train_pred_sample"] = m.predict(f, g, train_index[:2000])
    return d


def make_fit_fn(model: YieldModel, frame: pd.DataFrame, genotype: pd.DataFrame | None, env_cols: list[str],
                target: str, hybrid_col: str, train_index: pd.Index, test_index: pd.Index) -> Callable:
    """Full fitting procedure for the invariance check.

    The test records it is handed (original or perturbed) are written into a copy of the frame,
    and for a perturbed call the genotype rows of test-only hybrids are shifted too. Fitting
    uses ``train_index`` only, so any dependence on test records shows up as changed parameters.
    """
    train_h = set(frame.loc[train_index, hybrid_col])
    test_only = pd.Index(sorted(set(frame.loc[test_index, hybrid_col]) - train_h))
    test_only = test_only.intersection(genotype.index) if genotype is not None else test_only

    def fit_fn(X_train, y_train, X_test, y_test):
        f2 = frame.copy()
        f2.loc[X_test.index, env_cols] = X_test[env_cols].to_numpy()
        f2.loc[y_test.index, target] = y_test.to_numpy()
        perturbed = not np.array_equal(y_test.to_numpy(), frame.loc[y_test.index, target].to_numpy())
        g2 = genotype
        if perturbed and genotype is not None and len(test_only):
            g2 = genotype.copy()
            g2.loc[test_only] = g2.loc[test_only].to_numpy() + np.float32(1000.0)
        m = copy.deepcopy(model).fit(f2, g2, X_train.index)
        return _fitted_params(m, f2, g2, X_train.index)

    return fit_fn


def _evaluate(frame, task_test_index, pred: pd.Series, y: pd.Series, half: float, ly: str):
    ti = pd.Index(task_test_index)
    yt, yp = y.loc[ti].to_numpy(float), pred.loc[ti].to_numpy(float)
    lo, hi = M.conformal_intervals(yp, half)
    cov = M.prediction_interval_coverage(yt, lo, hi)
    df = pd.DataFrame({"env": frame.loc[ti, ly].to_numpy(), "y_true": yt, "y_pred": yp})
    env_rows, rhos, tops = [], [], []
    n_included = n_excluded = n_undefined = 0
    for env, g in df.groupby("env", sort=True):
        env_rows.append({"env": env, "n": int(len(g)), "mean_y_true": float(g.y_true.mean()),
                         "mean_y_pred": float(g.y_pred.mean()), "mae": M.mae(g.y_true, g.y_pred)})
        rk = M.rank_and_topk(g)
        if rk is None:
            n_excluded += 1
            continue
        n_included += 1
        # Identical feature rows can differ by float rounding in BLAS; below 1e-6 Mg/ha counts as constant.
        constant_pred = float(np.ptp(g.y_pred.to_numpy())) <= CONSTANT_PRED_TOL
        if constant_pred or math.isnan(rk["spearman"]):
            n_undefined += 1
            continue
        rhos.append(rk["spearman"])
        tops.append(rk["topk_precision"])
    env_mae = np.array([r["mae"] for r in env_rows], float)
    out = {
        "n_test": int(len(ti)), "n_test_envs": int(len(env_rows)),
        "mae": M.mae(yt, yp), "rmse": M.rmse(yt, yp), "r2": M.r2_or_undefined(yt, yp),
        "mae_per_env_mean": float(env_mae.mean()) if len(env_mae) else None,
        "mae_per_env_std": float(env_mae.std(ddof=1)) if len(env_mae) > 1 else None,
        "spearman_within_env_mean": float(np.mean(rhos)) if rhos else None,
        "spearman_within_env_median": float(np.median(rhos)) if rhos else None,
        "topk_precision_mean": float(np.mean(tops)) if tops else None,
        "n_envs_rank_included": n_included, "n_envs_excluded_lt10_records": n_excluded,
        "n_envs_rank_undefined": n_undefined,
        "conformal_target_coverage": M.TARGET_COVERAGE, "conformal_halfwidth": float(half),
        "interval_empirical_coverage": cov, "interval_calibrated": bool(M.is_calibrated(cov)),
        "mean_interval_width": float(2 * half),
        "folds_used": False, "n_folds": 0, "fold_mean": None, "fold_std": None,
    }
    return out, env_rows, df


def _limitations(info: Mapping[str, Any], demo: bool, hgb_iter: Any) -> list[str]:
    w = info.get("weather", {})
    out = [
        "Models labeled 'uses Retrospective_Features' take realized growing-season weather (planting date to "
        "30 September, Daymet monthly values) as input. Their results describe retrospective prediction on "
        "past seasons and cannot be produced before the season is known.",
        "One random grouped split (whole location-years, 60/20/20) and one most-recent-year holdout are "
        "evaluated. No repeated folds are used, so per-fold mean and standard deviation are not reported; "
        "small differences between models may be within split-to-split variation.",
        "Hyperparameters are fixed in configs/prediction.yaml (HistGradientBoosting max_iter "
        f"{hgb_iter}, early stopping off); nothing was tuned on test data and the tune partition is used "
        "only to calibrate the conformal intervals.",
        "The public G2F network covers a limited set of sites in the United States; results do not "
        "describe other regions, other crops or private breeding programs.",
        f"{info.get('hybrids_without_genotype', 0)} hybrids ({info.get('records_without_genotype', 0)} "
        "records) have no genotype row. Genotype-based models give them zero principal-component "
        "values (the training mean), so on those records they rely on environment information only.",
        f"{info.get('envs_total', 0) - w.get('envs_with_covariates', 0)} of {info.get('envs_total', 0)} environments "
        "have no weather covariates (no coordinates or incomplete season coverage); missing environment values are "
        "replaced by the training median inside each model (no imputation outside the training fit).",
        "Soil tests exist for part of the environments and their timing relative to planting is not "
        "confirmed. Precipitation totals are not soil water status.",
        "Within-environment rank metrics (Spearman, top-k) are undefined for models without genotype "
        "information because their predictions are constant inside an environment.",
        "Split-conformal intervals are calibrated on the tune partition; coverage on a test partition "
        "from a different year can deviate, which the calibrated flag reports.",
        "Held-out predictions and failure cases are plot-level G2F records and stay under "
        "outputs/prediction/restricted/; exported tables are aggregated to environment level.",
        "The benchmark reports model skill only. It does not recommend hybrids or varieties, and rank "
        "metrics are evaluation statistics, not selections.",
        "The 2024 competition labels are excluded; the final test partitions are drawn from 2014-2023.",
    ]
    if demo:
        out.append("DEMO fixture: every number is invented and illustrative.")
    return [_check_text(t) for t in out]


# ---------------------------------------------------------------------------- main

def run_benchmark(
    frame: pd.DataFrame,
    genotype: pd.DataFrame,
    env_cols: list[str],
    cfg: dict,
    out_dir: Path,
    record: Any,
    *,
    demo: bool,
    decision_md: Path,
    data_info: Mapping[str, Any],
    say: Callable[[str], None] = print,
    source_note: str = "",
) -> dict[str, Any]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cols = cfg["split"]["columns"]
    target, hy, ly = cfg["target"], cols["hybrid"], cols["location_year"]
    check_cols = [ly, hy, cols["plot"], *env_cols]

    # 1. Split_Definition and task definitions first.
    sd = make_grouped_split(frame, cfg["split"]["group_key"], cfg, out_dir)
    tasks, task_doc = build_tasks(frame, sd, cfg, out_dir)
    require_definitions(out_dir)
    for fn in (SPLIT_FILENAME, ECHO_FILENAME, TASKS_FILENAME):
        record.add_output(out_dir / fn)
    record.notes["split_id"] = sd.split_id
    record.write()
    partitions = ["primary"] + (["future_like"] if sd.future_like is not None else [])
    by_part = {p: {t.name: t for t in tasks if t.partition == p} for p in partitions}
    for p in partitions:
        counts = {n: len(getattr(sd.spec(p), f"{n}_groups")) for n in ("train", "tune", "test")}
        say(f"partition {p}: groups {counts}; records train/tune/test = "
            f"{sd.spec(p).n_train}/{sd.spec(p).n_tune}/{sd.spec(p).n_test}")
    for s in task_doc["skipped"]:
        say(f"task skipped: {s}")

    # 2. Models, then the decision records (before any test evaluation).
    models, skipped_models = build_models(cfg, frame, env_cols, genotype, target)
    say(f"models: {[m.name for m in models]}; skipped: {skipped_models}")
    prim_train = assign_partitions(frame, sd, "primary") == "train"
    train_h = frame.loc[prim_train, hy]
    n_train_hybrids = int(train_h[train_h.isin(genotype.index)].nunique())
    gr = genotype_reduction_record(cfg, int(genotype.shape[1]), n_train_hybrids, sd.split_id)
    stamp = date.today().isoformat()
    d1 = append_decision(
        decision_md,
        f"Genotype reduction for genomic models: centered TruncatedSVD, {gr['n_components_effective']} components "
        f"(requested {gr['n_components_requested']}) fitted on hybrid-level SNP rows of training hybrids only "
        f"(primary split: {n_train_hybrids} training hybrids with genotype, {gr['n_snps']} SNPs); refit inside each "
        "training partition; missing SNPs set to the training mean; hybrids without genotype get zero components.",
        "PCA on plot-level rows; genomic ridge on all SNPs; no reduction.",
        "Hybrid-level SVD keeps memory small (float32) and keeps the fit free of test-partition information. "
        f"Split {sd.split_id}, run {record.run_id}. Recorded before any test evaluation.",
        "recorded before test evaluation; PENDING REVIEW", stamp)
    d2 = append_decision(
        decision_md,
        "Prediction protocol: no hyperparameter tuning (values fixed in configs/prediction.yaml, HistGradientBoosting "
        f"max_iter {cfg['models']['hist_gradient_boosting'].get('max_iter')}); the tune partition calibrates split-conformal 80% "
        "intervals only; test partition read once per model after tuning is frozen; environment features = Daymet "
        "season covariates (retrospective) + soil tests + planting day of year; site code, latitude and longitude are not "
        "features; baseline = ridge.",
        "Small grid on the tune partition; repeated grouped folds; G2F EC covariates (optional, not used).",
        "A fixed configuration avoids selection effects on a single split and keeps the benchmark comparison "
        f"simple. Run {record.run_id}. Recorded before any test evaluation.",
        "recorded before test evaluation; PENDING REVIEW", stamp)
    record.notes["genotype_reduction"] = {**gr, "decision_log_id": d1}
    record.notes["protocol_decision_id"] = d2
    record.write()
    say(f"decision log entries {d1}, {d2} written before test evaluation")

    # 3. Fit / calibrate / freeze / read test once / leakage checks.
    metric_rows: list[dict[str, Any]] = []
    env_pred_rows: list[dict[str, Any]] = []
    restricted_fail: list[pd.DataFrame] = []
    pred_wide: dict[str, pd.DataFrame] = {}
    timing: dict[str, float] = {}
    for p in partitions:
        part = assign_partitions(frame, sd, p)
        train_idx, tune_idx, test_idx = (frame.index[part == k] for k in ("train", "tune", "test"))
        wide = pd.DataFrame({ly: frame.loc[test_idx, ly], hy: frame.loc[test_idx, hy],
                             "y_true": frame.loc[test_idx, target]})
        for model in models:
            key = f"{p}:{model.name}"
            t0 = time.time()
            m = copy.deepcopy(model).fit(frame, genotype, train_idx)
            half = M.fit_conformal_halfwidth(frame.loc[tune_idx, target].to_numpy(),
                                             m.predict(frame, genotype, tune_idx))
            guard = TestPartitionGuard(key)
            guard.freeze_tuning()

            def loader():
                return (frame.loc[test_idx, check_cols], frame.loc[test_idx, target],
                        pd.Series(m.predict(frame, genotype, test_idx), index=test_idx))

            X_test, y_test, pred = guard.read_test(loader)
            X_train, y_train = frame.loc[train_idx, check_cols], frame.loc[train_idx, target]
            fit_fn = make_fit_fn(model, frame, genotype, env_cols, target, hy, train_idx, test_idx)
            results = run_all(record, sd, frame, X_train, y_train, X_test, y_test, fit_fn=fit_fn,
                              partition=p, model_id=key)  # raises LeakageCheckFailed: no metrics
            record.write()
            wide[f"pred_{model.name}"] = pred
            n_missing_g = int((~frame.loc[test_idx, hy].isin(genotype.index)).sum()) if model.uses_genotype else 0
            for tname, task in by_part[p].items():
                if task.n_test == 0:
                    continue
                ev, env_rows, df = _evaluate(frame, task.test_index, pred, y_test, half, ly)
                ev["n_test_hybrids"] = int(task.n_test_hybrids)
                ev["n_test_records_without_genotype"] = (
                    int((~frame.loc[task.test_index, hy].isin(genotype.index)).sum()) if model.uses_genotype else 0)
                row = {"partition": p, "task": tname, "model": model.name, "role": model.role,
                       "ablation_of": model.ablation_of,
                       "feature_information_label": model.feature_information_label,
                       "n_train": int(len(train_idx)), "n_tune": int(len(tune_idx)), **ev,
                       "leakage_checks_passed": all(r.passed for r in results)}
                metric_rows.append(row)
                for r in env_rows:
                    env_pred_rows.append({"partition": p, "task": tname, "model": model.name,
                                          "environment": r["env"], "n_records": r["n"],
                                          "mean_y_true": r["mean_y_true"], "mean_y_pred": r["mean_y_pred"],
                                          "mae": r["mae"]})
                tf = M.top_failures(pd.DataFrame(
                    {ly: frame.loc[task.test_index, ly], hy: frame.loc[task.test_index, hy],
                     "y_true": df["y_true"].to_numpy(), "y_pred": df["y_pred"].to_numpy()},
                    index=pd.Index(task.test_index)))
                tf.insert(0, "model", model.name)
                tf.insert(0, "task", tname)
                tf.insert(0, "partition", p)
                restricted_fail.append(tf)
            timing[key] = round(time.time() - t0, 1)
            say(f"[{key}] done in {timing[key]}s; leakage checks passed; "
                + "; ".join(f"{r['task']}: MAE {r['mae']:.4f} RMSE {r['rmse']:.4f}" for r in metric_rows[-2:]
                            if r['model'] == model.name and r['partition'] == p))
        pred_wide[p] = wide
    record.notes["model_seconds"] = timing

    # 4. Derived comparisons (reported unchanged, including negative results).
    mdf = pd.DataFrame(metric_rows)
    comps: list[dict[str, Any]] = []
    for (p, t), g in mdf.groupby(["partition", "task"]):
        base = g[g.role == "baseline"]
        b = base.iloc[0] if len(base) else None
        for _, r in g.iterrows():
            if b is not None and r.role != "baseline":
                comps.append({"partition": p, "task": t, "model": r.model, "versus": b.model, "kind": "baseline",
                              "delta_mae": r.mae - b.mae, "delta_rmse": r.rmse - b.rmse,
                              "better_than_baseline_mae": bool(r.mae < b.mae),
                              "better_than_baseline_rmse": bool(r.rmse < b.rmse)})
            if r.role == "ablation":
                full = g[g.model == r.ablation_of]
                if len(full):
                    f0 = full.iloc[0]
                    comps.append({"partition": p, "task": t, "model": r.model, "versus": f0.model, "kind": "ablation",
                                  "delta_mae": r.mae - f0.mae, "delta_rmse": r.rmse - f0.rmse,
                                  "better_than_baseline_mae": None, "better_than_baseline_rmse": None})
    base_mae = {(r.partition, r.task): r.mae for r in mdf[mdf.role == "baseline"].itertuples()}
    mdf["delta_mae_vs_baseline"] = [r.mae - base_mae[(r.partition, r.task)] if (r.partition, r.task) in base_mae else None
                                    for r in mdf.itertuples()]
    metric_rows = mdf.astype(object).where(mdf.notna(), None).to_dict("records")

    # 5. Restricted record-level files, then manifested aggregate exports.
    rdir = out_dir / "restricted"
    rdir.mkdir(parents=True, exist_ok=True)
    (rdir / "README.txt").write_text(RESTRICTED_NOTE + "\n", encoding="utf-8")
    fails = pd.concat(restricted_fail, ignore_index=True)
    fails.to_csv(rdir / "failure_cases_record_level.csv", index=True, index_label="record_position", encoding="utf-8")
    for p, w in pred_wide.items():
        w.to_csv(rdir / f"held_out_predictions_{p}_record_level.csv", index=True, index_label="record_position",
                 encoding="utf-8")

    env_df = pd.DataFrame(env_pred_rows)
    fail_env = (env_df.sort_values(["partition", "task", "model", "mae"], ascending=[True, True, True, False])
                .groupby(["partition", "task", "model"], sort=False).head(M.MAX_FAILURES)
                .assign(rank_by_mae=lambda d: d.groupby(["partition", "task", "model"], sort=False).cumcount() + 1))
    hgb_iter = cfg["models"]["hist_gradient_boosting"].get("max_iter")
    lims = _limitations(data_info, demo, hgb_iter)
    lim_text = " ".join(lims)
    assumptions = _check_text(
        "Retrospective prediction of plot yield (Mg/ha) from realized growing-season weather, soil tests, planting "
        "day and hybrid genotype components. Models marked 'uses Retrospective_Features' depend on realized weather. "
        "Grouped splits by whole location-year; fixed hyperparameters; split-conformal 80% intervals from the tune "
        "partition.")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    primary_n = int(sd.primary.n_test)

    def mf(sample, extra_lim=""):
        return Manifest(
            run_id=record.run_id, generated_at=now,
            source=source_note, data_version="G2F GxE competition training release 2014-2023 (CyVerse DOI 10.25739/78mn-4394); "
                                              "Daymet V4 R1 monthly values" if not demo else "DEMO fixture (invented values)",
            evidence_type="PREDICTED", units="Mg/ha (yield); MAE and RMSE in Mg/ha", scenario=None,
            period="2014-2023 (retrospective)" if not demo else "DEMO years", split=sd.split_id,
            sample_size=sample, assumptions=assumptions, limitations=_check_text((lim_text + " " + extra_lim).strip()),
            status="computed")

    writer = ExportWriter(Path(record.output_dir))
    written: dict[str, str] = {}

    def put(name: str, data: Any, sample: int | None, is_metric: bool, extra: str = "") -> None:
        dp, mp = writer.write(data, mf(sample, extra), out_dir / name, is_metric=is_metric, is_demo=demo)
        record.add_output(dp)
        record.add_output(mp)
        written[name] = str(dp)

    metrics_clean = clean(metric_rows)
    put("metrics.json", metrics_clean, primary_n, True)
    put("metrics.csv", [{k: ("" if v is None else v) for k, v in r.items()} for r in metrics_clean], primary_n, True)
    put("model_descriptions.json", clean([{**m.describe(), "n_env_features": len(m.env_cols) if m.uses_env else 0}
                                          for m in models] + [{"skipped": skipped_models}]), None, False)
    spec_meta = {}
    for p in partitions:
        s = sd.spec(p)
        part = assign_partitions(frame, sd, p)
        tr_h = set(frame.loc[part == "train", hy])
        spec_meta[p] = {"n_groups": {k: len(getattr(s, f"{k}_groups")) for k in ("train", "tune", "test")},
                        "n_records": {"train": s.n_train, "tune": s.n_tune, "test": s.n_test},
                        "holdout_years": s.holdout_years,
                        "test_years": sorted(int(y) for y in frame.loc[part == "test", cols["year"]].unique()),
                        "n_test_hybrids": int(frame.loc[part == "test", hy].nunique()),
                        "n_test_hybrids_not_in_train": int(len(set(frame.loc[part == "test", hy]) - tr_h))}
    put("split_metadata.json", clean({"split_id": sd.split_id, "group_key": sd.group_key_type, "seed": sd.seed,
                                      "created_at": sd.created_at, "fractions": sd.fractions,
                                      "future_like_skipped_reason": sd.future_like_skipped_reason,
                                      "partitions": spec_meta, "tasks": task_doc["tasks"],
                                      "skipped_tasks": task_doc["skipped"],
                                      "excluded": "2024 test labels (never read)"}), None, False)
    put("env_level_predictions.csv", clean(env_df.to_dict("records")), primary_n, True)
    put("env_level_failure_cases.csv", clean(fail_env.to_dict("records")), primary_n, True)
    put("comparisons.json", clean(comps), primary_n, True)
    put("leakage_checks.json", clean(record.notes.get("leakage_checks", {})), None, False)
    put("limitations.json", lims, None, False)
    record.write()
    return {"metrics": metric_rows, "comparisons": comps, "split": sd, "task_doc": task_doc, "models": models,
            "skipped_models": skipped_models, "written": written, "decision_ids": [d1, d2], "timing": timing,
            "partitions": spec_meta}
