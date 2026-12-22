"""Analysis stage of the Phase 5 weather pilot (analysis plan A12). Run through Phase3Run; no model fit.
Exports are aggregates by zone and cell label: no field coordinates, no cell grid indices, no geometry.
"""
from __future__ import annotations
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import yaml
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from trialshift.allocation.greedy import build_problem, coverage, greedy_select  # noqa: E402
from trialshift.features import covariates as cov  # noqa: E402
from trialshift.features.baseline import baseline_spec  # noqa: E402
from trialshift.features.covariates import daily_to_monthly  # noqa: E402
from trialshift.gap import inputs, pipeline  # noqa: E402
from trialshift.gap.runner import _clean_weights  # noqa: E402
from trialshift.ingest.weather import parse_daymet_csv  # noqa: E402
from trialshift.revision.compute_ledger import ComputePlan  # noqa: E402
from trialshift.revision.phase3_common import Phase3Run  # noqa: E402
from trialshift.siteselect.params import phase5_param  # noqa: E402
from trialshift.siteselect.zones import climate_classes  # noqa: E402
import phase5_weather_pilot as P  # noqa: E402

FILE_YEARS = "1995_2023"


def cell_covariates(files: dict, gap: dict, years: list, covs: list) -> pd.DataFrame:
    """Baseline climatology (mean of the per-season covariates) per Daymet file, with the county pipeline's code."""
    st = cov.covariate_settings(gap)
    kw = dict(covariates=st["covariates"], base_temp_c=st["base_temp_c"], cap_temp_c=st["cap_temp_c"])
    frames = []
    for rid, f in files.items():
        daily = parse_daymet_csv(Path(f).read_text(encoding="utf-8"))
        daily.insert(0, "point_id", rid)
        frames.append(daily_to_monthly(daily, keys=["point_id"], yday_col="yday"))
    m = pd.concat(frames, ignore_index=True).rename(columns={"point_id": "region_id"})
    m = m[m["year"].between(years[0], years[-1])]
    rw = pipeline._region_windows(list(files), years, gap)
    res = cov.compute(m, rw[["region_id", "season_year", "window_start", "window_end"]], keys=["region_id"], **kw)
    excl: list = []
    clim = pipeline._climatology(res.features, years, covs, "pilot_cells", excl)
    return clim.set_index("region_id")[covs], excl


def gains(p) -> np.ndarray:
    """Standalone weighted distance-reduction gain of each candidate against the existing network."""
    return np.maximum(p.base_distance[None, :] - p.cand_distance, 0.0) @ p.weights


def top_ids(g: np.ndarray, ids: list, k: int) -> list:
    order = sorted(range(len(ids)), key=lambda i: (-round(float(g[i]), 12), ids[i]))
    return [ids[i] for i in order[:k]]


def expected_overlap(g_cell: np.ndarray, g_cty: np.ndarray, ids: list, k: int) -> float:
    """Expected top-k overlap when ties in the county gain are broken at random."""
    gc = np.round(g_cty, 12)
    cut = sorted(gc, reverse=True)[k - 1]
    above, tied = gc > cut, gc == cut
    slots = k - int(above.sum())
    p_in = np.where(above, 1.0, np.where(tied, slots / max(int(tied.sum()), 1), 0.0))
    cell_top = [ids.index(z) for z in top_ids(g_cell, ids, k)]
    return float(sum(p_in[i] for i in cell_top))


