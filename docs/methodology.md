# Methodology

Status (2026-12-06, task 12.2): consolidated for Objectives 1 to 3 and the common framework from the executed milestones M0 to M3. No section was deleted; the Objective sections keep their original design text and add the executed run. This file describes methods. Numerical results are in `docs/milestones/` and `outputs/`, and are not repeated here except where a number defines a method (for example a threshold rule). Every methodological change has a dated entry in `docs/decision_log.md` (date, choice, alternatives considered, rationale). Decisions marked PENDING REVIEW there are still awaiting the Project_Owner.

All parameter values are in `configs/`. Values listed as PENDING in the Decision_Log (`cfg-*` rows) are unreviewed placeholders.

## Choices, alternatives and rationale (consolidated)
Dates are ISO 8601. "Log" is the Decision_Log id. Review status is as recorded in `docs/decision_log.md` on 2026-12-05.

| Area | Choice | Alternatives considered | Rationale | Date | Log | Review status |
|---|---|---|---|---|---|---|
| Document precedence | `Kiro_Prompt.md` over `project_brief.extracted.md` | treat both as equal | stated by the Project_Owner; the brief is kept as DEFERRED roadmap | 2026-11-30 | D-001 | accepted |
| Weather source | Daymet V4 R1, one source for trial sites and county targets | PRISM; NASA POWER (the G2F files) | vapor pressure and radiation available; point API answered without credentials; one source for both groups avoids a source mismatch in the coverage distance | 2026-11-30 | D-004 | APPROVED |
| Projection source | LOCA2 (CMIP6), GFDL-ESM4 and ACCESS-CM2 (r1i1p1f1), ssp245 and ssp585, 2041-2060 | LOCA (CMIP5, RCP) | scenarios are CMIP6 SSPs; 1/16 degree | 2026-11-30 | D-005 | APPROVED |
| Covariates | tmax_mean, tmin_mean, precip_total, monthly-approximation GDD. Solar radiation and VPD dropped for all groups. Extreme heat days and dry spells out of scope | keep radiation for historical groups only; other projection product; daily LOCA2 files | a covariate is used only when inputs exist for trials, historical targets and projected targets; daily files exceed 100 GB per model | 2026-11-30 | D-006, D-008, cfg-covariates | APPROVED |
| Hidden labels | `Testing_data/7_Testing_Observed_Values.csv` excluded from training, tuning and evaluation | post-hoc validation on the public 2024 yields | the brief forbids using hidden challenge labels; the explicit path plus an extended filename pattern is enforced by the ingest guard | 2026-11-30 | D-007, cfg-hidden-pattern | APPROVED |
| G2F redistribution | record-level G2F data never published; aggregates only | none | Project_Owner decision; licence not confirmed | 2026-11-30 | gate g2f-record-level-redistribution | APPROVED |
| LOCA2 subset | monthly files: county-average tasmax and tasmin, full-grid monthly pr (nearest cell to the centroid) | one model only; USGS county summaries; daily files | fits the approved 7.6 GB estimate (measured 8.07 GB, +6%) | 2026-11-30, 2026-12-02 | D-008, D-012 | APPROVED (D-008); D-012 PENDING REVIEW |
| County study set | 997 counties: top counties by mean NASS corn-for-grain production 1995-2014, 95.008% of summed production | all 2,335 counties; top 1,500 | owner rule for more than about 1,500 counties | 2026-12-02 | D-009 | accepted |
| County centroids | Census 2021 Gazetteer internal points | population-weighted or cropland-weighted centroids | registration-free, small, keyed by the same FIPS as NASS; not a cropland centroid | 2026-12-02 | D-010 | PENDING REVIEW |
| Weather points | 219 trial locations + 997 county centroids = 1,216 Daymet requests, 1995-2023 | G2F NASA POWER only; geocode the 16 environments without coordinates | same source for trials and regions; no invented coordinate | 2026-12-02 | D-011 | accepted |
| Baseline alignment | 1995-2014 overlap of Daymet and LOCA2 historical, plus a delta treatment | quantile-mapping bias correction (needs daily data); raw LOCA2 (about 11% drier than Daymet) | the only common period; keeps Daymet as the single historical scale | 2026-11-30, 2026-12-04 | cfg-baseline-method, D-013, D-016 | baseline APPROVED; D-016 PENDING REVIEW |
| Coverage threshold | 95th percentile of historical nearest-trial distances, Euclidean on standardized covariates | 90th or 99th percentile (run as sensitivity); other metrics | declared before calibration; calibrated on historical data only | placeholder, 2026-11-30 | cfg-threshold-rule | PENDING |
| Season window | recorded planting date to 30 September for trials; fixed 1 May to 30 September for counties | fixed calendar for all (run as sensitivity) | the M1 run built 279 trial windows from recorded planting dates and none from the regional calendar; counties have no planting date | placeholder, 2026-11-30 | cfg-season-window | PENDING |
| Headline metric | production-weighted share of counties above threshold, mean over four scenario x model results | unweighted share; single scenario | fixes one reporting definition in advance of M1 reporting | 2026-12-05 | D-M1-01 | PENDING REVIEW |
| Prediction split | grouped by location-year, 60/20/20, seed 101, plus a 2023 holdout | repeated grouped folds (not run) | whole environments held out; Split_Definition written before evaluation | 2026-12-05 | cfg-split, D-018, D-019 | cfg-split PENDING; D-018, D-019 PENDING REVIEW |
| Genotype reduction | centered TruncatedSVD, 50 components, fit on training hybrids only | PCA on plot-level rows; all SNPs; no reduction | memory and no test information in the fit | 2026-12-05 | D-017 | PENDING REVIEW |
| Prediction protocol | no hyperparameter tuning; tune partition only calibrates conformal intervals; test read once per model; ridge baseline | small grid on the tune partition; repeated folds; EC covariates | avoids selection effects on a single split | 2026-12-05 | D-018 | PENDING REVIEW |
| Result reporting | Objective 2 results reported unchanged; new-hybrid task "not evaluated" | lower the minimum test size after seeing results | changing it after seeing test results would select on the test partition | 2026-12-05 | D-019 | PENDING REVIEW |
| Allocation protocol | Decision_Unit site_year (county centroid); retrospective Selection_Panel 2014-2021, Evaluation_Panel 2023; evaluator genomic_ridge; 100 random seeds; hypothetical costs 1/2/4 and budgets 5/10/20/40; results reported unchanged | other panel years; second evaluation year; unweighted targets only; real cost data | no real cost data exist; changing panels, costs or budgets after seeing results would select on the outcome | 2026-12-06 | D-020, cfg-costs-budgets, cfg-decision-unit | PENDING REVIEW |
| Climate-suitability status | every candidate and selected county labelled `climate_suitability` with operational status `not assessed` | claim feasibility from climate similarity | no field, cooperator or agronomic evidence exists; see `docs/limitations.md` and `docs/climate_suitability_status.csv` | 2026-12-06 | task 12.2 | accepted (a labelling rule, no analysis) |

