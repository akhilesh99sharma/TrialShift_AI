"""Run the Phase 3 validation analyses in ONE Revision_Run (task 19.27, with the A5 part of 19.26).

Order, sequential and with nothing else running: rolling years (21 fits), repeated folds (70 fits),
leave-location-out (3 main models x stable sites), then hybrid ranking (A7) and climate distance against
error (A5) on the out-of-fold predictions already in memory (no new fits). Every analysis is projected with
the compute ledger first. The limit comes from ``configs/revision.yaml`` (13, D-049). Each analysis is gated
alone and the running total is gated as well; a halt is raised and reported, never bypassed.
Out-of-fold predictions stay in memory and are never exported. Exports are aggregate only.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd

from trialshift.prediction import climate_distance_error as CD
from trialshift.prediction import data as D
from trialshift.prediction import hybrid_ranking as HR
from trialshift.prediction import leave_location_out as LL
from trialshift.prediction import repeated_cv as RC
from trialshift.prediction import rolling_years as RY
from trialshift.prediction import validation_analyses as V
from trialshift.prediction.models import build_models
from trialshift.revision.compute_ledger import GATE_OPTIONS, GATE_PREFIX, ComputePlan
from trialshift.revision.phase3_common import Phase3Run, assert_no_2024

ROOT = Path(__file__).resolve().parents[3]
EXPECTED_RAW_CODES, EXPECTED_SITES = 45, 34
FIT_OVERHEAD_SECONDS = 60.0  # projected load and split time added to each fitted analysis


def run_validation(root: Optional[Path] = None, plan: Optional[Path] = None, n_boot: int = 4000):
    root = Path(root) if root else ROOT
    if plan is None:
        plan = next(root.glob("outputs/revision/a9c487da-*/analysis_plan.md"))
    with Phase3Run.start(root, "phase3-validation", plan) as pr:
        say = V.log_say(pr)
        spent = {"ratio": 0.0}

        def stage(name: str, fits: int, overhead: float, fn):
            ratio = pr.project(ComputePlan(name, fits=fits, overhead_seconds=overhead))
            say(f"project {name}: {fits} fits, ratio {ratio:.2f}; spent so far {spent['ratio']:.2f} of {pr.ledger.limit:g}")
            if spent["ratio"] + ratio > pr.ledger.limit:
                gid = f"{GATE_PREFIX}-total-{name}"
                pr.halted_gate = gid
                pr.ledger.entries[name].halted = True
                pr.ledger.gate.halt(gid, list(GATE_OPTIONS),
                                    f"Phase 3 validation: running total {spent['ratio']:.2f} plus projected {ratio:.2f} for "
                                    f"'{name}' exceeds the limit of {pr.ledger.limit:g} times. The analysis is halted.")
            say(f"start {name}")
            with pr.measure(name, fits):
                out = fn()
            e = pr.ledger.entries[name]
            spent["ratio"] += e.ratio_measured
            say(f"done {name}: {e.wall_seconds_measured:.0f} s, ratio {e.ratio_measured:.2f}; total {spent['ratio']:.2f}")
            return out

        def load():
            r = pr.load_prediction_inputs()
            trait = pd.read_parquet(root / "data" / "processed" / "g2f_trait_train.parquet",
                                    columns=["Env", "Year", "Field_Location", "Hybrid", "Yield_Mg_ha", *HR.DESIGN_COLUMNS])
            assert_no_2024(trait, "Year")
            envs = pd.read_parquet(D.input_paths(root)["environments"], columns=["Env", "lat", "lon"])
            return r, trait, envs

        (frame, geno, env_cols, info, cfg), trait, envs = stage("load_inputs", 0, 0.0, load)
        models, _skipped = build_models(cfg, frame, env_cols, geno, cfg["target"])
        main3 = [m for m in models if m.name in V.MAIN_MODELS]
        say(f"models {[m.name for m in models]}; main {[m.name for m in main3]}")
        store = V.OOFStore(frame, cfg)

        roll = stage("rolling_years", RY.projected_fits(len(models)), FIT_OVERHEAD_SECONDS,
                     lambda: RY.run_rolling_years(frame, geno, env_cols, cfg, models=models, collect=store, say=say))
        rep = stage("repeated_cv", RC.projected_fits(len(models)), FIT_OVERHEAD_SECONDS,
                    lambda: RC.run_repeated_cv(frame, geno, env_cols, cfg, collect=store, say=say))

        coords = LL.coords_for_codes(frame, envs, cfg, env_id_col="Env")
        site_map = LL.derive_site_map(sorted(frame[cfg["split"]["columns"]["location"]].astype(str).unique()), coords)
        if (site_map.n_codes, site_map.n_sites) != (EXPECTED_RAW_CODES, EXPECTED_SITES):
            raise ValueError(f"expected {EXPECTED_RAW_CODES} codes and {EXPECTED_SITES} sites, got "
                             f"{site_map.n_codes} and {site_map.n_sites}")
        lloo = stage("leave_location_out", LL.projected_fits(site_map.n_sites, len(main3)), FIT_OVERHEAD_SECONDS,
                     lambda: LL.run_leave_location_out(frame, geno, env_cols, cfg, site_map, models=main3,
                                                       collect=store, say=say))

        rep_tags, roll_tags, ll_tags = store.tags("rep"), store.tags("rolling_"), store.tags("lloo:")
        groups = {**{t: [t] for t in rep_tags}, **{t: [t] for t in roll_tags}, "leave_location_out": ll_tags}

        def ranking():
            return {name: V.rank_group(name, tags, store, trait, geno.index, n_boot=n_boot) for name, tags in groups.items()}
        ranked = stage("hybrid_ranking", 0, 100.0, ranking)

        pref = cfg["features"]["weather_prefix"]
        climate_cols = [c for c in env_cols if c.startswith(pref)]
        env_tab = CD.environment_table(frame, env_cols, envs, cfg["split"]["columns"])

        def a5():
            g = {**{t: [t] for t in rep_tags}, "leave_location_out": ll_tags}
            return {name: V.a5_group(name, tags, store, env_tab, climate_cols) for name, tags in g.items()}
        a5res = stage("climate_distance_error", 0, CD.OVERHEAD_SECONDS, a5)

        # ---- tables (aggregates only)
        fm = lloo.fold_metrics
        envm = lloo.env_metrics.rename(columns={"env": "environment"})
        env_ll = V.env_long(envm, "leave_location_out", "pooled_all_sites", n_col="n_records")
        rep_long = pd.DataFrame({
            "analysis": "repeated_cv", "unit": "rep" + rep["repetition"].astype(int).map("{:02d}".format),
            "model": rep["model"], "n_envs": rep["n_test_envs"], "mae_plot_weighted": rep["mae_plot_pooled"],
            "mae_equal_environment": rep["mae_equal_env"], "wins_vs_ridge": rep["wins_vs_ridge"],
            "n_envs_compared": rep["n_envs_compared"]})
        rm = pd.DataFrame(roll["metrics"])
        roll_long = pd.DataFrame({
            "analysis": "rolling_years", "unit": rm["fold"], "model": rm["model"], "n_envs": rm["n_test_envs"],
            "mae_plot_weighted": rm["mae_plot_weighted"], "mae_equal_environment": rm["mae_equal_environment"],
            "wins_vs_ridge": rm["wins_vs_baseline"], "n_envs_compared": rm["n_envs_compared"]})
        env_preds = pd.read_csv(root / "outputs" / "prediction" / "env_level_predictions.csv")
        long = pd.concat([V.original_reference(env_preds), roll_long, rep_long,
                          V.mean_over_units(rep_long, "repeated_cv", "mean_over_10_repetitions"), env_ll],
                         ignore_index=True)
        weighting = V.weighting_table(long)
        per_site = pd.DataFrame({"unit": fm["site"], "model": fm["model"], "mae_plot_weighted": fm["mae"],
                                 "mae_equal_environment": fm["mae_per_env_mean"]})
        per_rep = pd.DataFrame({"unit": rep["repetition"], "model": rep["model"], "mae_plot_weighted": rep["mae_plot_pooled"],
                                "mae_equal_environment": rep["mae_equal_env"]})
        decision = pd.concat([V.decision_rows("repeated_cv", "repetition", per_rep),
                              V.decision_rows("leave_location_out", "held-out site", per_site),
                              V.rolling_rows(rm)], ignore_index=True)

        common = dict(period="2014-2023 location-years",
                      assumptions=("Fixed hyperparameters of the original run, nothing tuned. Every split passed the leakage "
                                   "checks. Out-of-fold predictions were kept in memory and are not exported."),
                      limitations=("Retrospective validation; 2024 labels excluded. Plot-weighted and equal-environment "
                                   "results are shown side by side."))
        W = lambda data, name, label="PREDICTED", **kw: pr.write(data, name, [label], **{**common, **kw})  # noqa: E731
        W(rep, "repeated_cv_metrics.csv", units="Mg/ha (MAE, RMSE); fraction (coverage)", split="repeated grouped folds, seeds 301-310")
        W(fm, "leave_location_out_metrics.csv", units="Mg/ha (MAE, RMSE); fraction (coverage)", split="leave-location-out, stable site ID")
        W(rm, "rolling_year_metrics.csv", units="Mg/ha (MAE, RMSE); fraction (coverage)", split="rolling years 2021-2023")
        W(weighting, "weighting_comparison.csv", units="Mg/ha", split="original, repeated, rolling, leave-location-out")
        W(decision, "validation_decision_rule.csv", units="Mg/ha", split="repeated, leave-location-out, rolling")
        W(V.selector_separation(), "selector_separation.csv", units="not applicable", split="not executed")
        W(lloo.site_map.report() | {"summary": lloo.summary(), "skipped_folds": lloo.skipped_folds,
                                    "skipped_models": lloo.skipped_models, "main_models_only": [m.name for m in main3]},
          "leave_location_out_summary.json", sample_size=int(lloo.summary()["n_folds"]), split="leave-location-out, stable site ID")

        r_by = pd.concat([r["by_env"] for r in ranked.values()], ignore_index=True)
        r_sum = pd.concat([r["summary"] for r in ranked.values()], ignore_index=True)
        r_cov = pd.concat([r["coverage"] for r in ranked.values()], ignore_index=True)
        design = HR.design_check(trait, r_by["environment"].unique())
        rep_sum = r_sum[r_sum["partition"].isin(rep_tags) & (r_sum["model"] != HR.BASELINE)]
        rules = HR.rules_json(design, {
            "counts": {k: v["counts"] for k, v in ranked.items()},
            "genotype_only_vs_full": {k: v["genotype_only_vs_full"] for k, v in ranked.items() if v["genotype_only_vs_full"]},
            "repeated_cv_ranking": {m: {"n_repetitions": int(len(g)),
                                        "n_better_than_baseline": int(g["decision"].str.startswith("ranks hybrids better").sum()),
                                        "mean_rho_minus_baseline": float(g["mean_rho_minus_baseline"].mean())}
                                    for m, g in rep_sum.groupby("model")},
            "leave_location_out_models": [c[5:] for c in V.RANK_MODELS if c[5:] in {m.name for m in main3}],
            "no_new_fits": True})
        W(r_by, "hybrid_ranking_by_env.csv", units="Spearman rho, precision (fraction)", split="repeated, rolling, leave-location-out")
        W(r_sum, "hybrid_ranking_summary.csv", units="Spearman rho, precision (fraction)", split="repeated, rolling, leave-location-out")
        W(r_cov, "coverage_width_by_env_year.csv", units="Mg/ha width; coverage fraction", split="repeated, rolling, leave-location-out")
        W(rules, "hybrid_ranking_rules.json", sample_size=len(ranked), split="repeated, rolling, leave-location-out")

        a5_tab = pd.concat([r["table"].drop(columns=["nearest_train_environment"]) for r in a5res.values()], ignore_index=True)
        a5_pair = pd.concat([r["paired"] for r in a5res.values()], ignore_index=True)
        a5_sum = {"task": "19.26 (plan A5) on repeated-fold and leave-location-out out-of-fold environments",
                  "climate_columns": climate_cols,
                  "standardization": "mean and std of the training environments of each fold only (complete weather only)",
                  "bootstrap": {"unit": "site", "draws": CD.N_BOOT, "seed": CD.BOOTSTRAP_SEED, "interval": "percentile 95%"},
                  "decision_rule": f"supported only if the clustered 95% interval excludes 0 and |rho| >= {CD.RHO_THRESHOLD}",
                  "repeated_cv": V.summarise_a5({k: v for k, v in a5res.items() if k in rep_tags}),
                  "leave_location_out": V.summarise_a5({"leave_location_out": a5res["leave_location_out"]}),
                  "no_new_fits": True}
        W(a5_tab, "climate_distance_vs_error_oof.csv", units="Mg/ha (MAE); standardized units; km", split="repeated, leave-location-out")
        W(V.association_rows(a5res), "climate_distance_association_oof.csv", units="Spearman rho", split="repeated, leave-location-out")
        W(a5_sum, "climate_distance_oof_summary.json", sample_size=int(len(a5_tab)), split="repeated, leave-location-out")
        W(a5_pair, "paired_uncertainty_oof.csv", units="Mg/ha", split="repeated, leave-location-out")
        ledger = pr.finish()
        say("finished; Revision_Run closed")
        return pr.run_id, ledger


if __name__ == "__main__":
    rid, led = run_validation()
    print(rid)
    print(json.dumps(led["entries"], indent=1, default=str))
