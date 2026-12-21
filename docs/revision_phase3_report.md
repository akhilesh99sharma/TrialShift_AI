# Phase 3 report: new analyses A1 to A10

Date: 2026-12-21. Plan: `outputs/revision/a9c487da-eb8a-49a5-8004-2b5c7b4d2306-61f2e9e-dirty/analysis_plan.md` (pre-registered, with two addenda). Every number below was read from the files in `outputs/revision/<run_id>/`. Negative and contradicting results are kept as computed. No 2024 label was read. The original outputs were not changed (guard verdict `ok` in every run).

## Run register

Run folders end in `-61f2e9e-dirty` unless shown. Short ids are the first 8 characters.

| Short id | Full id prefix | Analysis | Status |
|---|---|---|---|
| a9c487da | a9c487da-eb8a-49a5-8004-2b5c7b4d2306 | plan | completed |
| 94747760 | 94747760-8baf-4bd2-b9e1-8be0d23565ed | A1 | final |
| c9bc92d2 | c9bc92d2-7ca1-4560-bb17-a37315a65b67 | A2 | final |
| 3d2025e4 | 3d2025e4-6e09-4f30-876e-cd5abc53e063 (`-2cfa3df-dirty`) | A2 cross-check, equal cost | completed earlier, kept |
| 0bf6807e | 0bf6807e-2b8c-47e2-8a72-68bbbce6e9f2 | A3 | final |
| a557ad53 | a557ad53-ac3e-4f05-a0ad-23f1235f3b96 | A4 | final |
| 658f98f3 | 658f98f3-aa92-41b0-920f-8d022bf86446 | A5, A8 (original split) | final |
| 6fa8ee86 | 6fa8ee86-d49d-491b-be3a-61af81809a03 | A5 (out-of-fold), A6, A7 on repeated, location and rolling splits | final |
| 24b871e3 | 24b871e3-a4fe-418b-ab34-8c443f1f5bde | A7 (original split) | final |
| 8c466f47 | 8c466f47-dae2-47a7-9476-dcf30d3525ef | A9 (reworded export, same table) | final |
| 7643fc0b | 7643fc0b-9322-4549-a34c-500287bd9e0c | A9 first completed run | superseded by 8c466f47, kept (its `planner_separation.json` text "return on investment" failed the export contract test; the table is byte-identical; by owner choice that one phrase was reworded to "financial return" in place, so the sha256 values recorded for this file in its manifest and run record are now stale) |
| abf61952, a6bbce14 | abf61952-11c0-4a12-a5e7-dbfc2026df4c, a6bbce14-fa1e-4ab9-ad8a-0ab40b659c27 | A5 earlier versions | superseded by 658f98f3, kept |
| e17b0bfe | e17b0bfe-0687-4e49-a9b8-d7dc8f3cc792 | A1 duplicate | superseded by 94747760, kept |
| ca16644c | ca16644c-4b4e-4409-9339-6c1991d5bda9 | A9 first attempt | failed, kept (see A9) |
| 4f90eeb8, d8497dca | 4f90eeb8-2726-4741-b3bc-ec2361b8f9e9, d8497dca-2e79-4c22-9a9b-148d0d76e375 | A5 attempts | failed, kept (stored environment MAE disagreed with record-level predictions) |

## A1. Gap transitions (Requirement 27)

- **Question.** Which projected gaps are new, and which were already outside the historical cutoff?
- **Result.** The 5-by-2 county table reproduces the aggregate checks exactly (792, 39, 29, 34, 53 at or below the cutoff; 4, 7, 9, 5, 25 above). 201 of 997 counties have at least one flag. 78 have all 4 flags: 53 within the historical cutoff, 25 already outside. By production weight, new gaps are 8.48% of production, persistent gaps 2.64%, and flagged counties together 11.12%. New gaps are 76.2% of the flagged share.
- **Pre-registered verdict.** "Mostly new" (new gaps above half of the flagged share).
- **Run.** 94747760. **Label.** PROJECTED (flags are counts of model and pathway combinations, not probabilities).
- **Not executed.** Nothing.

## A2. Shortlist transfer and plan stability (Requirement 28)

