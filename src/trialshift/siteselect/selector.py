"""Task 21.6: prior-climate selector, scored on held-out seasons (analysis plan A11, addendum 2026-12-21).

For each held-out season Y the selector sees only seasons Y-10 to Y-1. It runs the existing greedy
(distance-reduction objective, production weights, unit costs) on prior-climate county points and picks
k_Y sites, k_Y being the number of G2F trial location-years in season Y. Every method is then scored on
the climate the target counties actually had in season Y. This is an out-of-sample backtest and is kept
apart from the in-sample A9 horizon table. No yield model is fitted and no new data are read.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
import yaml
from scipy.spatial.distance import cdist

from trialshift.allocation.greedy import CoverageProblem, greedy_select
from trialshift.siteselect.params import phase5_param

ROOT = Path(__file__).resolve().parents[3]
FIRST_WEATHER_YEAR = 1995   # first season of the county-point Daymet series
LAST_SEASON = 2023          # no 2024 label is read
RANDOM_PERCENTILES = (5, 95)
PROPHASE = 5
OVERHEAD_SECONDS = 600.0    # projected loading time; no model fits
PRINT_DECIMALS = 4
METHODS = ("prior_climate_selector", "historical_trial_placement", "matched_random_median",
           "geographic_spread", "last_season_selector", "realized_climate_reference")
RULE = ("supported when PCS < HTP in >= {m} of {n} seasons AND PCS < matched-random median in >= {m} of {n} "
        "seasons; partly supported when exactly one holds; not supported otherwise")


def production_weights(root: Path, years: Tuple[int, int], ids: Optional[Sequence[str]] = None) -> Dict[str, float]:
    """Mean annual NASS production per county over ``years`` (inclusive), unnormalized.

    Kept separate from the weather period. ``gap.inputs.load_real`` uses one year range for both weather and
    production, so the recorded A11 run (d3ae6417) weighted counties by 1995-2023 production, not the
    1995-2014 weights of the original climate-gap and allocation runs. See docs/revision_phase5_report.md.
    """
    n = pd.read_parquet(Path(root) / "data/processed/nass_county_corn.parquet")
    b = n[n["year"].between(int(years[0]), int(years[1]))].dropna(subset=["production_mg"])
    prod = b.groupby(b["fips"].astype(str))["production_mg"].mean()
    keys = list(prod.index) if ids is None else [str(i) for i in ids]
    return {k: float(prod[k]) for k in keys if k in prod.index}


def season_tables(root: Path, weight_years: Optional[Tuple[int, int]] = None
                  ) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, float], pd.DataFrame, List[str]]:
    """Per-season county covariates (1995-2023), trial env-year covariates, weights, county xy, covariates.

    ``weight_years`` None (default) keeps the recorded A11 behaviour: production weights over the weather
    period 1995-2023. Pass e.g. (1995, 2014) to weight by a separate production period.
    """
    from trialshift.features import covariates as cov
    from trialshift.gap import inputs, pipeline
    from trialshift.gap.runner import _clean_weights
    from trialshift.revision.phase3_common import assert_no_2024
    gap = yaml.safe_load((root / "configs/climate_gap.yaml").read_text(encoding="utf-8"))
    covs = json.loads((root / "outputs/climate_gap/summary_metrics.json").read_text(encoding="utf-8-sig"))["covariates"]
    years = list(range(FIRST_WEATHER_YEAR, LAST_SEASON + 1))
    inp = inputs.load_real(root, (years[0], years[-1]))
    tables = pipeline.build_tables(inp, gap, trial_only=True)
    trial = tables.trial.dropna(subset=covs)
    assert_no_2024(trial, "season_year")
    settings = cov.covariate_settings(gap)
    kw = dict(covariates=settings["covariates"], base_temp_c=settings["base_temp_c"], cap_temp_c=settings["cap_temp_c"])
    rids = list(inp.regions["region_id"])
    rw = pipeline._region_windows(rids, years, gap)
    feats = cov.compute(inp.region_monthly, rw[["region_id", "season_year", "window_start", "window_end"]],
                        keys=["region_id"], **kw).features
    assert_no_2024(feats, "season_year")
    weights = _clean_weights(inp.regions)
    if weight_years is not None:
        weights = production_weights(root, weight_years, list(weights))
    sc = pd.read_parquet(root / "data/processed/study_counties.parquet").set_index("fips")
    import geopandas as gpd
    pts = gpd.GeoSeries(gpd.points_from_xy(sc["lon"], sc["lat"]), crs="EPSG:4326").to_crs("EPSG:5070")
    xy = pd.DataFrame({"x": pts.x.values, "y": pts.y.values}, index=sc.index.astype(str))
    return feats, trial, weights, xy, list(covs)


def _greedy_k(cand: np.ndarray, targ: np.ndarray, w: np.ndarray, ids: Sequence[str], k: int) -> List[str]:
    d = cdist(cand, targ)
    base = np.full(len(targ), d.max() + 1.0)
    prob = CoverageProblem(tuple(ids), np.ones(len(ids)), w, base, d)
    return greedy_select(prob, float(k)).selected


def _metric(targ: np.ndarray, w: np.ndarray, sites: np.ndarray) -> float:
    return float(w @ cdist(targ, sites).min(axis=1))


def _spread(xy: pd.DataFrame, ids: List[str], w: pd.Series, k: int) -> List[str]:
    pick = [max(ids, key=lambda i: (w[i], i))]
    p = xy.loc[ids].to_numpy(float)
    pos = {i: n for n, i in enumerate(ids)}
    dmin = np.linalg.norm(p - p[pos[pick[0]]], axis=1)
    while len(pick) < k:
        j = int(np.argmax(dmin))
        pick.append(ids[j])
        dmin = np.minimum(dmin, np.linalg.norm(p - p[j], axis=1))
    return pick


def run_selector(feats: pd.DataFrame, trial: pd.DataFrame, weights: Dict[str, float], xy: pd.DataFrame,
                 covs: Sequence[str], *, seasons: Optional[Sequence[int]] = None, window: Optional[int] = None,
                 draws: Optional[int] = None, seed: Optional[int] = None, min_wins: Optional[int] = None
                 ) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    seasons = list(seasons or phase5_param("selector", "held_out_seasons"))
    window = int(window or phase5_param("selector", "prior_window_years"))
    draws = int(draws or phase5_param("selector", "random_draws"))
    seed = int(seed if seed is not None else phase5_param("selector", "seed"))
    min_wins = int(min_wins or phase5_param("selector", "min_wins"))
    covs = list(covs)
    full = feats.groupby("region_id")["season_year"].nunique()
    ids = sorted(full[full == feats["season_year"].nunique()].index.astype(str))
    ids = [i for i in ids if i in weights and i in xy.index]
    f = feats.assign(region_id=feats["region_id"].astype(str))
    f = f[f["region_id"].isin(ids)].set_index(["region_id", "season_year"])[covs].sort_index()
    w = np.array([weights[i] for i in ids], float)
    w = w / w.sum()
    ws = pd.Series(w, index=ids)
    rng = np.random.default_rng(seed)
    rows = []
    for y in seasons:
        if y > LAST_SEASON:
            raise ValueError("held-out seasons stop at 2023")
        prior_years = list(range(y - window, y))
        prior = f[f.index.get_level_values(1).isin(prior_years)]
        mu = prior.mean()
        sd = prior.std(ddof=0).replace(0, 1.0)
        z = lambda a: ((a - mu) / sd).to_numpy(float)
        clim = z(prior.groupby(level=0).mean().loc[ids])
        last = z(f.xs(y - 1, level=1).loc[ids])
        real = z(f.xs(y, level=1).loc[ids])
        ty = trial[trial["season_year"] == y]
        k = int(len(ty))
        if k == 0:
            continue
        htp = z(ty[covs])
        pos = {i: n for n, i in enumerate(ids)}
        def score(sel: Sequence[str]) -> float:
            return _metric(real, w, real[[pos[s] for s in sel]])
        pcs = _greedy_k(clim, clim, w, ids, k)
        lss = _greedy_k(last, last, w, ids, k)
        ora = _greedy_k(real, real, w, ids, k)
        rnd = np.array([score(list(rng.choice(ids, size=k, replace=False))) for _ in range(draws)])
        geo = _spread(xy, ids, ws, k)
        r = {"season": y, "k_sites": k, "prior_seasons": f"{prior_years[0]}-{prior_years[-1]}",
             "prior_climate_selector": score(pcs), "historical_trial_placement": _metric(real, w, htp),
             "matched_random_median": float(np.median(rnd)), "matched_random_p5": float(np.percentile(rnd, RANDOM_PERCENTILES[0])),
             "matched_random_p95": float(np.percentile(rnd, RANDOM_PERCENTILES[1])), "geographic_spread": score(geo),
             "last_season_selector": score(lss), "realized_climate_reference": score(ora)}
        den = r["matched_random_median"] - r["realized_climate_reference"]
        r["skill_vs_random"] = float((r["matched_random_median"] - r["prior_climate_selector"]) / den) if den > 0 else None
        r["pcs_retained_in_reference"] = len(set(pcs) & set(ora))
        r["pcs_county_ids"] = ";".join(pcs)
        rows.append(r)
    table = pd.DataFrame(rows)
    n = len(table)
    w_htp = int((table.prior_climate_selector < table.historical_trial_placement).sum())
    w_rnd = int((table.prior_climate_selector < table.matched_random_median).sum())
    a, b = w_htp >= min_wins, w_rnd >= min_wins
    verdict = "supported" if a and b else ("partly supported" if a != b else "not supported")
    summary = {
        "seasons": n, "wins_vs_historical_trial_placement": w_htp, "wins_vs_matched_random_median": w_rnd,
        "wins_vs_geographic_spread": int((table.prior_climate_selector < table.geographic_spread).sum()),
        "wins_vs_last_season_selector": int((table.prior_climate_selector < table.last_season_selector).sum()),
        "median_skill_vs_random": float(table.skill_vs_random.median()) if n else None,
        "mean_metric": {m: float(table[m].mean()) for m in METHODS if m in table},
        "verdict": verdict, "decision_rule": RULE.format(m=min_wins, n=n),
        "n_candidate_counties": len(ids), "prior_window_years": window, "random_draws": draws, "seed": seed,
        "plan": "analysis_plan.md section 6, addendum 2026-12-21 (A11)",
    }
    return table, summary


def run(root: Optional[Path] = None):
    from trialshift.revision.compute_ledger import ComputePlan
    from trialshift.revision.phase3_common import Phase3Run
    root = Path(root) if root else ROOT
    plan = next(root.glob("outputs/revision/a9c487da-*/analysis_plan.md"))
    with Phase3Run.start(root, "phase5-prior-climate-selector", plan) as pr:
        pr.run.record.config = {**pr.run.record.config, "phase": PROPHASE, "analysis": "A11"}
        pr.project(ComputePlan("prior_climate_selector", fits=0, overhead_seconds=OVERHEAD_SECONDS))
        with pr.measure("prior_climate_selector", 0):
            feats, trial, weights, xy, covs = season_tables(root)
            table, summary = run_selector(feats, trial, weights, xy, covs)
        common = dict(
            assumptions=("Candidates and targets: 997 county points, production weights, unit hypothetical costs. "
                         "Selector inputs: seasons Y-10 to Y-1 only. Existing greedy distance-reduction objective with "
                         "no existing network. Metric: weighted standardized distance to the nearest selected site in "
                         "season Y."),
            limitations=("Out-of-sample backtest of climate representativeness only; yield and hybrid-ranking "
                         "usefulness are not validated. County points, not fields. Candidate counties were never observed "
                         "as trials. G2F trials were not placed for this metric. Separate from the in-sample A9 table."))
        pr.write(table, "selector_seasons.csv", ["SIMULATED"], units="weighted standardized climate distance (lower is better)",
                 period="held-out seasons 2014-2023; prior seasons Y-10 to Y-1", **common)
        pr.write(summary, "selector_summary.json", ["SIMULATED"], sample_size=int(len(table)), **common)
        pr.finish()
        return pr.run_id, table, summary


if __name__ == "__main__":
    rid, t, s = run()
    print(rid)
    print(t.round(PRINT_DECIMALS).to_string())
    print(json.dumps(s, indent=1))
