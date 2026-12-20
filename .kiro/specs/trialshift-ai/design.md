> RECONSTRUCTED 2026-12-08 after the original file was lost. Rebuilt from tasks.md requirement references, docs/source/Kiro_Prompt.md and Kiro_Master_prompt.md, the implemented code, tests and docs. Wording may differ from the original; numbering follows the references in tasks.md.

# Design Document: TrialShift AI

## Overview

TrialShift AI is a reproducible Python research pipeline plus an optional local static Showcase. The pipeline answers one question for the U.S. maize case study: are today's crop trials preparing us for tomorrow's climate? It has three analyses that share one export layer.

| Objective | Question | Package | CLI |
|---|---|---|---|
| 1. WHERE | Are the trial environments the right ones? | `gap`, `features` | `scripts/run_climate_gap.py` |
| 2. WHAT | Which varieties could perform well? | `prediction` | `scripts/run_prediction.py` |
| 3. WHAT NEXT | Which trials are worth conducting? | `allocation` | `scripts/run_allocation.py` |

Design principles (all enforced in code or tests):

- **No invented result.** Every number in an export comes from a computed run that has a Run_Record. A result that is not computed is exported as status "not evaluated" and shown as "Not evaluated yet".
- **Evidence labels are never mixed.** OBSERVED, PROJECTED, PREDICTED, SIMULATED and ILLUSTRATIVE are combined by a fixed rule (rightmost wins).
- **Configuration over constants.** Parameters live in `configs/*.yaml`, validated by `configs/schema/config_schema.json`. A lint test rejects unexplained numeric literals in `src/trialshift`.
- **Gates before consequences.** Paid, gated, oversized, public or scope-expanding steps go through `DecisionGate`. Silence is never approval.
- **Private and local.** Git is local only. Record-level G2F data is never exported. Nothing is pushed or deployed.
- **Pipeline first, Showcase thin.** The Showcase reads cleared precomputed files and computes nothing.

The language is Python 3.12 with pinned packages (`requirements.lock.txt`), and TypeScript (Vite, React) for the Showcase in `web/`.

## Architecture

```mermaid
flowchart LR
    subgraph SRC[Sources]
        G2F[G2F training data<br/>2014-2023]
        DAY[Daymet V4 R1<br/>1995-2023]
        LOCA[LOCA2 monthly<br/>GFDL-ESM4, ACCESS-CM2<br/>ssp245, ssp585]
        NASS[USDA NASS bulk file<br/>corn for grain, county]
        CEN[Census Gazetteer 2021<br/>county internal points]
    end
    subgraph ING[ingest]
        GUARD[raw_guard + cache<br/>hidden-label filter]
        ADP[source adapters<br/>fetch / describe]
        VAL[JoinValidator<br/>attrition]
    end
    subgraph FEAT[features]
        SW[season_window]
        COV[covariates<br/>GDD, tmax, tmin, precip]
        BASE[baseline<br/>1995-2014 + delta]
    end
    subgraph OBJ[Objectives]
        GAP[gap<br/>Coverage_Distance, threshold,<br/>weights, Gap_Score, sensitivity]
        PRED[prediction<br/>grouped splits, models,<br/>leakage checks, metrics]
        ALLOC[allocation<br/>candidate pool, greedy,<br/>baselines, panels, grid]
    end
    subgraph SHARED[Shared layers]
        CFG[config]
        RR[run_record + cli]
        DG[decision_gate]
        EXP[export<br/>evidence, manifest,<br/>writer, figures]
    end
    OUT[outputs/<br/>CSV, JSON, GeoJSON,<br/>SVG/PNG, manifests]
    IDX[exports_index.json]
    SHOW[scripts/build_showcase_data.py<br/>web/public/data/]
    WEB[web/<br/>Showcase]
    FALL[scripts/build_static_fallback.py]

    G2F --> GUARD
    DAY --> GUARD
    LOCA --> GUARD
    NASS --> GUARD
    CEN --> GUARD
    GUARD --> ADP --> VAL --> FEAT
    SW --> COV --> BASE
    FEAT --> GAP
    FEAT --> PRED
    GAP --> ALLOC
    PRED --> ALLOC
    GAP --> EXP
    PRED --> EXP
    ALLOC --> EXP
    CFG -.-> ING
    CFG -.-> OBJ
    RR -.-> OBJ
    DG -.-> ING
    EXP --> OUT --> IDX --> SHOW --> WEB
    SHOW --> FALL
```

Run flow of an analysis script: load config, create a `RunRecord`, seed, read processed Parquet, compute, write exports through `ExportWriter` (manifest validated, atomic), register outputs and hashes in the Run_Record, complete the record. On any exception the shared CLI wrapper writes a failed record and exits non-zero.

Milestones: M0 audit and specs, M1 Objective 1, M2 Objective 2, M3 Objective 3, M4 integrated exports and documentation (REQUIRED); M5 Showcase (OPTIONAL).

## Package layout

```text
E:\TrialShift_AI\
  configs/                  base.yaml, data_sources.yaml, climate_gap.yaml, prediction.yaml,
                            allocation.yaml, schema/{config_schema.json, manifest_schema.json}
  src/trialshift/
    __init__.py
    audit.py                CandidateDataset, AuditReport, AuditModule, DataReadinessGate
    cli.py                  run_with_record, cli_main
    config.py               load_config, ConfigError
    decision_gate.py        DecisionGate, GateRecord, GateHalted, download_allowed
    run_record.py           RunRecord, seed_everything, sha256_file, run_record_exists
    export/                 evidence.py, manifest.py, writer.py, figures.py
    ingest/                 raw_guard.py, cache.py, hidden_labels.py, sources.py, validate.py,
                            g2f.py, weather.py, projection.py, nass.py, soil.py, regions.py,
                            ingest_run.py, demo.py
    features/               season_window.py, covariates.py, baseline.py
    gap/                    coverage_distance.py, threshold.py, weighting.py, sensitivity.py,
                            inputs.py, pipeline.py, outputs.py, runner.py
    prediction/             splits.py, tasks.py, models.py, metrics.py, leakage_checks.py,
                            data.py, benchmark.py
    allocation/             validation.py, candidate_pool.py, cost_guard.py, greedy.py,
                            baselines.py, retrospective.py, retro_study.py, sensitivity.py,
                            forward.py, outputs.py, runner.py
  scripts/                  run_audit.py, run_ingest.py, run_climate_gap.py, run_prediction.py,
                            run_allocation.py, run_all.py, build_data_inventory.py,
                            build_exports_index.py, build_climate_suitability_status.py,
                            record_m0_approvals.py, build_showcase_data.py, build_static_fallback.py
  tests/                    unit/, property/, contract/, integration/, fixtures/demo/
  data/raw/, data/processed/  ignored by Git (samples excepted)
  outputs/                  run_records/, logs/, climate_gap/, prediction/, allocation/, exports/,
                            ingest/, smoke/, static_fallback/, exports_index.json, decision_log.jsonl
  web/                      Vite + React + TypeScript Showcase (src/, e2e/, public/data/)
  docs/                     methodology, data_catalog, limitations, decision_log, IP_REGISTER,
                            RESEARCH_CONTRIBUTIONS, TASK_TRACKER, literature, milestones/M0-M5
  .kiro/specs/trialshift-ai/  requirements.md, design.md, tasks.md
  .kiro/steering/           scientific-standards, data-provenance, scope-boundaries, coding-conventions
```

## Components and Interfaces

### config

`load_config(name) -> dict` reads `configs/{name}.yaml`, validates against `config_schema.json` and raises `ConfigError` naming the offending key. It enforces at most 2 emissions pathways, one 20-year projection period (`PROJECTION_PERIOD_YEARS`), a Baseline_Period of at least 20 years (`MIN_BASELINE_YEARS`), 2 to 5 cost assumptions and 3 to 7 budget levels. Consequential values are PLACEHOLDERS marked pending review in the Decision_Log until the Project_Owner approves them. (Req 6.2, 6.9, 7.10, 14.1)

### run_record and cli

- `RunRecord`: `run_id` (UUID4 plus git-describe suffix when available), `config`, `seeds`, `python_version`, `packages`, `hashes` (path to sha256), `inputs`, `outputs`, `status` (running, completed, failed), `log_path`, `error`, `notes`. Methods: `add_input`, `add_output`, `rehash`, `get_logger`, `complete`, `fail(exc)`, `write` (atomic), `load`.
- `seed_everything(seed)` seeds Python, `PYTHONHASHSEED` and NumPy, and returns the seeds used.
- `run_with_record(main, config, seed, output_dir, inputs) -> int` and `cli_main(...)` catch every exception, write a failed record with the traceback in the log and exit with code 1. (Req 6.3, 6.6, 6.7, 6.8)

### decision_gate

- `DecisionGate.halt(gate_id, options, context, questions=None)` appends a pending row to `docs/decision_log.md` and a JSON line to `outputs/decision_log.jsonl`, then raises `GateHalted`. It requires at least two options including a decline option and at most 3 questions (`MAX_QUESTIONS`).
- `DecisionGate.resume(gate_id)` returns the latest record and proceeds only for approved, declined or modified outcomes. `record_outcome` appends the Project_Owner's decision.
- `download_allowed(estimated_size_gb, threshold_gb, approved)` treats an unknown size as over the threshold. (Req 3.1 to 3.11, 2.2, 2.3)

### export