- **Question.** Does a plan chosen for one pathway work under the other, across budgets and climate models, and is one fixed robust plan better?
- **Result.** The original 2-by-2 reproduces to 1e-6 (SSP2-4.5 plan: 39.60% under SSP2-4.5, 38.66% under SSP5-8.5; SSP5-8.5 plan: 35.37% and 40.12%; percent of starting weighted distance removed). Plans selected for one pathway lose 0.76 to 4.62 percentage points (median 1.57) under the other. Budget 10 plans share no counties (union 20); budget 20 and 40 plans share 2 and 4 counties (Jaccard 0.05). 7 of 12 cells are within 2 points of the own-pathway plan (58%). The fixed robust plan averages 27.59% on the omitted model against 28.09% for pathway-specific plans (difference -0.50 points, 13 wins, 11 losses in 24 comparisons). Greedy beats stratified and random in 24 of 24 grid rows; that is 12 distinct pathway and budget combinations with 12 unique greedy scores, not 24 replications. Greedy plans are heuristics with no proof of global optimality.
- **Pre-registered verdicts.** Transfer: "pathway-specific" (7 of 12 cells is below the 75% share). Robust plan: "loss". The run applied "3 of 4 cells" as a 75% share of the 12 distinct cells; that reading is stated in `transfer_checks.json`.
- **Runs.** c9bc92d2; cross-check 3d2025e4 (unit-cost cells; 48 of 48 rows meet k, 0 shortfalls). **Label.** SIMULATED, hypothetical costs.
- **Not executed.** Nothing.

## A3. Retrospective stop reason and matched comparisons (Requirement 29)

- **Question.** Why did greedy stop at 28 selections, does a count-matched comparison differ, and what drives the budget-10 MAE spike?
- **Result.** The replay on the 196-by-27 matrix reproduces `no_affordable_gain` and 28 selections (spend 28 of a cap of 40). The stored MAE reproduces exactly (greedy 2.5558 Mg/ha). The stop reason describes distance reduction only. With exactly 28 site-years, greedy MAE is 2.556 against a random mean of 2.986 (5th to 95th percentile 2.412 to 3.714, 100 draws) and stratified 3.700. Greedy is lower than 83% of random draws, but not below the random 5th percentile. At budget 10 the greedy MAE is 5.668 (budget 5: 2.653, budget 20: 2.630), inside the random 5th to 95th range (2.665 to 7.524); stratified is 8.875. The spike is not specific to greedy and is not a loss of covariate coverage; the cause is not identified.
- **Pre-registered verdict.** Rule triggered: "lower distance did not consistently give lower MAE". It rests on one held-out year (2023).
- **Run.** 0bf6807e. **Label.** PREDICTED (retrospective) for MAE, SIMULATED for selection distance.
- **Not executed.** Per-environment MAE for the budget-10 spike (not stored, and no refit was allowed by the plan), so the spike cannot be traced to particular environments.

## A4. Equivalent-window sensitivity and GDD note (Requirements 30, 34)

- **Question.** Does the climate-gap result depend on the mismatch between trial seasons and 20-year county means?
- **Result.** The fixed-calendar shift reproduces: projected mean share 7.56% to 9.41%, cutoff 0.659 to 0.510, mean distance 0.451 to 0.331. Change from each alternative's own historical share (percentage points, mean of four model and pathway runs): original 2.77% to 7.56% (+4.79); shared calendar +6.03; county-year seasons +1.05; delta-adjusted county-year seasons +3.87. Every alternative exceeds its own historical share, but the county-year change is 3.74 points smaller than the original. The four runs are a range, not confidence bounds. Mean of model distances against distance on the mean climate: 0.4370 vs 0.4377 (SSP2-4.5) and 0.4655 vs 0.4650 (SSP5-8.5), difference under 0.001 (negligible). Cutoff sweep (original): the mean change runs from +20.2 points at P90 to +4.79 at P95 and +1.97 at P99. Influential sites: removing 2 flagged sites (original) lifts the projected mean share from 7.56% to 11.79%; 7 sites flagged under the shared calendar, and removing them gives 8.67% (a change of -0.75 points). The GDD-held variants (17.6% and 66.9% projected share) are reported as computed but are not a clean attribution, because the covariates become inconsistent. The stored `no_gdd` test (+1.43 points) is cited, not rerun.
- **Pre-registered verdict.** "Window-dependent" (the county-year alternative differs from the original change by -3.74 points, more than 3).
- **Run.** a557ad53. **Label.** PROJECTED (OBSERVED for historical-only columns).
- **Not executed.** GDD bias quantification by group (no observed daily series loaded; net direction uncertain) and the LOCA2 to Daymet discrepancy by region and month (no independent data).

