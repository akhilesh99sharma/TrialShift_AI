"""Regenerate the DEMO fixture files in this directory (synthetic, deterministic).

Run:  .venv\\Scripts\\python.exe tests\\fixtures\\demo\\DEMO_generate.py

Every number is invented. The files exist only to exercise the three objectives in smoke
mode and carry the evidence label ILLUSTRATIVE. They are never real data and must never
reach outputs/showcase/.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
SEED = 20240601
MONTHS = list(range(4, 11))                 # April to October covers the season windows
TRIAL_YEARS = [2015, 2016, 2017, 2018]
BASELINE_YEARS = list(range(1995, 2015))
FUTURE_YEARS = list(range(2041, 2061))
MODELS = ["DEMO-GCM-A", "DEMO-GCM-B"]
SCENARIOS = {"ssp245": 1.6, "ssp585": 2.8}  # mean warming (degC) by 2041-2060, invented
N_HYBRIDS = 24
HYBRIDS_PER_ENV = 12

# region_id, lat, lon, base season-mean tmax (degC), has_trial
REGIONS = [
    ("DEMO-R1", 42.0, -93.5, 26.5, True), ("DEMO-R2", 40.5, -89.0, 27.5, True),
    ("DEMO-R3", 41.5, -85.0, 26.0, True), ("DEMO-R4", 38.5, -97.0, 29.0, True),
    ("DEMO-R5", 44.5, -96.0, 24.5, True), ("DEMO-R6", 35.0, -101.0, 31.5, False),
    ("DEMO-R7", 33.0, -91.0, 32.5, False), ("DEMO-R8", 46.5, -100.0, 23.0, False),
]
SEASON_SHAPE = {4: -6.0, 5: -2.0, 6: 1.5, 7: 3.0, 8: 2.5, 9: -1.0, 10: -5.5}


def monthly_climate(rng, base_tmax, years, delta=0.0, anomalies=None):
    rows = []
    for y in years:
        anom = 0.0 if anomalies is None else anomalies[y]
        for m in MONTHS:
            tmax = base_tmax + SEASON_SHAPE[m] + delta + anom + rng.normal(0, 0.4)
            tmin = tmax - 11.0 + rng.normal(0, 0.3)
            precip = max(5.0, 85.0 + 12.0 * np.sin((m - 4) / 6.0 * np.pi) - 3.0 * anom
                         + rng.normal(0, 12.0))
            rows.append((y, m, round(tmax, 3), round(tmin, 3), round(precip, 3)))
    return rows


def main() -> None:
    rng = np.random.default_rng(SEED)
    cols = ["year", "month", "tmax_mean", "tmin_mean", "precip_total"]

    # --- trial environments and monthly climate (regions with a trial)
    env_rows, trial_clim = [], []
    anomalies = {y: float(rng.normal(0, 0.8)) for y in TRIAL_YEARS}
    for rid, lat, lon, base, has_trial in REGIONS:
        if not has_trial:
            continue
        loc = rid.replace("R", "L")
        for y in TRIAL_YEARS:
            env_rows.append((f"{loc}_{y}", loc, y, lat, lon, f"{y}-05-{int(rng.integers(1, 15)):02d}"))
        for r in monthly_climate(rng, base, TRIAL_YEARS, anomalies=anomalies):
            trial_clim.append((loc, *r))
    env = pd.DataFrame(env_rows, columns=["location_year", "location", "year", "lat", "lon",
                                          "planting_date"])
    clim_trials = pd.DataFrame(trial_clim, columns=["location", *cols])

    # --- region climate, historical and projected
    hist, proj = [], []
    for rid, lat, lon, base, _ in REGIONS:
        for r in monthly_climate(rng, base, BASELINE_YEARS):
            hist.append((rid, *r))
        for model in MODELS:
            shift = 0.3 if model.endswith("B") else 0.0
            for scen, warm in SCENARIOS.items():
                for r in monthly_climate(rng, base, FUTURE_YEARS, delta=warm + shift):
                    proj.append((rid, model, scen, *r))
    clim_regions = pd.DataFrame(hist, columns=["region_id", *cols])
    clim_proj = pd.DataFrame(proj, columns=["region_id", "model", "scenario", *cols])

    # --- region weights (one region has no published production: weight stays empty)
    prod = [310.0, 420.0, 260.0, 180.0, 150.0, 90.0, np.nan, 60.0]
    weights = pd.DataFrame({
        "region_id": [r[0] for r in REGIONS], "lat": [r[1] for r in REGIONS],
        "lon": [r[2] for r in REGIONS],
        "production_mg": [None if np.isnan(p) else p * 1000.0 for p in prod],
    })
    total = weights["production_mg"].sum()
    weights["weight"] = weights["production_mg"] / total

    # --- genotype principal components and genetic values
    hybrids = [f"DEMO-H{i:02d}" for i in range(1, N_HYBRIDS + 1)]
    pcs = rng.normal(0, 1, size=(N_HYBRIDS, 5))
    gpc = pd.DataFrame(pcs.round(4), columns=[f"PC{i}" for i in range(1, 6)])
    gpc.insert(0, "hybrid", hybrids)
    genetic = pcs @ np.array([0.6, -0.4, 0.3, 0.2, -0.1])

    # --- soil per trial location
    soil = pd.DataFrame({
        "location": [r[0].replace("R", "L") for r in REGIONS if r[4]],
        "sand_pct": rng.uniform(15, 45, 5).round(1), "clay_pct": rng.uniform(15, 35, 5).round(1),
        "om_pct": rng.uniform(1.5, 4.5, 5).round(2),
    })

    # --- trial yields (Mg/ha): genetics + environment response + noise
    sm = clim_trials[clim_trials["month"].between(6, 8)].groupby(["location", "year"]).agg(
        tmax=("tmax_mean", "mean"), precip=("precip_total", "sum")).reset_index()
    sm["env_effect"] = 11.0 - 0.35 * (sm["tmax"] - 27.0) ** 2 / 4.0 + 0.012 * (sm["precip"] - 250.0)
    env_effect = {(r.location, r.year): r.env_effect for r in sm.itertuples()}
    recs = []
    k = 0
    for row in env.itertuples():
        picks = rng.choice(N_HYBRIDS, size=HYBRIDS_PER_ENV, replace=False)
        for h in sorted(picks):
            k += 1
            y = env_effect[(row.location, row.year)] + genetic[h] + rng.normal(0, 0.5)
            recs.append((f"DEMO-REC{k:04d}", hybrids[h], row.location, row.year, row.location_year,
                         f"DEMO-PLOT{k:04d}", round(float(y), 3)))
    trials = pd.DataFrame(recs, columns=["record_id", "hybrid", "location", "year",
                                         "location_year", "plot", "yield_mg_ha"])

    files = {
        "DEMO_trials.csv": trials, "DEMO_trial_environments.csv": env,
        "DEMO_climate_trials_monthly.csv": clim_trials,
        "DEMO_climate_regions_monthly.csv": clim_regions,
        "DEMO_climate_projections_monthly.csv": clim_proj,
        "DEMO_region_weights.csv": weights, "DEMO_genotype_pcs.csv": gpc, "DEMO_soil.csv": soil,
    }
    for name, df in files.items():
        df.to_csv(OUT / name, index=False, encoding="utf-8", lineterminator="\n")
        print(f"{name}: {len(df)} rows")


if __name__ == "__main__":
    main()
