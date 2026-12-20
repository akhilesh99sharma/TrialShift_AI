"""Build integrated exports, publication figures and ``outputs/exports_index.json`` (task 12.1).

* Validates every manifest under the objective output folders against the schema (non-zero exit on any
  invalid one).
* Generates the missing Objective 2 figures and the manuscript tables / methods description through the
  FigureWriter and ExportWriter. Numbers are read from existing outputs only; nothing is recomputed.
* Excludes outputs/smoke/, any ``restricted/`` folder, DEMO artifacts and artifacts whose table header shows
  record-level (plot-level) content, and reports each exclusion with its reason.

Usage: python scripts/build_exports_index.py [--force] [--output-dir outputs]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from trialshift.export.evidence import EvidenceLabel, enforce_wording  # noqa: E402
from trialshift.export.figures import FigureWriter  # noqa: E402
from trialshift.export.manifest import Manifest, utc_now_iso, validate_manifest  # noqa: E402
from trialshift.export.writer import DEMO_LIMITATION, DEMO_MARK, ExportWriter  # noqa: E402
from trialshift.run_record import RunRecord, run_record_exists  # noqa: E402

OBJECTIVES = {"climate_gap": "objective_1_climate_gap", "prediction": "objective_2_prediction",
              "allocation": "objective_3_allocation", "exports": "integrated"}
RECORD_LEVEL_COLUMNS = {"plot", "plot_id", "record_id", "row_id", "sample_id", "hybrid", "hybrid_id",
                        "genotype", "y_true", "y_pred", "field_location_plot"}
ATTRIBUTION = ("Data: Genomes to Fields GxE competition 2014-2023 (CyVerse DOI 10.25739/78mn-4394), "
               "Daymet V4 R1. Analysis: TrialShift AI.")


def _is_restricted(p: Path) -> bool:
    return any(x.lower() == "restricted" for x in p.parts)


def _is_smoke(p: Path) -> bool:
    return any(x.lower() == "smoke" for x in p.parts)


def _read_manifest(p: Path) -> Dict[str, Any]:
    return json.loads(p.read_text(encoding="utf-8"))


def _manifest_for(src: Dict[str, Any], run_id: str, *, evidence: str, units: str, assumptions: str,
                  limitations: str, sample_size, split=None) -> Manifest:
    enforce_wording(assumptions + " " + limitations, evidence)
    return Manifest(run_id=run_id, generated_at=utc_now_iso(), source=src["source"], data_version=src["data_version"],
                    evidence_type=evidence, units=units, scenario=None, period=src["period"], split=split,
                    sample_size=sample_size, assumptions=assumptions, limitations=limitations, status="computed")


def _write_figure_manifest(m: Manifest, stub: Path) -> Path:
    errs = validate_manifest(m)
    if errs:
        raise SystemExit(f"figure manifest invalid for {stub.name}: {errs}")
    p = stub.with_name(stub.name + ".manifest.json")
    p.write_text(m.to_json() + "\n", encoding="utf-8")
    return p


def _caption(fig, text: str) -> None:
    fig.text(0.01, -0.02, text, fontsize=6.5, ha="left", va="top", wrap=True)


def figure_model_comparison(metrics: pd.DataFrame):
    parts = [("primary", "Random grouped split (primary)"), ("future_like", "2023 holdout")]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
    for ax, (part, title) in zip(axes, parts):
        d = metrics[metrics["partition"] == part].reset_index(drop=True)
        x = range(len(d))
        w = 0.38
        for k, (col, colr, lab) in enumerate((("mae", "#2166ac", "MAE"), ("rmse", "#b2182b", "RMSE"))):
            bars = ax.bar([i + (k - .5) * w for i in x], d[col], w, color=colr, label=lab, edgecolor="black", lw=.4)
            for b, role in zip(bars, d["role"]):
                if role == "ablation":
                    b.set_hatch("//")
        ax.set_xticks(list(x))
        ax.set_xticklabels([("[abl] " if r == "ablation" else "") + m.replace("_", " ")
                            for m, r in zip(d["model"], d["role"])], rotation=40, ha="right", fontsize=7)
        ax.set_title(f"{title}, n test environments = {int(d['n_test_envs'].iloc[0])}", fontsize=9)
        ax.grid(axis="y", alpha=.3, lw=.4)
    axes[0].set_ylabel("Error on test records (Mg/ha)")
    h, l = axes[0].get_legend_handles_labels()
    from matplotlib.patches import Patch
    h.append(Patch(facecolor="white", edgecolor="black", hatch="//"))
    l.append("ablation (hatched)")
    axes[0].legend(h, l, fontsize=7, loc="upper left")
    fig.suptitle("Objective 2: model comparison, MAE and RMSE by model\nEvidence: PREDICTED (retrospective, uses "
                 "Retrospective_Features)", fontsize=10)
    _caption(fig, "Caption: PREDICTED retrospective yield errors, Mg/ha, one split per partition; differences between "
                  "models can fall within split-to-split variation.\n" + ATTRIBUTION)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    return fig


def figure_calibration(metrics: pd.DataFrame):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    parts = [("primary", "Random grouped split (primary)"), ("future_like", "2023 holdout")]
    for ax, (part, title) in zip(axes, parts):
        d = metrics[metrics["partition"] == part].reset_index(drop=True)
        target = float(d["conformal_target_coverage"].iloc[0])
        colors = ["#d95f02" if r == "ablation" else "#1b7837" for r in d["role"]]
        marks = ["o" if c else "X" for c in d["interval_calibrated"]]
        for i, (v, c, mk) in enumerate(zip(d["interval_empirical_coverage"], colors, marks)):
            ax.scatter(i, v, color=c, marker=mk, s=45, zorder=3)
        ax.axhline(target, color="black", ls="--", lw=1, label=f"target coverage {target:g}")
        ax.set_xticks(range(len(d)))
        ax.set_xticklabels([("[abl] " if r == "ablation" else "") + m.replace("_", " ")
                            for m, r in zip(d["model"], d["role"])], rotation=40, ha="right", fontsize=7)
        ax.set_title(title, fontsize=9)
        ax.grid(alpha=.3, lw=.4)
    axes[0].set_ylabel("Empirical interval coverage (share of test records)")
    from matplotlib.lines import Line2D
    h, _ = axes[0].get_legend_handles_labels()
    h += [Line2D([], [], marker="o", color="#1b7837", ls="", label="model, calibrated flag true"),
          Line2D([], [], marker="o", color="#d95f02", ls="", label="ablation, calibrated flag true"),
          Line2D([], [], marker="X", color="grey", ls="", label="calibrated flag false")]
    axes[0].legend(handles=h, fontsize=7, loc="lower left")
    fig.suptitle("Objective 2: split-conformal interval calibration, empirical versus target coverage\nEvidence: "
                 "PREDICTED (retrospective)", fontsize=10)
    _caption(fig, "Caption: PREDICTED retrospective 80% intervals calibrated on the tune partition; coverage is a "
                  "share of test records (dimensionless).\n" + ATTRIBUTION)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    return fig


def build_methods(root: Path) -> Dict[str, Any]:
    """Compose a methods description from existing output files (no new numbers)."""
    pred, alloc, gap = root / "prediction", root / "allocation", root / "climate_gap"
    load = lambda p: json.loads(p.read_text(encoding="utf-8"))  # noqa: E731
    models = [{k: m[k] for k in ("name", "kind", "role", "ablation_of", "feature_groups",
                                 "feature_information_label", "params", "genotype_reduction")}
              for m in load(pred / "model_descriptions.json") if "name" in m]
    sm = load(pred / "split_metadata.json")
    split = {k: sm[k] for k in ("split_id", "group_key", "seed", "fractions")}
    split["partitions"] = {k: {"holdout_years": v["holdout_years"], "n_groups": v["n_groups"],
                               "n_records": v["n_records"]} for k, v in sm["partitions"].items()}
    gm = load(gap / "methodology_metadata.json")
    return {
        "description": "Methods description assembled from the existing run outputs listed under 'sources'. "
                       "No value here is recomputed.",
        "sources": ["outputs/prediction/model_descriptions.json", "outputs/prediction/split_metadata.json",
                    "outputs/climate_gap/methodology_metadata.json", "outputs/allocation/assumptions.json"],
        "objective_1_climate_gap": gm,
        "objective_2_prediction": {"models": models, "split": split,
                                   "skipped_tasks": load(pred / "task_definitions.json")["skipped"]},
        "objective_3_allocation": load(alloc / "assumptions.json"),
    }


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output-dir", default=str(ROOT / "outputs"))
    ap.add_argument("--force", action="store_true", help="regenerate existing figures and tables")
    args = ap.parse_args(argv)
    out = Path(args.output_dir).resolve()
    pred, alloc = out / "prediction", out / "allocation"
    exp = out / "exports"

    metrics_manifest = _read_manifest(pred / "metrics.manifest.json")
    src_run = metrics_manifest["run_id"]
    metrics = pd.read_csv(pred / "metrics.csv")
    lim_text = " ".join(json.loads((pred / "limitations.json").read_text(encoding="utf-8")))

    fig_dir = pred / "figures"
    tasks = {
        "figure_model_comparison": (fig_dir / "model_comparison", "model_comparison.png", figure_model_comparison),
        "figure_calibration": (fig_dir / "calibration", "calibration.png", figure_calibration),
    }
    tables = {
        "model_comparison_table.csv": metrics[["partition", "model", "role", "ablation_of", "feature_information_label",
                                               "n_test", "n_test_envs", "mae", "rmse", "r2"]],
        "calibration_table.csv": metrics[["partition", "model", "role", "conformal_target_coverage",
                                          "interval_empirical_coverage", "interval_calibrated",
                                          "mean_interval_width"]],
    }
    cov = alloc / "matched_budget_comparison.csv"
    if cov.exists():
        c = pd.read_csv(cov)
        tables["coverage_vs_budget_table.csv"] = c[["pathway", "cost_assumption", "cost_value", "cost_label", "budget",
                                                    "strategy", "n_selected", "coverage",
                                                    "coverage_fraction_of_baseline_distance"]]

    need_fig = [k for k, (stub, _, _) in tasks.items() if args.force or not stub.with_name(stub.name + ".png").exists()]
    need_tab = [k for k in tables if args.force or not (exp / "tables" / k).exists()]
    need_methods = args.force or not (exp / "methods_descriptions.json").exists()
    new_files: List[Path] = []
    if need_fig or need_tab or need_methods:
        rec = RunRecord(output_dir=str(out))
        rec.notes["task"] = "12.1 integrated exports"
        rec.notes["source_prediction_run_id"] = src_run
        rec.seeds = {}
        rec.write()
        run_id = rec.run_id
        common_assume = (f"Values are read unchanged from outputs/prediction/metrics.csv (source run {src_run}); "
                         "nothing is recomputed. Models and ablations follow outputs/prediction/model_descriptions.json.")
        for key in need_fig:
            stub, _, fn = tasks[key]
            fig = fn(metrics)
            paths = FigureWriter().write(fig, stub)
            plt.close(fig)
            m = _manifest_for(metrics_manifest, run_id, evidence="PREDICTED",
                              units="Mg/ha" if key == "figure_model_comparison" else "share of test records",
                              assumptions=common_assume + " Ablations are hatched or marked [abl].",
                              limitations=lim_text, sample_size=metrics_manifest["sample_size"],
                              split=metrics_manifest["split"])
            new_files += [*paths.values(), _write_figure_manifest(m, stub)]
        ew = ExportWriter(out)
        for name in need_tab:
            units = ("Mg/ha (MAE, RMSE); r2 dimensionless" if name.startswith("model") else
                     "share of test records; interval width in Mg/ha" if name.startswith("calib") else
                     "share of baseline weighted distance")
            if name.startswith("coverage"):
                am = _read_manifest(alloc / "matched_budget_comparison.manifest.json")
                m = _manifest_for(am, run_id, evidence=am["evidence_type"], units=units,
                                  assumptions=f"Copied columns of outputs/allocation/matched_budget_comparison.csv "
                                              f"(source run {am['run_id']}). " + (am["assumptions"] or ""),
                                  limitations=am["limitations"], sample_size=int(len(tables[name])))
            else:
                m = _manifest_for(metrics_manifest, run_id, evidence="PREDICTED", units=units,
                                  assumptions=common_assume, limitations=lim_text, sample_size=int(len(tables[name])),
                                  split=metrics_manifest["split"])
            new_files += list(ew.write(tables[name], m, exp / "tables" / name))
        if need_methods:
            labs = [metrics_manifest["evidence_type"], "OBSERVED", "PROJECTED", "PREDICTED", "SIMULATED"]
            m = _manifest_for(metrics_manifest, run_id, evidence="SIMULATED",
                              units=None, assumptions="Methods of Objectives 1 to 3 as recorded in their own outputs. "
                              "Contributing evidence types: OBSERVED, PROJECTED, PREDICTED, SIMULATED.",
                              limitations=lim_text, sample_size=None)
            m.period = None
            new_files += list(ew.write(build_methods(out), m, exp / "methods_descriptions.json", is_metric=False))
        for f in new_files:
            rec.add_output(f)
        rec.complete()

    # ---- index ----
    schema_errors: List[Dict[str, Any]] = []
    entries: List[Dict[str, Any]] = []
    exclusions: List[Dict[str, str]] = []
    rel = lambda p: p.relative_to(out.parent).as_posix()  # noqa: E731
    n_smoke = 0
    for mp in sorted(out.rglob("*.manifest.json")):
        parts = mp.relative_to(out).parts
        if parts[0] not in OBJECTIVES:
            if parts[0] == "smoke":
                n_smoke += 1
            continue
        if _is_restricted(mp) or _is_smoke(mp):
            exclusions.append({"path": rel(mp), "reason": "restricted or smoke folder"})
            continue
        stem = mp.name[: -len(".manifest.json")]
        arts = sorted(p for p in mp.parent.glob(stem + ".*") if not p.name.endswith(".manifest.json")
                      and not p.name.startswith("."))
        data = _read_manifest(mp)
        errs = validate_manifest(data)
        if not run_record_exists(str(data.get("run_id")), out):
            errs.append(f"run_id: no Run_Record for {data.get('run_id')!r}")
        if errs:
            schema_errors.append({"manifest": rel(mp), "errors": errs})
            continue
        if DEMO_MARK in mp.name.upper() or DEMO_LIMITATION in (data.get("limitations") or ""):
            exclusions.append({"path": rel(mp), "reason": "DEMO artifact"})
            continue
        bad = None
        for a in arts:
            if a.suffix == ".csv":
                with a.open(encoding="utf-8", newline="") as fh:
                    header = next(csv.reader(fh), [])
                hit = sorted({h for h in header if h.lower() in RECORD_LEVEL_COLUMNS})
                if hit:
                    bad = f"record-level columns {hit} (G2F redistribution-restricted)"
        if bad:
            exclusions.append({"path": rel(mp), "reason": bad})
            continue
        entries.append({"path": rel(arts[0]) if arts else None, "files": [rel(a) for a in arts],
                        "manifest": rel(mp), "objective": OBJECTIVES[parts[0]],
                        "evidence_type": data["evidence_type"], "status": data["status"],
                        "run_id": data["run_id"], "generated_at": data["generated_at"]})
    if schema_errors:
        print(json.dumps({"invalid_manifests": schema_errors}, indent=2))
        return 1
    # restricted folders are never indexed; record their existence as an exclusion only
    for rd in sorted(out.rglob("restricted")):
        if rd.is_dir() and not _is_smoke(rd.relative_to(out)):
            exclusions.append({"path": rel(rd) + "/", "reason": "record-level G2F data, redistribution-restricted; "
                                                              "not indexed or copied"})
    if n_smoke:
        exclusions.append({"path": "outputs/smoke/", "reason": f"smoke and DEMO outputs, {n_smoke} manifests not indexed"})
    index = {"generated_at": utc_now_iso(), "n_entries": len(entries), "entries": entries,
             "excluded": exclusions,
             "excluded_scopes": ["outputs/smoke/", "outputs/**/restricted/", "DEMO artifacts"]}
    (out / "exports_index.json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    by_obj: Dict[str, int] = {}
    for e in entries:
        by_obj[e["objective"]] = by_obj.get(e["objective"], 0) + 1
    print(json.dumps({"entries": len(entries), "by_objective": by_obj, "new_files": len(new_files),
                      "exclusions": exclusions}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