Analyses that were designed but not executed are listed in `docs/milestones/M1.md` and `docs/milestones/M2.md` ("not executed"); this file does not describe them as done.

## Data acquisition and processing (M0 to M1)
- Sources, versions, access paths, sizes and licence status: `docs/data_catalog.md`. Per-file sha256 values: `outputs/raw_checksums.json` (1,262 files, 9.62 GB: 1,216 Daymet CSV, 30 LOCA2 NetCDF, 14 G2F, 1 NASS, 1 Census). Raw files stay under `data/raw/`, are never overwritten and are not committed.
- Any download above the 5 GB threshold, or any registration-gated or paid source, goes through `decision_gate` and is logged before the download. The only such gate approved so far is `data_readiness_download` (LOCA2, 2026-11-30).
- Joins, attrition and unit handling follow `ingest/validate.py`: no imputation; unit mismatches without a defined conversion are excluded; learned preprocessing is fitted on the training partition only. The ingestion report is `outputs/ingest/ingestion_report.json`.
- Yield unit: Mg/ha at 15.5% grain moisture (G2F). NASS acres and bushels convert with 56 lb per bushel and 0.4047 ha per acre (config).

## Common framework
- Reproducibility: pinned environment, config-driven parameters, deterministic seeds, Run_Record with sha256 hashes, one CLI per analysis with a smoke mode.
- Evidence labels: OBSERVED, PROJECTED, PREDICTED, SIMULATED, ILLUSTRATIVE. A combined result takes the least-observed label.
- Exports: every artifact has a Manifest (run_id, generated_at, source, data_version, evidence_type, units, scenario, period, split, sample_size, assumptions, limitations, status).