## A5 and A8. Climate distance against prediction error, paired env-only (Requirement 31)

- **Question.** Is distance to the nearest training climate related to an environment's prediction error?
- **Result, original split (genomic ridge, 54 primary environments).** Spearman between climate distance and MAE is -0.019 (95% site-clustered interval -0.293 to 0.292); geographic distance 0.198 (-0.091 to 0.466). Climate distance against hybrid rho: -0.148 (-0.424 to 0.149). None meets the support rule (interval excludes 0 and |rho| at least 0.3). Climate distance is not shown to be better than geographic distance. 20 of 272 environments have no weather covariates.
- **Result, out-of-fold (10 repeated folds plus leave-location-out).** The association is supported in 6 of 230 model, metric and distance rows, and not in any climate-versus-MAE row for genomic ridge. Mean Spearman with MAE is 0.009 for climate and 0.085 for geographic distance across the 10 folds; climate beat geographic in 0 of 10 folds. Leave-location-out (252 environments, genomic ridge): 0.135 (-0.042 to 0.288) for climate. No sentence may say that greater climate distance implies worse prediction.
- **A8, env-only against ridge (primary, plot-weighted).** 2.386 vs 2.392 Mg/ha, difference -0.0058 (-0.0158 to 0.0052), within noise. Against genomic ridge -0.0133 (-0.154 to 0.157), within noise. 2023 holdout (27 environments): HGB beats ridge (2.160 vs 2.451; difference -0.291, interval -0.525 to -0.059); genomic ridge is lower (2.310) but its interval (-0.297 to 0.037) includes 0.
- **Pre-registered verdict.** "Weak or not supported". Env-only against ridge: "within noise".
- **Runs.** 658f98f3 (original split), 6fa8ee86 (out-of-fold). **Label.** PREDICTED (retrospective).
- **Not executed.** Nothing.

## A6. Repeated, leave-location-out and rolling validation (Requirement 32)

- **Question.** Do the model comparisons depend on one split?
- **Original single split (primary, plot-weighted MAE, Mg/ha).** Ridge 2.392, genomic ridge 2.400, HGB 2.444. Neither full model beat ridge. By equal-environment weighting genomic ridge is lower (2.453 vs 2.475), so the two weightings disagree for genomic ridge. Wins against ridge: genomic ridge 30/54, HGB 27/54.
- **Repeated folds (10 repetitions, seeds 301 to 310, 7 models).** Mean plot-pooled MAE: ridge 2.365, genomic ridge 2.262, HGB 2.273. Genomic ridge beats ridge in 10/10 repetitions (mean paired difference -0.103 Mg/ha, interval -0.155 to -0.051), and 9/10 equal-environment (-0.100, interval -0.161 to -0.039). HGB beats ridge plot-weighted (8/10, -0.092, interval -0.183 to -0.001) but not equal-environment (7/10, interval includes 0). Env-only and genotype-only variants show no consistent difference; `hgb_env_only` is worse than ridge (interval above 0).
- **These contradict the single split.** The repeated folds say genomic ridge beats ridge; the original split said neither full model did. Both are reported. The website sentence "Neither full model beat ridge on primary plot MAE" is true for the original split only (open item for Phase 4 and the website).
- **Leave-location-out (34 sites, 3 models).** Mean site MAE: ridge 2.571, genomic ridge 2.477, HGB 2.535. Genomic ridge is lower in 23 of 34 sites (plot-weighted; interval -0.191 to 0.004, "no consistent difference") and 24 of 34 equal-environment (-0.094, interval -0.182 to -0.007, "beats ridge"). HGB: no consistent difference.
- **Rolling years (single years, shown alone).** Plot-weighted MAE, ridge vs genomic ridge vs HGB: 2021 2.146 / 2.331 / 2.295; 2022 2.603 / 2.676 / 2.771; 2023 2.423 / 2.433 / 2.474. Ridge is lowest of the three in all 3 years, which does not support the repeated-fold result.
- **Interval coverage (80% target).** Repeated folds 0.795 to 0.808; leave-location-out 0.748 to 0.757 (HGB just outside the 5 point tolerance); rolling 2022 as low as 0.638.
- **Pre-registered verdict.** Repeated folds: genomic ridge and (plot-weighted) HGB "beat ridge"; leave-location-out: "no consistent difference" plot-weighted; rolling: no rule applied to 3 years.
- **Run.** 6fa8ee86. **Label.** PREDICTED (retrospective).
- **A6b deviation (plan addendum 2026-12-21).** Leave-location-out runs 3 models (ridge, genomic ridge, HGB) on 34 stable sites (45 raw codes), not all 7 models, to stay within 13 times the original run. The ablation variants are not run there.
- **Not executed.** The retrospective-selector against prior-climate-selector comparison (`selector_separation.csv`): the plan names it but defines no prior-climate selector, and no prior-climate covariates exist in the repository. Running it would need an invented selector.

