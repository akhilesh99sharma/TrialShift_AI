# Implementation Plan: TrialShift AI

## Overview

The implementation language is Python, as specified in the design. The work follows milestones M0 to M4 (REQUIRED) and M5 (OPTIONAL), in this order: scaffold and shared layers, audit and source verification, ingest, Objective 1 (WHERE), Objective 2 (WHAT), Objective 3 (WHAT NEXT), integrated exports and documentation, then the optional static Showcase.

Rules that apply to every task:
- No task invents a result. Every metric comes from code run on verified real data or on clearly labeled DEMO fixtures.
- Any step that needs a paid service, a registration-gated or oversized download, a push to a remote, or a public deployment goes through `decision_gate` and is recorded as pending. Work that does not depend on the gate continues.
- Git is local only. No remote is added and no push is made.
- Property tests use Hypothesis with at least 100 examples and carry the tag `Feature: trialshift-ai, Property {n}: {title}`.
- Project root is `E:\TrialShift_AI\`. Use the installed Python (detect it in task 1.1) and pip with `requirements.lock.txt`.

## Tasks

- [x] 1. M0 scaffold: repository, shared layers and documentation skeletons
  - [x] 1.1 Create repository layout, git init, ignore rules and pinned environment
    - Detect the installed Python version and record it. If none is found, record "Python environment: not found" and stop for a Decision_Gate.
    - Create `configs/`, `configs/schema/`, `src/trialshift/` (with the subpackages from the design), `scripts/`, `notebooks/`, `tests/{unit,property,contract,integration,fixtures/demo}`, `data/raw/`, `data/processed/`, `outputs/`, `web/`, `docs/`, `.kiro/steering/`.
    - Run `git init` locally. Do not add a remote. Write `.gitignore` excluding `data/raw/`, large `data/processed/` files, `outputs/logs/`, `.hypothesis/`, `node_modules/`, caches.
    - Write `requirements.lock.txt` with exact pins (pandas, pyarrow, numpy, scipy, scikit-learn, statsmodels, jsonschema, pyyaml, matplotlib, psutil, pytest, hypothesis, requests). Add `pyproject.toml` with the package, the pytest config and the markers `integration` and `smoke`.
    - Create a virtual environment, install the pins and confirm `pytest -q` runs.
    - _Requirements: 1.7, 4.6, 6.1, 19.1_

  - [x] 1.2 Implement config loader and schemas
    - `src/trialshift/config.py` with `load_config(name)` and `ConfigError` that names the offending key.
    - `configs/schema/config_schema.json` and starter files `base.yaml`, `data_sources.yaml`, `climate_gap.yaml`, `prediction.yaml`, `allocation.yaml`. Include seeds, `storage_threshold_gb`, hidden-label filename pattern, yield unit, CRS, scenarios (at most 2 pathways, one 20-year period), baseline method, threshold rule, split definition, cost assumptions (2 to 5) and budget levels (3 to 7).
    - Config values are placeholders to verify. Mark each consequential assumption as pending review in the Decision_Log.
    - _Requirements: 6.2, 6.9, 7.10, 12.6, 14.1, 3.5_

  - [x] 1.3 Implement run record, seeding and logging
    - `src/trialshift/run_record.py`: `RunRecord` (run_id, config, seeds, Python and package versions, sha256 for each input and output file, status, log path), `seed_everything`, and a failure path that writes `status="failed"` with the traceback in the log.
    - Provide a shared CLI wrapper that catches exceptions, writes the record and exits non-zero.
    - _Requirements: 6.3, 6.6, 6.7, 6.8_

  - [x] 1.4 Implement decision gate helper
    - `src/trialshift/decision_gate.py`: `DecisionGate.halt(gate_id, options, context)` appends a pending row to `docs/decision_log.md` and `outputs/decision_log.jsonl` (ISO 8601 date, at least two options including decline), then raises `GateHalted`. Resume only when the JSONL outcome is approved, declined or modified. Silence is never approval. Limit prompts to 3 questions.
    - Add `download_allowed(estimated_size_gb, threshold_gb, approved)` where an unknown size counts as over the threshold.
    - _Requirements: 2.2, 2.3, 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9, 3.10, 3.11_

  - [x] 1.5 Implement export layer
    - `export/evidence.py`: `EvidenceLabel` enum, `combine` (rightmost in the fixed order wins), `enforce_wording` (reject "forecast"/"prospective" for retrospective results, "verified"/"observed"/"actual" for projected yield, and ROI or dollar-savings text).
    - `export/manifest.py`: the 13-field `Manifest` dataclass with nulls for non-applicable fields, JSON round-trip, and `configs/schema/manifest_schema.json`.
    - `export/writer.py`: validate manifest and data before touching disk, stage to a temp path, atomic rename, restrict formats to CSV/JSON/GeoJSON, require `status == "computed"` for metric payloads, require an existing RunRecord, force DEMO fixtures to ILLUSTRATIVE and refuse writes into `outputs/showcase/`, exclude redistribution-restricted record-level data.
    - `export/figures.py`: write SVG or PDF plus PNG at 300 dpi or more.
    - _Requirements: 4.8, 8.10, 9.10, 11.11, 14.3, 14.5, 15.1, 15.2, 15.3, 15.4, 15.7, 15.8, 16.1, 16.2, 16.3, 16.4, 16.5, 16.6, 16.7, 16.8, 16.9, 16.10, 16.11, 19.5_

  - [x] 1.6 Write steering docs, documentation skeletons and trackers
    - Steering files in `.kiro/steering/` for scientific standards, data provenance, scope boundaries and coding conventions.
    - Create `README.md` (research question, scope, setup, smoke commands, reproduction commands, the statement that academic publication does not make code, data, weights or inventions commercially reusable, and the Semlitz.pptx / Semlitz.extracted.md note), `docs/methodology.md`, `docs/data_catalog.md`, `docs/limitations.md` (one heading per objective, plus the retrospective-features statement), `docs/decision_log.md`, `docs/IP_REGISTER.md`, `docs/RESEARCH_CONTRIBUTIONS.md` (all entries "not yet computed"), `FUTURE_RESEARCH_ROADMAP.md` (foundation models, causal discovery, GNNs, LLM assistants, exhaustive deep learning, multi-crop/global, enterprise economics, live commercial software, all DEFERRED, populated from the brief), and `docs/TASK_TRACKER.md` (every work item classified exactly once and assigned to one milestone; M0 to M4 and the three objectives REQUIRED; M5 and the genotype-aware extension OPTIONAL).
    - Add a `docs/` note that `Kiro_Prompt.md` takes precedence over `project_brief.extracted.md`.
    - _Requirements: 1.8, 1.9, 6.10, 19.2, 19.4, 19.6, 20.1, 20.2, 20.3, 20.4, 20.6, 20.7, 21.1, 22.1, 22.2, 22.4, 22.6, 22.7_

  - [ ]* 1.7 Write property tests for shared layers
    - [ ]* 1.7.1 Write property test for evidence-label combination
      - **Property 11: Evidence-label combination is order-independent and always selects the least-observed contributing type**
      - **Validates: Requirements 15.1, 15.2, 15.3**
    - [ ]* 1.7.2 Write property test for manifest round-trip and validation
      - **Property 12: A Manifest round-trips through JSON and is schema-valid if and only if all required constraints hold**
      - **Validates: Requirements 16.1, 16.2, 16.3, 16.4, 16.5**
    - [ ]* 1.7.3 Write property test for run-record hashes
      - **Property 15: Every file touched by a run appears exactly once in the Run_Record's hash table**
      - **Validates: Requirements 6.6**
    - [ ]* 1.7.4 Write property test for determinism
      - **Property 14: Identical seed and configuration produce bit-identical stochastic output**
      - **Validates: Requirements 6.3**
    - Also add unit tests for config error messages, gate record shape and figure dpi.

- [x] 2. M0 audit and data verification
  - [x] 2.1 Implement audit module and data readiness gate
    - `src/trialshift/audit.py` and `scripts/run_audit.py`: inspect the file tree (each file "reused" or "not modified"), Python and packages, CPU, RAM, free disk, GPU (best effort), existing datasets and docs, and per-candidate download size, on-disk size and compute estimate. Write `docs/m0_audit.md` with six sections.
    - Flag datasets that exceed free disk as "exceeds available storage". Treat unknown sizes as over the threshold.
    - `DataReadinessGate.evaluate` rates each objective exactly one of sufficient, partially sufficient or insufficient, listing supporting sources, variables and missing items. Raise a Decision_Gate before any download over the threshold.
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6_

  - [ ]* 2.2 Write property test for download gate
    - **Property 13: A download proceeds only when its estimated size is within the approved threshold**
    - **Validates: Requirements 1.6, 2.2, 2.3**

  - [x] 2.3 Verify candidate sources against primary sources
    - Using web search and fetch, verify for G2F training data (DOI 10.1186/s13104-026-07629-5 and the data portal), one Weather_Source (Daymet vs PRISM), one Projection_Source (LOCA2 vs LOCA), USDA NASS Quick Stats and a soil source: current release, version, license, access method, units, resolution, variables, size and known limitations. Record each value with its URL and verification date.
    - Mark any source that cannot be verified as "unverified" with the reason, and do not use it. Record which Covariate_Set variables the projection source supports as compatible, incompatible or unverified, the NASS geography, years and unit, and the G2F public-network limitation statement.
    - Write `configs/data_sources.yaml`, the Data_Inventory (machine-readable JSON under `outputs/` plus `docs/data_catalog.md` with one entry per source, "not yet verified" for unknowns) and the IP_Register entries. Verify the citations for the literature and novelty comparison and mark unverifiable ones UNVERIFIED.
    - _Requirements: 2.7, 2.8, 2.9, 4.1, 4.2, 4.3, 4.4, 4.5, 4.10, 7.8, 19.2, 20.9, 20.10, 22.8_

  - [x] 2.4 Run the audit and produce the readiness decision
    - Execute `scripts/run_audit.py`. Write `docs/m0_audit.md`, the Data_Inventory and the data readiness decision. Record each Decision_Gate raised (registration-gated, oversized, paid) as pending in the Decision_Log, and note scope changes the audit implies for the Project_Owner without applying them.
    - Write the M0 Milestone_Report with eight sections, effort hours and blockers.
    - _Requirements: 1.1, 1.2, 1.5, 1.6, 2.1, 2.2, 2.5, 2.6, 3.7, 21.2, 21.4_

- [x] 3. Checkpoint - M0 complete
  - Run `pytest -q`. Confirm every gate raised in task 2 is recorded as pending in the Decision_Log. Continue only with work that does not depend on a pending gate, and mark tasks blocked by a gate as blocked in the Task_Tracker.
  - Ensure all tests pass, ask the user if questions arise.

- [x] 4. Ingest adapters, guards and validation
  - [x] 4.1 Implement raw guard, cache and ingest guards
    - `ingest/cache.py` (sha256 for files up to 1 GB, "not computed" with reason above, chunked download, checksum reuse), `write_raw` that refuses existing paths with `RawWriteConflictError`, the full-archive guard requiring an explicit override, and hidden-label filtering with skips logged to the RunRecord.
    - _Requirements: 4.1, 4.6, 4.7, 4.9, 5.1, 5.2_

  - [x] 4.2 Implement join validation and attrition accounting
    - `ingest/validate.py`: `JoinValidator.check` for CRS, duplicate keys, missing values per field, yield-unit consistency, genotype-id integrity and environment-record existence, each with pass/fail and counts. `attrition()` asserts input minus drops equals output. No imputation. Exclude unit mismatches without a defined conversion. Fit learned preprocessing on the training partition only. Write the ingestion report (JSON and Markdown) with the run_id, mark failed runs and exit non-zero.
    - _Requirements: 5.3, 5.4, 5.5, 5.6, 5.7, 5.8, 5.9_

  - [x] 4.3 Implement source adapters
    - `ingest/sources.py` plus adapters for G2F, weather (Daymet primary, alternates behind the same interface), projection, NASS and soil, each with `fetch` and `describe`. Restrict to the regional and temporal subset in config and write Parquet. Include a gated-source path that records the source as `blocked` and lets dependent analyses run in reduced-coverage mode with the dropped inputs logged. Add a tiny DEMO fixture under `tests/fixtures/demo/` for smoke mode (file names contain "DEMO").
    - _Requirements: 4.2, 4.5, 5.1, 5.2, 7.5, 11.14, 15.8_

  - [x] 4.4 Run ingest and acquire the supported subset
    - Add `scripts/run_ingest.py`. Acquire only sources that are verified and cleared by the readiness gate and the storage threshold. Raise a Decision_Gate for anything restricted or oversized and skip it. Update the Data_Inventory with checksums, produce the ingestion report and confirm `git status` shows no `data/raw/` files.
    - _Requirements: 2.2, 2.4, 2.6, 3.2, 4.1, 4.6, 5.8, 5.9_

  - [ ]* 4.5 Write property tests for raw guard and hidden labels
    - [ ]* 4.5.1 Write property test for raw-write protection
      - **Property 16: Ingest never overwrites an existing file under data/raw/**
      - **Validates: Requirements 4.6, 4.7**
    - [ ]* 4.5.2 Write property test for hidden-label exclusion
      - **Property 17: Hidden-label files are always excluded from ingestion, never partially processed**
      - **Validates: Requirements 4.9**

  - [ ]* 4.6 Write property test for join attrition
    - **Property 20: Join attrition accounting always balances**
    - **Validates: Requirements 5.3, 5.4**

- [x] 5. Checkpoint - ingest complete
  - Run `pytest -q`. Review the ingestion report and the coverage actually obtained.
  - Ensure all tests pass, ask the user if questions arise.

- [x] 6. M1: Objective 1, climate-gap assessment (WHERE)
  - [x] 6.1 Implement season windows, covariates and baseline alignment
    - `features/season_window.py` (planting date or fixed calendar, method counts, ±14-day shifts), `features/covariates.py` (single pure function for GDD, extreme heat days, seasonal precipitation, dry-spell, VPD only when inputs exist for all three groups, otherwise omit for all and log in the Decision_Log), `features/baseline.py` (at least 20-year Baseline_Period or delta/bias treatment recorded in config). Drop rows without full-window coverage to `coverage_exclusions.csv`. Add the "precipitation is not soil water status" limitation string.
    - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7, 7.8, 7.9, 7.10_

  - [x] 6.2 Implement coverage distance, threshold calibration and weighting
    - `gap/coverage_distance.py` (standardize with trial mean and std, cKDTree for Euclidean, cdist otherwise, exclude missing rows and log them, raise `NoTrialDataError` on empty), `gap/threshold.py` (historical distances only), `gap/weighting.py` (normalize, return excluded regions and unweighted output).
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5, 8.6_

  - [x] 6.3 Implement sensitivity and uncertainty range
    - `gap/sensitivity.py`: vary threshold, covariate composition, weighting and models/scenarios in at least 2 alternatives each; add the ±14-day season-window change; `uncertainty_range` returning (min, max) or "not_estimable" for a single scenario.
    - _Requirements: 7.2, 8.8, 8.9_

  - [x] 6.4 Implement the climate-gap run script and exports
    - `scripts/run_climate_gap.py` with `--smoke` (under 10 minutes on the DEMO fixture) and a full run. Compute shares above threshold and Gap_Score per region for OBSERVED baseline and each PROJECTED scenario. Label analogues "climate_suitability". Write PCA or clustering only to `*_explanatory.*`. Export trial map, coverage, gap and scenario maps, ranked candidate regions, climate-space comparison, methodology metadata and summary metrics, each with a Manifest and Evidence_Label. Write limitations (projections are not forecasts, coverage does not verify operational feasibility). If projection or NASS inputs are blocked, run in reduced-coverage mode and set status "not evaluated" for affected outputs.
    - _Requirements: 6.4, 6.5, 8.7, 8.10, 8.11, 8.12, 8.13, 16.9_

  - [ ]* 6.5 Write property test for coverage distance
    - **Property 6: Coverage_Distance equals brute-force nearest-neighbour distance and never increases when trial points are added**
    - **Validates: Requirements 8.1**

  - [ ]* 6.6 Write property tests for threshold and weighting
    - [ ]* 6.6.1 Write property test for threshold purity
      - **Property 7: Coverage_Threshold is a pure function of historical data only**
      - **Validates: Requirements 8.4**
    - [ ]* 6.6.2 Write property test for weight normalization
      - **Property 8: Production weights normalize to one over included regions and excluded regions never enter the weighted metric**
      - **Validates: Requirements 8.5, 8.6**

  - [x] 6.7 Run Objective 1 and write the M1 Milestone_Report
    - Run smoke, then the full run on verified data if available. Report actual coverage counts, checks with pass or fail, negative results, blockers, assumptions to review and effort hours. List any analysis not executed as "not executed". Update `docs/methodology.md`, `docs/limitations.md` and the Decision_Log.
    - _Requirements: 21.2, 21.3, 21.4, 21.5, 22.5, 22.9_

- [x] 7. Checkpoint - M1 complete
  - Run `pytest -q` and the Objective 1 smoke command.
  - Ensure all tests pass, ask the user if questions arise.

- [x] 8. M2: Objective 2, yield-prediction benchmark (WHAT)
  - [x] 8.1 Implement grouped splits and prediction tasks
    - `prediction/splits.py` (`make_grouped_split` with zero shared groups, duplicate-plot and aggregate co-assignment, writes the timestamped `SplitDefinition` to config echo and `outputs/prediction/split_definition.json`, raises `MissingSplitDefinitionError`), `prediction/tasks.py` (observed-hybrid and new-hybrid tasks, new-hybrid skipped with logged reason below the configured minimum), most-recent-years future-like holdout when at least 3 years exist.
    - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7, 9.8, 10.1, 10.2, 11.10_

  - [x] 8.2 Implement metrics and intervals
    - `prediction/metrics.py`: MAE, RMSE, `r2_or_undefined`, within-environment Spearman and top-k (at least 10 records, k = ceil(10%)), counts of included and excluded environments, per-fold mean and std with sample sizes, split-conformal 80% intervals with empirical coverage and the calibrated flag (within 5 points), `top_failures`.
    - _Requirements: 11.5, 11.6, 11.7, 11.8, 11.12_

  - [x] 8.3 Implement models and ablations
    - `prediction/models.py`: one baseline (default ridge, reason in the Decision_Log), one or two ML alternatives (genomic ridge/GBLUP, `HistGradientBoostingRegressor`), environment-only and genotype-only ablations where data allow, genotype reduction fit inside training folds with method recorded before test evaluation. Each model carries its feature-information label. Skip models whose inputs are unavailable and record the reason.
    - _Requirements: 9.9, 10.3, 10.5, 11.1, 11.2, 11.3, 11.4, 11.14_

  - [x] 8.4 Implement leakage checks
    - `prediction/leakage_checks.py`: zero shared groups, no test-derived value in the training matrix, fitted-parameter invariance when test records change, duplicate and aggregate rule. A failure raises `LeakageCheckFailed`, writes no metrics and exits non-zero. Record passing results in the RunRecord before export. Read the test partition once per model after tuning is frozen.
    - _Requirements: 9.5, 10.3, 10.4, 10.6, 10.7, 10.8_

  - [x] 8.5 Implement the prediction run script and exports
    - `scripts/run_prediction.py` with `--smoke`. Export held-out predictions, aggregate metrics, model descriptions, Split_Definition metadata, failure cases and limitations with Manifests. Label retrospective-feature models PREDICTED with a retrospective qualifier. Projected-climate predictions carry the extrapolation flag, scenario and period. Never output variety recommendations or genotype names absent from the input. Do not change the split or model selection after seeing test results.
    - _Requirements: 6.4, 6.5, 9.9, 9.10, 11.9, 11.11, 11.12, 11.13_

  - [ ]* 8.6 Write property tests for splits and leakage
    - [ ]* 8.6.1 Write property test for split disjointness
      - **Property 1: Grouped split partitions are disjoint and exhaustive**
      - **Validates: Requirements 9.3, 9.4, 10.1**
    - [ ]* 8.6.2 Write property test for preprocessing isolation
      - **Property 2: Preprocessing fitted parameters depend only on the training partition**
      - **Validates: Requirements 5.7, 10.3**
    - [ ]* 8.6.3 Write property test for duplicate and aggregate co-assignment
      - **Property 3: Duplicate plots and derived aggregates never cross partitions**
      - **Validates: Requirements 10.2**

  - [ ]* 8.7 Write property tests for metrics
    - [ ]* 8.7.1 Write property test for R² sentinel
      - **Property 18: R² is reported as the explicit "undefined" value if and only if the evaluation set is too small or has zero variance**
      - **Validates: Requirements 11.5**
    - [ ]* 8.7.2 Write property test for failure cases
      - **Property 19: Top-k failure cases are exactly the n largest-error records, capped at 10**
      - **Validates: Requirements 11.12**

  - [x] 8.8 Run Objective 2 and write the M2 Milestone_Report
    - Run smoke, then the full run on verified data if available. Report negative results unchanged. Update methodology, limitations and Decision_Log.
    - _Requirements: 21.2, 21.3, 21.4, 21.5, 22.5, 22.9_

- [x] 9. Checkpoint - M2 complete
  - Run `pytest -q` and the Objective 2 smoke command.
  - Ensure all tests pass, ask the user if questions arise.

- [x] 10. M3: Objective 3, budget-aware trial allocation (WHAT NEXT)
  - [x] 10.1 Implement candidate pool and budget guard
    - `allocation/candidate_pool.py` (exactly one Decision_Unit, `InvalidDecisionUnitError` otherwise, feasibility rule recorded), `allocation/cost_guard.py` (`within_budget`, `BudgetExceededError`), validation of costs and budgets (positive numeric, at least 3 budget levels) raising `InvalidCostOrBudgetError`.
    - _Requirements: 12.1, 12.2, 12.3, 12.6, 12.7, 12.11, 12.12, 14.7_

  - [x] 10.2 Implement greedy selection
    - `allocation/greedy.py`: pick argmax marginal coverage gain per cost against Production_Weight-weighted Coverage_Distance reduction, with lexicographic tie-break by candidate id, deterministic given seed. Optional integer optimization only when the Decision_Log holds a justification.
    - _Requirements: 12.3, 12.4, 12.5_

  - [x] 10.3 Implement matched-budget baselines
    - `allocation/baselines.py`: equal or stratified, random over at least 100 configured seeds with mean and 5th/95th percentile, coverage-only where applicable, and a replacement path for invalid baselines documented in the Decision_Log. Record the check that all strategies share costs, pool, constraints and budget.
    - _Requirements: 12.8, 12.9, 12.10_

  - [x] 10.4 Implement retrospective panels
    - `allocation/retrospective.py`: disjoint Selection and Evaluation panels on (genotype, site, year), recorded in the RunRecord before any strategy runs; `withhold_outcomes` view raising `OutcomeNotRevealedError` until reveal; evaluation only on observed outcomes; `SelectionBenefit.NOT_IDENTIFIABLE` with reason when a panel is empty or not disjoint; overspending strategies rejected while others are kept.
    - _Requirements: 13.1, 13.2, 13.3, 13.4, 13.5, 13.6, 12.14_

  - [x] 10.5 Implement cost and budget sensitivity grid
    - `allocation/sensitivity.py`: full grid of 2 to 5 cost assumptions by 3 to 7 budget levels with 100% of combinations present, hypothetical cost labels, only coverage or ranking improvements stated with metric, matched baseline and split, no ROI or dollar savings, no industry cost data.
    - _Requirements: 14.1, 14.2, 14.3, 14.4, 14.5, 14.6, 14.8_

  - [x] 10.6 Implement the allocation run script and exports
    - `scripts/run_allocation.py` with `--smoke`. Export candidate scores, matched-budget comparisons, selected environments or tests, coverage-versus-budget curves, maps, assumptions and panel-supported selection metrics, each with a Manifest and Evidence_Label SIMULATED or ILLUSTRATIVE. If panels overlap or the Evaluation_Panel is unavailable, omit retrospective metrics and state the reason in limitations. The genotype-aware extension is OPTIONAL and not implemented unless approved.
    - _Requirements: 6.4, 6.5, 12.13, 12.14, 13.7, 14.3_

  - [ ]* 10.7 Write property tests for budget and panels
    - [ ]* 10.7.1 Write property test for budget enforcement
      - **Property 4: An allocation is accepted if and only if its cost does not exceed its budget**
      - **Validates: Requirements 12.11, 12.12, 13.5**
    - [ ]* 10.7.2 Write property test for panel disjointness and outcome masking
      - **Property 5: Selection_Panel and Evaluation_Panel share no observations, and outcomes are invisible before selection**
      - **Validates: Requirements 13.1, 13.2**

  - [ ]* 10.8 Write property tests for greedy and random baseline
    - [ ]* 10.8.1 Write property test for greedy determinism and monotonicity
      - **Property 9: The greedy allocator is deterministic and its achieved coverage is non-decreasing in budget**
      - **Validates: Requirements 12.3, 12.4**
    - [ ]* 10.8.2 Write property test for random-baseline statistics
      - **Property 10: Random-baseline summary statistics match direct computation from the simulated draws**
      - **Validates: Requirements 12.8**

  - [x] 10.9 Run Objective 3 and write the M3 Milestone_Report
    - Run smoke, then the full run on verified data if available. Report whether a selection benefit is identifiable, including "not identifiable" outcomes. Update methodology, limitations and Decision_Log.
    - _Requirements: 13.6, 21.2, 21.3, 21.4, 21.5, 22.5, 22.9_

- [x] 11. Checkpoint - M3 complete
  - Run `pytest -q` and the Objective 3 smoke command.
  - Ensure all tests pass, ask the user if questions arise.

- [x] 12. M4: integrated exports, figures, documentation and reporting
  - [x] 12.1 Build integrated exports and publication figures
    - Add figure generation for each objective through `FigureWriter` (vector plus PNG at 300 dpi or more, units, legends, attribution, Evidence_Label in caption). Add `outputs/exports_index.json` listing every exported artifact with its manifest. Add methods descriptions and CSV tables as manifested exports so every manuscript figure or table traces to a Run_Record. Exclude artifacts that contain restricted or IP-sensitive content and report the reason.
    - _Requirements: 16.7, 19.5, 21.9_

  - [x] 12.2 Complete methodology, limitations and literature documentation
    - Complete `docs/methodology.md` (choices, alternatives, rationale, dates), `docs/limitations.md` (per-objective limitations, retrospective-feature statement, climate-suitability status per candidate environment as verified, unverified or not assessed), the literature and novelty comparison with verified citations (authors, title, year, venue, DOI or URL; others UNVERIFIED), and update `docs/data_catalog.md` and `docs/IP_REGISTER.md`. Write no manuscript text and no unsupported findings.
    - _Requirements: 8.12, 20.8, 20.9, 20.10, 21.8, 22.1, 22.5, 22.6, 22.7, 22.8_

  - [x] 12.3 Add repository-wide lint, contract and integration tests
    - `tests/unit/test_no_hardcoded_params.py` (flag numeric literals outside `configs/` and `tests/`), `tests/contract/` (every exported artifact validates against its manifest schema, DEMO artifacts never reach `outputs/showcase/`, no ROI or dollar text), and `tests/integration/` (tiny recorded-fixture ingest per adapter, `--smoke` run of each analysis with exit code 0 and expected outputs, using the DEMO fixture).
    - _Requirements: 6.2, 6.4, 6.5, 13.8, 14.5, 15.7, 15.8, 15.9, 16.4, 16.11_

  - [x] 12.4 Finalize README commands, contributions and the M4 report
    - Fill the README with copy-pasteable smoke and full reproduction commands for each objective, and `scripts/run_all.py` as a convenience wrapper. Update `docs/RESEARCH_CONTRIBUTIONS.md` with each claimed contribution linked to a Run_Record or marked "not yet computed". Write the M4 Milestone_Report with effort hours, blockers, and the overrun-risk statement if cumulative effort is at least 96 hours. Confirm that no REQUIRED Task_Tracker item references a roadmap item and that no remote or deployment workflow has been run.
    - _Requirements: 6.10, 19.1, 19.7, 19.8, 20.4, 21.2, 21.4, 21.5, 21.6, 22.2, 22.3_

- [x] 13. Checkpoint - M4 complete
  - Run `pytest -q`. Run each `--smoke` command. Confirm that all required documents exist and are non-empty.
  - Ensure all tests pass, ask the user if questions arise.

- [x] 14. M5 (OPTIONAL): static research Showcase
  - [x]* 14.1 Build showcase data pipeline
    - Record the export contracts in the Decision_Log first. `scripts/build_showcase_data.py` re-validates each export against the manifest schema, copies only cleared aggregate files (no Raw_Data, hidden labels, record-level data or DEMO artifacts) into `web/public/data/`, and fails with a non-zero exit code on any violation.
    - _Requirements: 17.1, 17.13, 15.9, 18.11_

  - [x]* 14.2 Scaffold the Vite + React + TypeScript app
    - Create `web/` with a single `loadExport(slug)` data-access function, `theme.css` tokens (ivory, forest green, teal, charcoal, earth tones), `<EvidenceBadge>` and `<NotEvaluatedYet>`. No server requests other than static files and no metric literals in source. Record library licenses in the IP_Register.
    - _Requirements: 17.2, 17.5, 17.14, 17.15, 18.1, 15.5, 15.6_

  - [x]* 14.3 Implement the five routes
    - Overview, Where to test, What to select, What to test next, and Methods and evidence, in a persistent nav. Landing text "Research project | U.S. maize case study" with limitations visible at 1280 by 720. Filters limited to values present in loaded manifests. Show units, legends, attribution, hypothetical cost labels, `generated_at`, `source`, `run_id` and the Evidence_Label. Handle missing data per slice without breaking other routes. Respect reduced motion, keyboard focus and AA contrast. Map tiles only from a source approved in the Decision_Log.
    - _Requirements: 17.3, 17.4, 17.6, 17.7, 17.8, 17.9, 17.10, 17.11, 17.12, 17.16, 18.2, 18.3, 18.4, 18.5, 18.6, 18.8_

  - [x]* 14.4 Add Showcase checks and docs
    - Playwright and axe-core suite at 1280 and 375 px (console errors, AA violations, legend range equals plotted data range, cross-page metric equality, budget control restricted to precomputed values), a missing-data test for each route, and documented build and preview commands in the README.
    - _Requirements: 18.7, 18.9, 18.10, 18.12, 18.13_

  - [x]* 14.5 Implement the static fallback
    - If the 12-hour Showcase budget is exceeded or the owner requests it, generate a static HTML page that embeds exported figures and links CSV/JSON exports, using the same "Not evaluated yet" convention driven by the manifests, in `scripts/build_static_fallback.py`.
    - _Requirements: 21.6, 21.7_

- [x] 15. Final checkpoint
  - Run `pytest -q` (and the Showcase checks if M5 was built). Confirm that nothing was pushed or deployed.
  - Ensure all tests pass, ask the user if questions arise.

- [x] 16. M5b: Showcase redesign (owner-approved)
  - [x] 16.1 Record approvals and build the county-boundary export
    - Append Decision_Log entries first: (a) CARTO Positron basemap tiles (OpenStreetMap data), attribution "© OpenStreetMap contributors © CARTO", local demo only, with the tile and style hosts named; (b) download of the US Census cartographic boundary file `cb_2021_us_county_20m`. Record both as owner-approved 2026-12-08.
    - Download the boundary zip into `data/raw/census/` through the ingest cache and raw guard (`cache.download`, `write_raw`, no overwrite, sha256 in `outputs/raw_checksums.json`). Add the reader dependency (default `pyshp`) as an exact pin with its license in `docs/IP_REGISTER.md`, and the boundary source in `docs/data_catalog.md`.
    - Join the boundaries by FIPS to the county-level gap, candidate and allocation aggregates, keep the analysis counties only (997), keep missing values as null, and simplify with a tolerance read from `configs/`. Write GeoJSON through `ExportWriter` with a Manifest each (evidence type of the values, boundary source, tolerance and vertex counts in `assumptions`). No G2F record-level field is joined.
    - Add the new artifacts to `outputs/exports_index.json` (`scripts/build_exports_index.py`) and make `scripts/build_showcase_data.py` re-validate and copy them to `web/public/data/` under the D-022 contract, failing non-zero on any violation.
    - Unit and contract tests: download guard, FIPS join (analysis counties only, nulls kept), simplification, manifest validity and showcase contract. DEMO inputs never reach `outputs/showcase/`.
    - _Requirements: 23.6, 23.13, 23.14, 17.1, 17.12, 17.13, 16.7, 16.10, 16.11, 15.9, 4.6, 4.7, 5.2, 19.2_
  - [x] 16.2 Design system and app shell
    - Add `tailwindcss`, `maplibre-gl` and `echarts` to `web/package.json` as exact pins with the lockfile, and record each license from its primary source in `docs/IP_REGISTER.md`. Wire Tailwind into the Vite build without a CDN. Keep the theme tokens (ivory, forest green, teal, charcoal, earth tones).
    - Build the UI kit in `web/src/ui/`: `AppShell`, `Hero`, `StatCard`, `SectionCard`, `InfoTip`, `Glossary` (central `glossary.ts`, no result values), `StepFlow`, `Takeaway`, `MapPanel`, `ChartPanel`, `ProvenancePopover`. Keep `EvidenceBadge`, `NotEvaluatedYet`, `loadExport` and `useSlice`.
    - `AppShell` carries the five-route nav, skip link, footer and the route error boundary. Cards are responsive at 1280 and 375 px, with visible focus, AA contrast and reduced motion.
    - `MapPanel`: MapLibre county choropleth on the approved CARTO Positron style, visible attribution, hover popup, click-select, zoom and pan, legend from plotted values, scenario switch, plain-shape fallback with a notice. `ChartPanel`: ECharts with tooltips, axis units and a table alternative.
    - `npm run build` (typecheck and Vite build) passes, or the blocker is reported unchanged.
    - _Requirements: 23.4, 23.5, 23.6, 23.7, 23.8, 23.9, 23.10, 23.13, 17.14, 17.15, 17.16, 18.1, 18.13, 19.4_
  - [x] 16.3 Overview landing redesign
    - `Hero` with the research question, a plain-language promise, the tag "Research project | U.S. maize case study" and CTAs to "Where to test" and "Methods and evidence".
    - "The problem" and "Why it matters" cards, a three-step `StepFlow` (Where / What / What next) linking to each route, and `StatCard`s read from the exports with unit, evidence badge, InfoTip and the "Not evaluated yet" state.
    - A preview map of the headline scenario, a "done versus proposed" card, a visible Limitations card at 1280 by 720, and a `Takeaway` built from export values.
    - _Requirements: 23.1, 23.2, 23.3, 23.4, 23.11, 23.14, 17.7, 17.8, 15.5, 15.6, 17.11, 17.16_
  - [x] 16.4 Where to test redesign
    - Main `MapPanel` with the scenario switch (observed, ssp245, ssp585), county gap choropleth, trial points, legend, hover popups and click-select detail card.
    - Ranked candidate regions table linked to the map selection, ECharts climate-space and coverage summary charts, InfoTips on Coverage_Distance, Coverage_Threshold, Gap_Score and Production_Weight, provenance popover and a `Takeaway`.
    - Filters offer only values present in the loaded manifests. The candidate label stays `climate_suitability` with operational status "not assessed".
    - _Requirements: 23.4, 23.6, 23.7, 23.8, 23.9, 23.11, 23.13, 17.3, 17.8, 17.10, 17.12, 18.5, 8.11, 8.12_
  - [x] 16.5 What to select and What to test next redesign
    - What to select: ECharts observed versus predicted and model-comparison charts (primary and 2023 holdout), rank metrics and calibration where computed, sample counts and Split_Definition summary, retrospective qualifier, InfoTips for MAE, RMSE, R², Spearman, top-k and conformal intervals, and a `Takeaway`.
    - What to test next: budget and cost controls limited to precomputed values with the "hypothetical" label, county `MapPanel` of selected counties, ECharts coverage-versus-budget curves with the matched baselines, selected-counties table, retrospective metrics card with the "not identifiable" state, assumptions card and a `Takeaway`.
    - No ROI or dollar text, no variety recommendation, no verified-yield wording for extrapolation.
    - _Requirements: 23.4, 23.9, 23.11, 23.14, 17.6, 17.9, 17.10, 14.3, 14.5, 9.10, 11.11, 13.7_
  - [x] 16.6 Methods and evidence redesign
    - Visual methods pipeline with `StepFlow` (data, covariates, coverage distance, gap, prediction, allocation, exports), data-source cards (Daymet V4 R1, LOCA2, USDA NASS, G2F aggregates, Census Gazetteer and boundary file, soil) with role, release and license status taken from the project documents and export manifests.
    - Evidence-label legend, split and calibration tables, limitations, reproducibility commands and downloads of cleared aggregates.
    - The `Glossary` section with every term and metric used on the site, basemap and boundary attribution in the provenance, and a `Takeaway`.
    - _Requirements: 23.4, 23.5, 23.11, 23.12, 23.13, 17.6, 15.5, 8.12, 20.8_
  - [x] 16.7 Update Showcase checks, README and M5 report
    - Update the Playwright and axe suites for the new pages at 1280 and 375 px. Replace the "abort on any external request" guard with an allow-list of the local origin and the CARTO tile and style hosts only.
    - Add checks: stat-card, Takeaway, legend and cross-page values equal the exports; InfoTip keys resolve to Glossary entries and work by keyboard; attribution "© OpenStreetMap contributors © CARTO" is visible on each basemap map; tile-failure fallback; missing-boundary state; no ROI or dollar text; costs labelled hypothetical.
    - Update the README (build, preview and check commands, the approved basemap, the boundary download command, the statement that nothing is pushed or deployed) and `docs/milestones/M5.md` with an M5b section: effort hours, checks as pass or fail, blockers, "not executed" items, and `docs/TASK_TRACKER.md` with the new items.
    - _Requirements: 23.15, 23.14, 18.7, 18.9, 18.10, 18.11, 18.12, 18.13, 21.2, 21.4, 22.2, 22.3_
- [x] 17. Checkpoint - Showcase redesign complete
  - Run `npm run check` in `web/` and `pytest -q`. Confirm that nothing was pushed or deployed and that every external request in the checks went to the CARTO tile or style hosts only.
  - Ensure all tests pass, ask the user if questions arise.
- [x] 18. M5c: Visual polish and imagery (owner-approved)
  - [x] 18.1 Source, license and optimize photos
    - Append Decision_Log entries first: owner approval of 2026-12-09 for real photographs (public-domain or free-licence sources only) and original SVG illustrations. Then pick photos of maize fields, field trials, farmland and weather or climate from USDA ARS or NRCS libraries, Wikimedia Commons (PD or CC0) and Unsplash or Pexels.
    - Download each original once into `web/img-src/`. Record source URL, author, licence and date for each in `docs/IP_REGISTER.md` and the Decision_Log, and write `web/public/img/credits.json` (`src`, `alt`, `author`, `licence`, `source_url`, `width`, `height`). Never hotlink.
    - Add `sharp` as an exact pin with its licence in `docs/IP_REGISTER.md`; add `npm run images` (`web/scripts/optimize-images.mjs`) producing WebP at 640, 1024 and 1600 px with per-image size limits, failing non-zero above a limit.
    - Build the `Picture` component (srcset, sizes, width and height, lazy loading, alt from the manifest).
    - _Requirements: 24.2, 24.4, 24.5, 24.6, 24.12, 23.13, 23.14_
  - [x] 18.2 Original illustrations and visual system upgrade
    - Create original SVG and CSS illustrations in `web/src/ui/illustrations/`: pipeline, problem, why it matters, empty states, and an icon set. No third-party illustration asset and no code or asset copied from VulneraSafe AI.
    - Add `SectionHeader` (eyebrow, display title, lede), `FeatureGrid`, subtle gradient and pattern backgrounds, a polished `Footer` and an `About` block using only the Project_Owner name already in the docs.
    - Add hover, focus and reveal micro-interactions gated by `prefers-reduced-motion`. Keep the design tokens and AA contrast.
    - _Requirements: 24.3, 24.8, 24.9, 24.10, 24.12, 23.10_
  - [x] 18.3 Overview and Where to test visual redesign
    - Overview: photo-led hero with a gradient overlay, the "Research project | U.S. maize case study" pill, CTAs and limitations visible at 1280 by 720; illustrated problem and why-it-matters sections; pipeline illustration for the three steps; feature grid and stat cards; about block and footer.
    - Where to test: photo banner, eyebrow headers, map as focal panel, illustrated empty state.
    - Keep every value read from exports, no invented number, no ROI or dollar text.
    - _Requirements: 24.1, 24.2, 24.3, 24.8, 24.9, 24.10, 24.11, 23.1, 23.2, 23.14_
  - [x] 18.4 What to select, What to test next and Methods visual redesign
    - What to select and What to test next: photo banners, eyebrow headers, feature grids, illustrated empty states (including "not identifiable"), costs still labelled hypothetical.
    - Methods and evidence: pipeline illustration, icon data-source cards, and a Credits section listing every image from `credits.json` with author, licence and source link, plus a note that the illustrations are original.
    - _Requirements: 24.2, 24.3, 24.4, 24.8, 24.10, 24.11, 23.12, 23.14_
  - [x] 18.5 Polish fixes, image and visual checks, docs
    - Fix chart markLine labels that overlap bar values, make publication figures readable at 1280 and 375 px, and make card titles fit without clipping.
    - Add Playwright checks: every `img` has alt and a `credits.json` entry; no external image request; AA contrast on hero and banner overlays; image weight under 1.5 MB per route; reduced-motion; no overflow at 375 px; axe on the five routes. Keep all existing tests green.
    - Update the README (image pipeline command, credits, local-only and nothing pushed or deployed), `docs/milestones/M5.md` with an M5c section (effort hours, checks as pass or fail, blockers, "not executed" items) and `docs/TASK_TRACKER.md`.
    - _Requirements: 24.4, 24.5, 24.6, 24.7, 24.11, 24.12, 23.15, 23.14, 22.2, 22.3_
- [x] 19. Checkpoint - Visual polish complete
  - Run `npm run check` and `pytest -q`. Confirm nothing was pushed or deployed. Ensure all tests pass, ask the user if questions arise.
- [x] 20. M5d: Professional product redesign (owner-approved)
  - [x] 20.1 Build full-US county outline and state border exports
    - Append a Decision_Log entry first: owner approval of 2026-12-15 for the professional redesign and for drawing all US counties from the already-downloaded `cb_2021_us_county_20m` (no new download, no overwrite).
    - Extend `src/trialshift/export/county_geo.py` to export every county as simplified GeoJSON `us_counties.json` (`fips`, `name`, `state_fips`, `state_abbr`, `in_analysis` true for the 997 analysis FIPS, no data fields on the others) and a derived simplified `us_states.json` of state borders.
    - Register both in the export manifest (path, sha256, feature counts, boundary source and licence) and copy them to `web/public/data/` through `scripts/build_showcase_data.py`, which keeps rejecting record-level and restricted inputs.
    - Add Python tests: feature count equals the source, `in_analysis` count is 997, every analysis FIPS present, vertex and file-size limits, manifest checksums, source file not overwritten.
    - _Requirements: 25.7, 25.8, 25.13, 25.14, 23.12, 23.14_
  - [x] 20.2 Forest-gold design system, full-width shell, 4-page routing and methods doc
    - Replace the palette with the forest and gold tokens and the type scale in `web/src/styles/tokens.css`; check AA for every text token pair. No pastel mint.
    - Build the full-bleed shell and the `AppHeader`, `PageHero`, `KpiStrip`, `Panel`, `HowWeKnow`, `ProblemCard` and `Footer` components; the content grid is at least 80rem wide with no large gutters at 1440 px and a single column with a header menu at 375 px.
    - Switch the router to `#/overview`, `#/map`, `#/prediction`, `#/planner` with the redirects `#/where`, `#/select`, `#/next` and `#/methods` (to `#/overview#data-and-methods`); remove the Methods page and the M5c illustration components in favour of one icon set.
    - Write `docs/showcase_methods.md` (methods, glossary, evidence register, sources, limitations, photo credits) and add the footer "Data and methods" section and the credits link or block.
    - _Requirements: 25.1, 25.2, 25.3, 25.6, 25.10, 25.11, 25.12, 25.13, 24.4, 24.5, 24.10, 23.12_
  - [x] 20.3 Overview page redesign
    - Full-bleed hero with the "Research project | U.S. maize case study" pill and the limitations visible at 1280 by 720; opener blocks "The problem", "What this page answers", "How to use it".
    - `KpiStrip` read from the manifest, a three-step how-it-works row linking to the three pages, a limitations band, about block and a `HowWeKnow` strip. No invented number, no ROI or dollar text.
    - _Requirements: 25.4, 25.5, 25.13, 24.1, 24.10, 23.1, 23.14_
  - [x] 20.4 Climate Gap Map page redesign
    - Load `us_counties.json` and `us_states.json`: grey non-analysis counties, value-filled analysis counties, county and state outlines, and a legend entry "Not in analysis (outside top 95% of production)".
    - Add county search, state zoom, side-by-side (large screens) or swipe (narrow screens) scenario compare, rich hover tooltip and a county profile panel (bottom sheet at 375 px), all keyboard-operable, with a table view and the tile-failure fallback kept.
    - Opener blocks, `KpiStrip` and `HowWeKnow` with every value read from exports.
    - _Requirements: 25.4, 25.5, 25.8, 25.9, 25.11, 25.12, 25.13, 23.3, 23.4, 23.7_
  - [x] 20.5 Variety Prediction page redesign
    - Rebuild the former What to select content on the new shell: county or region picker, ranked candidates with uncertainty, held-out evaluation figures, "not identifiable" shown as a text state.
    - Opener blocks, `KpiStrip` from model evaluation exports, `HowWeKnow` with retained or not evaluated labels (may sit behind an (i) popover). No invented number, no ROI or dollar text.
    - _Requirements: 25.4, 25.5, 25.12, 25.13, 23.5, 23.12, 23.14_
  - [x] 20.6 Trial Planner page redesign
    - Rebuild the former What to test next content: ranked trial locations, coverage-gain chart, hypothetical cost panel labelled hypothetical, table of displayed export rows.
    - Opener blocks, `KpiStrip` and `HowWeKnow`; no ROI or dollar text, no G2F record-level data.
    - _Requirements: 25.4, 25.5, 25.12, 25.13, 23.6, 23.12, 23.14_
  - [x] 20.7 Update Showcase checks, screenshot review and docs
    - Update Playwright checks to four pages at 1440, 1280 and 375 px: redirects, no console error, axe A and AA, no overflow, header menu, full-bleed header and hero, grid at least 80rem with small gutters at 1440 px, opener blocks and `HowWeKnow` on every page, footer methods section and credits, full-US county layer with 997 analysis counties and the grey legend entry, map interactions by keyboard.
    - Keep the checks for external requests (CARTO hosts only), tile-failure fallback, export equality for stat cards, legends and cross-page values, InfoTip keys against the Glossary, no ROI or dollar text, AA over photographs and image weight; add a test that `docs/showcase_methods.md` credits match `credits.json`.
    - Review screenshots at 1440, 1280 and 375 px; update the README, `docs/milestones/M5.md` with an M5d section (effort hours, checks pass or fail, blockers, "not executed" items) and `docs/TASK_TRACKER.md`.
    - _Requirements: 25.3, 25.6, 25.9, 25.12, 25.13, 25.14, 23.15, 22.2, 22.3_