- `evidence.py`: `EvidenceLabel` enum, `PRECEDENCE`, `parse_label`, `combine(labels)` (rightmost present label wins, error on an empty set), `enforce_wording(text, label, retrospective, projected_yield)` which rejects "forecast"/"prospective" for retrospective PREDICTED text, "verified"/"observed"/"actual" for predicted values and projected yield, and ROI or dollar-savings patterns for every label.
- `manifest.py`: `Manifest` dataclass (13 fields), `to_json`/`from_json`, `validate_manifest` returning `"field: reason"` errors against `manifest_schema.json`.
- `writer.py`: `ExportWriter(output_dir).write(data, manifest, path, is_metric, source_path, is_demo, redistribution_restricted)` validates everything before touching disk, stages to temp files and replaces atomically, writes `<stem>.manifest.json` beside the data file, accepts only `.csv`, `.json`, `.geojson`, requires status "computed" for metric payloads and an existing Run_Record, forces DEMO inputs to ILLUSTRATIVE with "DEMO" in the file name, refuses `outputs/showcase/` for DEMO artifacts and refuses redistribution-restricted record-level data. Raises `ExportError` listing every reason.
- `figures.py`: `FigureWriter` writes SVG or PDF plus PNG at 300 dpi or more, raising `FigureError` otherwise.
- `scripts/build_exports_index.py` writes `outputs/exports_index.json` (every artifact, its files, manifest, objective, evidence type, status, run id and time) and the integrated figures and tables. (Req 15, 16, 19.5)

### audit

`AuditModule` inspects the file tree, Python and packages, CPU, RAM, free disk, GPU and candidate datasets (`CandidateDataset`, size unknown counts as over the threshold) and renders `docs/m0_audit.md` with six sections. `DataReadinessGate.evaluate` returns one `ObjectiveRating` per objective (sufficient, partially sufficient, insufficient) with supporting sources, variables, missing items and per-source verification state, inside a `ReadinessDecision`. (Req 1, 2)

### ingest

- `raw_guard.write_raw` refuses an existing path (`RawWriteConflictError`); `require_full_archive_override` blocks full-archive downloads (`FullArchiveNotAllowedError`).
- `cache.download` streams in chunks, hashes files up to 1 GB (larger files record "not computed" with the reason) and reuses a cached file whose checksum matches.
- `hidden_labels.is_hidden_label` and `filter_hidden_labels` apply the explicit path list and the extended filename pattern from `configs/base.yaml`; each skip is logged to the Run_Record.
- `sources.SourceAdapter` defines `fetch` and `describe`. `SourceResult(source, status, reason, outputs, raw_files, rows, subset, dropped)` and `coverage_decision` implement the gated-source path: a blocked source is recorded as `blocked` and dependent analyses run in reduced-coverage mode with the dropped inputs logged.
- Adapters: `G2FAdapter`, `WeatherAdapter` (Daymet single-pixel API, with a `WeatherProvider` interface for alternates), `ProjectionAdapter` (LOCA2 monthly files), `NASSAdapter` (Quick Stats bulk file), `SoilAdapter`, plus `regions.build_regions` (997 counties from NASS and the Census Gazetteer internal points).
- `validate.JoinValidator.check` runs six checks (CRS, duplicate keys, missing values per field, yield-unit consistency, genotype-id integrity, environment-record existence); `attrition(join, in, out, dropped)` asserts the books balance (`AttritionError`); `apply_unit_policy` excludes unit mismatches without a conversion; `fit_on_training` fits learned preprocessing on the training partition only; `write_ingestion_report` writes JSON and Markdown with the run id. (Req 4, 5)

### features

- `season_window`: `SeasonWindow(start, end, method)`, `resolve_windows` (recorded planting date, else fixed calendar), `method_counts`, `shift_window` and `shift_windows_frame` for plus and minus 14 days.
- `covariates.compute`: one pure function for trial location-years, historical regions and projected regions. It returns `tmax_mean`, `tmin_mean`, `precip_total` and `gdd_monthly_approx` (`GDD_m = d_m * max(0, min(Tmean_m, 30) - 10)`, summed). `daily_to_monthly` aggregates Daymet first so all groups share the same logic. Rows without full-window coverage go to `coverage_exclusions.csv`. `unavailable_covariates` reports dropped (solar radiation, VPD) and out-of-scope (extreme heat days, dry spells) covariates.
- `baseline`: `BaselineSpec`, `restrict_to_baseline`, `missing_baseline_years`, `baseline_means` for the 1995-2014 overlap. (Req 7)

### gap

- `coverage_distance.nearest_neighbour(trials, targets)` standardizes with the trial mean and standard deviation, uses `cKDTree` for Euclidean distance and `cdist` otherwise, excludes and logs rows with missing values and raises `NoTrialDataError` when no trial remains.
- `threshold.calibrate(historical_distances, rule)` uses historical distances only (95th percentile of unweighted nearest-trial distances).
- `weighting.normalize(weights)` returns a `WeightingResult(normalized, unweighted, excluded)`.
- `pipeline` holds `delta_adjust` (per county, model, pathway and calendar month: additive for tmax and tmin, ratio for precipitation), `build_tables`, `analyse` and `nearest_trial_and_analogue`.
- `sensitivity.run` varies threshold (90, 99), covariate subsets, weighting, models, pathways and season windows (plus and minus 14 days); `uncertainty_range` returns (min, max) or "not_estimable".
- `outputs` writes the trial map, gap maps (observed, ssp245, ssp585), candidate regions, summary metrics, sensitivity, climate-space comparison, `*_explanatory.*` PCA files and figures through `ExportWriter`; `guard_no_record_level` and `scan_exports_for_record_fields` stop record-level fields. (Req 8)

### prediction

- `splits.make_grouped_split` partitions whole location-years into train, tune and test (60/20/20, seed 101), co-assigns duplicate plots and aggregates (union-find), writes the timestamped `SplitDefinition` to `outputs/prediction/split_definition.json`, and adds a future-like holdout (most recent year) when at least 3 years exist. `require_definitions` raises `MissingSplitDefinitionError`.
- `tasks`: `observed_hybrid_task` and `new_hybrid_task` (skipped with a logged reason below 20 hybrids or 200 records); `build_tasks`.
- `models`: `YieldModel` and `build_models` (ridge baseline, `genomic_ridge`, `hgb` with `HistGradientBoostingRegressor`, environment-only and genotype-only ablations). `GenotypeReducer` is a centered `TruncatedSVD` with 50 components fitted on training hybrids only. `feature_information_label` returns the retrospective label when any realized-weather covariate is used.
- `metrics`: `mae`, `rmse`, `r2_or_undefined`, `rank_and_topk` (at least 10 records, k = ceil(10%)), `summarize_folds`, split-conformal `fit_conformal_halfwidth`, `conformal_intervals`, `prediction_interval_coverage`, `is_calibrated` (within 5 points of 0.80), `top_failures` (n largest errors, at most 10).
- `leakage_checks`: `check_zero_shared_groups`, `check_no_test_derived_in_train`, `check_fitted_parameter_invariance`, `check_duplicate_aggregate`, `run_all`, and `TestPartitionGuard` (test partition read once after tuning is frozen). A failure raises `LeakageCheckFailed` and no metric is written.
- `benchmark.run_benchmark` runs tasks, models and checks, exports predictions, metrics, model descriptions, split metadata, failure cases and limitations. Plot-level held-out predictions stay under `outputs/prediction/restricted/`. (Req 9, 10, 11)

### allocation

- `validation`: `validate_decision_unit` (`InvalidDecisionUnitError`), `validate_costs` and `validate_budgets` (`InvalidCostOrBudgetError`).
- `candidate_pool.CandidatePool(decision_unit, candidates, feasibility_rule, excluded_ids)` with `record()` for the Run_Record.
- `cost_guard`: `total_cost`, `within_budget`, `enforce_budget` (`BudgetExceededError`).
- `greedy.greedy_select` picks the candidate with the largest weighted Coverage_Distance reduction per cost, breaks ties by candidate id and is deterministic given the seed; optional integer optimization requires a Decision_Log justification (`MissingJustificationError`).
- `baselines`: `equal_baseline`, `stratified_baseline`, `random_baseline` (at least 100 seeds, mean, 5th and 95th percentile), `coverage_only_baseline`, `resolve_with_replacement`, `fairness_check`, `run_baselines`.
- `retrospective`: `make_panels` (disjoint Selection_Panel and Evaluation_Panel on (genotype, site, year)), `withhold_outcomes` returning an `OutcomeView` that raises `OutcomeNotRevealedError` until reveal, `evaluate_on_panel`, `SelectionBenefit.NOT_IDENTIFIABLE` with a reason. `retro_study` runs the study with `genomic_ridge`.
- `sensitivity.build_sensitivity_grid` builds the full cost-by-budget grid (`IncompleteGridError`), labels costs hypothetical and builds statements through `value_statement` (measured values only).
- `forward` builds the per-pathway site-year study (county centroid, ensemble-mean 2041-2060 season), `outputs` writes figures and exports through `ExportWriter`. (Req 12, 13, 14)

### web (Showcase, M5)

Vite 7, React 19 and TypeScript 5.9 in `web/` with exact pins. One data function, `loadExport(slug)`, fetches static files under `data/`; a missing or invalid manifest or a status other than "computed" renders `<NotEvaluatedYet>`. `useSlice` caches loads so a metric shown on several routes has one source. Hash routes (`#/overview`, `#/where`, `#/select`, `#/next`, `#/methods`) need no server rewrite. Components: `EvidenceBadge`, `NotEvaluatedYet`, `Provenance`, `PointMap`, `Charts`, `Controls`, `DataTable`. The error boundary in `App.tsx` contains a route failure. Design tokens are in `theme.css` (ivory, forest green, teal, charcoal, earth tones).