## A7. Hybrid-level ranking (Requirement 33)

- **Question.** Does ranking on one row per hybrid and environment change the plot-level conclusions?
- **Result, original split.** Counts reproduce: 24,042 hybrid-environment pairs (primary) and 11,538 (2023). Primary (54 environments): no model ranks better than the training-only hybrid-mean baseline. Mean rho minus baseline: genomic ridge -0.143 (-0.169 to -0.114), HGB +0.015 (-0.016 to 0.050), HGB genotype-only +0.006 (-0.001 to 0.013). 2023 (27 environments): HGB genotype-only ranks better (rho 0.398 vs baseline 0.369, difference +0.030, interval 0.019 to 0.041, top-k precision 0.225 against chance 0.102); full HGB does not (0.333, difference -0.035, interval -0.079 to 0.0004). Genotype-only minus full HGB on 2023 is +0.065 (0.033 to 0.104), which by the pre-registered rule is reported as ranking noise from G by E terms. On the primary partition the same difference is -0.009 (-0.042 to 0.021), no clear difference.
- **Result, other splits.** Genomic ridge and HGB beat the baseline in 0 of 14 splits. HGB genotype-only beats it in 5 of 13, each by 0.010 rho or less.
- **Design.** Unadjusted means were used because design columns are incomplete (primary: range 17.0% and pass 15.5% missing); labelled "descriptive, unequal replication". The ranking does not recommend hybrids.
- **Pre-registered verdict.** The models do not rank hybrids better than the baseline, except HGB genotype-only on the 2023 split.
- **Runs.** 24b871e3 (original split), 6fa8ee86 (repeated, rolling, leave-location-out). **Label.** PREDICTED (retrospective).
- **Not executed.** Nothing.

## A9. Horizon table and planner separation (Requirement 28)

- **Question.** How much does the shortlist depend on a 2041 to 2060 candidate climate, and how are the future-network and next-season questions kept apart?
- **Result.** All 8 rows reproduce. With a projected candidate climate the fixed and reselected plans are identical (39.60% under SSP2-4.5, 40.12% under SSP5-8.5; 10/10 county IDs retained). With a historical candidate window the fixed plan removes 6.1% to 10.6% of distance, and the reselected plan 31.7% to 34.8%, retaining 0/10 IDs. This is an in-sample sensitivity test on period averages. It does not measure realized field performance, return on investment, yield gain or stress probability, and replaces no published number.
- **Pre-registered verdict.** Reproduces within 1e-6 (test `test_horizon_table_8_rows`).
- **Run.** 8c466f47 (table identical to 7643fc0b). **Label.** SIMULATED. The first attempt ca16644c failed (EvidenceError: the wording "return on investment" is not allowed in an export); it is kept.
- **Not executed.** The next-season question (eligible fields, recent seasons) is deferred to Phase 5; the `siteselect` package was not created.

