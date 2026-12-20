"""Export context, limitations and figures of the allocation run (Objective 3, WHAT NEXT)."""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from trialshift.export.evidence import EvidenceLabel, combine, enforce_wording  # noqa: E402
from trialshift.export.manifest import Manifest, utc_now_iso  # noqa: E402
from trialshift.gap.outputs import ExportContext, _setup_axes  # noqa: E402

SOURCE = ("TrialShift AI budget-aware allocation (projected-climate coverage study on Daymet, LOCA2, USDA NASS "
          "and G2F environments; retrospective experiment on the G2F training release)")

LIMITATIONS: List[str] = [
    "The forward allocation study is a simulation. Selected counties are climate suitability candidates "
    "(the climate is poorly covered by existing trials); their operational feasibility is not assessed and "
    "they are not recommended sites.",
    "All costs and budgets are hypothetical relative units, not industry cost data. The state-stratum cost "
    "multiplier is an assumption. No return-on-investment or monetary claim is made; the only value "
    "statements are measured coverage differences against matched baselines.",
    "Decision_Unit site_year is realized as a county centroid with one projected season: the ensemble-mean "
    "2041-2060 climatology (Daymet baseline plus the LOCA2 change). Interannual variability, soil and "
    "management are not represented, and a county centroid is not a cropland location.",
    "Coverage is a distance in a four-variable season covariate space. Higher coverage does not by itself "
    "mean more useful trial information.",
    "Targets are weighted by mean 1995-2014 NASS corn production; future cropping patterns are not modeled. "
    "The coverage-only baseline ignores these weights by design.",
    "The retrospective experiment uses OBSERVED G2F outcomes with SIMULATED selection. Selection_Panel "
    "years and Evaluation_Panel years are disjoint by construction. It rests on a single Evaluation_Panel "
    "year of about 27 site-years and a handful of selected site-years, so differences between strategies "
    "can be within noise; results are reported as measured.",
    "The retrospective evaluator uses realized growing-season weather (Retrospective_Features). It is not a "
    "pre-planting forecast. The Evaluation_Panel climate is treated as known when selecting; outcomes are not.",
    "The genotype-aware extension (variety by site tests) is optional and not implemented.",
    "G2F is a public trial network and does not represent all commercial or public maize trials.",
]


class AllocExportContext(ExportContext):
    """ExportContext with allocation limitations and a ``split`` field."""

    def manifest(self, labels: Sequence[str], *, units: Optional[str] = None, scenario: Optional[str] = None,
                 period: Optional[str] = None, sample_size: Optional[int] = None, assumptions: str = "",
                 limitations: Sequence[str] = (), status: str = "computed", source: str = "",
                 split: Optional[str] = None) -> Manifest:
        label = combine(labels)
        lim = " ".join([*LIMITATIONS, *limitations])
        enforce_wording(lim, label)
        enforce_wording(assumptions, label)
        uniq = sorted({(x.value if isinstance(x, EvidenceLabel) else str(x)) for x in labels})
        contrib = (" Contributing evidence types: " + ", ".join(uniq) + ".") if len(uniq) > 1 else ""
        return Manifest(
            run_id=self.record.run_id, generated_at=utc_now_iso(), source=source or SOURCE,
            data_version=self.data_version, evidence_type=label.value, units=units, scenario=scenario,
            period=period, split=split, sample_size=sample_size, assumptions=assumptions + contrib,
            limitations=lim, status=status)


def _title_label(demo: bool) -> str:
    return "ILLUSTRATIVE (DEMO fixture)" if demo else "SIMULATED"


def _watermark(ax: Any, demo: bool) -> None:
    if demo:
        ax.text(.5, .5, "ILLUSTRATIVE - DEMO", transform=ax.transAxes, ha="center", va="center",
                fontsize=22, color="grey", alpha=.25, rotation=25)