`scripts/build_showcase_data.py` re-validates each export index entry (manifest schema, matching evidence type, run id and status, files present), copies only cleared aggregates to `web/public/data/` and writes `showcase_index.json`. It exits non-zero and copies nothing on a violation (restricted, smoke or raw path, hidden-label name, record-level columns). DEMO artifacts and the two location-year tables (`env_level_predictions.csv`, `env_level_failure_cases.csv`) are excluded (Decision_Log D-022). `scripts/build_static_fallback.py` builds `outputs/static_fallback/index.html` from the same cleared data with a restrictive Content-Security-Policy and no network request (D-024). (Req 17, 18, 21.7)

## Data Models

### Manifest (13 fields)

| Field | Type | Notes |
|---|---|---|
| `run_id` | string, non-empty | must name an existing Run_Record |
| `generated_at` | string | ISO 8601 UTC (`Z` or `+00:00`) |
| `source` | string or null | |
| `data_version` | string or null | |
| `evidence_type` | enum | OBSERVED, PROJECTED, PREDICTED, SIMULATED, ILLUSTRATIVE |
| `units` | string or null | |
| `scenario` | string or null | for example `ssp245` |
| `period` | string or null | for example `2041-2060` |
| `split` | string or null | split id |
| `sample_size` | integer >= 0 or null | |
| `assumptions` | string or null | |
| `limitations` | string or null | |
| `status` | enum | `computed`, `not evaluated`, `blocked` |

The schema has `additionalProperties: false` and requires all 13 keys. Non-applicable fields are null.

### RunRecord

`run_id`, `config` (dict), `seeds` (dict), `python_version`, `packages` (name to version), `hashes` (path to sha256), `inputs` (paths), `outputs` (paths), `status` (`running`, `completed`, `failed`), `log_path`, `error`, `notes`. Stored at `outputs/run_records/{run_id}.json`; the log is `outputs/logs/{run_id}.log`.

### SplitDefinition and PartitionSpec

`SplitDefinition`: `split_id`, `group_key_type` (`location_year`), `seed`, `created_at`, `primary: PartitionSpec`, `future_like: PartitionSpec | None`, `future_like_skipped_reason`, `columns` (column-name map), `fractions`. Accessors `n_train`, `n_tune`, `n_test` and `spec(partition)`.
`PartitionSpec`: `train_groups`, `tune_groups`, `test_groups`, `n_train`, `n_tune`, `n_test`, `holdout_years`.
`PredictionTask`: `name`, `partition` (`primary` or `future_like`), `train_index`, `tune_index`, `test_index`, counts, `n_test_hybrids`.

### Gate, ingest and validation records

- `GateRecord`: `gate_id`, `date`, `options`, `context`, `outcome` (`pending`, `approved`, `declined`, `modified`, `withdrawn`), `questions`, `response_date`.
- `SourceResult`: `source`, `status`, `reason`, `outputs`, `raw_files` (path, sha256, size), `rows`, `subset`, `dropped`. `CoverageDecision`: `analysis`, `mode`, `dropped_inputs`, `blocked_required`, `reasons`.
- `CheckResult`: `name`, `passed`, `affected`, `detail`. `AttritionRecord`: `join`, `input_count`, `output_count`, `dropped`, `dropped_total`, `attrition_pct`.
- `ObjectiveRating`: `objective`, `rating`, `supporting_sources`, `variables`, `missing`, `verification`.

### Analysis models

- `SeasonWindow(start, end, method)` with method `planting_date` or `fixed_calendar`.
- `WeightingResult(normalized, unweighted, excluded)`.
- `CandidatePool(decision_unit, candidates, feasibility_rule, excluded_ids)`; `CoverageProblem(candidate_ids, costs, weights, base_distance, cand_distance, objective, threshold)`.
- `Panels(benefit, reason, split_by, selection, evaluation)` with `SelectionBenefit` in {identifiable, not identifiable}.
- Summary metrics block (`summary_metrics.json`): `threshold`, `observed_baseline` and `scenario_models`, each block holding `n_regions`, `share_above_weighted`, `gap_score_weighted`, `share_above_unweighted`, `gap_score_unweighted`.

### Exported artifacts (paths under `outputs/`)

Climate gap: `climate_gap/trial_map.geojson`, `gap_map_observed.geojson`, `gap_map_ssp245.geojson`, `gap_map_ssp585.geojson`, `candidate_regions.csv`, `summary_metrics.json`, `sensitivity.json`, `coverage_exclusions.csv`. Prediction: `prediction/split_definition.json`, `limitations.json`, model-comparison and calibration tables under `exports/tables/`. Allocation: `allocation/candidate_scores.csv`, `selected_counties.csv`, `assumptions.json`, `exports/tables/coverage_vs_budget_table.csv`. Every file has a `<stem>.manifest.json`.

## Correctness Properties

A property is a statement that must hold for all valid inputs. Each is tested with Hypothesis (at least 100 examples) and tagged `Feature: trialshift-ai, Property {n}: {title}`. Property tests are OPTIONAL tasks in tasks.md. The unit, contract and integration tests cover the same rules with examples.

**Property 1: Grouped split partitions are disjoint and exhaustive**
**Validates: Requirements 9.3, 9.4, 10.1**

**Property 2: Preprocessing fitted parameters depend only on the training partition**
**Validates: Requirements 5.7, 10.3**

**Property 3: Duplicate plots and derived aggregates never cross partitions**
**Validates: Requirements 10.2**

**Property 4: An allocation is accepted if and only if its cost does not exceed its budget**
**Validates: Requirements 12.11, 12.12, 13.5**

**Property 5: Selection_Panel and Evaluation_Panel share no observations, and outcomes are invisible before selection**
**Validates: Requirements 13.1, 13.2**

**Property 6: Coverage_Distance equals brute-force nearest-neighbour distance and never increases when trial points are added**
**Validates: Requirements 8.1**

**Property 7: Coverage_Threshold is a pure function of historical data only**
**Validates: Requirements 8.4**

**Property 8: Production weights normalize to one over included regions and excluded regions never enter the weighted metric**
**Validates: Requirements 8.5, 8.6**

**Property 9: The greedy allocator is deterministic and its achieved coverage is non-decreasing in budget**
**Validates: Requirements 12.3, 12.4**

**Property 10: Random-baseline summary statistics match direct computation from the simulated draws**
**Validates: Requirements 12.8**

**Property 11: Evidence-label combination is order-independent and always selects the least-observed contributing type**
**Validates: Requirements 15.1, 15.2, 15.3**

**Property 12: A Manifest round-trips through JSON and is schema-valid if and only if all required constraints hold**
**Validates: Requirements 16.1, 16.2, 16.3, 16.4, 16.5**

**Property 13: A download proceeds only when its estimated size is within the approved threshold**
**Validates: Requirements 1.6, 2.2, 2.3**

**Property 14: Identical seed and configuration produce bit-identical stochastic output**
**Validates: Requirements 6.3**

**Property 15: Every file touched by a run appears exactly once in the Run_Record's hash table**
**Validates: Requirements 6.6**