## A10. Compute ledger (Requirement 32.5)

- **Question.** How much compute did each analysis use against the original prediction run (251.1 s, 14 fits)?
- **Result.** Measured ratios: A3 0.99, A5 original split 0.22, A7 original split 0.009, A9 0.11 (8c466f47), A4 0.24, A2 0.13. Run 6fa8ee86 totals 8.85 (rolling 0.22, repeated 2.22, leave-location-out 5.76, ranking 0.06, climate distance 0.59). The plan addendum quotes about 12.2 times and 9.1 for leave-location-out in total; the ledger in 6fa8ee86 shows 5.76, so that addendum figure is not reproduced by the stored ledger. No analysis was halted. The limit was raised from 4 to 13 times by the owner (D-049); the original limit applied to the earlier runs.
- **Verdict.** No halt. **Run.** `compute_ledger.json` in each run. **Label.** OBSERVED (run time, not a research result).

## Publication decision (task 19.30)

No change to `web/public/data`. Reasons: the Phase 3 aggregates sit in revision runs and the revision index lists only the 3 equal-cost files; the main new result (repeated folds against the single split) conflicts with a statement the website generates, and the owner must decide the wording first; the website was not edited and `tsc` and the unit tests were re-run unchanged.

## Implications for the manuscript (Phase 4)

- Present the model comparison on repeated folds beside the original split. Genomic ridge beats ridge on repeated folds (10/10) but not on the original split, and ridge leads in 2021 and 2022 rolling years. The honest summary is "split-dependent".
- Say climate distance is not shown to predict error (weak in the original split and in 224 of 230 out-of-fold rows).
- Say projected gaps are mostly new (76% of the flagged production share) but depend on how the historical window is built (county-year change 1.05 points against 4.79).
- Say pathway plans are specific (7 of 12 cells), and a fixed robust plan did not beat them.
- Say greedy MAE advantage rests on one held-out year, and ranking beats the hybrid-mean baseline only for HGB genotype-only on 2023.
- Keep the horizon table as a sensitivity test, never a performance claim.

## Open owner decisions

1. Website sentence "Neither full model beat ridge on primary plot MAE": keep with "original split" qualifier or add the repeated-fold result (design.md lines 378 and 648 define the claim).
2. Whether to publish any Phase 3 aggregate to the website (default: none).
3. Selector comparison: define a prior-climate selector (new addendum and run) or drop it.
4. Accept the A6b 3-model scope or approve more compute for ablations at each held-out site.
5. Whether the "3 of 4 cells" reading used in A2 (75% of 12 cells) is accepted.
6. Whether design-adjusted means are worth building for A7 given the missing range and pass columns.
7. How to word the A4 "window-dependent" verdict next to the headline shares.

## Prior-climate selector (owner decision 2026-12-21; appended)
- **Decision.** The prior-climate selector is deferred to Phase 5 as a proposed experiment. It is not run in Phase 3 (decision log, 2026-12-21, approved). Task 21 in `.kiro/specs/trialshift-revision/tasks.md` carries it as an optional line.
- **What exists now: a historical candidate-climate SENSITIVITY analysis.** The A9 horizon table varies the time horizon over which candidate-county climate is summarised and recomputes the same shortlist metrics. It uses climate that is already in the data, evaluated in-sample on the years used to build the shortlist. It shows how much the shortlist depends on that choice. It is not a performance claim and was never used to choose a county.
- **What does not exist: a PROSPECTIVE selector.** A prospective selector would fix its rule using only information available before a given season (prior-year climate and earlier results), pick counties or sites for that season, and be scored on the season that followed. No such selector was defined, coded or run. `selector_separation.csv` records only that the comparison is not executed. Nothing in A9 may be read as evidence that a prior-climate selector works.

