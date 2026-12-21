"""Model-level validation summary for the website (Phase 3 owner decision, 2026-12-21).

Reads the final validation run's repeated-fold, rolling-year and leave-location-out metrics and its
decision-rule table, and writes ONE aggregate table, ``validation_model_summary.csv``, with its manifest into
the same run folder. One row per validation design and model. No environment, site or location-year rows.
Nothing is refitted. Usage: python scripts/build_validation_summary.py [--run RUN_ID]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUN = "6fa8ee86-d49d-491b-be3a-61af81809a03-61f2e9e-dirty"
MAIN = ("ridge", "genomic_ridge", "hgb")
OUT = "validation_model_summary.csv"
COLUMNS = ["design", "unit_kind", "model", "role", "n_units", "mean_mae_plot_weighted", "mean_mae_equal_environment",
           "units_lower_mae_than_ridge", "units_lowest_mae_of_main_models", "mean_diff_vs_ridge_plot_weighted",
           "ci_low_plot_weighted", "ci_high_plot_weighted", "decision_verdict_plot_weighted", "mean_env_wins_vs_ridge"]


def _units(df: pd.DataFrame, unit: str, mae: str, eq: str, design: str, kind: str, wins: str) -> pd.DataFrame:
    wide = df.pivot_table(index=unit, columns="model", values=mae)
    best = wide[list(MAIN)].idxmin(axis=1).value_counts()
    rows = []
    for model, g in df.groupby("model", sort=False):
        lower = int((wide[model] < wide["ridge"]).sum()) if model != "ridge" else None
        rows.append({
            "design": design, "unit_kind": kind, "model": model, "role": g["role"].iloc[0], "n_units": int(g[unit].nunique()),
            "mean_mae_plot_weighted": g[mae].mean(), "mean_mae_equal_environment": g[eq].mean(),
            "units_lower_mae_than_ridge": lower,
            "units_lowest_mae_of_main_models": int(best.get(model, 0)) if model in MAIN else None,
            "mean_env_wins_vs_ridge": (g[wins].sum() / g["n_envs_compared"].sum()
                                       if wins in g and g[wins].notna().any() else None),
        })
    return pd.DataFrame(rows)


def build(run_dir: Path) -> pd.DataFrame:
    rep = pd.read_csv(run_dir / "repeated_cv_metrics.csv")
    rol = pd.read_csv(run_dir / "rolling_year_metrics.csv")
    llo = pd.read_csv(run_dir / "leave_location_out_metrics.csv")
    rule = pd.read_csv(run_dir / "validation_decision_rule.csv")
    parts = [
        _units(rep, "repetition", "mae_plot_pooled", "mae_equal_env", "repeated_grouped_splits", "repetition", "wins_vs_ridge"),
        _units(rol.rename(columns={"wins_vs_baseline": "wins_vs_ridge"}), "test_year", "mae_plot_weighted",
               "mae_equal_environment", "rolling_years", "year", "wins_vs_ridge"),
        _units(llo.rename(columns={"env_wins_vs_baseline": "wins_vs_ridge", "env_compared_vs_baseline": "n_envs_compared"}),
               "site", "mae", "mae_per_env_mean", "leave_location_out", "held-out location", "wins_vs_ridge"),
    ]
    out = pd.concat(parts, ignore_index=True)
    names = {"repeated_cv": "repeated_grouped_splits", "leave_location_out": "leave_location_out"}
    pw = rule[rule["weighting"] == "plot_weighted"]
    for _, r in pw.iterrows():
        if r["analysis"] not in names:
            continue
        m = (out["design"] == names[r["analysis"]]) & (out["model"] == r["model"])
        out.loc[m, ["mean_diff_vs_ridge_plot_weighted", "ci_low_plot_weighted", "ci_high_plot_weighted",
                    "decision_verdict_plot_weighted"]] = [r["mean_diff"], r["ci_low"], r["ci_high"], r["verdict"]]
    for c in COLUMNS:
        if c not in out:
            out[c] = None
    out = out[COLUMNS]
    for c in ("mean_mae_plot_weighted", "mean_mae_equal_environment", "mean_diff_vs_ridge_plot_weighted",
              "ci_low_plot_weighted", "ci_high_plot_weighted", "mean_env_wins_vs_ridge"):
        out[c] = pd.to_numeric(out[c]).round(6)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", default=DEFAULT_RUN)
    args = ap.parse_args(argv)
    run_dir = ROOT / "outputs" / "revision" / args.run
    out = build(run_dir)
    csv_path = run_dir / OUT
    csv_path.write_bytes(out.to_csv(index=False, lineterminator="\n").encode("utf-8"))
    man = json.loads((run_dir / "validation_decision_rule.manifest.json").read_text(encoding="utf-8"))
    man["assumptions"] = (man["assumptions"] + " Derived by scripts/build_validation_summary.py from this run's "
                          "repeated_cv_metrics, rolling_year_metrics, leave_location_out_metrics and validation_decision_rule. "
                          "One row per design and model; no environment or location rows. The original grouped split is "
                          "not part of this table.")
    man["sample_size"] = int(len(out))
    man["split"] = "repeated grouped splits (10), rolling years (3), leave-location-out (34 sites)"
    (run_dir / OUT.replace(".csv", ".manifest.json")).write_bytes(
        (json.dumps(man, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    print(f"wrote {csv_path}: {len(out)} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
