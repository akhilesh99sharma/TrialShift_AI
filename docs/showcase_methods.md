# TrialShift AI Showcase: methods, evidence and credits

This document holds the full methods, glossary, evidence register, data sources, limitations and photo credits of the TrialShift AI Showcase. The site keeps only the key "How we know" points on each page and a short "Data and methods" section in the footer; this file is the long form (Requirement 25.6). It replaces the former Methods and evidence page.

TrialShift AI is a research project and a U.S. maize case study by Akhilesh Sharma, Cornell University. It is not a commercial service and gives no advice for real planting or investment decisions. Every number on the site is read from a precomputed export with a manifest. No number in this document is new: the figures below are quoted from the named export file and run ID, rounded only for display.

Contents: [Pipeline](#pipeline) | [Data sources](#data-sources) | [How we keep it honest](#how-we-keep-it-honest) | [Model comparison summary](#model-comparison-summary) | [Evidence labels](#evidence-labels) | [Limitations](#limitations-per-objective) | [Glossary](#glossary) | [Evidence register](#evidence-register) | [Photo credits](#photo-credits)

## Pipeline

Six stages, from public data to labelled exports. Each stage feeds the next, and nothing is shown that did not pass through all of them.

1. **Data sources** (Inputs). Public trial, weather, climate-projection, crop-statistics and county-boundary files, each with its release and licence status recorded.
2. **Climate features** (Describe). Each trial location and county is described by four growing-season climate numbers on a common scale.
3. **Coverage gap** (Climate Gap Map). We measure how far each county's climate is from the nearest climate the trials have sampled, and weight it by maize production.
4. **Yield prediction** (Variety Prediction). Models are tested on seasons they have not seen, with grouped splits and honest prediction intervals.
5. **Budget allocation** (Trial Planner). A transparent rule picks counties that close the most gap for a hypothetical budget, compared with simple baselines.
6. **Evidence-labelled exports** (Outputs). Every table and map the site shows is a precomputed export with a manifest and an evidence label.

## Data sources

Descriptions follow `docs/data_catalog.md` and `docs/IP_REGISTER.md`. No metric values appear here.

| Source | What it provides | Resolution | Release | Licence status |
|---|---|---|---|---|
| Genomes to Fields (G2F) | Public maize trial results and trial-site information. Only aggregate results leave the pipeline. | Trial plots grouped by location and year | CyVerse 2024 competition release, DOI 10.25739/78mn-4394 | Not confirmed. Record-level data are never published. |
| Daymet V4 R1 | Past daily weather (temperature and rainfall) for trial sites and county centres; the observed baseline. | 1 km grid, daily | Version 4 R1, DOI 10.3334/ORNLDAAC/2129 | Openly shared under EOSDIS data use and citation guidance. |
| LOCA2 (GFDL-ESM4, ACCESS-CM2) | Downscaled climate-model projections. Pathways ssp245 and ssp585, period 2041-2060 compared with 1995-2014, applied to Daymet as a delta (change) so the two products are not mixed directly. | 1/16 degree (about 6 km), monthly files used | LOCA2 version 2, run r1i1p1f1 | Not confirmed. |
| USDA NASS Quick Stats | County maize-for-grain harvested area and production, used to weight each county by how much maize it grows. | County, annual | Bulk file from the NASS datasets page | Terms of Service text not yet read. Redistribution not confirmed. |
| Census Gazetteer and county boundaries | County centre points (Gazetteer 2021) and county shapes (cartographic boundary file cb_2021_us_county_20m) for the maps, joined by county FIPS code. All counties are drawn as outlines; counties outside the analysis are shown in grey. | County; generalised at 1:20,000,000 and simplified for display | 2021 vintage | U.S. federal government work, public domain in the United States. |
| CARTO basemap | Background map tiles under the county layers (CARTO Positron, built on OpenStreetMap data). Local demo only. If it cannot load, the map falls back to plain county shapes. | Web map tiles | Requested live from the CARTO hosts, no key | Attribution required: (c) OpenStreetMap contributors (c) CARTO. Approved for the local demo only. |

## How we keep it honest

1. **Grouped splits and leakage checks.** Whole location-years are held out together, so a model is never tested on a season it has already seen part of. Checks look for any overlap between training and test groups.
2. **Hidden 2024 labels never used.** The 2024 competition yields were withheld by the organisers. They are excluded from training, tuning and evaluation, so no score here is a score against those labels.
3. **Evidence labels on everything.** Each result says whether it is observed, projected, predicted, simulated or illustrative, and a combined result takes the least-observed label.
4. **No invented results.** Every number on the site is read from a precomputed export with a manifest. If an export is missing, the page says "Not evaluated yet" instead of showing a value.
5. **Hypothetical costs.** Budgets and per-trial costs are stated assumptions used to compare strategies. They are not quotes, and the site makes no claim about financial return.
6. **The Decision_Log.** Every consequential choice, such as the data downloaded, the models used and the approvals given, is written to a dated, append-only log (`docs/decision_log.md`) with its alternatives and review status.

## Model comparison summary

These are retrospective tests: models are scored on past seasons they did not train on. Values are quoted from `web/public/data/exports/tables/model_comparison_table.csv` (manifest `model_comparison_table.manifest.json`, run ID `6ac30f75-1ff6-4869-82b5-3296ab2b3f28`, generated 2026-12-06T07:04:24Z, evidence label PREDICTED; source prediction run `c571455a-f914-417c-9e20-2c5f2f140df3`). Units: Mg/ha (MAE, RMSE); r2 dimensionless. Values are rounded to three decimals for display; the CSV holds full precision.

### Partition: primary

| Model | Role | Feature information | Test rows | Test environments | MAE | RMSE | R2 |
|---|---|---|---:|---:|---:|---:|---:|
| ridge | baseline | uses Retrospective_Features | 35808 | 54 | 2.392 | 3.013 | 0.105 |
| genomic_ridge | ml | uses Retrospective_Features | 35808 | 54 | 2.400 | 3.006 | 0.109 |
| genomic_ridge_env_only | ablation | uses Retrospective_Features | 35808 | 54 | 2.386 | 3.009 | 0.108 |
| genomic_ridge_genotype_only | ablation | uses only information available before planting | 35808 | 54 | 2.568 | 3.200 | -0.009 |
| hgb | ml | uses Retrospective_Features | 35808 | 54 | 2.444 | 3.103 | 0.051 |
| hgb_env_only | ablation | uses Retrospective_Features | 35808 | 54 | 2.489 | 3.160 | 0.016 |
| hgb_genotype_only | ablation | uses only information available before planting | 35808 | 54 | 2.494 | 3.137 | 0.030 |

### Partition: future_like

| Model | Role | Feature information | Test rows | Test environments | MAE | RMSE | R2 |
|---|---|---|---:|---:|---:|---:|---:|
| ridge | baseline | uses Retrospective_Features | 18164 | 27 | 2.451 | 3.032 | 0.190 |
| genomic_ridge | ml | uses Retrospective_Features | 18164 | 27 | 2.310 | 2.864 | 0.277 |
| genomic_ridge_env_only | ablation | uses Retrospective_Features | 18164 | 27 | 2.454 | 3.036 | 0.188 |
| genomic_ridge_genotype_only | ablation | uses only information available before planting | 18164 | 27 | 2.688 | 3.307 | 0.036 |
| hgb | ml | uses Retrospective_Features | 18164 | 27 | 2.160 | 2.728 | 0.344 |
| hgb_env_only | ablation | uses Retrospective_Features | 18164 | 27 | 2.499 | 3.132 | 0.136 |
| hgb_genotype_only | ablation | uses only information available before planting | 18164 | 27 | 2.627 | 3.228 | 0.082 |

### Prediction-interval calibration

Quoted from `web/public/data/exports/tables/calibration_table.csv` (run ID `6ac30f75-1ff6-4869-82b5-3296ab2b3f28`, generated 2026-12-06T07:04:24Z, evidence label PREDICTED). Interval widths are in the units of the yield target (Mg/ha (MAE, RMSE)).

| Partition | Model | Role | Target coverage | Empirical coverage | Calibrated flag | Mean interval width |
|---|---|---|---:|---:|---|---:|
| primary | ridge | baseline | 0.80 | 0.784 | True | 7.284 |
| primary | genomic_ridge | ml | 0.80 | 0.735 | False | 6.686 |
| primary | genomic_ridge_env_only | ablation | 0.80 | 0.784 | True | 7.286 |
| primary | genomic_ridge_genotype_only | ablation | 0.80 | 0.767 | True | 7.698 |
| primary | hgb | ml | 0.80 | 0.742 | False | 6.882 |
| primary | hgb_env_only | ablation | 0.80 | 0.765 | True | 7.356 |
| primary | hgb_genotype_only | ablation | 0.80 | 0.773 | True | 7.551 |
| future_like | ridge | baseline | 0.80 | 0.808 | True | 7.985 |
| future_like | genomic_ridge | ml | 0.80 | 0.786 | True | 7.220 |
| future_like | genomic_ridge_env_only | ablation | 0.80 | 0.807 | True | 7.994 |
| future_like | genomic_ridge_genotype_only | ablation | 0.80 | 0.746 | False | 7.886 |
| future_like | hgb | ml | 0.80 | 0.843 | True | 7.788 |
| future_like | hgb_env_only | ablation | 0.80 | 0.820 | True | 8.578 |
| future_like | hgb_genotype_only | ablation | 0.80 | 0.741 | False | 7.656 |

How to read it: models labelled "uses Retrospective_Features" take the realized growing-season weather as input, so their results describe retrospective prediction on past seasons and cannot be produced before the season is known. Small differences between models may lie within split-to-split variation, because one random grouped split and one most-recent-year holdout are evaluated and no repeated folds are used. The benchmark reports model skill only and does not recommend any variety. Full text: the limitations field of the manifest named above.

## County climate profile, production layer and product features (M5g)

Two aggregate county exports, built by `scripts/build_county_profile_exports.py` from the processed monthly tables (no G2F record-level data) through the usual manifest and run record:

- `climate_gap/county_climate_profile.csv`: one row per analysis county with the observed season climate (`tmax_mean`, `tmin_mean`, `precip_total`, `gdd_monthly_approx`, 1995-2014) and the change under SSP245 and SSP585 (mean of the two climate models). Units are read from the manifest. Observed values are labelled OBSERVED, changes PROJECTED.
- `climate_gap/county_production.csv`: mean annual maize production in bushels (1995-2014) and the production weight used by the gap score.

The map's "Maize production" measure and the county panel (climate profile, compare two counties, county report as CSV or print-styled HTML) read only these files and the existing county exports in the browser. A county outside the analysis shows "Not in analysis (outside top 95% of production)" and no value. The Trial Planner leads with a count of new trial sites; the hypothetical cost multipliers are an optional "what if" view. No cost data, dollar amount or ROI figure exists.

## Evidence labels

Every result carries one of these five labels. A combined result takes the least-observed label.

- **OBSERVED.** Measured values from real data, such as past weather and recorded trial results.
- **PROJECTED.** Values from climate model projections of a future scenario. They describe a possible future, not a certain one.
- **PREDICTED.** Values estimated by a statistical or machine-learning model rather than measured.
- **SIMULATED.** Values produced by running a computer experiment under stated assumptions, such as a trial-allocation run.
- **ILLUSTRATIVE.** Example values made up to show how something looks. They carry no research result.

## Limitations per objective

### Climate Gap Map (where to test)

- Climate suitability is not operational feasibility. No candidate county has been assessed for land, cooperators or logistics.
- Projections are scenarios from two climate models and two pathways, not predictions of what will happen.
- The coverage threshold is a calibrated choice, and the climate description leaves out radiation, humidity, heat extremes and dry spells.
- The public G2F network does not represent all commercial or public trials.
- Counties outside the analysis (outside the top 95 percent of production) are drawn in grey with no value; nothing is invented for them.

Manifest text, quoted from `web/public/data/climate_gap/summary_metrics.manifest.json` (run ID `e0b397f5-4348-4690-a75d-febd0a0047f4`, generated 2026-12-05T15:50:39Z):

> Projections are scenarios, not forecasts or observations. Trial-location coverage does not verify operational feasibility. Candidate regions and climate analogues are climate suitability only; their operational status is not assessed. Seasonal precipitation is not soil water status: it ignores soil storage, runoff, irrigation and evapotranspiration. gdd_monthly_approx uses monthly mean temperatures without daily clipping at the 10/30 degC thresholds; its bias direction is uncertain (the 10 degC floor biases low, the 30 degC cap biases high). The bias is not shared equally by all groups, because the cap binds mainly in hot and projected counties, and it is not removed. Projected covariates are the Daymet 1995-2014 baseline plus a per-county, per-month LOCA2 change (additive for temperature, ratio for precipitation). LOCA2 temperature is a county average and LOCA2 precipitation is the 1/16-degree cell nearest the county centroid, so the delta carries that spatial mismatch. Change in variability is not represented. Targets are counties represented by the Census internal point, not by cropland. Counties use the fixed 1 May to 30 September window; trial environments use their planting date. Two climate models (one run each) and two pathways for one 20-year period: the range across them understates structural uncertainty and is not a probability interval. Coverage_Threshold is a calibrated percentile of historical distances. By construction about 5 percent of historical counties lie above it, so the observed share is not an independent finding. Solar radiation and VPD are omitted for all groups; extreme heat days and dry spells are out of scope (daily LOCA2 data are not used). Heat-extreme and drought-spell exposure is not assessed. G2F is a public trial network and does not represent all commercial or public maize trials. Production weights are the mean 1995-2014 NASS corn-for-grain production of the counties in the study set (997 counties, 95 percent of published production); future cropping patterns are not modeled. Trial environments without coordinates, outside the Daymet extent or without weather for the full season window (including the 2024 test-year environments) are excluded and listed in coverage_exclusions.csv. PCA is an explanatory visualization only; every reported coverage metric is computed from Coverage_Distance in the full standardized covariate space. County polygons are now provided; maps draw county shapes from the Census boundary file.

Note: the last sentence of this quotation is out of date for the Showcase. The maps now draw county outlines from the Census file cb_2021_us_county_20m (see Data sources); the quoted manifest text is shown unchanged.

### Variety Prediction (what to select)

Quoted from `web/public/data/prediction/limitations.json` (manifest `limitations.manifest.json`):

- Models labeled 'uses Retrospective_Features' take realized growing-season weather (planting date to 30 September, Daymet monthly values) as input. Their results describe retrospective prediction on past seasons and cannot be produced before the season is known.
- One random grouped split (whole location-years, 60/20/20) and one most-recent-year holdout are evaluated. No repeated folds are used, so per-fold mean and standard deviation are not reported; small differences between models may be within split-to-split variation.
- Hyperparameters are fixed in configs/prediction.yaml (HistGradientBoosting max_iter 200, early stopping off); nothing was tuned on test data and the tune partition is used only to calibrate the conformal intervals.
- The public G2F network covers a limited set of sites in the United States; results do not describe other regions, other crops or private breeding programs.
- 89 hybrids (1895 records) have no genotype row. Genotype-based models give them zero principal-component values (the training mean), so on those records they rely on environment information only.
- 20 of 272 environments have no weather covariates (no coordinates or incomplete season coverage); missing environment values are replaced by the training median inside each model (no imputation outside the training fit).
- Soil tests exist for part of the environments and their timing relative to planting is not confirmed. Precipitation totals are not soil water status.
- Within-environment rank metrics (Spearman, top-k) are undefined for models without genotype information because their predictions are constant inside an environment.
- Split-conformal intervals are calibrated on the tune partition; coverage on a test partition from a different year can deviate, which the calibrated flag reports.
- Held-out predictions and failure cases are plot-level G2F records and stay under outputs/prediction/restricted/; exported tables are aggregated to environment level.
- The benchmark reports model skill only. It does not recommend hybrids or varieties, and rank metrics are evaluation statistics, not selections.
- The 2024 competition labels are excluded; the final test partitions are drawn from 2014-2023.

### Trial Planner (what to test next)

- Budgets and costs are hypothetical assumptions used to compare strategies.
- A selected county is a climate-space suggestion only, not a recommended trial site.
- Results come from simulation on exported scores and are not field outcomes.

Manifest text, quoted from `web/public/data/allocation/assumptions.manifest.json` (run ID `e82d1048-5f46-45f4-af74-01448247075b`, generated 2026-12-06T06:58:44Z):

> The forward allocation study is a simulation. Selected counties are climate suitability candidates (the climate is poorly covered by existing trials); their operational feasibility is not assessed and they are not recommended sites. All costs and budgets are hypothetical relative units, not industry cost data. The state-stratum cost multiplier is an assumption. No return-on-investment or monetary claim is made; the only value statements are measured coverage differences against matched baselines. Decision_Unit site_year is realized as a county centroid with one projected season: the ensemble-mean 2041-2060 climatology (Daymet baseline plus the LOCA2 change). Interannual variability, soil and management are not represented, and a county centroid is not a cropland location. Coverage is a distance in a four-variable season covariate space. Higher coverage does not by itself mean more useful trial information. Targets are weighted by mean 1995-2014 NASS corn production; future cropping patterns are not modeled. The coverage-only baseline ignores these weights by design. The retrospective experiment uses OBSERVED G2F outcomes with SIMULATED selection. Selection_Panel years and Evaluation_Panel years are disjoint by construction. It rests on a single Evaluation_Panel year of about 27 site-years and a handful of selected site-years, so differences between strategies can be within noise; results are reported as measured. The retrospective evaluator uses realized growing-season weather (Retrospective_Features). It is not a pre-planting forecast. The Evaluation_Panel climate is treated as known when selecting; outcomes are not. The genotype-aware extension (variety by site tests) is optional and not implemented. G2F is a public trial network and does not represent all commercial or public maize trials.

## Glossary

Every term and metric used on the site, in plain language. The site renders the same entries from `web/src/ui/glossary.ts`.

### Where to test

- **Coverage distance** (`coverage_distance`). How far a county's growing-season climate is from the closest climate that field trials have actually sampled. Climate is described by temperature, rainfall and heat accumulation, put on a common scale. A small distance means trials already cover that kind of climate; a large distance means they do not.
- **Coverage threshold** (`coverage_threshold`). The cut-off on coverage distance. It is set from the distances seen in past, real trial data, so it marks what is ordinary for the existing trial network. A county beyond the cut-off counts as under-represented.
- **Gap score** (`gap_score`). A single number for how much a county's climate is missing from today's trials, weighted by how much maize the county grows. It is zero when the county is within the coverage threshold. It grows as the county moves further beyond the threshold and as its share of production rises.
- **Production weight** (`production_weight`). A county's share of total maize grain production over the baseline years, scaled so all counties in the analysis add up to one. It makes a gap in a major growing county count for more than the same gap in a minor one.
- **Maize production** (`maize_production`). The mean annual bushels of corn for grain a county produced over the baseline years that have a published value. Counties without a published value get no colour. It is the raw quantity behind the production weight; it is not a measure of how suitable the county is.
- **Candidate region** (`candidate_region`). A county ranked as a place where a new trial could help close a climate gap. A candidate is a climate suggestion only. Whether a trial could run there in practice has not been assessed.
- **Climate space** (`climate_space`). A chart-friendly view where each trial location and each county is a point placed by its growing-season climate. Points far from any trial point are climates the trials have not covered.
- **Season covariates** (`covariate_set`). The four growing-season climate summaries used to compare places: average daily high temperature, average daily low temperature, total rainfall and an approximate heat accumulation (growing degree days) for the season.
- **Growing degree days** (`gdd`). A running total of warmth that crops can use for growth. Warmer days add more. Here it is approximated from monthly averages rather than daily records.
- **Scenario** (`scenario`). A precomputed view of the climate: the observed recent past, or one of two future pathways. The site only switches between results that were already computed. Nothing is recalculated in your browser.
- **SSP245** (`ssp245`). A middle-of-the-road future pathway used in climate projections, where greenhouse gas emissions are moderate. It is one plausible future, not a prediction of what will happen.
- **SSP585** (`ssp585`). A high-emissions future pathway used in climate projections. It is a stress-test case for climate, not a prediction of what will happen.
- **Baseline period** (`baseline_period`). The stretch of recent past years that both the historical weather data and the climate projections cover. Projected changes are measured against it so the two sources line up.
- **Trial location** (`trial_location`). A place where a public maize field trial was grown. Only aggregate climate summaries per location are shown, never individual plot records.

### What to select

- **Observed versus predicted** (`observed_vs_predicted`). A comparison of what was measured in the field with what a model estimated for the same plots. Points near the diagonal line mean the model was close.
- **Prediction task** (`prediction_task`). One named question a model is tested on, for example estimating yield for known hybrids in environments the model has not seen.
- **Holdout** (`holdout`). Data kept out of training and tuning, such as a whole later year, and used only to score the models. It shows how a model behaves on conditions it has not learned from.
- **Split definition** (`split_definition`). The written record of which groups of data went to training, tuning and testing, fixed before any model was scored so results cannot be steered.
- **Baseline** (`baseline`). A simple reference method that a new method has to beat to be worth using, for example predicting the average. Reporting it shows whether the more complex model adds anything.
- **MAE (mean absolute error)** (`mae`). The average size of the model's misses, ignoring direction. Lower is better. It is in the same unit as the quantity predicted.
- **RMSE (root mean squared error)** (`rmse`). Like MAE, but large misses count extra. Lower is better. When RMSE is much larger than MAE, a few big errors are present.
- **R-squared** (`r2`). The share of the variation in the measured values that the model accounts for. Higher is better. It can be below zero when a model does worse than simply predicting the average.
- **Spearman rank correlation** (`spearman`). How well the model puts hybrids in the right order from best to worst, regardless of exact values. One means a perfect ordering, zero means no relation.
- **Top-k overlap** (`top_k`). Of the k best hybrids according to the measurements, the share that the model also puts in its own top k. It matters when the aim is choosing a short list.
- **Conformal interval** (`conformal_interval`). A range around a prediction built from the model's past errors on held-out data, so that it is meant to contain the true value at a stated rate. A narrower interval means more precise, and its observed coverage is checked, not assumed.
- **Calibration** (`calibration`). Whether stated uncertainty can be trusted: when intervals are said to contain the truth a given share of the time, they do so about that often in held-out data.
- **Retrospective** (`retrospective`). An evaluation done after the season using weather that had already happened. It shows what a method could have done in past data. It does not claim the method can be used before planting.
- **Retrospective features** (`retrospective_features`). Climate inputs computed from the weather that actually occurred during the growing season. They are not known before planting, so models using them are judged as retrospective studies.
- **Climate models agreeing** (`models_agreeing`). How many of the climate models in the projection place a county beyond the coverage threshold. A county that all models flag is a firmer candidate than one that only a single model flags.

### What to test next

- **Allocation** (`allocation`). Choosing which candidate counties to add trials in, given a limited budget, so that the chosen set closes as much of the climate gap as possible.
- **Greedy allocation** (`greedy_allocation`). A step-by-step selection that, at each step, picks the county that closes the most remaining gap per unit of assumed cost, until the budget is used. It is simple and fast, and not guaranteed to be the best possible set.
- **Random baseline** (`random_baseline`). A comparison where counties are picked at random under the same budget, repeated many times. The shaded band shows the range of outcomes luck alone would give.
- **Stratified baseline** (`stratified_baseline`). A comparison that spreads picks evenly across regions or climate groups instead of targeting gaps, under the same budget.
- **Coverage-only baseline** (`coverage_only_baseline`). A comparison that targets under-covered climates but ignores how much maize each county produces.
- **Budget** (`budget`). The limit on how much testing can be added, expressed in the same relative units as the cost assumptions. It is a modelling input, not a real funding amount.
- **New trial site** (`new_trial_site`). One additional county chosen to host new trials. The default Planner view works in a count of new sites and assumes no cost. Costs only appear in the optional what-if view, where they are hypothetical.
- **Hypothetical cost** (`hypothetical_cost`). A made-up cost assumption used only to compare strategies. Costs are labelled hypothetical because no real trial costs were collected.
- **Decision unit** (`decision_unit`). The thing being chosen. Here it is a county centre paired with one projected season.
- **Marginal gain** (`marginal_gain`). How much extra climate coverage one more county adds at the step it is chosen, given the counties already chosen. Gains usually shrink as the list grows.
- **Coverage closed** (`coverage_fraction`). The share of today's weighted climate distance to the existing trials that a set of new counties removes. Zero means no change; larger means more of the climate gap is covered.

### Evidence and data

- **Evidence label** (`evidence_label`). A tag on every result saying what kind of evidence it is: observed, projected, predicted, simulated or illustrative. When results are combined, the least-observed kind wins, so a label never overstates how real a number is.
- **OBSERVED** (`observed`). Measured values from real data, such as past weather and recorded trial results.
- **PROJECTED** (`projected`). Values from climate model projections of a future scenario. They describe a possible future, not a certain one.
- **PREDICTED** (`predicted`). Values estimated by a statistical or machine-learning model rather than measured.
- **SIMULATED** (`simulated`). Values produced by running a computer experiment under stated assumptions, such as a trial-allocation run.
- **ILLUSTRATIVE** (`illustrative`). Example values made up to show how something looks. They carry no research result.
- **Not evaluated yet** (`not_evaluated`). Shown when a result has not been computed or its file is missing. The site never fills the gap with an invented value.
- **Provenance** (`provenance`). Where a result came from: the data source, the run that produced it, when it was produced, and what to keep in mind when reading it.
- **Manifest** (`manifest`). A small file that travels with every exported result and records its evidence label, source, units, scenario, period, assumptions and limitations.
- **Run ID** (`run_id`). A unique code for one execution of the analysis, so any figure can be traced to the exact run that made it.
- **Daymet** (`daymet`). A gridded daily weather dataset of North America built from station measurements. It supplies the historical weather in this project.
- **LOCA2** (`loca2`). A set of climate-model projections downscaled to a fine grid across North America. It supplies the future scenarios in this project.
- **USDA NASS** (`nass`). The U.S. Department of Agriculture's statistics service. Its county records of maize grain production give each county's production weight.
- **Genomes to Fields (G2F)** (`g2f`). A public, multi-site maize field-trial network. It does not represent all commercial or public trials. Only aggregates are used here, never record-level data.
- **Research project** (`research_project`). This site presents academic research on a U.S. maize case study. It is not a commercial service and offers no advice for real planting or investment decisions.

## Evidence register

Aggregate result files listed in `web/public/data/showcase_index.json`, each with its own evidence label and run ID. Static figure images (PNG and SVG) are omitted from this list. 37 files are listed. Raw data, hidden labels and record-level files are not included (Decision_Log D-022).

| File | Page | Evidence label | Run ID | Generated at |
|---|---|---|---|---|
| `allocation/assumptions.json` | Trial Planner | SIMULATED | `e82d1048-5f46-45f4-af74-01448247075b` | 2026-12-06T06:58:44Z |
| `allocation/candidate_scores.csv` | Trial Planner | SIMULATED | `e82d1048-5f46-45f4-af74-01448247075b` | 2026-12-06T06:58:44Z |
| `allocation/county_selection_ssp245.geojson` | Trial Planner | SIMULATED | `89639e73-c265-4ea8-9012-45777d4bf629` | 2026-12-08T22:03:05Z |
| `allocation/county_selection_ssp585.geojson` | Trial Planner | SIMULATED | `89639e73-c265-4ea8-9012-45777d4bf629` | 2026-12-08T22:03:05Z |
| `allocation/matched_budget_comparison.csv` | Trial Planner | SIMULATED | `e82d1048-5f46-45f4-af74-01448247075b` | 2026-12-06T06:58:44Z |
| `allocation/retrospective_metrics.json` | Trial Planner | SIMULATED | `e82d1048-5f46-45f4-af74-01448247075b` | 2026-12-06T06:58:45Z |
| `allocation/selected_counties.csv` | Trial Planner | SIMULATED | `e82d1048-5f46-45f4-af74-01448247075b` | 2026-12-06T06:58:44Z |
| `allocation/selected_counties_map.geojson` | Trial Planner | SIMULATED | `e82d1048-5f46-45f4-af74-01448247075b` | 2026-12-06T06:58:44Z |
| `allocation/sensitivity_grid.json` | Trial Planner | SIMULATED | `e82d1048-5f46-45f4-af74-01448247075b` | 2026-12-06T06:58:44Z |
| `climate_gap/candidate_regions.csv` | Climate Gap Map | PROJECTED | `e0b397f5-4348-4690-a75d-febd0a0047f4` | 2026-12-05T15:50:38Z |
| `climate_gap/climate_space_comparison.csv` | Climate Gap Map | PROJECTED | `e0b397f5-4348-4690-a75d-febd0a0047f4` | 2026-12-05T15:50:38Z |
| `climate_gap/climate_space_explanatory.csv` | Climate Gap Map | PROJECTED | `e0b397f5-4348-4690-a75d-febd0a0047f4` | 2026-12-05T15:50:38Z |
| `climate_gap/county_gap_observed.geojson` | Climate Gap Map | OBSERVED | `89639e73-c265-4ea8-9012-45777d4bf629` | 2026-12-08T22:03:05Z |
| `climate_gap/county_gap_ssp245.geojson` | Climate Gap Map | PROJECTED | `89639e73-c265-4ea8-9012-45777d4bf629` | 2026-12-08T22:03:05Z |
| `climate_gap/county_gap_ssp585.geojson` | Climate Gap Map | PROJECTED | `89639e73-c265-4ea8-9012-45777d4bf629` | 2026-12-08T22:03:05Z |
| `climate_gap/coverage_observed.csv` | Climate Gap Map | OBSERVED | `e0b397f5-4348-4690-a75d-febd0a0047f4` | 2026-12-05T15:50:37Z |
| `climate_gap/coverage_projected.csv` | Climate Gap Map | PROJECTED | `e0b397f5-4348-4690-a75d-febd0a0047f4` | 2026-12-05T15:50:37Z |
| `climate_gap/gap_map_observed.geojson` | Climate Gap Map | OBSERVED | `e0b397f5-4348-4690-a75d-febd0a0047f4` | 2026-12-05T15:50:37Z |
| `climate_gap/gap_map_ssp245.geojson` | Climate Gap Map | PROJECTED | `e0b397f5-4348-4690-a75d-febd0a0047f4` | 2026-12-05T15:50:37Z |
| `climate_gap/gap_map_ssp585.geojson` | Climate Gap Map | PROJECTED | `e0b397f5-4348-4690-a75d-febd0a0047f4` | 2026-12-05T15:50:38Z |
| `climate_gap/methodology_metadata.json` | Climate Gap Map | PROJECTED | `e0b397f5-4348-4690-a75d-febd0a0047f4` | 2026-12-05T15:50:39Z |
| `climate_gap/sensitivity.json` | Climate Gap Map | PROJECTED | `e0b397f5-4348-4690-a75d-febd0a0047f4` | 2026-12-05T15:50:39Z |
| `climate_gap/summary_metrics.json` | Climate Gap Map | PROJECTED | `e0b397f5-4348-4690-a75d-febd0a0047f4` | 2026-12-05T15:50:39Z |
| `climate_gap/trial_map.geojson` | Climate Gap Map | OBSERVED | `e0b397f5-4348-4690-a75d-febd0a0047f4` | 2026-12-05T15:50:37Z |
| `exports/methods_descriptions.json` | Across pages | SIMULATED | `6ac30f75-1ff6-4869-82b5-3296ab2b3f28` | 2026-12-06T07:04:24Z |
| `exports/tables/calibration_table.csv` | Across pages | PREDICTED | `6ac30f75-1ff6-4869-82b5-3296ab2b3f28` | 2026-12-06T07:04:24Z |
| `exports/tables/coverage_vs_budget_table.csv` | Across pages | SIMULATED | `6ac30f75-1ff6-4869-82b5-3296ab2b3f28` | 2026-12-06T07:04:24Z |
| `exports/tables/model_comparison_table.csv` | Across pages | PREDICTED | `6ac30f75-1ff6-4869-82b5-3296ab2b3f28` | 2026-12-06T07:04:24Z |
| `exports/us_counties.json` | Across pages | OBSERVED | `2521dad7-86e0-47e5-bd3b-edec48539dd8` | 2026-12-15T18:27:26Z |
| `exports/us_states.json` | Across pages | OBSERVED | `2521dad7-86e0-47e5-bd3b-edec48539dd8` | 2026-12-15T18:27:27Z |
| `prediction/comparisons.json` | Variety Prediction | PREDICTED | `c571455a-f914-417c-9e20-2c5f2f140df3` | 2026-12-05T15:53:35Z |
| `prediction/leakage_checks.json` | Variety Prediction | PREDICTED | `c571455a-f914-417c-9e20-2c5f2f140df3` | 2026-12-05T15:53:35Z |
| `prediction/limitations.json` | Variety Prediction | PREDICTED | `c571455a-f914-417c-9e20-2c5f2f140df3` | 2026-12-05T15:53:35Z |
| `prediction/metrics.csv` | Variety Prediction | PREDICTED | `c571455a-f914-417c-9e20-2c5f2f140df3` | 2026-12-05T15:53:35Z |
| `prediction/metrics.json` | Variety Prediction | PREDICTED | `c571455a-f914-417c-9e20-2c5f2f140df3` | 2026-12-05T15:53:35Z |
| `prediction/model_descriptions.json` | Variety Prediction | PREDICTED | `c571455a-f914-417c-9e20-2c5f2f140df3` | 2026-12-05T15:53:35Z |
| `prediction/split_metadata.json` | Variety Prediction | PREDICTED | `c571455a-f914-417c-9e20-2c5f2f140df3` | 2026-12-05T15:53:35Z |

Files deliberately not exported (restricted or not cleared):

- `outputs/prediction/env_level_failure_cases.csv`: location-year rows of a redistribution-restricted source (Requirement 15.9); not cleared
- `outputs/prediction/env_level_predictions.csv`: location-year rows of a redistribution-restricted source (Requirement 15.9); not cleared

## Photo credits

Every photograph on the site is stored locally. All were published under a public-domain or free licence, except the landing drone photo and video (`drone-corn-plots`), which are the project author's own footage (2023) and are not openly licensed. This table lists every entry of `web/public/img/credits.json` (mirrored in `web/src/ui/credits.json`). Diagrams and the logo are original to this project; no asset or code from another project was used.

| Image | Author | Licence | Source page | Retrieved |
|---|---|---|---|---|
| hero-maize-sunset | Oliversamson1 | [CC0 1.0 Universal (public domain dedication)](https://creativecommons.org/publicdomain/zero/1.0/) | [Original page](https://commons.wikimedia.org/wiki/File:Sunset_over_Maize_Fields_in_Rural_Uganda.jpg) | 2026-12-09 |
| field-plots | Lynn Betts, USDA Natural Resources Conservation Service | [Public domain (work of the U.S. federal government)](https://www.usa.gov/government-works) | [Original page](https://commons.wikimedia.org/wiki/File:NRCSIA99045_-_Iowa_(2795)(NRCS_Photo_Gallery).jpg) | 2026-12-09 |
| corn-ears | Lynn Betts, USDA Natural Resources Conservation Service | [Public domain (work of the U.S. federal government)](https://www.usa.gov/government-works) | [Original page](https://commons.wikimedia.org/wiki/File:NRCSIA99104_-_Iowa_(2907)(NRCS_Photo_Gallery).jpg) | 2026-12-09 |
| drought-cracked-field | Tim McCabe, USDA Natural Resources Conservation Service | [Public domain (work of the U.S. federal government)](https://www.usa.gov/government-works) | [Original page](https://commons.wikimedia.org/wiki/File:NRCSAR83002_-_Arkansas_(267)(NRCS_Photo_Gallery).jpg) | 2026-12-09 |
| drought-soil-closeup | Wilfredo Rodríguez (Wilfredor) | [CC0 1.0 Universal (public domain dedication)](https://creativecommons.org/publicdomain/zero/1.0/) | [Original page](https://commons.wikimedia.org/wiki/File:Polygonal_cracks_in_drought-dried_soil_near_La_Guardia,_Margarita_Island,_Venezuela.jpg) | 2026-12-09 |
| storm-farmland | Charles O'Rear (U.S. National Archives, Documerica) | [Public domain (work of the U.S. federal government)](https://www.usa.gov/government-works) | [Original page](https://commons.wikimedia.org/wiki/File:SUN_RAYS_THROUGH_STORM_CLOUDS_OVER_GRAFTON,_IN_THE_FARMLANDS_WEST_OF_LINCOLN_-_NARA_-_547356.jpg) | 2026-12-09 |
| aerial-contour-farms | Erwin Cole, USDA Natural Resources Conservation Service | [Public domain (work of the U.S. federal government)](https://www.usa.gov/government-works) | [Original page](https://commons.wikimedia.org/wiki/File:NRCSIA99360_-_Iowa_(3413)(NRCS_Photo_Gallery).jpg) | 2026-12-09 |
| aerial-patchwork-fields | Jesse Allen, NASA Earth Observatory | [Public domain (work of the U.S. federal government)](https://www.nasa.gov/nasa-brand-center/images-and-media/) | [Original page](https://commons.wikimedia.org/wiki/File:Precision_Farming_in_Minnesota_-_Natural_Colour.jpg) | 2026-12-09 |
| midwest-waterway | Bob Nichols, USDA Natural Resources Conservation Service | [Public domain (work of the U.S. federal government)](https://www.usa.gov/government-works) | [Original page](https://commons.wikimedia.org/wiki/File:NRCSIL00018_-_Illinois_(4143)(NRCS_Photo_Gallery).jpg) | 2026-12-09 |
| drone-corn-plots | Akhilesh Sharma | [All rights reserved, original footage by the project author](https://github.com/akhilesh99sharma/TrialShift_AI) | [Original page](https://github.com/akhilesh99sharma/TrialShift_AI) | 2026-12-22 |

Maps use the CARTO basemap with OpenStreetMap data, credited on each map. County boundaries: U.S. Census Bureau, cb_2021_us_county_20m.
