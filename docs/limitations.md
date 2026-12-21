# Limitations

Status (2026-12-06, task 12.2): consolidated after milestones M0 to M3. Limitations follow from the design and governing documents and from the executed runs (`docs/milestones/M1.md` to `M3.md`, `outputs/*/limitations.*`). Computed numbers appear only where a limitation depends on them; results stay in the milestone files and `outputs/`.

This project makes no manuscript claim. Open items that need the Project_Owner (PENDING REVIEW rows in `docs/decision_log.md`) and license statuses still unconfirmed (G2F, LOCA2, NASS Terms of Service; see `docs/IP_REGISTER.md`) limit what may be released.

## Retrospective features
Retrospective_Features are computed from realized growing-season weather and are not available before planting. Models using them are retrospective evaluations. They do not provide a prospective forecasting capability.

## Climate-suitability status of candidate environments
Climate suitability is not operational feasibility. For every candidate environment the status is one of verified, unverified or not assessed. A status other than "not assessed" needs recorded evidence (for example a documented cooperator, field availability or agronomic review); none exists in this project.

Status per candidate environment: **not assessed** for all of them (checked 2026-12-06).
- `outputs/climate_gap/candidate_regions.csv`: 201 candidate counties, `label` = climate_suitability, `operational_status` = not assessed in every row.
- `outputs/allocation/selected_counties.csv`: 259 selection rows covering 75 distinct counties across pathways, cost assumptions and budgets, `operational_status` = not assessed in every row.
- `docs/climate_suitability_status.csv`: one row per distinct county in either file (262 counties), `climate_suitability_status` = not assessed in every row, `evidence_source` empty in every row.

A county appearing in either list is a climate-space candidate only. It is not a recommended trial site, and no claim about land, cooperators, soils, management, irrigation, infrastructure or logistics is made.

## General
- License status is unconfirmed for G2F (this DOI), LOCA2 and the NASS Terms of Service (`docs/IP_REGISTER.md`). Record-level G2F data and unconfirmed-license data are not redistributed. Cornell IP and data review is PENDING.
- Changes to analysis choices after results were seen are not recorded for Objectives 2 and 3 (D-019, D-020). For Objective 1 the headline metric (D-M1-01) is not pre-registered. Several `cfg-*` parameters and D-010, D-012, D-016 to D-020 are PENDING REVIEW.
- G2F is a public trial network. It does not represent all commercial or public maize trials. Coverage results do not describe industry-wide coverage.
- Projections are scenarios, not forecasts or observations.
- Data source availability, versions and units are recorded in `docs/data_catalog.md`; license status is recorded in `docs/IP_REGISTER.md` and remains unconfirmed for three sources.
- The 2024 observed yields (`Testing_data/7_Testing_Observed_Values.csv`) are excluded from all training, tuning and evaluation. Model results are therefore not scored against the public 2024 labels.
- G2F record-level data are never published; only aggregate results are exported.
- Illustrative and DEMO materials carry no evidential weight.

## Objective 1: Climate-gap assessment (WHERE)
- Precipitation is not soil water status.
- Season windows are approximated from planting dates or a regional calendar; results are tested for sensitivity to a shift of at least 14 days.
- Historical and projected products differ in climatology and bias; a Baseline_Period or bias treatment is required and its choice affects results.
- Coverage is measured in a limited set of interpretable covariates: growing-season tmax_mean, tmin_mean, precip_total and a monthly-approximation GDD.
- Solar radiation and VPD are omitted for all groups because LOCA2 has no counterpart (decision 2026-11-30). Water-stress and radiation effects are therefore not represented in coverage.
- Extreme heat days and dry spells are out of scope: they need daily LOCA2 files (over 100 GB). Heat-extreme and drought-spell exposure are not assessed (decision 2026-11-30).
- GDD uses monthly mean temperatures, not daily values. It ignores within-month variability. The bias direction is uncertain (the 10 degC floor biases low, the 30 degC cap biases high) and is not shared equally by all groups, because the cap binds mainly in hot and projected counties; it is not removed.
- Projections use two models (GFDL-ESM4, ACCESS-CM2, one run each), so the model range understates structural uncertainty.
- Coverage_Threshold is a calibrated choice, not a physical boundary.
- Production weights use current production as the reference; future cropping patterns are not modeled.
- Projections are limited to at most two pathways, one 20-year period and a named model subset. Uncertainty across scenarios is a range, not a probability.
- Projected covariates use a delta on the Daymet baseline (D-016): LOCA2 county-average temperature and nearest-cell precipitation are compared with Daymet at the county centroid pixel; changes in variability and extremes are not represented.
- Counties are represented by one internal point and a fixed 1 May to 30 September window, trials by their planting-date window; GDD and precipitation totals differ in window length between the two groups.
- By construction about 5 percent of historical counties lie above the 95th-percentile threshold; the observed share is not an independent finding.
- Trial coverage uses 252 usable location-years at 199 locations; 43 of 295 environments were excluded (16 without coordinates, 27 without full-window Daymet weather).
- The stability of the candidate-region ranking under the sensitivity alternatives was not tested (not executed). Only the headline shares were re-computed per alternative.
- 23 of the 27 environments excluded for a missing month are 2024 environments (Daymet 1995-2023 ends before their season), so no 2024 environment is in the trial set.
- Climate analogues do not verify that a location can host a trial.
- Not every extreme future climate is a desirable breeding target.