## Objective 1: Climate-gap assessment (WHERE), milestone M1
Specification as designed. The choices that were fixed during M0 and M1 are in the consolidated table above and in the two sections that follow; where they differ from this list (covariate set, weather and projection source, scenarios), the later sections apply:
- Season_Window: recorded planting dates where valid, otherwise a fixed regional calendar; sensitivity shifts of at least 14 days earlier and later.
- Covariate_Set: growing-degree days, extreme heat days, seasonal precipitation, dry-spell indicators; VPD only if inputs exist for trial location-years, historical target regions and projected target regions. Same definitions and units for all three groups.
- Historical weather: one Weather_Source (candidates Daymet, PRISM). Projections: one Projection_Source (candidates LOCA2, LOCA), at most two emissions pathways, one 20-year mid-century period, named model subset.
- Baseline alignment: Baseline_Period of at least 20 years, or a documented bias or delta treatment.
- Coverage_Distance: standardized nearest-neighbor distance (standardized with trial mean and standard deviation); Coverage_Threshold calibrated on historical data with a rule declared before calibration.
- Weighting: USDA NASS harvested area or production, normalized over included regions; unweighted metrics also reported.
- Sensitivity: threshold, covariate composition, weighting, climate models and scenarios; uncertainty range across scenarios.
- PCA or clustering only as explanatory visualization.

## Time horizon of the allocation

**Time horizon.** The Trial Planner is a simulation of a 2041-2060 network. Each candidate county is represented by its projected mid-century climate. The result is not a recommendation for next-season field placement.