## Publication decision update (2026-12-21, after owner approval; appended)
The "Publication decision (task 19.30)" section above is superseded for the benchmark. Two model-level aggregates are now published through the revision index: `validation_model_summary.csv` (run 6fa8ee86; one row per validation design and model, built by `scripts/build_validation_summary.py` from that run's own metric files, no environment or location-year rows) and `paired_uncertainty_site_clustered.csv` (run 658f98f3; site-clustered paired differences, no environment rows). The website sentence on split dependence and the paired result for environment-only against ridge are generated from them in `web/src/pages/prediction/claims.ts`. G2F location-year rows stay out of the showcase.

## Reporting checks (2026-12-21)
Computed from existing outputs only. Nothing was refitted.

### 1. Why 18,164 records in the original 2023 holdout and 18,274 in rolling 2023
- **Evaluated population.** The original `future_like` partition has 18,274 test records (`split_metadata.json`, partitions.future_like.n_records.test). The scored task `observed_hybrid` keeps only previously observed hybrids: 18,164 records, 549 hybrids (tasks list). The other 110 records belong to the 7 test hybrids that never appear in training (`n_test_hybrids_not_in_train` = 7; 556 - 7 = 549; 18,274 - 110 = 18,164). Rolling 2023 (6fa8ee86, `rolling_year_metrics.csv`, n_test) scores the full test year: 18,274 records, 27 environments. Both use the same 27 test location-years of 2023.
- **Training years.** Original: a random grouped 75% of the location-years of 2014-2022 (184 of 245 groups, 109,103 records). Rolling 2023: all of 2014-2021 (128,079 records).
- **Calibration (conformal half-width).** Original: the other random 25% of 2014-2022 (61 groups, 37,544 records). Rolling 2023: the year 2022 only (18,568 records).
- **Check.** Original train + tune = 146,647 records; rolling train + tune = 128,079 + 18,568 = 146,647. The pool is the same; only the partition differs. The two results are separate rows and are never merged.

### 2. Repeated validation: "ten repeated grouped splits"
- Use that phrase, not "ten-fold cross-validation". Each repetition is a new random grouped split (seeds 301 to 310; whole location-years kept together). Test sets overlap across repetitions, so repetitions are not independent.
- **Interval.** For each model, the paired MAE difference against ridge is taken per repetition (model minus ridge, plot-pooled MAE). The interval is a two-sided 95% Student-t interval on the mean of those 10 differences: mean +/- t(0.975, 9) x sd / sqrt(10), with sd on ddof=1 (`paired_rule` in `validation_analyses.py`). It treats the 10 repetitions as independent draws. Because test sets overlap, it understates uncertainty and is narrower than an interval that accounts for the shared test records. The rule "beats ridge" needs the model lower in more than half of the repetitions and the interval entirely below 0.
- **Site-clustered alternative.** The paired site-clustered bootstrap (2,000 draws, resampling sites) is per repetition in `paired_uncertainty_oof.csv`; it is not pooled across repetitions.

### 3. Climate distance
- Wording to use: "consistent evidence of an association between climate distance and prediction error was not found". Do not write "never predicts". In the out-of-fold rows the association is supported in 6 of 230 model, metric and distance rows, and in no climate-versus-MAE row for genomic ridge; on the original split it is not supported (Spearman -0.019 with MAE, interval -0.293 to 0.292). The leave-location-out interval for climate (0.135, -0.042 to 0.288) includes 0.

### 4. Denominator of the 76.2%
- 76.2% = 8.48 / 11.12: the production share of counties with a NEW gap (8.48% of total production) divided by the production share of ALL flagged counties (new 8.48% + persistent 2.64% = 11.12% of total production). 8.48 / 11.12 = 0.7626.
- Alternative denominator: total production. On that base the new-gap share is 8.48% of all production (persistent 2.64%, flagged together 11.12%). Quote the 8.48% beside the 76.2% so the reader can see both bases.

### 5. "Pre-registration" status
- The analysis plan (`outputs/revision/a9c487da-eb8a-49a5-8004-2b5c7b4d2306-61f2e9e-dirty/analysis_plan.md`, dated 2026-12-21) is a dated internal analysis plan. It was written before the Phase 3 analyses ran but it was not deposited in a public registry. Do not call it a public preregistration.
- **Addenda (both dated 2026-12-21, below the line, nothing above edited).** (1) Compute limit raised from 4x to 13x (D-049). (2) A6b leave-location-out scope: 3 main models over 34 stable sites, no ablations (D-050).
- **Prior exploratory analyses that came first.** The reviewer's `check_results.py` and `site_screen_check.py` (with the outputs `aggregate_checks.txt` and `site_screen_results.txt`) and our own `VERIFICATION_REPORT.md` were all produced before the plan. They are the source of the reproduction targets in the plan (the 5-by-2 county table, the 2-by-2 transfer matrix, hybrid pairs, env wins 30/27/16, the fixed-calendar shift). The plan was therefore informed by those earlier looks at the same data; the reproduction targets are checks, not independent hypotheses.

### 6. Compute ledger against the earlier estimate (no rerun)
Ledger: `compute_ledger.json` in 6fa8ee86. Baseline wall time 251.135 s (14 fits).
- **Estimate (plan addendum, D-049).** About 51 min = 3,060 s = 12.2x, assuming leave-location-out over 45 sites x 3 models at 16.8 s per fit: 45 x 3 x 16.8 = 2,268 s = 9.03x of baseline (the addendum rounds this to 9.1).
- **Fewer sites.** 34 stable sites, not 45: 9.03 x 34 / 45 = 6.82x.
- **Faster fits.** Measured 1,445.56 s over 102 fits = 14.17 s per fit, not 16.8: 6.82 x 14.17 / 16.8 = 5.76x. The ledger shows 5.756x for leave-location-out. This matches.
- **Everything else.** Measured 0.67 + 55.75 + 556.91 + 14.71 + 148.91 = 776.95 s = 3.09x, against about 3.2x implied by the estimate (12.2 - 9.03).
- **Total.** Measured 2,222.5 s (37.0 min) = 8.85x of baseline, against 12.2x estimated. The ledger's own projected total (fit count x projected seconds per fit plus fixed allowances for ranking and climate distance) is 3,503 s = 13.95x; no single entry halted. The earlier A10 line "the addendum figure is not reproduced by the stored ledger" is resolved by the arithmetic above: the addendum used 45 sites and a slower per-fit time.

### 7. Final valid run_ids per analysis (superseded and failed runs are excluded from every result)
All end in `-61f2e9e-dirty` unless shown.
| Analysis | Final run_id |
|---|---|
| Plan | a9c487da-eb8a-49a5-8004-2b5c7b4d2306-61f2e9e-dirty |
| A1 gap transitions | 94747760-8baf-4bd2-b9e1-8be0d23565ed-61f2e9e-dirty |
| A2 transfer and stability | c9bc92d2-7ca1-4560-bb17-a37315a65b67-61f2e9e-dirty (equal-cost cross-check: 3d2025e4-6e09-4f30-876e-cd5abc53e063-2cfa3df-dirty) |
| A3 retrospective matched | 0bf6807e-2b8c-47e2-8a72-68bbbce6e9f2-61f2e9e-dirty |
| A4 equivalent window | a557ad53-ac3e-4f05-a0ad-23f1235f3b96-61f2e9e-dirty |
| A5, A8 original split | 658f98f3-aa92-41b0-920f-8d022bf86446-61f2e9e-dirty |
| A5 out-of-fold | 6fa8ee86-d49d-491b-be3a-61af81809a03-61f2e9e-dirty |
| A6 repeated, leave-location-out, rolling | 6fa8ee86-d49d-491b-be3a-61af81809a03-61f2e9e-dirty |
| A7 ranking, original split | 24b871e3-a4fe-418b-ab34-8c443f1f5bde-61f2e9e-dirty |
| A7 ranking, out-of-fold | 6fa8ee86-d49d-491b-be3a-61af81809a03-61f2e9e-dirty |
| A9 horizon table | 8c466f47-dae2-47a7-9476-dcf30d3525ef-61f2e9e-dirty |
| A10 compute ledger | `compute_ledger.json` of each final run above |
Excluded: 7643fc0b (A9, superseded), abf61952 and a6bbce14 (A5, superseded), e17b0bfe (A1 duplicate, superseded), ca16644c (A9, failed), 4f90eeb8 and d8497dca (A5, failed).