def figure_coverage_vs_budget(rows: pd.DataFrame, demo: bool) -> Any:
    paths = sorted(rows["pathway"].unique())
    costs = list(dict.fromkeys(rows["cost_assumption"]))
    fig, axes = plt.subplots(len(paths), len(costs), figsize=(3.6 * len(costs), 3.2 * len(paths)),
                             squeeze=False, sharey=True)
    style = {"greedy": ("#1b7837", "o"), "stratified": ("#762a83", "s"), "coverage_only": ("#e08214", "^"),
             "random": ("#555555", "d")}
    for i, p in enumerate(paths):
        for j, c in enumerate(costs):
            ax = axes[i][j]
            sub = rows[(rows["pathway"] == p) & (rows["cost_assumption"] == c)]
            for s, (col, mk) in style.items():
                d = sub[sub["strategy"] == s].sort_values("budget")
                if d.empty or d["coverage_fraction_of_baseline_distance"].isna().all():
                    continue
                ax.plot(d["budget"], d["coverage_fraction_of_baseline_distance"], marker=mk, color=col,
                        label="random (mean, 5-95%)" if s == "random" else s.replace("_", "-"))
                if s == "random" and d["coverage_p5"].notna().all():
                    base = d["baseline_weighted_distance"]
                    ax.fill_between(d["budget"], d["coverage_p5"] / base, d["coverage_p95"] / base,
                                    color=col, alpha=.2, lw=0)
            cv = float(sub["cost_value"].iloc[0])
            ax.set_title(f"{p}, cost '{c}' ({cv:g}, hypothetical)", fontsize=8)
            ax.set_xscale("log", base=2)
            ax.set_xticks(sorted(sub["budget"].unique()))
            ax.set_xticklabels([f"{b:g}" for b in sorted(sub["budget"].unique())], fontsize=7)
            ax.grid(alpha=.25, lw=.4)
            if i == len(paths) - 1:
                ax.set_xlabel("Budget level (hypothetical cost units)", fontsize=8)
            if j == 0:
                ax.set_ylabel("Share of baseline weighted\nCoverage_Distance removed", fontsize=8)
            _watermark(ax, demo)
    axes[0][0].legend(fontsize=7, loc="upper left")
    fig.suptitle("Coverage versus budget, matched-budget strategies\nEvidence: " + _title_label(demo), fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.93))  # noqa: param (figure layout margin)
    return fig


def figure_selected_map(selected: pd.DataFrame, regions: pd.DataFrame, trials: pd.DataFrame,
                        budget: float, cost_name: str, demo: bool) -> Any:
    paths = sorted(selected["pathway"].unique())
    fig, axes = plt.subplots(1, len(paths), figsize=(6.2 * len(paths), 4.6), squeeze=False)
    for ax, p in zip(axes[0], paths):
        ax.scatter(regions["lon"], regions["lat"], s=4, c="#cccccc", label="study counties (centroids)", zorder=1)
        ax.scatter(trials["lon"], trials["lat"], marker="^", s=16, c="white", edgecolor="black", linewidth=.5,
                   label="existing trial locations", zorder=2)
        s = selected[(selected["pathway"] == p) & (selected["budget"] == budget)
                     & (selected["cost_assumption"] == cost_name)]
        ax.scatter(s["lon"], s["lat"], s=34, c="#b2182b", edgecolor="black", linewidth=.4, zorder=3,
                   label=f"greedy selection ({len(s)} counties, climate suitability only)")
        _setup_axes(ax, f"{p}: selected counties, budget {budget:g}, cost '{cost_name}' (hypothetical)",
                    "SIMULATED", demo)
        ax.legend(loc="lower left", fontsize=7)
    fig.tight_layout()
    return fig


def figure_retrospective(retro: Mapping[str, Any], demo: bool) -> Any:
    rows = retro["per_budget"]
    b = [e["budget"] for e in rows]
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6))
    for ax, key, lab in ((axes[0], "mae", "MAE on Evaluation_Panel (Mg/ha)"),
                         (axes[1], "spearman_within_env", "Within-environment Spearman")):
        rnd = [e["random"][key] for e in rows]
        if all(r["mean"] is not None for r in rnd):
            ax.plot(b, [r["mean"] for r in rnd], color="#555555", marker="d", label="random (mean, 5-95%)")
            ax.fill_between(b, [r["p5"] for r in rnd], [r["p95"] for r in rnd], color="#555555", alpha=.2, lw=0)
        for name, col, mk in (("greedy_coverage", "#1b7837", "o"), ("stratified_by_year", "#762a83", "s")):
            vals = [None if e[name] is None else e[name][key] for e in rows]
            if all(v is not None for v in vals):
                ax.plot(b, vals, color=col, marker=mk, label=name.replace("_", " "))
        ref = retro["reference_all_selection_panel"].get(key)
        if ref is not None:
            ax.axhline(ref, color="black", ls=":", lw=1, label="all Selection_Panel revealed")
        ax.set_xscale("log", base=2)
        ax.set_xticks(b)
        ax.set_xticklabels([f"{x:g}" for x in b])
        ax.set_xlabel("Budget (site-years, hypothetical unit cost)")
        ax.set_ylabel(lab)
        ax.grid(alpha=.25, lw=.4)
        _watermark(ax, demo)
    axes[0].legend(fontsize=7)
    fig.suptitle("Retrospective selection experiment (observed outcomes, simulated selection)\nEvidence: "
                 + _title_label(demo), fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.9))  # noqa: param (figure layout margin)
    return fig