## Objective 1 covariates: monthly-approximation GDD (task 6.1, approved 2026-11-30)
- Covariate_Set: `tmax_mean`, `tmin_mean`, `precip_total`, `gdd_monthly_approx`. Solar radiation and VPD are dropped for all groups (no LOCA2 counterpart). Extreme heat days and dry spells are out of scope (they need daily LOCA2 data, over 100 GB).
- One function (`features.covariates.compute`) handles trial location-years, historical regions and projected regions. Input is a monthly table; daily Daymet is first aggregated to monthly (`daily_to_monthly`: mean tmax and tmin, summed precipitation), and LOCA2 monthly files are used directly, so all groups share identical logic.
- Formula: for each month overlapping the Season_Window, `GDD_m = d_m * max(0, min(Tmean_m, 30) - 10)` with `Tmean_m = (tmax_mean_m + tmin_mean_m) / 2` (degC), `d_m` the number of window days in that month; GDD is the sum over months. Season temperatures are day-weighted means; precipitation is the monthly total prorated by covered days.
- Limitation: the monthly mean is not clipped day by day at the 10 and 30 degC thresholds, so by Jensen's inequality this underestimates daily-method GDD. The bias is not removed and is not shared equally by all groups: the 30 degC cap binds mainly in hot months and in hot and projected counties, so the bias can differ between trial location-years, historical counties and projected counties. Its direction is uncertain, because the floor at 10 degC (convex, biases low) and the cap (concave, biases high) act in opposite directions; it does not always underestimate.
- Seasonal precipitation is not soil water status.
- Daymet uses a 365-day calendar (Dec 31 is dropped in leap years); dates are rebuilt from `yday`, so late-December days fall in the correct month.
- Windows lacking any overlapped month, or with null values, are excluded to `coverage_exclusions.csv` with a reason. No imputation.
- Baseline: 1995-2014 overlap of Daymet and LOCA2 historical (20 years). Season_Window sensitivity shifts: plus and minus 14 days (`season_window.shift_days`).
## Objective 1 run: targets, projection delta, Gap_Score (task 6.4, D-016)
- Command: `.venv\Scripts\python.exe scripts\run_climate_gap.py` (full, writes `outputs/climate_gap/`); `--smoke` uses the DEMO fixture and writes ILLUSTRATIVE files to `outputs/smoke/climate_gap/`. Config: `configs/climate_gap.yaml`.
- Trials: one season per G2F environment with coordinates, Daymet at the trial point for its own year, window from the recorded planting date to 30 September. Environments without coordinates, outside the Daymet extent or without full-window weather (including 2024) are excluded and listed in `coverage_exclusions.csv`.
- Targets: 997 study counties (D-009), represented by the Census internal point (D-010). Historical target = mean over 1995-2014 of the season covariates (fixed 1 May to 30 September window).
- Projection delta: per county, model, pathway and calendar month, tmax and tmin add (LOCA2 2041-2060 mean minus LOCA2 1995-2014 mean) to each Daymet baseline month; precipitation is multiplied by the ratio of the two means (additive in mm, clipped at 0, where the historical LOCA2 mean is below 1 mm). Covariates are computed per baseline year, then averaged. This puts all groups on the Daymet scale and removes the LOCA2 dry bias (D-013) from the comparison. Variability change is not represented.
- Coverage_Threshold: 95th percentile of historical distances to the nearest trial location-year (unweighted), so about 5 percent of historical counties are above it by construction.
- Gap_Score of a region: `w_r * max(0, d_r - T) / T`, `w_r` the production weight normalized over included regions (`1/n` unweighted). Production = mean NASS corn-for-grain production over 1995-2014 in published years (missing stays missing). Shares above threshold are reported weighted and unweighted.
- Scenarios: ssp245 and ssp585, 2041-2060, GFDL-ESM4 and ACCESS-CM2; the ensemble is the equal-weight mean over models. Uncertainty range = min and max across the four scenario x model results and across the two pathway ensembles.
- Sensitivity: threshold (90, 99), covariate subsets, weighting, models, pathways, season windows shifted by 14 days, and trial windows all on the fixed calendar.
- Headline metric (D-M1-01): the production-weighted share of counties above threshold, averaged over the four scenario x model results; the sensitivity output uses the same definition (`primary_metric` in `sensitivity.json`). The observed-baseline share is a calibration check.
- Candidate regions: counties above threshold in at least one scenario x model, ranked by mean Gap_Score, label `climate_suitability`, operational status `not assessed`. The present-day analogue is the county whose baseline climate is nearest to the ensemble-mean projected climate. PCA is written only to `*_explanatory.*` files and the figure.
## Objective 2: Yield-prediction benchmark (WHAT), milestone M2
Specification as designed (the executed run is described in the next subsection):
- Tasks: observed hybrids in new environments; new hybrids only where feasible.
- Splits: whole location-years or years held out; grouped tuning; final untouched test partition; Split_Definition written before evaluation.
- Models: simple baseline (default ridge), one or two ML alternatives (genomic ridge or GBLUP, gradient boosting), environment-only and genotype-only ablations where data allow.
- Leakage checks: shared groups, duplicate plots and aggregates, preprocessing fit on training only, tuning isolation.
- Metrics: MAE, RMSE, R² (explicit "undefined" when not defined), within-environment Spearman, top-k, per-fold variation with sample sizes. Intervals: split-conformal 80% with empirical coverage check.
- Retrospective features are labeled retrospective.