- [x] 21. Checkpoint - Professional redesign complete
  - Run `npm run check` and `pytest -q`. Confirm nothing was pushed or deployed. Ensure all tests pass, ask the user if questions arise.
- [x] 22. M5e: Showcase refinement (owner-approved)
  - [x] 22.1 Restructure the Trial Planner page
    - Append a Decision_Log entry first: owner request for the M5e refinement (presentation and tests only, no export or model change).
    - Add a reusable `SectionTabs` (WAI-ARIA tabs, roving tabindex, arrow keys, Home and End) with a sticky sub-navigation, and move the Planner panels into tabs: Ranked locations, Coverage gain, Hypothetical costs, Table and download. Keep the opener, `KpiStrip` and `HowWeKnow`, and keep every existing panel, value and table row.
    - Keep the active tab in the hash query (`?tab=`), fall back to the first tab on an unknown value, render only the active panel, and scroll the tab list horizontally at 375 px with 44 px targets.
    - Add component tests (tab keyboard behaviour, deep link, the hypothetical label stays inside its tab) and a Playwright height check: each tab is at most about 3,500 px tall at 1440 px.
    - _Requirements: 26.1, 26.2, 26.10, 25.4, 25.5, 25.11, 25.12, 25.13_
  - [x] 22.2 Map readability and mobile layout
    - Default the baseline map to coverage distance, keep gap score selectable, and show the explanatory note when gap score is active, with the zero-score and analysis county counts computed from the exports.
    - Add the "0 = covered" legend swatch with its count, keep the "Not in analysis (outside top 95% of production)" entry and the min and max equal to the plotted range, and add the zero wording to the tooltip.
    - At 375 px make the map frame `max(420px, 60svh)` and make the legend a collapsible disclosure (`aria-expanded`, collapsed by default, 44 px target, attribution always visible); keep the profile bottom sheet clear of the legend button.
    - Add component tests for the default measure, the note, the legend swatches and the collapse behaviour, and Playwright checks at 375 px for map height, legend toggle by keyboard and no overflow.
    - _Requirements: 26.3, 26.4, 26.5, 26.10, 25.8, 25.9, 25.11, 25.13, 23.7_
  - [x] 22.3 Offline tests, visual checks, full screenshot review and docs
    - Add `web/e2e/helpers/cartoStub.ts` and an auto-use fixture that routes the approved CARTO style and tile hosts to a local style JSON and a blank tile; keep the external-request guard, make the tile-failure test abort the stub routes, and add the opt-in `web/e2e/live-carto.spec.ts` that runs only when `LIVE_CARTO=1` (script `npm run test:e2e:live`).
    - Set Playwright `fullyParallel` and a capped worker count, serialise tests that share state, and record the run time before (about 13 minutes) and after (target under 6 minutes).
    - Add `web/e2e/visual.spec.ts` with `toHaveScreenshot` for the four pages at 1440 and 375 px (eight baselines under `web/e2e/visual.spec.ts-snapshots/`, animations disabled, stubbed basemap, `maxDiffPixelRatio` 0.01) and the script `npm run test:visual:update`.
    - Review ALL screenshots of the four pages at 1440, 1280 and 375 px (plus each Planner tab and the map legend states), fix defects, and update the README, `docs/milestones/M5.md` (M5e section: views inspected, defects fixed, effort hours, checks pass or fail, "not executed" items, timings) and `docs/TASK_TRACKER.md`.
    - _Requirements: 26.6, 26.7, 26.8, 26.9, 26.10, 25.12, 25.13, 25.14, 23.13, 23.15_
