"""Exports and figures of the climate-gap run (Requirements 8.7, 8.10, 8.11, 8.12, 8.13, 16).

Every data export goes through ``ExportWriter`` (Manifest, schema validation, Run_Record check,
DEMO handling). G2F plot, hybrid and yield records are never read here; the trial map is
aggregated to location level (location id, lat, lon, number of years).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from trialshift.export.evidence import EvidenceLabel, combine, enforce_wording  # noqa: E402
from trialshift.export.figures import FigureWriter  # noqa: E402
from trialshift.export.manifest import Manifest, utc_now_iso, validate_manifest  # noqa: E402
from trialshift.export.writer import DEMO_LIMITATION, DEMO_MARK, ExportError, ExportWriter  # noqa: E402
from trialshift.features import covariates as cov  # noqa: E402
from trialshift.gap import pipeline as pl  # noqa: E402
from trialshift.run_record import RunRecord  # noqa: E402

CLIMATE_SUITABILITY = "climate_suitability"
EXPLANATORY = "explanatory"
FORBIDDEN_RECORD_FIELDS = ("hybrid", "plot", "yield", "replicate", "block", "range", "pass",
                           "env", "env_id", "genotype", "stand_count", "date_planted")

LIMITATIONS: List[str] = [
    "Projections are scenarios, not forecasts or observations.",
    "Trial-location coverage does not verify operational feasibility. Candidate regions and "
    "climate analogues are climate suitability only; their operational status is not assessed.",
    cov.LIMITATION_PRECIP,
    cov.LIMITATION_GDD,
    "Projected covariates are the Daymet 1995-2014 baseline plus a per-county, per-month LOCA2 "
    "change (additive for temperature, ratio for precipitation). LOCA2 temperature is a county "
    "average and LOCA2 precipitation is the 1/16-degree cell nearest the county centroid, so the "
    "delta carries that spatial mismatch. Change in variability is not represented.",
    "Targets are counties represented by the Census internal point, not by cropland. Counties use "
    "the fixed 1 May to 30 September window; trial environments use their planting date.",
    "Two climate models (one run each) and two pathways for one 20-year period: the range across "
    "them understates structural uncertainty and is not a probability interval.",
    "Coverage_Threshold is a calibrated percentile of historical distances. By construction about "
    "5 percent of historical counties lie above it, so the observed share is not an independent finding.",
    "Solar radiation and VPD are omitted for all groups; extreme heat days and dry spells are out of "
    "scope (daily LOCA2 data are not used). Heat-extreme and drought-spell exposure is not assessed.",
    "G2F is a public trial network and does not represent all commercial or public maize trials.",
    "Production weights are the mean 1995-2014 NASS corn-for-grain production of the counties in "
    "the study set (997 counties, 95 percent of published production); future cropping patterns "
    "are not modeled.",
    "Trial environments without coordinates, outside the Daymet extent or without weather for the "
    "full season window (including the 2024 test-year environments) are excluded and listed in "
    "coverage_exclusions.csv.",
    "PCA is an explanatory visualization only; every reported coverage metric is computed from "
    "Coverage_Distance in the full standardized covariate space.",
    "County polygons are not available; maps show county centroids as points.",
]


class RecordLevelDataError(ValueError):
    """An export would carry a G2F record-level field."""


def clean(v: Any) -> Any:
    """JSON-safe value: NaN and inf become None, numpy scalars become Python scalars."""
    if isinstance(v, (np.floating, float)):
        f = float(v)
        return None if (math.isnan(f) or math.isinf(f)) else round(f, 6)  # noqa: param (presentation/rounding/plot style)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, pd.Timestamp):
        return v.strftime("%Y-%m-%d")
    if v is pd.NA or v is pd.NaT:
        return None
    return v


def records(df: pd.DataFrame) -> List[dict]:
    return [{k: clean(v) for k, v in r.items()} for r in df.to_dict(orient="records")]


def guard_no_record_level(columns: Sequence[str], name: str) -> None:
    bad = [c for c in columns if c.lower() in FORBIDDEN_RECORD_FIELDS]
    if bad:
        raise RecordLevelDataError(f"{name}: record-level G2F fields {bad} must not be exported")


@dataclass
class ExportContext:
    writer: ExportWriter
    record: RunRecord
    out_dir: Path
    is_demo: bool
    data_version: str
    written: List[Path] = field(default_factory=list)
    skipped: List[Dict[str, str]] = field(default_factory=list)

    def manifest(self, labels: Sequence[str], *, units: Optional[str], scenario: Optional[str],
                 period: Optional[str], sample_size: Optional[int], assumptions: str,
                 limitations: Sequence[str] = (), status: str = "computed", source: str = "") -> Manifest:
        label = combine(labels)
        lim = " ".join([*LIMITATIONS, *limitations])
        enforce_wording(lim, label)
        enforce_wording(assumptions, label)
        contrib = ""
        if len({EvidenceLabel(x) if isinstance(x, str) else x for x in labels}) > 1:
            contrib = " Contributing evidence types: " + ", ".join(
                sorted({(x.value if isinstance(x, EvidenceLabel) else x) for x in labels})) + "."
        return Manifest(
            run_id=self.record.run_id, generated_at=utc_now_iso(),
            source=source or "TrialShift AI climate-gap analysis (Daymet, LOCA2, USDA NASS, G2F environments)",
            data_version=self.data_version, evidence_type=label.value, units=units, scenario=scenario,
            period=period, split=None, sample_size=sample_size,
            assumptions=assumptions + contrib, limitations=lim, status=status)

    def write(self, data: Any, name: str, manifest: Manifest) -> Path:
        path, mpath = self.writer.write(data, manifest, self.out_dir / name, is_demo=self.is_demo)
        for p in (path, mpath):
            self.record.add_output(p)
            self.written.append(p)
        return path

    def write_figure(self, fig: Any, stem: str, manifest: Manifest) -> Dict[str, Path]:
        if self.is_demo:
            manifest = Manifest(**{**manifest.to_dict(), "evidence_type": "ILLUSTRATIVE",
                                   "limitations": (manifest.limitations or "") + " " + DEMO_LIMITATION})
            stem = f"{DEMO_MARK}_{stem}"
        errs = validate_manifest(manifest)
        if errs:
            raise ExportError(errs)
        paths = FigureWriter("svg", 300).write(fig, self.out_dir / "figures" / stem, publication=True)  # noqa: param (presentation/rounding/plot style)
        mpath = self.out_dir / "figures" / f"{stem}.manifest.json"
        ExportWriter._commit([(mpath, (manifest.to_json() + "\n").encode("utf-8"))])
        for p in (*paths.values(), mpath):
            self.record.add_output(p)
            self.written.append(p)
        plt.close(fig)
        return paths


# ----------------------------------------------------------------------------- tables
def region_frame(regions: pd.DataFrame, scored: pl.Scored, *, period: str) -> pd.DataFrame:
    f = scored.frame.merge(regions[["region_id", "region_name", "state", "lat", "lon"]], on="region_id", how="left")
    f["period"] = period
    return f


def trial_locations(tables: pl.Tables, inp: Any) -> pd.DataFrame:
    """One row per trial location: id, lat, lon, number of years. Aggregate level only."""
    t = tables.trial[["env_id", "location_id", "season_year"]]
    envs = inp.trial_envs[["env_id", "lat", "lon"]]
    m = t.merge(envs, on="env_id", how="left")
    g = m.groupby("location_id").agg(lat=("lat", "mean"), lon=("lon", "mean"),
                                     n_years=("season_year", "nunique")).reset_index()
    g["lat"], g["lon"] = g["lat"].round(4), g["lon"].round(4)  # noqa: param (presentation/rounding/plot style)
    return g.sort_values("location_id").reset_index(drop=True)


def geojson_points(df: pd.DataFrame, props: Sequence[str]) -> dict:
    feats = []
    for r in df.to_dict(orient="records"):
        feats.append({"type": "Feature",
                      "geometry": {"type": "Point", "coordinates": [clean(r["lon"]), clean(r["lat"])]},
                      "properties": {p: clean(r[p]) for p in props}})
    return {"type": "FeatureCollection", "features": feats}


def climate_space_summary(tables: pl.Tables, covs: Sequence[str], regions: pd.DataFrame,
                          raw_weights: Optional[Mapping[str, float]]) -> pd.DataFrame:
    rows = []

    def add(group: str, df: pd.DataFrame, weights: Optional[pd.Series] = None) -> None:
        for c in covs:
            v = df[c].dropna()
            wm = None
            if weights is not None:
                w = weights.reindex(df.loc[v.index, "region_id"]).to_numpy(dtype=float)
                okw = ~np.isnan(w)
                if okw.any() and w[okw].sum() > 0:
                    wm = float(np.average(v.to_numpy()[okw], weights=w[okw]))
            rows.append({"group": group, "covariate": c, "n": int(len(v)), "mean": float(v.mean()),
                         "std": float(v.std(ddof=0)), "p05": float(v.quantile(.05)),  # noqa: param (presentation/rounding/plot style)
                         "p50": float(v.quantile(.5)), "p95": float(v.quantile(.95)),  # noqa: param (presentation/rounding/plot style)
                         "production_weighted_mean": wm})

    w = pd.Series(dict(raw_weights)) if raw_weights else None
    add("trial_location_years", tables.trial)
    add("counties_baseline_1995_2014", tables.hist, w)
    for (p, m), df in sorted(tables.scenarios.items()):
        add(f"counties_{p}_{m}_2041_2060", df, w)
    for p in sorted({k[0] for k in tables.scenarios}):
        ens = pd.concat([df.set_index("region_id")[list(covs)] for k, df in tables.scenarios.items() if k[0] == p])
        ens = ens.groupby(level=0).mean().reset_index()
        add(f"counties_{p}_ensemble_2041_2060", ens, w)
    return pd.DataFrame(rows)


def pca_points(tables: pl.Tables, covs: Sequence[str]) -> tuple[pd.DataFrame, List[float]]:
    """PCA of the standardized covariates (trial mean/std). Explanatory visualization only."""
    from sklearn.decomposition import PCA

    mu = tables.trial[list(covs)].mean().to_numpy()
    sd = tables.trial[list(covs)].std(ddof=0).to_numpy()
    sd = np.where(sd > 0, sd, 1.0)
    parts = [("trial_location_years", tables.trial[list(covs)].reset_index(drop=True),
              tables.trial["location_id"].reset_index(drop=True)),
             ("counties_baseline", tables.hist[list(covs)].reset_index(drop=True),
              tables.hist["region_id"].reset_index(drop=True))]
    for p in sorted({k[0] for k in tables.scenarios}):
        ens = pd.concat([df.set_index("region_id")[list(covs)] for k, df in tables.scenarios.items() if k[0] == p])
        ens = ens.groupby(level=0).mean()
        parts.append((f"counties_{p}_ensemble", ens.reset_index(drop=True), pd.Series(ens.index)))
    pca = PCA(n_components=2, random_state=0).fit((parts[0][1].to_numpy() - mu) / sd)
    out = []
    for name, g, ids in parts:
        pc = pca.transform((g.to_numpy() - mu) / sd)
        out.append(pd.DataFrame({"group": name, "id": ids.to_numpy(), "pc1": pc[:, 0], "pc2": pc[:, 1]}))
    return pd.concat(out, ignore_index=True), [float(x) for x in pca.explained_variance_ratio_]


# ----------------------------------------------------------------------------- figures
def _setup_axes(ax: Any, title: str, label: str, demo: bool) -> None:
    ax.set_title(f"{title}\nEvidence: {'ILLUSTRATIVE' if demo else label}" + (" (DEMO fixture)" if demo else ""), fontsize=10)
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.grid(alpha=.2, lw=.4)
    if demo:
        ax.text(.5, .5, "ILLUSTRATIVE - DEMO", transform=ax.transAxes, ha="center", va="center",
                fontsize=26, color="grey", alpha=.25, rotation=25)


def figure_trial_map(trials: pd.DataFrame, regions: pd.DataFrame, demo: bool) -> Any:
    fig, ax = plt.subplots(figsize=(7.5, 5))
    ax.scatter(regions["lon"], regions["lat"], s=4, c="#c8c8c8", label="study counties (centroids)", zorder=1)
    sc = ax.scatter(trials["lon"], trials["lat"], s=18 + 10 * trials["n_years"], c=trials["n_years"],
                    cmap="viridis", edgecolor="black", linewidth=.4, label="trial locations", zorder=2)
    fig.colorbar(sc, ax=ax, label="years with a usable trial environment")
    _setup_axes(ax, "G2F trial locations used for coverage", "OBSERVED", demo)
    ax.legend(loc="lower left", fontsize=8)
    return fig


def figure_gap_map(frame: pd.DataFrame, trials: pd.DataFrame, threshold: float, title: str,
                   label: str, demo: bool) -> Any:
    fig, ax = plt.subplots(figsize=(7.5, 5))
    ratio = (frame["coverage_distance"] / threshold).clip(upper=3.0)
    size = 6 + 400 * frame["weight"].fillna(0).clip(upper=0.02) if "weight" in frame else 10  # noqa: param (presentation/rounding/plot style)
    sc = ax.scatter(frame["lon"], frame["lat"], c=ratio, cmap="RdYlBu_r", vmin=0, vmax=2, s=size,
                    edgecolor=np.where(frame["above"].fillna(0) >= 0.5, "black", "none"), linewidth=.4, zorder=2)
    ax.scatter(trials["lon"], trials["lat"], marker="^", s=14, c="white", edgecolor="black",
               linewidth=.5, label="trial locations", zorder=3)
    fig.colorbar(sc, ax=ax, label="Coverage_Distance / Coverage_Threshold (outline: above threshold)")
    _setup_axes(ax, title, label, demo)
    ax.legend(loc="lower left", fontsize=8)
    return fig


def figure_climate_space(pts: pd.DataFrame, var: Sequence[float], demo: bool) -> Any:
    fig, ax = plt.subplots(figsize=(7, 5.5))
    style = {"trial_location_years": ("black", "^", 20), "counties_baseline": ("#4c78a8", "o", 6)}  # noqa: param (presentation/rounding/plot style)
    for g, d in pts.groupby("group", sort=False):
        c, m, s = style.get(g, ("#e45756" if "ssp585" in g else "#f58518", "o", 6))  # noqa: param (presentation/rounding/plot style)
        ax.scatter(d["pc1"], d["pc2"], s=s, c=c, marker=m, alpha=.55 if "counties" in g else .9,
                   label=g.replace("_", " "))
    ax.set_xlabel(f"PC1 ({var[0]:.0%} of variance)")
    ax.set_ylabel(f"PC2 ({var[1]:.0%} of variance)")
    ax.set_title("Climate space, trials vs counties (explanatory visualization only)\n"
                 "Evidence: " + ("ILLUSTRATIVE (DEMO fixture)" if demo else "PROJECTED"), fontsize=10)
    ax.grid(alpha=.2, lw=.4)
    ax.legend(fontsize=7)
    if demo:
        ax.text(.5, .5, "ILLUSTRATIVE - DEMO", transform=ax.transAxes, ha="center", va="center",
                fontsize=26, color="grey", alpha=.25, rotation=25)
    return fig


def scan_exports_for_record_fields(paths: Sequence[Path]) -> List[str]:
    """Names of record-level G2F fields found in the columns or GeoJSON properties of exports."""
    import csv
    import json

    found: List[str] = []
    for p in paths:
        names: List[str] = []
        if p.suffix == ".csv" and "manifest" not in p.name:
            with open(p, encoding="utf-8", newline="") as fh:
                names = next(csv.reader(fh), [])
        elif p.suffix == ".geojson":
            feats = json.loads(p.read_text(encoding="utf-8")).get("features", [])
            names = list(feats[0]["properties"]) if feats else []
        found += [f"{p.name}:{n}" for n in names if n.lower() in FORBIDDEN_RECORD_FIELDS]
    return found