### Objective 2 run (task 8.8, run c571455a-f914-417c-9e20-2c5f2f140df3, D-017, D-018)
- Data: G2F GxE training release 2014-2023, 164,921 plot records, 272 location-year environments; 2024 labels never read. Features: Daymet season covariates (planting date to 30 September, monthly approximation GDD), soil tests, planting day of year, genotype components. Site code and coordinates are not features.
- Splits (seed 101, whole location-years): one random grouped 60/20/20 split (primary) and one 2023 holdout (future_like). Split_Definition written to `outputs/prediction/split_definition.json` before evaluation. No repeated folds.
- Models: ridge (baseline), genomic_ridge and hgb (HistGradientBoostingRegressor, `max_iter` 200), each with environment-only and genotype-only ablations. Genotype reduction: centered TruncatedSVD, 50 components, fit on training hybrids only (D-017). No hyperparameter tuning (D-018).
- Intervals: split-conformal 80%, calibrated on the tune partition; calibrated flag = empirical coverage within 5 points of 0.80.
- Leakage checks (4 per model-partition run) must pass before any metric is written. Within-environment Spearman and top-k need at least 10 records per environment and genotype information.
- New-hybrid task: not evaluated, hybrid-disjoint test set below 20 hybrids / 200 records.
- Results and caveats: `docs/milestones/M2.md`.

## Objective 3: Budget-aware trial allocation (WHAT NEXT), milestone M3
Planned:
- One Decision_Unit (site, site-year or variety-by-site test); no mixing.
- Greedy coverage gain per cost, deterministic with lexicographic tie-break.
- Baselines under identical costs, pool and constraints: equal or stratified, random over many seeds, coverage-only where applicable.
- Retrospective validation: disjoint Selection_Panel and Evaluation_Panel; outcomes masked until selection; "not identifiable" reported when the panel cannot support it.
- Cost and budget sensitivity grid with hypothetical costs. No ROI or dollar savings.

### Objective 3 run (task 10.9, run e82d1048-5f46-45f4-af74-01448247075b, D-020)
- Decision_Unit `site_year`, realized as a county centroid with the ensemble-mean 2041-2060 projected season. Candidate pool: 997 counties per pathway (ssp245, ssp585).
- Objective: weighted Coverage_Distance reduction over targets weighted by mean 1995-2014 NASS corn production. Greedy gain per cost with lexicographic tie-break. Hypothetical costs 1, 2, 4 (state-stratum multiplier 1.5 for states with no G2F location), budgets 5, 10, 20, 40.
- Matched baselines (same costs, pool, constraints, budget; fairness checked in 24 of 24 cells): stratified by state, random over 100 seeds (mean, 5th and 95th percentile), coverage-only (unweighted targets).
- Retrospective validation: Selection_Panel years 2014-2021, Evaluation_Panel year 2023, 2022 unused; disjoint on genotype, site and year; `genomic_ridge` fitted on the selected site-years and scored on the Evaluation_Panel (MAE, RMSE, within-environment Spearman, climate coverage). Evidence label SIMULATED.
- Equal-cost experiment (revision): every site has unit cost 1; each comparator (greedy, stratified, coverage-only, random) selects exactly k distinct sites, with k = 1, 2, 5, 10, 20, 40; the random comparator uses at least 100 seeded draws. Checks and results are in outputs/revision/<run_id>/allocation/equal_cost_checks.json (invariants only here; no result numbers quoted).
- Not executed: genotype-aware extension (OPTIONAL), integer optimization.
- Results and caveats: `docs/milestones/M3.md`.

## Integrated exports (M4)
Figures (SVG or PDF plus PNG at 300 dpi or more), CSV tables, methods descriptions, exports index; each traceable to a Run_Record.

## Evidence labels in the executed work
- Objective 1 coverage of the observed baseline: OBSERVED. Coverage under LOCA2 scenarios: PROJECTED (scenario results, not forecasts).
- Objective 2 held-out predictions: PREDICTED, with the retrospective qualifier, because the covariates use realized season weather.
- DEMO fixtures and smoke outputs: ILLUSTRATIVE, never mixed with real results.

## Change history
Methodological changes are recorded in `docs/decision_log.md` (D-001 to D-019, D-M1-01 and the `cfg-*` and gate rows). Changes made after test or run results were seen: none recorded for Objective 2 (D-019). For Objective 1 the headline metric is recorded in D-M1-01 (2026-12-05, the same day as the full run); the log does not state whether it was fixed before or after the run, so treat it as not pre-registered.