- [x] 23. Checkpoint - Showcase refinement complete
  - Run `npm run check` and `pytest -q`. Confirm nothing was pushed or deployed. Ensure all tests pass, ask the user if questions arise.
- [x] 24. M5f: Map no-data styling and remaining layout fixes (owner-approved)
  - [x] 24.1 Map no-data counties in white
    - Append a Decision_Log entry first: owner request for the M5f map fix and layout fixes (presentation and tests only, no export or model change).
    - Replace the light-grey no-data token with a near-white fill (for example #fbfbf9) and a thin outline token (contrast at least 3:1 against the fill), with an optional subtle hatch that is never the only cue.
    - Move the lowest ramp colour so it differs from the no-data fill by CIEDE2000 at least 15 and contrast at least 1.3:1; give the zero-valued ("0 = covered") and "no published value" colours the same separation from white and from each other; add a colour-distance unit test and record the measured values.
    - Update the legend swatch, tooltip, profile wording, MapPanel and the SVG fallback (script and React) to read the one token with the same wording "Not in analysis (outside top 95% of production)"; update the e2e checks that referenced the grey colour or token; regenerate and review the eight visual baselines.
    - _Requirements: 27.1, 27.2, 27.3, 27.9, 27.10, 26.4, 25.8, 25.13_
  - [x] 24.2 Phone map fit, profile balance, page length and leaderboard cards
    - At 375 px fit the map to the lower-48 bounds (`fitBounds`, real frame size, refit on resize) so the empty band above and below is at most 5 percent of the frame each, keeping the frame at least 420 px; add the e2e check.
    - At 1440 px make the open county profile no taller than the map frame (compact layout, scrollable focusable profile, every value reachable) and add the check.
    - Shorten Overview and Variety Prediction to about 4,000 px or less at 1440 px with tighter sections, `SectionTabs` or collapsed detail, keeping every value and evidence label; add a per-page height check that fails above 4,000 px.
    - Render the Variety Prediction leaderboard as stacked cards at 375 px with every column value and no sideways scroll (`scrollWidth` equals `clientWidth` check); bring the Planner "Table and download" tab under 3,500 px and make the Planner height check strict (fail above 3,500 px, no tolerance) if all tabs can meet it.
    - Regenerate and review the eight visual baselines; review all four pages at 1440, 1280 and 375 px (plus profile open and legend states); update the README, `docs/milestones/M5.md` (M5f section: views inspected, defects fixed, colour distances, heights, effort hours, checks pass or fail, "not executed" items) and `docs/TASK_TRACKER.md`.
    - _Requirements: 27.4, 27.5, 27.6, 27.7, 27.8, 27.9, 27.10, 26.2, 26.5, 25.11, 25.12, 25.13_
- [x] 25. Checkpoint - M5f complete
  - Run `npm run check` and `pytest -q`. Confirm nothing was pushed or deployed. Ensure all tests pass, ask the user if questions arise.
- [x] 26. M5g: Product features and real-data layers (owner-approved)
  - [x] 26.1 Build the county climate profile and production exports
    - Append a Decision_Log entry first: owner request for M5g product features and real-data layers; no real or proxy cost data (the NASS land-rent proxy is NOT approved), no dollar or ROI text.
    - Check `data/processed` for the observed and projected covariate tables and for a mean annual production column in the NASS data; record which exist. If a table is missing, say so in the task report and omit that part ("Not evaluated yet"); do not invent values.
    - Build the aggregate `county_climate_profile` export (`tmax_mean`, `tmin_mean`, `precip_total`, `gdd_monthly_approx`, SSP245 and SSP585 change as the ensemble mean across the two models, units from the data) through `ExportWriter`, `Manifest`, `Run_Record`, `exports_index.json` and the validation in `scripts/build_showcase_data.py`; no G2F record-level data.
    - Add unit, schema, manifest and source-equality tests; keep `pytest -q` green.
    - _Requirements: 28.3, 28.4, 28.13, 28.14, 27.10, 26.10_
  - [x] 26.2 Lead with trial-site counts and keep hypothetical costs as a what-if view
    - Make "Number of new trial sites" the default Planner cost view (equal cost per site, a count and not a dollar value), reading an existing equal-cost scenario if the allocation exports have one, otherwise deriving k and coverage from the `step` rows of `selected_counties.csv` only.
    - Move the cost multipliers behind an optional "What if" toggle (off by default, every cost labelled hypothetical); add no real or proxy cost data.
    - Add unit tests for the derivation against the export rows and a text check that no "$", "USD", "dollar" or "ROI" text exists in the built pages.
    - _Requirements: 28.1, 28.2, 28.14, 26.1, 26.10, 25.13_
  - [x] 26.3 Production layer, county climate profile, compare counties and county report
    - Add the "Where U.S. maize is grown" metric from `production_weight_normalized` (and mean annual production with its unit only if the data has it); legend min and max equal the plotted data; add the legend-range test.
    - Add the climate profile section to the county panel (observed season climate next to SSP245 and SSP585 change, units and evidence labels from the export, "Not evaluated yet" state) and the export-equality test.
    - Add compare two counties side by side in the county panel (stacked at 375 px, clear button, hash-query state).
    - Add `buildCountyReport` with CSV and print-styled HTML download generated in the browser from the loaded exports; test CSV values against the exports; no server and no new request.
    - _Requirements: 28.3, 28.5, 28.6, 28.7, 28.9, 28.14, 27.3, 27.5, 26.4_
  - [x] 26.4 Guided tour, skeletons, print stylesheet, FAQ and About
    - Add the first-visit tour (3 to 4 steps: map, scenario switch, metric switch, planner), dismissible, one localStorage key, replay from the footer or header, keyboard operable, reduced-motion safe; e2e fixtures start with the tour dismissed.
    - Replace every bare "Loading" text with `Skeleton` components and add the source and rendered-page check.
    - Add the `@media print` stylesheet for the four pages and a print-media check.
    - Add the FAQ and About (dialog or section on the Overview, or a small fifth route with redirects and updated nav tests), using only text already in the docs.
    - _Requirements: 28.8, 28.10, 28.11, 28.12, 28.14, 26.5, 25.12_
  - [x] 26.5 Update checks, screenshot baselines and docs
    - Extend the offline Playwright and unit checks for the new features; regenerate the visual baselines, review every changed image by eye, and review all four pages at 1440, 1280 and 375 px.
    - Update the README and `docs/milestones/M5.md` (M5g section: views inspected, defects fixed, effort hours, checks passed or failed, "not executed" items, any missing covariate tables).
    - Update `docs/TASK_TRACKER.md` with exactly one precise single-line row edit (never a wholesale rewrite or an overwriting script) and verify the row count and unique IDs. Never delete, move or overwrite anything under `.kiro/specs/`. Keep edits UTF-8-safe (check the © in `MapPanel.tsx`) and use no PowerShell Format-* cmdlets.
    - Confirm no new external host; `npm run check` and `pytest -q` stay green.
    - _Requirements: 28.13, 28.14, 27.9, 27.10, 26.6, 26.7, 26.8, 26.10_
- [x] 27. Checkpoint - M5g complete
  - Run `npm run check` and `pytest -q`. Confirm nothing was pushed or deployed. Ensure all tests pass, ask the user if questions arise.
## Notes

- Tasks marked with `*` are optional and can be skipped for a faster path. M5 is OPTIONAL by requirement.
- Each task references requirements for traceability. Checkpoints validate each milestone.
- Property tests validate the 20 design properties, unit and contract tests cover examples and schemas.
- Tasks that depend on a pending Decision_Gate stay blocked while independent tasks proceed. Blocked analyses export with status "not evaluated".

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2", "1.3", "1.4", "1.6"] },
    { "id": 2, "tasks": ["1.5", "2.1"] },
    { "id": 3, "tasks": ["1.7.1", "1.7.2", "1.7.3", "1.7.4", "2.2", "2.3"] },
    { "id": 4, "tasks": ["2.4", "4.1", "4.2", "6.1", "6.2", "8.1", "8.2"] },
    { "id": 5, "tasks": ["4.3", "4.5.1", "4.5.2", "4.6", "6.3", "6.5", "6.6.1", "6.6.2", "8.3", "8.4", "8.7.1", "8.7.2", "10.1"] },
    { "id": 6, "tasks": ["4.4", "8.6.1", "8.6.2", "8.6.3", "10.2", "10.3", "10.4"] },
    { "id": 7, "tasks": ["6.4", "8.5", "10.5", "10.7.1", "10.7.2", "10.8.1", "10.8.2"] },
    { "id": 8, "tasks": ["6.7", "8.8", "10.6"] },
    { "id": 9, "tasks": ["10.9", "12.1", "12.2", "12.3"] },
    { "id": 10, "tasks": ["12.4", "14.1", "14.2"] },
    { "id": 11, "tasks": ["14.3", "14.5"] },
    { "id": 12, "tasks": ["14.4"] },
    { "id": 13, "tasks": ["16.1", "16.2"] },
    { "id": 14, "tasks": ["16.3", "16.4", "16.5", "16.6"] },
    { "id": 15, "tasks": ["16.7"] },
    { "id": 16, "tasks": ["18.1", "18.2"] },
    { "id": 17, "tasks": ["18.3", "18.4"] },
    { "id": 18, "tasks": ["18.5"] },
    { "id": 19, "tasks": ["20.1", "20.2"] },
    { "id": 20, "tasks": ["20.3", "20.4", "20.5", "20.6"] },
    { "id": 21, "tasks": ["20.7"] },
    { "id": 22, "tasks": ["22.1", "22.2"] },
    { "id": 23, "tasks": ["22.3"] },
    { "id": 24, "tasks": ["24.1"] },
    { "id": 25, "tasks": ["24.2"] },
    { "id": 26, "tasks": ["26.1", "26.2", "26.4"] },
    { "id": 27, "tasks": ["26.3"] },
    { "id": 28, "tasks": ["26.5"] }
  ]
}
```