**Property 16: Ingest never overwrites an existing file under data/raw/**
**Validates: Requirements 4.6, 4.7**

**Property 17: Hidden-label files are always excluded from ingestion, never partially processed**
**Validates: Requirements 4.9**

**Property 18: R² is reported as the explicit "undefined" value if and only if the evaluation set is too small or has zero variance**
**Validates: Requirements 11.5**

**Property 19: Top-k failure cases are exactly the n largest-error records, capped at 10**
**Validates: Requirements 11.12**

**Property 20: Join attrition accounting always balances**
**Validates: Requirements 5.3, 5.4**

Status: no property test exists yet in `tests/property/` (the tasks are optional and unchecked). The invariants are covered by unit tests (`test_splits_tasks.py`, `test_leakage_checks.py`, `test_allocation_guard.py`, `test_allocation_greedy.py`, `test_export.py`, `test_run_record.py`, `test_ingest_guards.py`, `test_ingest_validate.py`, `test_metrics.py`, `test_gap_coverage.py`, `test_decision_gate.py`).

## Error Handling

| Condition | Behaviour |
|---|---|
| Invalid config value | `ConfigError` naming the key |
| Gate condition (paid, gated, oversized, public) | `GateHalted`; pending row in the Decision_Log; work that does not depend on the gate continues |
| Download over threshold or of unknown size | blocked until gate approval (`download_allowed`) |
| Write to an existing `data/raw/` file | `RawWriteConflictError` |
| Full-archive download without override | `FullArchiveNotAllowedError` |
| Hidden-label file in an ingest listing | skipped whole and logged |
| Join count mismatch | `AttritionError`; report marked failed; non-zero exit |
| Source blocked | `SourceResult.status = blocked`; `CoverageDecision` selects reduced-coverage mode; affected outputs get status "not evaluated" |
| No trial rows | `NoTrialDataError` |
| Missing Split_Definition | `MissingSplitDefinitionError` |
| Leakage check fails | `LeakageCheckFailed`; no metrics written; non-zero exit |
| Test partition read before tuning is frozen | `TestPartitionAccessError` |
| Invalid decision unit, cost or budget | `InvalidDecisionUnitError`, `InvalidCostOrBudgetError` |
| Allocation over budget | `BudgetExceededError` |
| Outcomes read before reveal | `OutcomeNotRevealedError` |
| Panels empty or overlapping | `SelectionBenefit.NOT_IDENTIFIABLE` with reason; retrospective metrics omitted |
| Incomplete cost-by-budget grid | `IncompleteGridError` |
| Forbidden wording (ROI, dollars, "forecast" for retrospective results) | `EvidenceError` |
| Invalid manifest, data, format or missing Run_Record | `ExportError` listing every reason; nothing written |
| Record-level data in an export | `RecordLevelDataError`; `ExportError` when flagged restricted |
| Any uncaught exception in a script | failed Run_Record with traceback in the log; exit code 1 |
| Showcase slice missing, invalid or not computed | "Not evaluated yet" for that slice; other routes unaffected |
| Showcase data contract violation | `build_showcase_data.py` copies nothing and exits non-zero |

## Testing Strategy

- **Unit tests** (`tests/unit/`): config errors, gate record shape, raw guard, cache, adapters with recorded fixtures, join validation, features, coverage distance, sensitivity, splits and tasks, leakage checks, models, metrics, retrospective panels, greedy, baselines, cost guard, sensitivity grid, export layer, run record, showcase data build, static fallback, and the lint `test_no_hardcoded_params.py` (numeric literals outside `configs/` and `tests/`).
- **Property tests** (`tests/property/`, Hypothesis, at least 100 examples): Properties 1 to 20 above. OPTIONAL.
- **Contract tests** (`tests/contract/`): every exported artifact validates against the manifest schema; DEMO artifacts never reach `outputs/showcase/`; no ROI or dollar text; no record-level columns.
- **Integration tests** (`tests/integration/`): tiny recorded-fixture ingest per adapter and a `--smoke` run of each analysis (exit code 0 and expected outputs) on the DEMO fixture.
- **Showcase checks** (`web/e2e/`): Playwright 1.65.2 with `@axe-core/playwright` 4.14.1 in the installed Microsoft Edge, five routes at 1280 and 375 px: no console error, failed request or uncaught error; no WCAG 2.1 A or AA violation; no horizontal overflow; legend range equals plotted data; cross-page metric equality; budget control limited to precomputed levels; axis units; provenance and attribution; a missing-data test per route; every test fails on any request outside the preview origin. Last recorded result (docs/milestones/M5.md): 73 passed, 1 skipped, 0 failed.
- **Commands**: `.\.venv\Scripts\python.exe -m pytest -q`; smoke commands per objective; in `web/`, `npm run check` (build, then Playwright).
- **Evidence rule for tests**: DEMO and smoke outputs test wiring only and are never evidence.

## Data-source decisions as implemented

| Area | Decision (as implemented) | Log |
|---|---|---|
| Document precedence | `Kiro_Prompt.md` over `project_brief.extracted.md` | D-001 |
| Weather_Source | Daymet V4 R1 single-pixel API, 1995-2023, one source for 219 trial locations and 997 county centroids (1,216 requests) | D-004, D-011 |
| Projection_Source | LOCA2 (CMIP6), GFDL-ESM4 and ACCESS-CM2 (r1i1p1f1), ssp245 and ssp585, 2041-2060, monthly files (30 files, 8.07 GB measured) | D-005, D-008, D-012 |
| Baseline and projection treatment | 1995-2014 overlap of Daymet and LOCA2 historical plus a delta method: tmax and tmin additive, precipitation by ratio (additive in mm where the reference is below 1 mm), applied to each baseline year and then averaged. LOCA2 is about 11% drier than Daymet, so raw LOCA2 is never compared with Daymet | D-013, D-016 |
| Covariates | `tmax_mean`, `tmin_mean`, `precip_total`, `gdd_monthly_approx`. Solar radiation and VPD dropped for all groups; extreme heat days and dry spells out of scope (daily LOCA2 over 100 GB) | D-006, cfg-covariates |
| Production weights | USDA NASS Quick Stats bulk file (`qs.crops_20261201.txt.gz`, no API key): corn for grain, county, harvested area and production, 1995-2025; mean 1995-2014 production as the weight; 56 lb per bushel and 0.4047 ha per acre | gate `nass_access` |
| County set and centroids | 997 counties, top by mean production covering 95.008% of the summed production; Census Gazetteer 2021 internal points (`2021_Gaz_counties_national`), keyed by FIPS | D-009, D-010 |
| Trial data | G2F 2024 Maize GxE Prediction Competition training data 2014-2023 (about 164,921 plot records, 272 location-year environments); hidden 2024 labels excluded by explicit path and filename pattern; record-level data never redistributed | D-007, gate `g2f-record-level-redistribution` |
| Coverage rule | Euclidean distance on covariates standardized with the trial mean and standard deviation; threshold at the 95th percentile of historical distances; headline metric is the production-weighted share of counties above threshold averaged over four scenario-by-model results | cfg-threshold-rule, D-M1-01 |
| Prediction protocol | grouped by location-year, 60/20/20, seed 101, plus a 2023 future-like holdout; ridge baseline, `genomic_ridge`, `hgb` (`max_iter` 200), environment-only and genotype-only ablations; hybrid-level centered TruncatedSVD with 50 components fitted on training hybrids; no hyperparameter tuning; tune partition only calibrates split-conformal 80% intervals; test read once per model | D-017, D-018, D-019 |
| Allocation protocol | Decision_Unit `site_year` (county centroid, ensemble-mean 2041-2060 season); hypothetical costs 1, 2, 4 with a 1.5 multiplier for states with no G2F location; budgets 5, 10, 20, 40; greedy gain per cost; stratified-by-state, random (100 seeds) and coverage-only baselines; retrospective Selection_Panel 2014-2021 and Evaluation_Panel 2023 with `genomic_ridge` | D-020 |
| Climate-suitability status | Every candidate is `climate_suitability`, operational status "not assessed" | D-021 |
| Showcase data contracts | Cleared aggregates only, generated index, DEMO and location-year tables excluded | D-022, D-023, D-024 |

Review state: D-010, D-012, D-016 to D-023 and several `cfg-*` parameters are PENDING REVIEW by the Project_Owner (see `docs/decision_log.md`). License status is unconfirmed for G2F, LOCA2 and the NASS Terms of Service (`docs/IP_REGISTER.md`), so nothing is released.

## Showcase redesign (M5b)

Owner-approved on 2026-12-08. The owner described the M5 site as "basic and confusing, no interactive maps, no i icon, old fashioned". M5b replaces its presentation layer so a first-time visitor understands what the project does, why and how, with interactive county maps, (i) explanations and a product-grade look. Data contracts, evidence rules and the five routes do not change. Requirement 23 holds the acceptance criteria.

### Approvals and hard rules

- (a) CARTO Positron basemap tiles (OpenStreetMap data), attribution "© OpenStreetMap contributors © CARTO" always visible, local demo only.
- (b) Download of the US Census cartographic boundary file `cb_2021_us_county_20m` for county shapes.
- Both are recorded in the Decision_Log before use. Hard rules from M5 still apply: no invented results, every number from exports or manifests, no ROI or dollar text, costs labelled hypothetical, no G2F record-level data, the landing keeps "Research project | U.S. maize case study" and the limitations, evidence labels kept (they may sit behind an (i) popover), no code or assets from E:\VulneraSafe_AI (the same public libraries are allowed), local only, nothing pushed or deployed.

### Stack

| Package | Role | Pin and license |
|---|---|---|
| `tailwindcss` | utility CSS, card-based design system | exact version in `web/package.json`; license recorded in `docs/IP_REGISTER.md` |
| `maplibre-gl` | county choropleth maps, hover, click, zoom and pan | exact version; license recorded in `docs/IP_REGISTER.md` |
| `echarts` | interactive charts with tooltips | exact version; license recorded in `docs/IP_REGISTER.md` |

All three are pinned exactly with the lockfile, and each license is read from its primary source and entered in the IP_REGISTER (replacing "TO_VERIFY") before the library is used. The Tailwind build integrates with Vite (a PostCSS or Vite plugin, whichever the pinned release requires; no CDN). Transitive dependencies are reviewed in the register. If the native-binary policy that blocked `npm run build` (D-023) still applies on the machine, the build result is reported as-is and no bypass is attempted.

### UI kit (`web/src/ui/`)

| Component | Purpose |
|---|---|
| `AppShell` | header with brand and the five-route nav (current page marked), skip link, footer with the research-project statement, route error boundary |
| `Hero` | landing headline, one-sentence promise, "Research project \| U.S. maize case study" tag, CTAs |
| `StatCard` | one value read from an export with unit, `EvidenceBadge`, InfoTip and "Not evaluated yet" state |
| `SectionCard` | titled card container for each section with an anchor id and a slot for a `Takeaway` |
| `InfoTip` | (i) button, accessible popover with the glossary definition for a key; opens on hover, focus or click, closes on Escape or outside click |
| `Glossary` | data file `glossary.ts` (key, term, plain definition, no result values) and the rendered Glossary section; `InfoTip` reads from it |
| `StepFlow` | numbered flow of steps with icons, used for Where / What / What next and for the methods pipeline |
| `Takeaway` | one sentence built by a template from export values; renders "Not evaluated yet" when a value is missing; text passes `enforce_wording`-equivalent rules (no "forecast", ROI or dollar text) |
| `MapPanel` | MapLibre county choropleth with legend, scenario switch, hover popup, click-select detail panel, attribution control and the plain-shape fallback |
| `ChartPanel` | ECharts wrapper with a tooltip formatter (value, unit, evidence label), axis titles with units and a table alternative |
| `ProvenancePopover` | (i) popover that shows `generated_at`, `source`, `run_id`, Evidence_Label, units, scenario, period and limitations from the manifest; also available as visible text for assistive technology |

`EvidenceBadge`, `NotEvaluatedYet`, `loadExport`, `useSlice` and the contract helpers are kept. Metric literals stay out of source. Glossary text is static prose; any number in a Takeaway or StatCard is read from an export.

### Page layouts

All pages sit in `AppShell` and use `SectionCard` blocks in a responsive grid (one column at 375 px, two to three at 1280 px).

1. **Overview**: `Hero` (the question, a plain-language promise, the research-project tag, CTAs to "Where to test" and "Methods and evidence"); a "The problem" and "Why it matters" pair of cards; `StepFlow` with three steps, Where / What / What next, each linking to its route; a row of `StatCard`s from `summary_metrics` and the allocation and prediction exports (each with InfoTip and evidence badge); a small preview `MapPanel` of the headline scenario; a "What is done and what is proposed" card; a visible Limitations card; `Takeaway`.
2. **Where to test**: `MapPanel` as the main element (scenario switch among observed, ssp245 and ssp585, trial points layer, county gap choropleth, legend, hover and click-select with a detail card); ranked candidate regions table linked to map selection; ECharts climate-space and coverage summary charts; InfoTips on Coverage_Distance, Coverage_Threshold, Gap_Score, Production_Weight; `Takeaway`.
3. **What to select**: ECharts observed versus predicted scatter and model-comparison bars (primary and 2023 holdout), rank metrics and calibration chart where computed, sample counts and Split_Definition summary, retrospective qualifier and InfoTips for MAE, RMSE, R², Spearman, top-k and conformal intervals; `Takeaway`.
4. **What to test next**: budget and cost-assumption controls limited to precomputed values (labelled hypothetical), `MapPanel` of selected counties for the chosen pathway, budget and cost, ECharts coverage-versus-budget curves with the matched baselines (stratified, random mean with 5th to 95th percentile band, coverage-only), selected-counties table, retrospective selection metrics card with the "not identifiable" state when applicable, assumptions card; `Takeaway`.
5. **Methods and evidence**: `StepFlow` methods pipeline (data, covariates, coverage distance, gap, prediction, allocation, exports); data-source cards (Daymet, LOCA2, USDA NASS, G2F aggregates, Census Gazetteer and boundary file, soil) with role, release and license status from project documents; evidence-label legend; split and calibration tables; limitations; reproducibility commands; downloads of cleared aggregates; the `Glossary`; basemap and boundary attribution.

### County-boundary export

- **Source**: US Census Bureau cartographic boundary file `cb_2021_us_county_20m` (shapefile zip), downloaded once into `data/raw/census/` through the ingest cache and raw guard (`cache.download`, `raw_guard.write_raw`, sha256 recorded in `outputs/raw_checksums.json`). The file is small, so no size gate is needed, but the download is logged and the approval recorded in the Decision_Log. An existing raw file is never overwritten.
- **Reader**: a pure-Python shapefile reader pinned in `requirements.lock.txt` (default `pyshp`) with its license in `docs/IP_REGISTER.md`. This is a design assumption: a different reader may be chosen if the dependency is recorded the same way.
- **Join**: boundaries are joined by 5-digit FIPS (`GEOID`) to county-level aggregates already exported by the pipeline: climate-gap values per scenario (Gap_Score, Coverage_Distance, above-threshold flag) and the candidate rank, and allocation selection counts per pathway, cost assumption and budget. Only the analysis counties (997) are kept. Counties without a published value keep their shape with a null value (never zero).
- **Simplification**: coordinate rounding and a Douglas-Peucker tolerance read from `configs/` (no hardcoded value), keeping each export small enough for local loading. The tolerance and the vertex counts are written to the manifest's `assumptions`.
- **Output**: GeoJSON FeatureCollections written through `ExportWriter` with a Manifest each, for example `outputs/climate_gap/county_gap_{observed,ssp245,ssp585}.geojson` and `outputs/allocation/county_selection_{pathway}.geojson` (final names are set in task 16.1). The manifest keeps the evidence type of the values (OBSERVED for the observed baseline, PROJECTED for scenarios, SIMULATED for allocation) and cites the boundary source in `source`. DEMO inputs are forced to ILLUSTRATIVE and cannot reach `outputs/showcase/`.
- **Index and copy**: `scripts/build_exports_index.py` lists the new artifacts in `outputs/exports_index.json`; `scripts/build_showcase_data.py` re-validates and copies them to `web/public/data/` under the same contract as D-022. No G2F record-level field is joined, so no restricted data enters the files.

### Basemap and fallback

- **Style**: CARTO Positron raster or vector style, requested from the CARTO style and tile hosts only. No API key and no token. The style host and tile hosts are named in the Decision_Log entry and in the e2e allow-list.
- **Layers**: the county choropleth is drawn from the local GeoJSON as a MapLibre fill layer with a data-driven color ramp (colorblind-safe, from the design tokens) over the basemap; a thin outline layer; a trial-points layer on Where to test. Legend minimum and maximum come from the plotted values.
- **Attribution**: MapLibre's attribution control is configured with "© OpenStreetMap contributors © CARTO" and kept expanded and visible; the county boundary source (US Census Bureau, cb_2021_us_county_20m) appears in the provenance.
- **Interaction**: hover popup (county name, FIPS, value, unit, evidence label), click-to-select with a detail card, wheel, drag and on-screen zoom controls, keyboard pan and zoom, scenario switch and reset view. Interactions only read precomputed slices.
- **Fallback**: on a style or tile load error (or when the style host is blocked), the map removes the basemap layers, keeps the county fill and outline layers on a neutral background, shows a visible notice "Basemap unavailable; showing county shapes only" and stays interactive. When the county GeoJSON is missing or not computed, the panel shows "Not evaluated yet" and the existing point view of trials still renders where its export exists. No uncaught error is raised.
- **Local only**: the basemap is for the local demo. The static fallback page (`build_static_fallback.py`) stays free of network requests and shows no tiles.

### Testing

- Playwright and axe-core suites are updated for the new pages: five routes at 1280 and 375 px, no console error (a blocked tile request is handled and not logged as an uncaught error), no WCAG 2.1 A or AA violation, no horizontal overflow, and the existing legend, cross-page and budget-control checks adapted to the new components.
- The off-origin guard changes from "abort on any external request" to an allow-list: requests may go only to the local preview origin and the CARTO tile and style hosts. Any other host fails the test.
- New checks: stat cards and Takeaway values equal the exports; the legend range equals the plotted county values; every InfoTip key resolves to a Glossary entry and each InfoTip opens by keyboard and closes on Escape; the attribution text "© OpenStreetMap contributors © CARTO" is visible on each basemap map; a tile-failure test routes the CARTO hosts to an error and asserts the plain-shape fallback and notice; a missing-boundary test shows "Not evaluated yet" without breaking other routes; text scan finds no ROI or dollar text and every cost is labelled hypothetical.
- Python side: unit tests for the boundary download guard (no overwrite), the FIPS join (analysis counties only, nulls kept), simplification (vertex count and tolerance), manifest and evidence labels, and the showcase data contract (new artifacts copied, record-level or restricted inputs rejected). `pytest -q` and `npm run check` must pass before the checkpoint; nothing is pushed or deployed.
## Visual polish and imagery (M5c)
Approved by the Project_Owner on 2026-12-09. VulneraSafe AI (`E:\VulneraSafe_AI\web`) is a layout and quality reference only; no code or asset is copied.

### Image pipeline
- **Sources**: public-domain or free-licence photographs only (USDA ARS and NRCS image libraries, Wikimedia Commons PD or CC0, Unsplash or Pexels licence). Topics: maize fields, field trials, farmland, weather and climate.
- **Originals**: downloaded once to `web/img-src/` (outside `public/`, not served) with the source URL kept beside each file. Never hotlinked.
- **Build step**: `npm run images` runs `web/scripts/optimize-images.mjs` using `sharp` (exact pin in `web/package.json` and the lockfile, licence in `docs/IP_REGISTER.md`). It writes WebP (AVIF optional) at widths 640, 1024 and 1600 into `web/public/img/`. Per-image limits: 640 w under 80 KB, 1024 w under 160 KB, 1600 w under 300 KB. The script fails non-zero above a limit.
- **Manifest**: `web/public/img/credits.json` lists, per image: `src`, `alt`, `author`, `licence`, `source_url`, `width`, `height`. It is the single source for the Credits section and for the tests.
- **Component**: `Picture` in `web/src/ui/` renders `<img>` with `srcset`, `sizes`, explicit width and height, `loading="lazy"` below the fold (`fetchpriority="high"` for the hero only) and alt from the manifest. A missing manifest entry fails the build.
- **Records**: each photo is also recorded in `docs/IP_REGISTER.md` and the Decision_Log (source URL, author, licence, date).

### Credits on Methods
A Credits section on Methods and evidence lists every image from `credits.json` with author, licence and a link to the source page, plus a note that the SVG illustrations are original to this project.

### Illustration component set
Original SVG and CSS components in `web/src/ui/illustrations/`, using design tokens and `currentColor`, with `aria-hidden` when decorative or a `title` when meaningful:
- `PipelineIllustration` (data, covariates, coverage, gap, prediction, allocation).
- `ProblemIllustration` and `WhyItMattersIllustration` (trial sites versus shifting climate zones).
- `EmptyState` illustrations for "Not evaluated yet" and missing-export states.
- A small icon set (one family, inline SVG), plus pattern and gradient backgrounds as CSS.
- `SectionHeader` (eyebrow label, display title, lede), `FeatureGrid`, `Footer` and `About` blocks. Micro-interactions use CSS transitions gated by `prefers-reduced-motion`.

### Page-by-page visual plan
- **Overview**: photo-led hero with a gradient overlay, the pill and CTAs; problem and why-it-matters with illustrations; pipeline illustration for the three steps; stat cards on a subtle pattern; preview map; limitations card; about block and footer.
- **Where to test**: a slim photo banner (farmland or climate); eyebrow headers; map as the focal panel; illustrated empty state; fixed markLine labels on charts.
- **What to select**: a field-trial photo banner; chart panels with readable publication figures and no label overlap; feature grid of metric explanations.
- **What to test next**: a farmland photo banner; budget controls card with the hypothetical label; county map; illustrated empty state for "not identifiable".
- **Methods and evidence**: pipeline illustration, data-source cards with icons, Glossary, Credits section, reproducibility block.
Chart fixes: markLine labels are placed away from bar value labels (position, offset or a legend note); card titles use wrapping or `text-balance` and a minimum card width so they fit at 375 px.

### Testing
- Playwright: every `<img>` has an `alt` attribute (non-empty unless decorative) and a matching entry in `credits.json`; every `credits.json` entry has author, licence and source URL and a file on disk.
- Network: no image request leaves the local origin, and the existing allow-list (local origin plus CARTO hosts) is unchanged.
- Contrast: an automated check computes the contrast ratio of hero and banner text against the overlay-over-image colour (sampled at the darkest and lightest regions of the text box) and requires AA; axe-core runs on all five routes at 1280 and 375 px.
- Weight budget: total image bytes transferred per route stay under 1.5 MB; per-image limits are enforced by the optimize script.
- Other checks: reduced-motion emulation shows no running transitions; no horizontal overflow; no card title clipping at 375 px; text scan keeps no ROI or dollar text. `npm run check` and `pytest -q` must pass before the checkpoint; nothing is pushed or deployed.
## Professional product redesign (M5d)
Approved by the Project_Owner on 2026-12-15 after a review of the Showcase following task 19 ("childish, not professional"). Requirement 25 holds the acceptance criteria. VulneraSafe AI (`E:\VulneraSafe_AI\web`) is a layout and quality reference only (full-width header bars, gradient page headers, wide dashboard grid, formal palette, KPI cards); no code or asset is copied. The data contracts, the Requirement 23 and 24 hard rules and the stack (Vite, React, TypeScript, MapLibre, ECharts, Playwright) do not change. This section supersedes the five-route structure, the Methods route, the illustration set of M5c and the narrow centred column.
### Design tokens
Tokens live in `web/src/styles/tokens.css` (CSS variables) and replace the existing palette. Values are starting points; the final values must pass the contrast check.
- **Primary (forest)**: `--forest-900 #0a2a1f` (footer, hero overlay), `--forest-800 #0f3d2e` (header bar, primary buttons), `--forest-700 #17543f`, `--forest-100 #e6efe9` (subtle bands). No pastel mint.
- **Accent (gold)**: `--gold-500 #c9a227` (rules, active nav marker, KPI figure accents), `--gold-600 #a8841a`, `--gold-100 #f6efd6`. Gold text on white is only used at large size or on forest backgrounds, where the AA ratio is checked.
- **Neutrals**: `--ink-900 #14201b`, `--ink-700 #33423b`, `--ink-500 #5b6b63`, `--line #d9e0dc`, `--surface #ffffff`, `--surface-alt #f4f6f5`, `--grey-county #e3e6e4` (non-analysis counties).
- **Status**: one muted red and one muted amber for gap and risk, one forest tone for "covered"; each also carries a text or pattern cue so colour is never the only signal.
- **Type**: system sans stack (no web font, local only). Scale 12, 14, 16, 18, 24, 32, 44 px; headings weight 650 to 700, body 400, line height 1.5, tabular numerals for KPI figures. Small caps eyebrow labels in gold on dark bands and in forest on light bands.
- **Shape**: radius 4 to 6 px, 1 px lines, one soft shadow level, no cartoon shapes or emoji.
### Layout grid
- A full-bleed shell: header, page hero and bands span 100% of the viewport. The inner content wrapper `.container` has `max-width: 90rem` (at least 80rem), 12 columns, a 1.5rem gap and a gutter of `clamp(1rem, 3vw, 2.5rem)`, so at 1440 px the content is about 1280 px wide and side gutters are 80 px or less.
- Bands alternate `--surface` and `--surface-alt` or a forest band, each band full-bleed with a contained inner grid.
- Breakpoints: 1280 and up (dashboard grid, 12 columns), 768 to 1279 (6 columns, panels stack), under 768 and 375 (single column, sticky bottom action bar for the map controls, 44 px touch targets).
### Components
All in `web/src/ui/`, original to this project.
- `AppHeader`: full-bleed forest bar with product mark, four nav links (Overview, Climate Gap Map, Variety Prediction, Trial Planner), a gold active marker, and a menu button under 768 px. Carries the "Research project | U.S. maize case study" pill.
- `PageHero`: full-bleed gradient band (forest-900 to forest-700, with an optional local photograph under the overlay), eyebrow, display title, lede and the three-block opener `ProblemCard` set.
- `ProblemCard`: three cards "The problem", "What this page answers", "How to use it", each with an icon and two or three sentences. Terms are defined in the text or behind an `InfoTip`.
- `KpiStrip`: a row of 3 to 6 `KpiCard`s (label, large figure, unit, one-line source), every figure read from an export or manifest via the existing value helpers.
- `Panel`: bordered surface with a title bar, optional (i) and toolbar slot, used for the map, charts and tables.
- `HowWeKnow`: strip of 3 to 4 evidence points with the evidence label (retained or not evaluated) and a link to the matching `docs/showcase_methods.md` section.
- `Footer`: forest-900 band with the limitations, the "Data and methods" section (key sources, evidence rule, a link to the methods doc), a Credits block or link listing `credits.json`, and the local-only note.
- The M5c illustration components (`PipelineIllustration`, `ProblemIllustration`, `WhyItMattersIllustration`, empty-state art) are removed. A single line-icon set replaces them; empty states use an icon and a text message. Local photographs and `Picture` stay.
### Routes and redirects
Hash router, four pages:
- `#/overview` (default): Overview.
- `#/map`: Climate Gap Map.
- `#/prediction`: Variety Prediction.
- `#/planner`: Trial Planner.
Redirects (`replace`, so Back does not loop): `#/where` to `#/map`, `#/select` to `#/prediction`, `#/next` to `#/planner`, `#/methods` to `#/overview#data-and-methods` (the footer anchor). Unknown hashes go to `#/overview`. Deep-link state (scenario, county, state) in the query part of the hash is kept across a redirect.
### Per-page content plan
Every page opens with `PageHero` and the three `ProblemCard`s, then a `KpiStrip`, the main `Panel`s, and a `HowWeKnow` strip. All numbers come from exports; nothing is invented, no ROI or dollar text, costs are labelled hypothetical.
- **Overview**: hero with the pill, headline and the limitations visible at 1280 by 720; the problem in one paragraph (trial sites versus shifting climate); `KpiStrip` from the manifest (analysis counties, share of production covered, scenarios, retained results); a three-step "how it works" row (see the gap, predict varieties, plan trials) as icon cards linking to the three pages; a limitations band; about block; footer.
- **Climate Gap Map**: full-width map `Panel` as the focal element with the legend, scenario and metric controls, county search, state zoom and compare, a county profile panel at the right on large screens (a bottom sheet at 375 px), a `KpiStrip` of national gap figures, and `HowWeKnow`.
- **Variety Prediction**: a county or region picker, ranked variety candidates with uncertainty, held-out evaluation figures and the not-identifiable states as text, a `KpiStrip` of model evaluation values, and `HowWeKnow` with the retained or not evaluated labels.
- **Trial Planner**: ranked recommended trial locations from the existing allocation export, the hypothetical cost panel (labelled hypothetical), the coverage-gain chart, a table with download of the displayed rows from exports only, and `HowWeKnow`.
### County outline and state border exports
- **Source**: the existing `cb_2021_us_county_20m` file already downloaded under the boundary data folder. No new download, no overwrite; the existing guard stays.
- **Counties**: `src/trialshift/export/county_geo.py` is extended with a function that reads every county feature (all states and territories in the file; the display filter in the UI hides none), keeps `fips`, `name`, `state_fips`, `state_abbr`, and sets `in_analysis` true for the 997 analysis FIPS and false otherwise. Geometry is simplified with a fixed tolerance, coordinates rounded to 4 decimals and written as GeoJSON `showcase/us_counties.json` (target under 1.5 MB, size limit tested). The analysis counties keep their existing value export, joined by FIPS on the client; non-analysis counties carry no data fields.
- **States**: a derived `showcase/us_states.json` of state border lines built by dissolving the county boundaries by `state_fips` (or taking shared-boundary lines), then simplified with the same tolerance, so borders match the county layer without a new download.
- **Path**: both files are registered in the export manifest (path, sha256, feature count, `in_analysis` count equal to 997, the boundary source label and licence) and copied by `scripts/build_showcase_data.py` into `web/public/data/`. The copy step keeps rejecting record-level and restricted inputs.
- **Tests (Python)**: feature count equals the source count, analysis count equals 997, every analysis FIPS is present, no data field on non-analysis counties, simplification keeps vertex count under the limit, file size under the limit, manifest entries and checksums match, and a second run does not overwrite the source file.
### Map component upgrade
`web/src/ui/map/` (MapLibre GL, CARTO Positron basemap, attribution always visible):
- Layers: non-analysis counties (fill `--grey-county`, thin outline), analysis counties (value fill from the active metric), county outlines, state borders (heavier line above the county layer), selected-county highlight.
- Legend: the value scale plus a swatch "Not in analysis (outside top 95% of production)".
- Search: a combobox over all county names and FIPS from the outline export (non-analysis hits open the profile with the "not in analysis" message and no values).
- State zoom: a state select and a click on the state border fit the view to that state's bounds (bounds computed from the state export).
- Compare: a side-by-side two-map view with synchronized camera on large screens, a swipe slider on narrow screens; each side has its own scenario select; both read the same exports.
- Hover tooltip: county, state, in-analysis status, the active metric value, the other scenario's value and the evidence label, all from exports.
- County profile panel: name, FIPS, production rank or share when in the export, current and future climate-analogue figures, nearest trial site gap, link to Variety Prediction and Trial Planner for that county. Fully keyboard-operable (arrow keys move between counties from the search list; Escape closes the panel).
- Text alternative: a table view toggle listing the same values, and the tile-failure fallback is kept.
### Where the methods content goes
- `docs/showcase_methods.md` (new, in the repo docs folder) holds the full methods, glossary, evidence register, data sources, limitations and the photo credits table (generated from `credits.json` by `scripts/build_showcase_data.py` or written by hand and checked by a test against `credits.json`).
- On the site: each page keeps a `HowWeKnow` strip with key points; the footer has a short "Data and methods" section (anchor `#data-and-methods`) and a Credits link or block; `InfoTip` keys still resolve to the Glossary entries, now rendered from the same glossary data in the bundle and mirrored in the doc.
- The Methods page, its route and its tests are removed from the web app; no file in the spec folder or elsewhere is deleted by this spec edit.
### Testing updates
- Playwright suites move from five routes to four at 1440, 1280 and 375 px: no console error, axe with no A or AA violation, no horizontal overflow, header menu at 375 px.
- New checks: old hash routes redirect to the new ones; the 1440 px content grid is at least 1280 px wide with gutters of 80 px or less and header and hero are full-bleed; each page shows the three opener blocks and a `HowWeKnow` strip; the footer shows "Data and methods" and the credits; the map draws every county feature in `us_counties.json` (count equal to the export) with 997 analysis counties and the grey "Not in analysis (outside top 95% of production)" legend entry; county search, state zoom, compare, tooltip and profile panel work by keyboard; no illustration components remain.
- Kept checks: external requests only to the CARTO hosts, tile-failure fallback, stat-card, legend and cross-page values equal the exports, every InfoTip key resolves to a Glossary entry, no ROI or dollar text, costs hypothetical, no record-level G2F data, the pill and limitations on the landing, AA contrast over photographs, image weight under 1.5 MB per route.
- Python: the outline and state-border tests above plus the existing contract tests. A screenshot review at 1440, 1280 and 375 px is done before the checkpoint. `npm run check` and `pytest -q` must pass; nothing is pushed or deployed.

## Showcase refinement (M5e)

After M5d the Project_Owner asked for five fixes (Requirement 26). This is presentation and test work only: no export, model or analysis changes, and every number still comes from exports or manifests.

### Trial Planner tab structure

- `web/src/pages/Planner.tsx` keeps the opener (`PageHero`, three `ProblemCard`s), the `KpiStrip` and the `HowWeKnow` strip, and moves the panels into tabs: **Ranked locations**, **Coverage gain**, **Hypothetical costs**, **Table and download**.
- A new reusable `SectionTabs` component (in `web/src/ui/`) renders a sticky sub-navigation under the header (`position: sticky`, offset by the header height, solid background). It follows the WAI-ARIA tabs pattern: `role="tablist"`, `role="tab"` with `aria-selected` and `aria-controls`, `role="tabpanel"`, roving tabindex, arrow keys, Home and End, visible focus. At 375 px the tab list scrolls horizontally inside its own container with targets of at least 44 px and no page overflow.
- The active tab lives in the hash query (`#/planner?tab=coverage`), is read on load and is kept with the existing deep-link state (scenario, county, state). An unknown tab falls back to the first tab. Inactive panels are not rendered, which shortens the page and the DOM.
- Page-length target: at 1440 px every tab, with the opener, `KpiStrip` and `HowWeKnow`, is at most about 3,500 px tall (the page was about 8,700 px). A Playwright check measures `document.documentElement.scrollHeight` per tab and fails above the target. The hypothetical-cost panel keeps its "hypothetical" label inside its tab, and the table keeps its download of displayed export rows.

### Map default measure and legend

- The baseline view opens on **coverage distance**, the measure with spread across the analysis counties. **Gap score** stays in the metric control. The default is set in one place (the map page's initial state), and a deep link that names a metric overrides it.
- When gap score is active, a note under the controls explains that most analysis counties have a score of 0 because a trial site already covers their matched climate. The counts in the note (zero-score counties and analysis counties) are computed from the exported county values at load time, never typed in.
- Legend (`web/src/ui/map/`): the continuous scale keeps its minimum and maximum equal to the plotted range. A separate "0 = covered" swatch with its count (from the exports) appears whenever the active measure has zero values, so zeros are not read as missing data. The "Not in analysis (outside top 95% of production)" swatch stays. Each swatch has a text label, so colour is not the only cue. The tooltip for a zero county says it is covered by a trial site in the matched climate.

### Mobile map layout (375 px)

- At widths of 640 px and below the map frame height is `max(420px, 60svh)`; above that the large-screen height is kept. Map controls sit at the frame edge and do not cover counties.
- The legend becomes a disclosure (button with `aria-expanded` and `aria-controls`) that is collapsed by default at 375 px and open on large screens. The collapsed bar shows the active measure name and its range in one line. The button is at least 44 px tall. The attribution stays visible in both states.
- The county profile bottom sheet from M5d is kept and must not overlap the legend button; it closes on Escape.

### CARTO stub fixture

- `web/e2e/helpers/cartoStub.ts` exports `stubCarto(page)`, applied by an auto-use fixture in `web/e2e/helpers/fixtures.ts`. It calls `page.route()` for the approved CARTO style and tile hosts (the host list the external-request guard already allows) and fulfils the style URL with a small local style JSON (one background layer, a tile source pointing at a stubbed tile URL, attribution text kept) and every tile URL with a fixed blank 256 px PNG. Responses are static, so runs are deterministic and need no internet.
- The external-request guard stays: any request to a host that is neither the local origin nor a stubbed CARTO host fails the test. Stubbed CARTO requests are counted so a test can assert that the map asked for the basemap.
- The tile-failure fallback test aborts the stub routes (`route.abort()`) instead of relying on a blocked network.
- One opt-in live test, `web/e2e/live-carto.spec.ts`, is skipped unless `LIVE_CARTO=1`. It does not install the stub; it checks that the real style and tiles load, the attribution shows and the tile-failure fallback works against the live hosts. The script `npm run test:e2e:live` sets the variable.
- Speed: `playwright.config.ts` sets `fullyParallel: true` and a capped worker count (about half of the CPU cores). Tests that share state (the screenshot update run, anything that mutates the preview server) run serially. The measured run time before (about 13 minutes) and after is recorded in `docs/milestones/M5.md`; the target is under 6 minutes.

### Screenshot baselines (visual regression)

- `web/e2e/visual.spec.ts` uses `expect(page).toHaveScreenshot()` for the four pages (`#/overview`, `#/map`, `#/prediction`, `#/planner`, Planner on its first tab) at 1440 by 900 and 375 by 812: eight images.
- Determinism: the CARTO stub fixture, `animations: 'disabled'`, reduced motion, hidden caret, fonts loaded before capture, device scale factor 1, capture after the stub tiles settle. Threshold: `maxDiffPixelRatio` 0.01, set and documented in the Playwright config.
- Storage: baselines are committed under `web/e2e/visual.spec.ts-snapshots/` with Playwright's default naming (`{name}-{project}-{platform}.png`). They are test artefacts, not served, and never copied to `web/public/`. They are generated on the development machine (Windows) and are platform-specific.
- Update procedure: after an intended visual change, run `npm run test:visual:update` (Playwright `--update-snapshots` for `visual.spec.ts` only), inspect every changed image, and commit the images with the change that caused them. The procedure is written in the README Showcase section.
- Screenshot review: besides the automated diff, all pages are inspected by eye at 1440, 1280 and 375 px, with each Planner tab and both legend states on the map at 375 px. The result is recorded in the M5e section of `docs/milestones/M5.md`.
- Kept checks: external requests only to approved hosts, export equality, InfoTip keys, no ROI or dollar text, axe A and AA, no overflow, redirects. `npm run check` and `pytest -q` must pass; nothing is pushed or deployed.

## Map no-data styling and layout fixes (M5f)

Presentation and tests only. No export, model or analysis change; every number still comes from the exports. Requirement 27 is the contract.

### No-data colour token and outline (part A, done first)
- One token pair in the design tokens, `--map-nodata-fill` (near-white, for example #fbfbf9, CIE L* of at least 97) and `--map-nodata-stroke` (a mid grey chosen so its contrast against the fill is at least 3:1, for example about #8a8a85, checked, not assumed). The old light-grey token is removed; MapPanel, the legend swatch, the tooltip, the profile text and the SVG fallback (`build_static_fallback.py` and the React fallback) all read the one token, and the e2e checks reference the token, not a hex value.
- Non-analysis counties use a thin outline (about 0.5 px at low zoom, 0.75 px at higher zoom) layered under the state borders. An optional subtle diagonal hatch (pattern fill or a low-opacity line layer) may be added but is never the only cue; the legend swatch shows the same fill, outline and hatch, with the text "Not in analysis (outside top 95% of production)".

### Ramp start colour and the distance check
- The lowest ramp colour is moved off the near-white end: it must differ from the no-data fill by a CIEDE2000 of at least 15 and a contrast ratio of at least 1.3:1. The zero-valued county colour ("0 = covered") and the "no published value" colour get the same minimum against the no-data fill, and the two differ from each other by a CIEDE2000 of at least 15.
- A WCAG 3:1 contrast of a fill against white is not practical for a sequential ramp start, so the 3:1 target is applied to the outline against the fill and, where practical, to county outlines against their own fill; the ramp start is separated by colour difference, outline and legend text.
- A unit test (`web/src/ui/map/__tests__/colours.test.ts`) computes CIEDE2000 and the contrast ratio from the token values and fails below the minimums. The chosen hex values and the measured numbers are recorded in `docs/milestones/M5.md`. Colour is never the only cue: each legend swatch has a text label.

### Mobile map fitting (375 px)
- At 640 px and below the frame keeps `max(420px, 60svh)`. Instead of a fixed zoom and centre, the map calls `fitBounds` on the lower-48 bounding box of the exported county layer, with small padding, the frame's real width and height, `animate: false`, on load and on resize or orientation change. The resulting empty band above and below the outline is measured by an e2e check (at most 5 percent of the frame height each). If the aspect ratio of the outline cannot fill 420 px, the frame is trimmed toward the outline height but never below 420 px.
- Zoom controls, attribution and the collapsed legend button stay at the frame edge and do not cover counties.

### County profile layout (1440 px)
- With the profile open, the profile card is placed beside the map with `max-height` equal to the map frame height (CSS variable or grid stretch) and a compact layout: tighter spacing, key values first, secondary detail in collapsed `details` sections. Overflow inside the card scrolls (`overflow-y: auto`, `tabindex="0"`, a labelled region, visible focus), so every value stays reachable. An e2e check asserts the profile's bounding height is no more than the map frame's. The 375 px bottom sheet is unchanged.

### Overview and Variety Prediction shortening plan
- Target: at most about 4,000 px at 1440 px, with the check failing above 4,000 px.
- Measure the section heights first and record them. Then shorten in this order: tighter vertical spacing and section bands; a two-column grid for short cards; move long secondary content (methods notes, per-model detail, extra tables) into `SectionTabs` or collapsed `details` regions that keep every value in the DOM and reachable by keyboard; keep the opener, `KpiStrip` and `HowWeKnow` visible. Nothing is deleted and no value is retyped; evidence labels stay visible next to the values they qualify.

### Leaderboard card layout (Variety Prediction)
- At 640 px and below the leaderboard table is replaced by a list of stacked cards, one per row, from the same exported rows: a heading with the rank and the name, then a definition list of every other column (label and value, with the same number formatting and evidence labels). At wider widths the table is kept. No `overflow-x` scroll container remains at 375 px; a check asserts `scrollWidth === clientWidth` for the card and the page. Cards are real list items, so screen readers read each row.

### Planner tab limit
- The "Table and download" tab is brought from 3,523 px to under 3,500 px by tighter table row padding and spacing, without removing a row or a column. The Planner height check changes to a strict limit: every tab at 1440 px must be at most 3,500 px, with no tolerance, and the check fails above it. If a tab cannot meet the limit it is recorded in the M5 report with its measured height and the owner is asked, instead of the limit being relaxed.

### Visual baselines and review
- After the changes, run `npm run test:visual:update`, inspect all eight changed images by eye, and commit them with the change. Review all four pages at 1440, 1280 and 375 px, with the county profile open and the legend states, and record the M5f section in `docs/milestones/M5.md`. The default run keeps the CARTO stub; nothing is pushed or deployed.
## Product features and real-data layers (M5g)
Requirement 28 is the contract. Every number comes from exports or manifests. No dollar or ROI text, no real or proxy cost data (the NASS land-rent proxy is not approved), no G2F record-level data, no new external host.

### County climate profile export
- Name: `county_climate_profile` (`county_climate_profile.csv` and `.json` or the format the other county exports use), registered in `exports_index.json` and validated in `scripts/build_showcase_data.py` (columns, one row per county, FIPS format, units present, no NaN written as a number).
- Columns: `fips`, `county_name`, `state`, observed season climate `tmax_mean`, `tmin_mean`, `precip_total`, `gdd_monthly_approx` (each with a unit column or a units map in the manifest, read from the data), and for each of SSP245 and SSP585 the projected change of each variable (`delta_<variable>_ssp245`, `delta_<variable>_ssp585`), computed as the ensemble mean across the two climate models, plus `n_models`, `evidence_label` and a `status` column.
- Source tables: the county covariate tables already computed in `data/processed` (observed and projected season climate). Only aggregate county-level values are read; no G2F record-level column is read or written.
- Written through `ExportWriter` with a `Manifest` (source tables with hashes, units, model list, scenario list) and a `Run_Record`. If the needed covariate tables are not in `data/processed`, the builder does not guess: it writes nothing for the profile, the task report states which tables are missing, and the UI shows "Not evaluated yet".
- Tests: unit tests of the ensemble mean on a small fixture, a schema and manifest test, and an equality test of the export against the processed source for sample counties.

### Production metric
- `production_weight_normalized` is read from the observed county export. The metric ("Where U.S. maize is grown") is added to the metric switch with a sequential ramp, a legend whose minimum and maximum are computed from the same array that is plotted, and the note that the layer shows production weight, not suitability.
- Mean annual production is added only if the processed NASS data holds such a column; its unit is read from the data and shown. Otherwise the layer uses the weight only and the legend note says so. If a new column is needed it goes through the same export path as the profile (manifest and validation); no value is typed by hand.

### Count view derivation
- The Planner cost tab opens on "Number of new trial sites". Each site counts as one equal-cost unit (a count, not a dollar value). The x-axis is k. The y values are read from the exports: if an allocation export already has an equal-cost scenario, it is used; otherwise k and the coverage after the first k selected counties are derived from the `step` rows of `selected_counties.csv` (the coverage already stored at each step). Nothing is interpolated or extrapolated beyond the exported rows.
- The existing multiplier view moves behind a "What if" toggle, off by default, with the label "Hypothetical" kept on every cost, and no dollar sign. A text check scans the built pages for "$", "USD", "dollar", "ROI" and "return on investment".

### County report generator
- A pure function `buildCountyReport(fips, exports)` in `web/src/lib/report/` returns one typed object from the loaded exports: name, state, FIPS, in-analysis flag, gap score, coverage distance, candidate rank, production weight, climate profile, evidence labels, run ids, sources and limitations. A county outside the analysis gets the "Not in analysis (outside top 95% of production)" text and empty values.
- CSV: `reportToCsv` with UTF-8 BOM-free output, quoted fields, and a Blob download (`URL.createObjectURL`, revoked after use). HTML: a print-styled page rendered in a hidden iframe or a new same-origin window (`window.print()`), using the print stylesheet, with no external request. Tests compare every CSV value with the export for sample counties.

### Guided tour component
- `Tour` in `web/src/ui/tour/`: 3 to 4 steps (map, scenario switch, metric switch, Planner link) with `data-tour` anchors, a `role="dialog"` popover with `aria-labelledby`, Next, Back, Skip and Close buttons, Escape closes, focus is trapped in the popover and returned to the trigger, and the highlight ring has no animation when `prefers-reduced-motion` is set.
- One localStorage key, `trialshift.tour.v1`, set to "done" on finish or dismiss; read inside try/catch so a blocked storage does not break the page. A "Take the tour" button in the footer (and header) replays it. Playwright fixtures set the key before load so existing tests and baselines are unaffected; one test covers the first visit, keyboard use, persistence and replay.

### Compare counties panel
- The county panel gets "Compare with another county": pick a second county by the existing search, then a two-column table (stacked at 375 px) of the same values as the single profile (gap score, coverage distance, candidate rank, production weight, climate profile) from the exports, with a clear button. State is kept in the URL hash query so it is deep-linkable.

### Loading skeletons
- A `Skeleton` component (block, line and card variants) with a CSS shimmer disabled under reduced motion, `aria-hidden`, and a single polite live region message. All bare "Loading" strings are replaced; a source grep test and a rendered-page check assert none remain. Skeleton heights match the final content to keep layout shift low.

### Print stylesheet
- `@media print` rules in the global stylesheet: hide the header navigation, footer links, tour, map controls and toggles; show a printable list for the map instead of the canvas where it exists; black on white, `break-inside: avoid` on cards, show link URLs only for local anchors; keep the limitations and evidence labels. A Playwright `page.emulateMedia({ media: "print" })` check asserts the hidden elements and visible limitations for each of the four pages.

### FAQ and About
- A short FAQ (about six questions) and an About section built only from text already in the README and docs (what the project is, what the data are, what a gap score means, why costs are hypothetical, limitations, who made it: the Project_Owner name and Cornell as already shown). Reachable from the footer as a dialog or a section on the Overview. If a small fifth route is chosen, add redirects, update the nav tests and the sitemap-style route list.

### Tests and checks
- Python: unit and contract tests for the climate profile export, the manifest, the validation in `build_showcase_data.py`, and the exports index entry.
- Web unit: count-view derivation, production legend range, report builder and CSV equality, tour state and keyboard handling, compare state, skeleton usage, no-dollar text scan.
- E2E: the tour (first visit, keyboard, persistence, replay), compare counties, report download, print media, FAQ and About, axe A and AA, no overflow at 375 px, the redirects. The default run stays offline with the CARTO stub. Visual baselines are regenerated, every changed image is reviewed by eye, and the M5g section is added to `docs/milestones/M5.md`.
- Process: `docs/TASK_TRACKER.md` gets one precise single-line row edit and the row count and unique IDs are verified; nothing under `.kiro/specs/` is deleted, moved or overwritten; edits are UTF-8-safe; no PowerShell Format-* cmdlets.