def analyze() -> None:
    s = P.settings()
    gap = yaml.safe_load((ROOT / "configs/climate_gap.yaml").read_text(encoding="utf-8"))
    covs = json.loads((ROOT / "outputs/climate_gap/summary_metrics.json").read_text(encoding="utf-8-sig"))["covariates"]
    spec = baseline_spec(gap)
    years = list(range(int(phase5_param("weather_pilot", "baseline_years")[0]),
                       int(phase5_param("weather_pilot", "baseline_years")[1]) + 1))
    assert (spec.start_year, spec.end_year) == (years[0], years[-1])
    tol = float(phase5_param("zones", "climate_tolerance_sd"))
    ks = [int(k) for k in phase5_param("weather_pilot", "select_k")]
    tops = [int(k) for k in phase5_param("weather_pilot", "topk")]
    rho_min = float(phase5_param("weather_pilot", "spearman_min"))
    t10_max = int(phase5_param("weather_pilot", "top10_overlap_max"))
    s10_max = int(phase5_param("weather_pilot", "select10_overlap_max"))
    with Phase3Run.start(ROOT, "phase5-weather-pilot", P.PLAN) as pr:
        pr.run.record.config = {**pr.run.record.config, "phase": 5}
        pr.project(ComputePlan("weather_pilot", fits=0, overhead_seconds=300.0))
        with pr.measure("weather_pilot", 0):
            tab = pd.read_parquet(P.PLAN_TABLE)
            dl = json.loads((P.PRIV / "weather_pilot_download.json").read_text(encoding="utf-8"))
            plan = json.loads(P.PLAN_JSON.read_text(encoding="utf-8"))
            inp = inputs.load_real(ROOT, (years[0], years[-1]))
            tables = pipeline.build_tables(inp, gap, with_scenarios=False)
            hist = tables.hist.set_index("region_id")[covs]
            trial = tables.trial.dropna(subset=covs)[covs]
            wts = _clean_weights(inp.regions)
            tids = [r for r in hist.index if wts.get(r) is not None]
            targ, w = hist.loc[tids], np.array([wts[r] for r in tids], float)
            cache = {c: n for c, n in P.cached_cells(s).items() if not n.startswith("D_")}
            cells = sorted(tab["cell_id"].unique())
            files = {}
            for c in cells:
                own = P.CELLS_DIR / f"{c}_{FILE_YEARS}.csv"
                files[c] = str(own if own.exists() else P.RAW_DAYMET / cache[c])
            clim, excl = cell_covariates(files, gap, years, covs)
            # check: the cell route reproduces the county pipeline on a county file
            chk = cell_covariates({"36011": str(P.RAW_DAYMET / f"C_36011_{FILE_YEARS}.csv")}, gap, years, covs)[0]
            repro = float(np.abs(chk.loc["36011"].values - hist.loc["36011"].values).max())
            label = {c: f"cell_{i + 1:03d}" for i, c in enumerate(cells)}
            z = tab.sort_values("zone_id").reset_index(drop=True)
            ids = z["zone_id"].tolist()
            v_cell = clim.loc[z["cell_id"]].to_numpy(float)
            v_cty = hist.loc[z["county"]].to_numpy(float)
            # (a) climate grouping
            c_cell = climate_classes(clim.loc[cells], tol, hist)
            cty_units = sorted(z["county"].unique())
            c_cty = climate_classes(hist.loc[cty_units], tol, hist)
            z["class_county"] = z["county"].map(c_cty).values
            z["class_cell"] = z["cell_id"].map(c_cell).values
            ct = pd.crosstab(z["class_cell"], z["class_county"])
            mapped = {r: sorted(ct.columns, key=lambda c: (-ct.loc[r, c], c))[0] for r in ct.index}
            z["class_cell_mapped"] = z["class_cell"].map(mapped)
            z["changed_class"] = z["class_cell_mapped"] != z["class_county"]
            # (b) ranking and (c) selection
            costs = np.ones(len(ids))
            p_cell = build_problem(trial, v_cell, targ, w, ids, costs)
            p_cty = build_problem(trial, v_cty, targ, w, ids, costs)
            g_cell, g_cty = gains(p_cell), gains(p_cty)
            rho = float(spearmanr(g_cell, g_cty).statistic)
            rank = {}
            for k in tops:
                a, b = top_ids(g_cell, ids, k), top_ids(g_cty, ids, k)
                rank[f"top{k}_overlap"] = len(set(a) & set(b))
                rank[f"top{k}_expected_overlap_random_county_ties"] = round(expected_overlap(g_cell, g_cty, ids, k), 2)
            sel_rows, sel = [], {}
            pos = {zid: i for i, zid in enumerate(ids)}
            for k in ks:
                s_cell = greedy_select(p_cell, float(k)).selected
                s_cty = greedy_select(p_cty, float(k)).selected
                s_cty_fill = s_cty + [zid for zid in ids if zid not in set(s_cty)][: k - len(s_cty)]
                ov, ov_f = len(set(s_cell) & set(s_cty)), len(set(s_cell) & set(s_cty_fill))
                sel[k] = {"overlap": ov, "overlap_filled": ov_f}
                for who, picks in (("cell", s_cell), ("county", s_cty), ("county_filled", s_cty_fill)):
                    ix = [pos[x] for x in picks]
                    sel_rows.append({"k": k, "picked_by": who, "n_selected": len(picks),
                                     "zones": ";".join(picks), "shared_with_cell_selection": len(set(picks) & set(s_cell)),
                                     "gain_under_cell_climate": coverage(p_cell, ix),
                                     "gain_under_county_climate": coverage(p_cty, ix)})
            selection = pd.DataFrame(sel_rows)
            for k in ks:
                a = selection[(selection.k == k) & (selection.picked_by == "cell")].iloc[0]
                b = selection[(selection.k == k) & (selection.picked_by == "county")].iloc[0]
                sel[k]["gain_cell_under_cell"] = float(a.gain_under_cell_climate)
                sel[k]["gain_county_pick_under_cell"] = float(b.gain_under_cell_climate)
                sel[k]["change_in_gain_under_cell"] = float(b.gain_under_cell_climate - a.gain_under_cell_climate)
                sel[k]["n_county_selected"] = int(b.n_selected)
            matters = bool(rho < rho_min or rank["top10_overlap"] <= t10_max or sel[10]["overlap"] <= s10_max)
            verdict = "finer weather matters" if matters else "county-level weather is adequate for this pilot"
            # exports
            diff = pd.DataFrame(v_cell - v_cty, columns=[f"{c}_cell_minus_county" for c in covs])
            zone_cmp = pd.concat([z[["zone_id", "county", "zone_area_ha", "zone_n_fields", "n_cells", "extent_km", "flag",
                                     "class_county", "class_cell", "class_cell_mapped", "changed_class"]].rename(
                columns={"flag": "too_large_or_heterogeneous", "n_cells": "field_cells", "zone_n_fields": "n_fields"}),
                diff], axis=1)
            zone_cmp["cell_label"] = z["cell_id"].map(label).values
            zone_cmp["gain_cell"], zone_cmp["gain_county"] = g_cell, g_cty
            zone_cmp["rank_cell"] = pd.Series(g_cell).rank(ascending=False, method="min").values
            zone_cmp["rank_county"] = pd.Series(g_cty).rank(ascending=False, method="min").values
            nz = z.groupby("cell_id").agg(n_zones=("zone_id", "size"), n_flagged_zones=("flag", "sum"))
            cells_df = clim.loc[cells].assign(cell_label=[label[c] for c in cells]).join(nz)
            cells_df["bytes"] = [int(Path(files[c]).stat().st_size) for c in cells]
            cells_df["source"] = ["downloaded for the pilot" if c not in cache else "cached" for c in cells]
            cells_df = cells_df.reset_index(drop=True)[["cell_label", "n_zones", "n_flagged_zones", "bytes", "source", *covs]]
            ranking = {"n_zones": len(ids), "n_targets": len(tids), "spearman": rho,
                       "county_distinct_gain_values": int(len(np.unique(np.round(g_cty, 12)))),
                       "cell_distinct_gain_values": int(len(np.unique(np.round(g_cell, 12)))), **rank,
                       "tie_rule": "top lists by gain descending, ties by zone ID ascending"}
            checks = {
                "verdict": verdict, "decision_rule": "finer weather matters if Spearman < " + f"{rho_min}" +
                " OR top-10 overlap <= " + f"{t10_max}" + " OR k=10 selection overlap <= " + f"{s10_max}",
                "rule_inputs": {"spearman": rho, "top10_overlap": rank["top10_overlap"],
                                "select10_overlap": sel[10]["overlap"]},
                "rule_parts_met": {"spearman": bool(rho < rho_min), "top10": bool(rank["top10_overlap"] <= t10_max),
                                   "select10": bool(sel[10]["overlap"] <= s10_max)},
                "zones": len(ids), "zones_by_county_touching": plan["zones_by_county_touching"],
                "unique_cells": len(cells), "cached_cells": int(sum(c in cache for c in cells)),
                "downloaded_cells": dl["downloaded"], "downloaded_bytes": dl["bytes"],
                "all_downloaded_cells_in_planned_cell": dl["all_cells_ok"],
                "heterogeneity_flags": int(z["flag"].sum()), "heterogeneity_rule": {
                    "max_cells_per_zone": s.max_cells_per_zone, "max_extent_km": s.max_extent_km},
                "flagged_zone_ids": z.loc[z["flag"], "zone_id"].tolist(),
                "representative_points_inside_field": int(z["rep_inside"].sum()),
                "classes": {"county_scenario": int(z["class_county"].nunique()), "cell_scenario": int(z["class_cell"].nunique()),
                            "share_zones_changing_class": float(z["changed_class"].mean()),
                            "zones_changing_class": int(z["changed_class"].sum()),
                            "contingency_cell_class_by_county_class": {str(r): {str(c): int(ct.loc[r, c]) for c in ct.columns}
                                                                       for r in ct.index}},
                "selection": {str(k): v for k, v in sel.items()},
                "cell_route_reproduces_county_pipeline_max_abs_diff": repro,
                "excluded_cells_incomplete_seasons": len(excl),
                "caveats": ["exploratory, no yield claim", "Daymet about 1 km; one cell does not represent a whole large zone",
                            "LOCA2 projections stay at about 6 km", "no field-level precision",
                            "county climate gives all zones of a county the same vector, so county ranks are tied"]}
        common = dict(
            assumptions=("Zones of Cayuga (36011) and Steuben (36101) from the Phase 5 pilot; one representative Daymet cell "
                         f"per zone; baseline seasons {years[0]}-{years[-1]}, the same covariates and windows as the county "
                         f"baseline ({', '.join(covs)}); gain against the existing trial network on the 997 county targets "
                         "with 1995-2014 production weights; unit costs; thresholds fixed in analysis plan A12."),
            limitations=("Exploratory pilot on two counties; no yield claim and no field-level precision. Daymet is about 1 km "
                         "and one cell does not represent a whole large zone; LOCA2 projections stay at about 6 km. County "
                         "climate gives every zone of a county one vector, so county rankings are tied."))
        pr.write(cells_df, "pilot_cells_summary.csv", ["OBSERVED"], units="baseline mean covariates; bytes",
                 period=f"{years[0]}-{years[-1]}", **common)
        pr.write(zone_cmp, "zone_weather_comparison.csv", ["OBSERVED"], units="covariate differences in covariate units; gain in "
                 "weighted standardized distance", period=f"{years[0]}-{years[-1]}", **common)
        pr.write(ranking, "ranking_comparison.json", ["OBSERVED"], sample_size=len(ids), period=f"{years[0]}-{years[-1]}", **common)
        pr.write(selection, "selection_comparison.csv", ["OBSERVED"], units="gain in weighted standardized distance",
                 period=f"{years[0]}-{years[-1]}", **common)
        pr.write(checks, "weather_pilot_checks.json", ["OBSERVED"], sample_size=len(ids), period=f"{years[0]}-{years[-1]}", **common)
        pr.finish()
    print(pr.run_id)
    print(json.dumps({k: checks[k] for k in ("verdict", "rule_inputs", "rule_parts_met", "classes", "selection",
                                              "heterogeneity_flags", "cell_route_reproduces_county_pipeline_max_abs_diff")}, indent=1))
    print(json.dumps(ranking, indent=1))