## Objective 2: Yield-prediction benchmark (WHAT)
- Retrospective features, see above.
- New-hybrid prediction is evaluated only where the data support it.
- Predictions under projected climate are extrapolation and are flagged. They are not verified future yields.
- Prediction intervals are reported only with an empirical coverage check.
- Model feature importance does not establish genetic causation.
- No recommendation of commercial varieties or genotype names absent from the input data.
- M2 run (2026-12-05): the new-hybrid task is not evaluated (19 hybrids / 28 records in the primary test set and 7 hybrids / 110 records in the 2023 holdout, below the 20 / 200 minimum).
- M2 run: one random grouped split and one 2023 holdout only. Model ranking differs between them (primary: no ML model beats ridge in MAE; 2023: hgb and genomic_ridge do), so the ranking is not established. R² is low (primary 0.051 to 0.109 for the full models).
- M2 run: 4 of 14 conformal interval runs fall more than 5 points below the 0.80 target (primary genomic_ridge and hgb; 2023 genotype-only ablations). Those intervals are under-covered.
- M2 run: 89 hybrids (1,895 records) have no genotype row and 20 of 272 environments have no weather covariates; fallbacks are described in `outputs/prediction/limitations.json`.
- M2 run: G2F EC covariates were not used and projected-climate predictions were not produced.
- Plot-level held-out predictions are restricted and stay under `outputs/prediction/restricted/`.

## Objective 3: Budget-aware trial allocation (WHAT NEXT)
- Costs are hypothetical assumptions, not observed industry costs. No ROI or dollar-savings claims.
- Historical records cannot reveal outcomes of experiments never conducted. A selection benefit is reported only when the observed Selection_Panel and a disjoint Evaluation_Panel support it; otherwise it is reported as not identifiable.
- Model-predicted yields are not ground truth for evaluation.
- Results are for one Decision_Unit and one candidate pool; they do not generalize to other units without a new analysis.
- Genotype-aware allocation is OPTIONAL and not implemented unless approved.
- M3 run: site_year is a county centroid with one projected season (ensemble mean 2041-2060); interannual variability, soil and management are not represented. Selected counties are climate suitability candidates, not recommended sites.
- M3 run: coverage is a distance in a four-variable season covariate space; higher coverage does not by itself mean more useful trial information. Targets use 1995-2014 NASS production weights, with no future cropping change.
- M3 retrospective: one Evaluation_Panel year (2023, 27 site-years) and 5 to 28 selected site-years per strategy. Greedy MAE was worse than the random mean at budget 10 (5.668 against 4.417), so differences between strategies can be within noise. The evaluator uses realized growing-season weather and is not a pre-planting forecast.
- M3 run: the genotype-aware extension and integer optimization were not executed.
- Showcase (M5b): the climate-gap export text (manifest limitations and methodology metadata) still says "County polygons are not available; maps show county centroids as points". That is out of date: county shapes are drawn from the Census boundary file (D-025, task 16.1). The export was not edited and the pipeline was not rerun; the site adds a note next to that sentence wherever it is shown. Regenerating the export would remove the stale sentence.
- Showcase (M5b): the exported PNG and SVG figures (PCA and calibration on Methods, retrospective comparison on What to test next) have small text because they are pipeline outputs for papers. The site shows them full width, in a collapsed section or details block, with a link to open them full size.
