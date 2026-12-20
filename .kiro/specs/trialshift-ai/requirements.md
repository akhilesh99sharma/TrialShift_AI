> RECONSTRUCTED 2026-12-08 after the original file was lost. Rebuilt from tasks.md requirement references, docs/source/Kiro_Prompt.md and Kiro_Master_prompt.md, the implemented code, tests and docs. Wording may differ from the original; numbering follows the references in tasks.md.

# Requirements Document: TrialShift AI

## Introduction

TrialShift AI is an academic research project (Semlitz Family Sustainability Fellowship, Cornell University; U.S. maize case study; target completion May 2027; Project_Owner Akhilesh Sharma). It asks one question: **Are today's crop trials preparing us for tomorrow's climate?**

The project has three REQUIRED research objectives and one OPTIONAL presentation layer:

1. **WHERE** (Objective 1, milestone M1): a climate-gap assessment of the coverage of trial environments against historical and projected U.S. maize-growing environments.
2. **WHAT** (Objective 2, milestone M2): a leakage-safe genotype-by-environment yield-prediction benchmark.
3. **WHAT NEXT** (Objective 3, milestone M3): a budget-constrained trial-allocation study with matched-budget baselines and retrospective validation.
4. **Showcase** (milestone M5, OPTIONAL): a local, static research Showcase that reads precomputed, manifested exports only. Requirement 23 adds the owner-approved redesign (M5b).

Scope precedence: `docs/source/Kiro_Prompt.md` defines the current implementation scope and takes precedence over `docs/source/project_brief.extracted.md` (the long-term vision, kept as DEFERRED in `FUTURE_RESEARCH_ROADMAP.md`). `Kiro_Master_prompt.md` frames the three documents and the Semlitz deck.

Standing rules that apply to every requirement:

- The pipeline is the primary deliverable. The Showcase is a thin presentation layer.
- No result is invented. Every metric comes from code run on verified real data or from a clearly labeled DEMO fixture.
- The project is private and local. Nothing is pushed, deployed or released without explicit written authorization and a completed Cornell IP and data review.
- Steps that need a paid service, a registration-gated or oversized download, a push, a public deployment, a consequential scientific assumption or a materially expanded scope stop at a Decision_Gate.
- The tool stack is Python (pinned environment) for the pipeline and Vite, React and TypeScript for the Showcase.

## Glossary

- **Project_Owner**: Akhilesh Sharma, the person who approves Decision_Gates and reviews PENDING REVIEW decisions.
- **Raw_Data**: Files downloaded from a source and stored under `data/raw/`. Raw_Data is immutable and excluded from Git.
- **DEMO**: A small synthetic fixture under `tests/fixtures/demo/` (file names contain "DEMO") used for tests and `--smoke` runs. DEMO artifacts are labeled ILLUSTRATIVE and carry no research result.
- **Data_Inventory**: The machine-readable record (`outputs/data_inventory.json`) plus `docs/data_catalog.md` of every source: URL or DOI, release, checksum where practical, license, access restrictions, resolution, variables, units and known limitations.
- **Decision_Gate**: A recorded stop (`DecisionGate.halt`) before a consequential action. It appends a pending row to the Decision_Log and a record to `outputs/decision_log.jsonl` and raises `GateHalted`. Silence is never approval.
- **Decision_Log**: `docs/decision_log.md` plus `outputs/decision_log.jsonl`. It records dated decisions, alternatives, rationale, review status and gate outcomes. It is append-only.
- **Manifest**: The 13-field metadata record that accompanies every exported artifact: `run_id`, `generated_at`, `source`, `data_version`, `evidence_type`, `units`, `scenario`, `period`, `split`, `sample_size`, `assumptions`, `limitations`, `status`. Fields that do not apply are null.
- **Run_Record**: The JSON record of one run (`outputs/run_records/{run_id}.json`): run_id, configuration, seeds, Python and package versions, sha256 of every input and output file, status and log path.
- **Evidence_Label**: One of OBSERVED, PROJECTED, PREDICTED, SIMULATED, ILLUSTRATIVE. A combined result takes the rightmost label in that fixed order (the least-observed contributing type).
- **Weather_Source**: The single historical weather dataset used for trial locations and target regions: Daymet V4 R1.
- **Projection_Source**: The downscaled CMIP6 dataset used for future climate: LOCA2, models GFDL-ESM4 and ACCESS-CM2 (r1i1p1f1), pathways ssp245 and ssp585, period 2041-2060.
- **Baseline_Period**: The historical overlap of the Weather_Source and the Projection_Source (1995-2014, 20 years), used with a delta treatment.
- **Season_Window**: The date range over which season covariates are computed: the recorded planting date to 30 September for trials, 1 May to 30 September for counties.
- **Covariate_Set**: The season covariates shared by all groups: `tmax_mean`, `tmin_mean`, `precip_total` and `gdd_monthly_approx`.
- **Coverage_Distance**: The standardized Euclidean distance from a target region to its nearest trial location-year in Covariate_Set space (standardized with the trial mean and standard deviation).
- **Coverage_Threshold**: The cut-off on Coverage_Distance, calibrated as the 95th percentile of historical nearest-trial distances. A region above it is under-represented.
- **Production_Weight**: A region's mean NASS corn-for-grain production over the baseline years, normalized to sum to 1 over included regions.
- **Gap_Score**: For a region, `w_r * max(0, d_r - T) / T`, with `w_r` the Production_Weight, `d_r` the Coverage_Distance and `T` the Coverage_Threshold. The national Gap_Score is the sum over regions.
- **Retrospective_Features**: Covariates computed from realized growing-season weather. They are not available before planting, so models that use them are retrospective evaluations.
- **Split_Definition**: The timestamped record of a grouped train, tune and test partition (split id, group key, seed, group ids and counts per partition, holdout years), written before any evaluation.
- **Prediction_Task**: A named evaluation built from one Split_Definition: observed hybrids in new environments, or new hybrids.
- **Decision_Unit**: The single kind of thing an allocation decides on: a site, a site-year or a variety-by-site test. This project uses `site_year` (a county centroid with one projected season).
- **Candidate_Pool**: The set of feasible options of exactly one Decision_Unit, with the recorded feasibility rule.
- **Selection_Panel / Evaluation_Panel**: Disjoint sets of observed (genotype, site, year) records. The Selection_Panel feeds the selection strategies. The Evaluation_Panel scores the downstream result. Outcomes are hidden from selection until revealed.
- **Hidden labels**: The G2F 2024 observed yields (`Testing_data/7_Testing_Observed_Values.csv`). They are never used for training, tuning or evaluation.
- **Showcase**: The local static research website in `web/` that reads cleared, precomputed exports only.
- **Milestone_Report**: The report written after each milestone (`docs/milestones/M0.md` to `M5.md`).
- **Task_Tracker**: `docs/TASK_TRACKER.md`, which classifies every work item once as REQUIRED, OPTIONAL or DEFERRED and assigns it to one milestone.
- **Climate suitability**: A label for a climate analogue or candidate environment. It is not operational feasibility. The operational status of every candidate in this project is "not assessed".
- **InfoTip / Glossary / Takeaway / MapPanel / ChartPanel / StepFlow**: Showcase UI-kit elements defined in Requirement 23.

## Requirements

### Requirement 1: Repository, environment and data audit (M0)

**User Story:** As the Project_Owner, I want the workspace, environment and candidate data audited before any work starts, so that scope decisions rest on what is actually available.

#### Acceptance Criteria

1. WHEN the audit runs, THE Audit_Module SHALL inspect the file tree and classify each existing file as "reused" or "not modified".
2. WHEN the audit runs, THE Audit_Module SHALL record the Python version and installed packages, CPU, RAM, free disk space and GPU (best effort).
3. WHEN the audit runs, THE Audit_Module SHALL list existing datasets and documents found in the workspace.
4. WHEN the audit runs, THE Audit_Module SHALL record for each candidate dataset its download size, on-disk size and compute estimate.
5. WHEN the audit completes, THE Audit_Module SHALL write `docs/m0_audit.md` with six sections.
6. IF a candidate dataset exceeds free disk space, THEN THE Audit_Module SHALL flag it "exceeds available storage", and IF a size is unknown, THEN THE Audit_Module SHALL treat it as over the storage threshold.
7. WHEN the repository is created, THE Pipeline SHALL detect the installed Python version and record it, and IF no Python is found, THEN THE Pipeline SHALL record "Python environment: not found" and stop for a Decision_Gate.
8. THE Pipeline SHALL provide steering documents in `.kiro/steering/` for scientific standards, data provenance, scope boundaries and coding conventions.
9. THE Pipeline SHALL record in `docs/` that `Kiro_Prompt.md` takes precedence over `project_brief.extracted.md`.

### Requirement 2: Data readiness and source verification

**User Story:** As the Project_Owner, I want each objective rated for data readiness and every source verified against its primary documentation, so that no analysis rests on an unverified source.

#### Acceptance Criteria

1. WHEN the audit completes, THE Data_Readiness_Gate SHALL rate each objective as exactly one of sufficient, partially sufficient or insufficient.
2. THE Data_Readiness_Gate SHALL list, for each rating, the supporting sources, the variables and the missing items.
3. WHEN a download is proposed, THE Decision_Gate SHALL be raised before the download if its estimated size exceeds the approved threshold (default 5 GB), and a download SHALL proceed only when its size is within the threshold or the gate is approved, with an unknown size counted as over the threshold.
4. THE Ingest_Layer SHALL acquire only sources that are verified and cleared by the readiness gate and the storage threshold.
5. WHEN the audit implies a scope change, THE Pipeline SHALL note it for the Project_Owner and SHALL NOT apply it.
6. IF a source is registration-gated, oversized or paid, THEN THE Pipeline SHALL record it as pending in the Decision_Log, skip it and continue with work that does not depend on it.
7. WHEN a candidate source is verified, THE Pipeline SHALL record for it the release, version, license, access method, units, resolution, variables, size and known limitations, each with its URL and verification date.
8. IF a source cannot be verified, THEN THE Pipeline SHALL mark it "unverified" with the reason and SHALL NOT use it.
9. THE Pipeline SHALL record the G2F public-network limitation: the G2F network does not represent all commercial or public maize trials.

### Requirement 3: Decision gates

**User Story:** As the Project_Owner, I want every consequential action to stop at a recorded gate, so that nothing paid, restricted, destructive or public happens without my approval.

#### Acceptance Criteria

1. WHEN an action involves a paid service, a registration-gated or oversized download, a push, a public deployment, a destructive step, a consequential scientific assumption or a materially expanded scope, THE Decision_Gate SHALL halt the action.
2. WHEN a gate is raised, THE Decision_Gate SHALL append a row with status `pending` to `docs/decision_log.md` and a JSON line to `outputs/decision_log.jsonl`.
3. THE Decision_Gate SHALL record each gate with an ISO 8601 date.
4. THE Decision_Gate SHALL offer at least two options and SHALL include a decline option.
5. THE Pipeline SHALL mark each consequential configuration assumption as pending review in the Decision_Log.
6. WHEN a gate is raised, THE Decision_Gate SHALL raise `GateHalted`.
7. WHEN the audit finds a restricted, oversized or paid source, THE Pipeline SHALL record the gate as pending in the Decision_Log.
8. THE Decision_Gate SHALL resume only when the latest JSONL outcome for the gate is approved, declined or modified.
9. THE Decision_Gate SHALL NOT treat silence or the absence of an outcome as approval.
10. THE Decision_Gate SHALL limit a gate prompt to at most 3 questions.
11. WHEN `download_allowed` evaluates a download, THE Decision_Gate SHALL treat an unknown size as over the threshold.

### Requirement 4: Data inventory and acquisition

**User Story:** As a researcher, I want sources inventoried and raw data kept immutable and private, so that results are reproducible and no restricted data leaks.

#### Acceptance Criteria

1. THE Pipeline SHALL maintain a Data_Inventory with, for each source, the URL or DOI, release, checksum where practical, license, access restrictions, resolution, variables, units and known limitations.
2. THE Pipeline SHALL use one coherent Weather_Source for trial locations and target regions, with documented coverage (Daymet V4 R1).
3. THE Pipeline SHALL use one Projection_Source with at most two emissions pathways, one mid-century period and a named model subset, and SHALL verify scenario availability and variable compatibility before use.
4. THE Pipeline SHALL verify the geography, years and unit of the USDA NASS production data used for weighting.
5. THE Pipeline SHALL record the soil source and its variables (G2F-provided soil tests first).
6. THE Ingest_Layer SHALL keep `data/raw/` out of Git and SHALL NOT modify files stored there.
7. IF a write targets an existing file under `data/raw/`, THEN THE Ingest_Layer SHALL refuse it with `RawWriteConflictError`.
8. WHEN an export or document describes trial coverage, THE Pipeline SHALL state that the public G2F network is not the commercial trial network.
9. THE Ingest_Layer SHALL exclude every hidden-label file from ingestion entirely, never partially, and SHALL log each skip to the Run_Record.
10. THE Pipeline SHALL record the G2F competition reference (DOI 10.1186/s13104-026-07629-5) and the data portal for the G2F training data.

### Requirement 5: Ingestion and join validation

**User Story:** As a researcher, I want joins validated and attrition accounted for, so that no record is lost or invented silently.

#### Acceptance Criteria

1. THE Ingest_Layer SHALL restrict each source to the regional and temporal subset in configuration, download in chunks and write Parquet.
2. THE Ingest_Layer SHALL reuse a cached file when its checksum matches, and SHALL refuse a full-archive download without an explicit override.
3. WHEN joins run, THE JoinValidator SHALL check CRS, duplicate keys, missing values per field, yield-unit consistency, genotype-id integrity and environment-record existence, each with pass or fail and counts.
4. THE Ingest_Layer SHALL assert for each join that input count minus dropped records equals output count.
5. THE Ingest_Layer SHALL NOT impute or fill missing values silently.
6. IF a yield unit differs and no conversion is defined, THEN THE Ingest_Layer SHALL exclude the record.
7. THE Pipeline SHALL fit learned preprocessing on the training partition only.
8. WHEN ingestion completes, THE Ingest_Layer SHALL write an ingestion report (JSON and Markdown) with the run_id.
9. IF an ingestion run fails, THEN THE Ingest_Layer SHALL mark the report failed and exit non-zero.

### Requirement 6: Reproducibility and configuration

**User Story:** As a researcher, I want every run reproducible from pinned code, configuration and seeds, so that results can be regenerated and audited.

#### Acceptance Criteria

1. THE Pipeline SHALL use a pinned Python environment (`requirements.lock.txt`) and a `pyproject.toml` with the `integration` and `smoke` markers.
2. THE Pipeline SHALL read research parameters from `configs/` and SHALL NOT hardcode numeric parameters elsewhere.
3. WHEN a run uses the same seed and configuration, THE Pipeline SHALL produce bit-identical stochastic output.
4. THE Pipeline SHALL provide a CLI entry point under `scripts/` for each analysis with a `--smoke` mode that completes in under 10 minutes on the DEMO fixture.
5. THE Pipeline SHALL label smoke outputs ILLUSTRATIVE and write them to `outputs/smoke/`, apart from research outputs.
6. WHEN a run completes, THE Run_Record SHALL list every input and output file exactly once with its sha256.
7. IF a run fails, THEN THE Run_Record SHALL be written with `status="failed"` and the traceback SHALL go to the log.
8. THE CLI wrapper SHALL catch exceptions, write the Run_Record and exit non-zero on failure.
9. WHEN a configuration file is loaded, THE Config_Loader SHALL validate it against `configs/schema/config_schema.json` and raise `ConfigError` naming the offending key.
10. THE README SHALL give the exact commands to reproduce each result.

### Requirement 7: Season windows and covariates (Objective 1)

**User Story:** As a researcher, I want interpretable covariates computed identically for trials and target regions, so that coverage compares like with like.

#### Acceptance Criteria

1. THE Features_Module SHALL define each Season_Window from the recorded planting date where valid, otherwise from a fixed regional calendar.
2. THE Features_Module SHALL report the count of windows per method and SHALL support season-window shifts of at least 14 days earlier and later for sensitivity.
3. THE Features_Module SHALL extract a small set of biologically interpretable covariates (the Covariate_Set).
4. THE Features_Module SHALL compute covariates for trials, historical regions and projected regions with one pure function, the same definitions and the same units.
5. THE Features_Module SHALL include VPD only when its inputs exist for trial location-years, historical regions and projected regions, and otherwise SHALL omit it for all groups and log the omission in the Decision_Log.
6. IF a row lacks full Season_Window coverage, THEN THE Features_Module SHALL drop it to `coverage_exclusions.csv` with a reason.
7. THE Features_Module SHALL align historical and projected climate with a Baseline_Period of at least 20 years or a documented delta or bias treatment recorded in configuration.
8. THE Pipeline SHALL record which Covariate_Set variables the Projection_Source supports as compatible, incompatible or unverified.
9. THE Pipeline SHALL state the limitation "precipitation is not soil water status" with every covariate set that includes precipitation.
10. THE Config_Loader SHALL accept at most two emissions pathways and exactly one 20-year projection period.

### Requirement 8: Coverage distance, threshold, weighting and gap (Objective 1)

**User Story:** As a researcher, I want a defensible, transparent measure of how well trials cover current and future maize environments, so that gaps can be identified and ranked.

#### Acceptance Criteria

1. THE Gap_Module SHALL compute Coverage_Distance as the standardized nearest-neighbor Euclidean distance to the nearest trial location-year, standardized with the trial mean and standard deviation.
2. THE Gap_Module SHALL exclude regions with missing covariates from the distance and log them.
3. IF no trial data remain, THEN THE Gap_Module SHALL raise `NoTrialDataError`.
4. THE Gap_Module SHALL calibrate the Coverage_Threshold from historical distances only, with the rule declared before calibration.
5. THE Gap_Module SHALL normalize Production_Weights to sum to 1 over included regions.
6. THE Gap_Module SHALL list regions excluded from weighting, SHALL keep them out of the weighted metric and SHALL also output the unweighted metric.
7. WHEN the climate-gap run executes, THE Gap_Module SHALL compute the share of regions above the Coverage_Threshold and the Gap_Score per region for the OBSERVED baseline and for each PROJECTED scenario.
8. THE Gap_Module SHALL run sensitivity analyses on threshold, covariate composition, weighting and models or scenarios, with at least 2 alternatives each, and on the season-window shift.
9. THE Gap_Module SHALL return an uncertainty range as (min, max) across scenarios, or "not_estimable" when only a single scenario exists.
10. THE Gap_Module SHALL export the trial map, historical and projected coverage, gap and scenario maps, ranked candidate regions, the climate-space comparison, methodology metadata and summary metrics, each with a Manifest and an Evidence_Label.
11. THE Gap_Module SHALL label climate analogues and candidate regions `climate_suitability` and SHALL write PCA or clustering output only to `*_explanatory.*` files.
12. THE Gap_Module SHALL state in its limitations that projections are not forecasts and that coverage does not verify operational feasibility, and SHALL record each candidate's climate-suitability status as verified, unverified or not assessed.
13. IF the projection or NASS input is blocked, THEN THE Gap_Module SHALL run in reduced-coverage mode and set status "not evaluated" for the affected outputs.

### Requirement 9: Prediction tasks, splits and labelling (Objective 2)

**User Story:** As a researcher, I want prediction tasks and splits fixed before evaluation and clearly labelled, so that results are neither leaked nor overstated.

#### Acceptance Criteria

1. THE Prediction_Module SHALL define the Prediction_Tasks before any evaluation: observed hybrids in new environments, and new hybrids.
2. THE Prediction_Module SHALL treat prediction of previously observed hybrids and prediction of new hybrids as separate tasks and SHALL NOT mix their results.
3. THE Prediction_Module SHALL hold out whole location-years as groups, with zero groups shared between partitions.
4. THE Prediction_Module SHALL make the train, tune and test partitions disjoint and exhaustive over the groups.
5. THE Leakage_Checker SHALL verify that no group is shared between partitions.
6. IF the new-hybrid test set is below the configured minimum, THEN THE Prediction_Module SHALL skip the task and log the reason.
7. WHERE at least 3 years exist, THE Prediction_Module SHALL define a future-like holdout of the most recent years.
8. THE Prediction_Module SHALL write the timestamped Split_Definition to the configuration echo and `outputs/prediction/split_definition.json` before evaluation, and SHALL raise `MissingSplitDefinitionError` when it is absent.
9. THE Prediction_Module SHALL give each model a feature-information label and SHALL label models that use Retrospective_Features as retrospective.
10. THE Export_Layer SHALL label retrospective-feature results PREDICTED and SHALL reject the words "forecast" and "prospective" for them.

### Requirement 10: Leakage prevention

**User Story:** As a researcher, I want leakage prevented and checked, so that held-out metrics are honest.

#### Acceptance Criteria

1. THE Prediction_Module SHALL assign each location-year group to exactly one partition.
2. THE Prediction_Module SHALL assign duplicate plots and derived aggregates to the same partition as their source records.
3. THE Prediction_Module SHALL fit preprocessing and genotype reduction on the training partition only, and the training matrix SHALL contain no test-derived value.
4. THE Leakage_Checker SHALL verify that fitted parameters are unchanged when test records change.
5. THE Prediction_Module SHALL fit genotype reduction inside the training partition and SHALL record the reduction method before test evaluation.
6. IF a leakage check fails, THEN THE Leakage_Checker SHALL raise `LeakageCheckFailed`, write no metrics and exit non-zero.
7. THE Prediction_Module SHALL record passing leakage-check results in the Run_Record before export.
8. THE Prediction_Module SHALL read the test partition once per model, after tuning is frozen.

### Requirement 11: Models, metrics and uncertainty (Objective 2)

**User Story:** As a researcher, I want a modest benchmark with honest metrics and calibrated intervals, so that I can say what the data support and no more.

#### Acceptance Criteria

1. THE Prediction_Module SHALL include one baseline model (default ridge), with the choice and reason recorded in the Decision_Log.
2. THE Prediction_Module SHALL include one or two ML alternatives (genomic ridge or GBLUP, and `HistGradientBoostingRegressor`).
3. WHERE the data allow, THE Prediction_Module SHALL include environment-only and genotype-only ablations.
4. THE Prediction_Module SHALL attach a feature-information label to each model.
5. THE Prediction_Module SHALL report MAE and RMSE, and SHALL report R² as the explicit value "undefined" if and only if the evaluation set is too small or has zero variance.
6. THE Prediction_Module SHALL report within-environment Spearman correlation and top-k overlap for environments with at least 10 records (k = ceil(10%)), with the counts of included and excluded environments.
7. THE Prediction_Module SHALL report per-fold mean and standard deviation with sample sizes.
8. THE Prediction_Module SHALL compute split-conformal 80% intervals on the tune partition, report the empirical coverage on the test partition, and set a calibrated flag when coverage is within 5 points of 0.80.
9. THE Prediction_Module SHALL export held-out predictions, aggregate metrics, model descriptions, Split_Definition metadata, failure cases and limitations, each with a Manifest.
10. WHERE a future-like holdout exists, THE Prediction_Module SHALL evaluate on it and report it separately from the primary split.
11. THE Prediction_Module SHALL flag predictions under projected climate as extrapolation with scenario and period, and SHALL NOT describe them as verified or observed yield.
12. THE Prediction_Module SHALL report the top failure cases as exactly the n largest-error records, capped at 10.
13. THE Prediction_Module SHALL NOT output variety recommendations or genotype names absent from the input, and SHALL NOT change the split or model selection after seeing test results.
14. IF a model's inputs are unavailable, THEN THE Prediction_Module SHALL skip the model and record the reason.

### Requirement 12: Budget-aware trial allocation (Objective 3)

**User Story:** As a researcher, I want a transparent, budget-constrained allocation compared fairly against baselines, so that I can test whether climate-aware selection adds coverage.

#### Acceptance Criteria

1. THE Allocation_Module SHALL define exactly one Decision_Unit per study.
2. IF a candidate pool mixes Decision_Units or names none, THEN THE Allocation_Module SHALL raise `InvalidDecisionUnitError`.
3. THE Allocation_Module SHALL build the Candidate_Pool from options that satisfy a recorded feasibility rule, and the greedy allocator SHALL pick the candidate with the largest marginal reduction in Production_Weight-weighted Coverage_Distance per unit cost.
4. THE Allocation_Module SHALL make the greedy allocation deterministic for a given seed, with lexicographic tie-break by candidate id, and its achieved coverage SHALL be non-decreasing in budget.
5. THE Allocation_Module SHALL use integer optimization or a genotype-aware extension only when the Decision_Log holds a justification or the Project_Owner approves it.
6. THE Allocation_Module SHALL require costs to be positive numbers.
7. THE Allocation_Module SHALL require at least 3 budget levels.
8. THE Allocation_Module SHALL run the random baseline over at least 100 configured seeds and report the mean and the 5th and 95th percentiles.
9. THE Allocation_Module SHALL compare equal or stratified allocation, random allocation and a coverage-only baseline (where applicable) under identical costs, Candidate_Pool, constraints and budget, and SHALL record the fairness check.
10. IF a baseline is invalid for the network structure, THEN THE Allocation_Module SHALL replace it with a fair alternative documented in the Decision_Log.
11. THE Allocation_Module SHALL accept an allocation if and only if its total cost does not exceed its budget.
12. IF an allocation exceeds its budget, THEN THE Allocation_Module SHALL raise `BudgetExceededError`.
13. THE Allocation_Module SHALL export candidate scores, matched-budget comparisons, selected environments, coverage-versus-budget curves, maps, assumptions and panel-supported selection metrics, each with a Manifest and the label SIMULATED or ILLUSTRATIVE.
14. IF the panels overlap or the Evaluation_Panel is unavailable, THEN THE Allocation_Module SHALL omit retrospective metrics and state the reason in limitations.

### Requirement 13: Retrospective validation (Objective 3)

**User Story:** As a researcher, I want selection evaluated on observed outcomes the algorithm never saw, so that any claimed benefit is identifiable.

#### Acceptance Criteria

1. THE Allocation_Module SHALL build a Selection_Panel and an Evaluation_Panel that share no (genotype, site, year) observation, and SHALL record both in the Run_Record before any strategy runs.
2. THE Allocation_Module SHALL withhold outcomes from selection and SHALL raise `OutcomeNotRevealedError` on access before reveal.
3. THE Allocation_Module SHALL reveal outcomes only for selected records, and SHALL evaluate only on observed outcomes and never on model-predicted yields.
4. IF a panel is empty or the panels are not disjoint, THEN THE Allocation_Module SHALL report `SelectionBenefit.NOT_IDENTIFIABLE` with the reason.
5. THE Allocation_Module SHALL reject a strategy that overspends its budget and keep the others.
6. THE Allocation_Module SHALL report whether a selection benefit is identifiable, including "not identifiable" outcomes.
7. THE Allocation_Module SHALL label retrospective selection results SIMULATED and SHALL export retrospective metrics only when the panels support them.
8. THE Allocation_Module SHALL pass every allocation export through checks that budgets are respected and panels are disjoint.

### Requirement 14: Cost and budget sensitivity (Objective 3)

**User Story:** As a researcher, I want to explore hypothetical costs and budgets without making financial claims, so that decision-relevance is shown without invented economics.

#### Acceptance Criteria

1. THE Config_Loader SHALL accept 2 to 5 cost assumptions and 3 to 7 budget levels.
2. THE Allocation_Module SHALL produce the full grid of cost assumptions by budget levels with 100% of combinations present, and SHALL raise `IncompleteGridError` otherwise.
3. THE Allocation_Module SHALL label every cost assumption "hypothetical".
4. THE Allocation_Module SHALL state an improvement only as a coverage or ranking improvement with its metric, the matched baseline and the split.
5. THE Export_Layer SHALL reject ROI wording and dollar-savings wording.
6. THE Allocation_Module SHALL NOT require or use industry cost data.
7. IF a cost or budget is not a positive number, THEN THE Allocation_Module SHALL raise `InvalidCostOrBudgetError`.
8. THE Allocation_Module SHALL generate each improvement statement from measured values, and SHALL state "no improvement" where a cell shows none.

### Requirement 15: Evidence labels

**User Story:** As a reader, I want every result labelled by how it was obtained, so that observed data, projections, predictions and simulations are never conflated.

#### Acceptance Criteria

1. THE Export_Layer SHALL use exactly five Evidence_Labels: OBSERVED, PROJECTED, PREDICTED, SIMULATED, ILLUSTRATIVE.
2. WHEN labels are combined, THE Export_Layer SHALL select the rightmost label in the fixed order OBSERVED, PROJECTED, PREDICTED, SIMULATED, ILLUSTRATIVE.
3. THE Export_Layer SHALL return the same combined label regardless of input order.
4. THE Export_Layer SHALL reject the words "forecast" and "prospective" for retrospective results, "verified", "observed" and "actual" for projected yield, and ROI or dollar-savings text.
5. THE Showcase SHALL show the Evidence_Label with every value it displays.
6. WHERE a result has not been computed or cleared, THE Showcase SHALL show "Not evaluated yet" instead of a value, and every figure SHALL carry its Evidence_Label in the caption.
7. THE Export_Layer SHALL write figures as vector (SVG or PDF) plus PNG at 300 dpi or more, with units and legends.
8. THE Export_Layer SHALL force DEMO fixture artifacts to ILLUSTRATIVE, and no DEMO artifact SHALL be reported as evidence.
9. THE Export_Layer SHALL exclude redistribution-restricted record-level data from every export and from the Showcase.

### Requirement 16: Manifests and export writing

**User Story:** As a reader of any artifact, I want a validated manifest and an atomic write, so that every file is traceable and none is half-written.

#### Acceptance Criteria

1. THE Export_Layer SHALL define the Manifest with 13 fields: `run_id`, `generated_at`, `source`, `data_version`, `evidence_type`, `units`, `scenario`, `period`, `split`, `sample_size`, `assumptions`, `limitations`, `status`.
2. THE Export_Layer SHALL set Manifest fields that do not apply to null.
3. THE Export_Layer SHALL round-trip a Manifest through JSON without change.
4. THE Export_Layer SHALL treat a Manifest as valid if and only if it satisfies `configs/schema/manifest_schema.json`.
5. IF a Manifest is invalid, THEN THE Export_Layer SHALL return errors that name the field and the reason.
6. THE Export_Layer SHALL validate the Manifest, the data and the format (CSV, JSON or GeoJSON) before touching disk.
7. THE Export_Layer SHALL list every exported artifact with its manifest in `outputs/exports_index.json`.
8. THE Export_Layer SHALL stage files to a temporary path and replace them atomically, leaving no partial artifact on failure.
9. THE Export_Layer SHALL accept the Manifest status values "computed", "not evaluated" and "blocked", SHALL require "computed" for metric payloads and SHALL write no data for the other two.
10. THE Export_Layer SHALL require an existing Run_Record for the manifest's run_id.
11. THE Export_Layer SHALL force DEMO artifacts to ILLUSTRATIVE, add "DEMO" to their file names and refuse any write into `outputs/showcase/`.

### Requirement 17: Static research Showcase (M5, OPTIONAL)

**User Story:** As a visitor, I want an interactive view of the precomputed results, so that I can explore them without any live computation.

#### Acceptance Criteria

1. THE Showcase SHALL read data only through one `loadExport(slug)` function, from static files under `web/public/data/` filled by `scripts/build_showcase_data.py` from cleared exports.
2. THE Showcase SHALL use no server, database, API key, account, live inference or on-demand optimization, SHALL make no request other than static files and approved map tiles, and SHALL show the Evidence_Label as a badge beside each value.
3. THE Showcase SHALL offer filters only for values present in the loaded manifests, and a filter SHALL select an existing precomputed slice and never compute a new result.
4. IF a slice's manifest is missing or invalid or its status is not "computed", THEN THE Showcase SHALL show "Not evaluated yet" for that slice and keep every other slice working.
5. THE Showcase source SHALL contain no metric literals.
6. THE Showcase SHALL have exactly five routes in a persistent navigation: Overview, Where to test, What to select (held-out versus predicted yield, baseline comparison, rank metrics, sample counts, split definitions, retrospective qualifier), What to test next, and Methods and evidence (data inventory, methodology, splits, evidence types, assumptions, limitations, reproducibility, citations, last run date and source).
7. THE Showcase landing SHALL show "Research project | U.S. maize case study" and the limitations at 1280 by 720.
8. THE Showcase SHALL show on Overview the research question, why climate-ready trials matter, the scope, the three objectives, key findings computed from exports only and the distinction between proposed work and completed evidence, and on Where to test the trial points, historical and projected gap layers, scenario and period selectors for existing combinations, ranked candidate regions, the climate-space chart and the coverage summary.
9. THE Showcase SHALL show on What to test next the matched-budget comparisons, the selected counties, coverage versus budget, the precomputed cost scenarios, the supported selection metrics and the assumed costs and constraints, with no savings claim.
10. THE Showcase SHALL show units, legends, attribution and hypothetical cost labels where applicable.
11. THE Showcase SHALL show `generated_at`, `source`, `run_id` and the Evidence_Label for each visualization, and SHALL NOT show DEMO or ILLUSTRATIVE fixture artifacts in the research view.
12. THE Showcase SHALL draw maps from local simplified geometry, and SHALL request map tiles only from a source approved in the Decision_Log.
13. IF an export violates the data contract, THEN `scripts/build_showcase_data.py` SHALL copy nothing and exit non-zero.
14. THE Showcase SHALL use design tokens (ivory, forest green, teal, charcoal, restrained earth tones) from `theme.css`.
15. THE Pipeline SHALL record the license of every Showcase library in the IP_Register.
16. THE Showcase SHALL respect reduced-motion preferences, show a keyboard focus indicator and meet WCAG AA contrast.

### Requirement 18: Showcase quality and checks

**User Story:** As the Project_Owner, I want the Showcase tested and independent of other projects, so that it is reliable and unencumbered.

#### Acceptance Criteria

1. THE Showcase SHALL follow a distinct editorial scientific design and SHALL use the earlier VulneraSafe AI site as visual inspiration only.
2. THE Showcase SHALL work at desktop (1280 px) and mobile (375 px) widths.
3. THE Showcase SHALL be operable by keyboard on every route.
4. THE Showcase SHALL give maps and charts text alternatives.
5. THE Showcase SHALL show meaningful legends whose range equals the plotted data range, with units and attribution.
6. THE Showcase SHALL support reduced motion.
7. THE Showcase SHALL have a missing-data test for each route.
8. IF one route fails, THEN THE Showcase SHALL contain the failure so that the other routes keep working.
9. THE Showcase checks SHALL load every route at 1280 and 375 px and assert no console error and no WCAG 2.1 A or AA violation.
10. THE Showcase checks SHALL assert that a metric shown on more than one page is equal everywhere and that the budget control offers only precomputed levels.
11. THE Pipeline SHALL include data contract checks that fail on restricted, hidden-label, smoke or record-level inputs.
12. THE README SHALL document the build, preview and check commands.
13. THE Showcase SHALL contain no code, data or assets copied from the VulneraSafe AI project.

### Requirement 19: Privacy, IP and publication

**User Story:** As the Project_Owner, I want the project kept private and its IP position recorded, so that nothing is released before review.

#### Acceptance Criteria

1. THE Pipeline SHALL use local git only, with no remote added and no push made.
2. THE Pipeline SHALL record each data source's license status in the IP_Register.
3. THE Pipeline SHALL keep future commercial development separate from the fellowship scope.
4. THE Pipeline SHALL maintain `docs/IP_REGISTER.md` with data licenses, code dependencies, contributor work, funding and context, and materials subject to university review.
5. THE Export_Layer SHALL exclude artifacts that contain restricted or IP-sensitive content and SHALL report the reason.
6. THE README SHALL state that academic publication does not make code, data, weights or inventions commercially reusable.
7. THE Pipeline SHALL NOT select an open-source license, deploy publicly, release models or publish code without explicit written authorization and a completed Cornell IP and data review.
8. THE Pipeline SHALL run no remote or deployment workflow.

### Requirement 20: Research contributions, tracking and roadmap

**User Story:** As the Project_Owner, I want contributions, scope classes and deferred ideas tracked, so that required work is not displaced by future ideas.

#### Acceptance Criteria

1. THE Pipeline SHALL keep `docs/RESEARCH_CONTRIBUTIONS.md` with each entry "not yet computed" until a run supports it.
2. THE Pipeline SHALL keep `FUTURE_RESEARCH_ROADMAP.md` listing foundation models, causal discovery, GNNs, LLM assistants, exhaustive deep learning, multi-crop or global analysis, enterprise economics and live commercial software, each marked DEFERRED.
3. THE Task_Tracker SHALL classify every work item exactly once as REQUIRED, OPTIONAL or DEFERRED.
4. THE Pipeline SHALL link each claimed contribution to a Run_Record or mark it "not yet computed".
5. THE Task_Tracker SHALL assign every work item to exactly one milestone.
6. THE Task_Tracker SHALL classify M0 to M4 and the three objectives as REQUIRED, and M5 and the genotype-aware extension as OPTIONAL.
7. THE Task_Tracker SHALL state the priority order: scientific novelty, reproducibility, meaningful comparisons and decision-level evaluation first, software complexity last.
8. THE Pipeline SHALL record the climate-suitability status of each candidate environment as verified, unverified or not assessed.
9. THE Pipeline SHALL keep a literature and novelty comparison with verified citations (authors, title, year, venue, DOI or URL).
10. THE Pipeline SHALL mark an unverifiable citation UNVERIFIED and SHALL NOT claim novelty beyond the searches actually run.

### Requirement 21: Milestones, effort and reporting

**User Story:** As the Project_Owner, I want a report after each milestone with effort and blockers, so that I can steer scope and spot overruns early.

#### Acceptance Criteria

1. THE Task_Tracker SHALL define milestones M0 to M5 and assign each work item to one of them.
2. WHEN a milestone completes, THE Pipeline SHALL write a Milestone_Report with eight sections: completed artifacts and commands, actual data coverage, scientific checks, results including negative results, blockers, assumptions requiring review, next steps and effort hours.
3. THE Milestone_Report SHALL give actual coverage counts and each check as pass or fail.
4. THE Milestone_Report SHALL state the effort hours and the blockers.
5. THE Milestone_Report SHALL list any analysis not executed as "not executed" and SHALL NOT claim completion of an analysis that was not run.
6. IF cumulative effort reaches 96 hours (80% of the 120-hour planning limit), THEN THE Pipeline SHALL state the overrun risk, and IF the 12-hour Showcase budget is exceeded, THEN THE Pipeline SHALL simplify.
7. WHERE the Showcase budget is exceeded or the Project_Owner requests it, THE Pipeline SHALL generate a static HTML fallback driven by the same manifests and the same "Not evaluated yet" convention.
8. THE Pipeline SHALL write no manuscript text and no unsupported findings.
9. THE Export_Layer SHALL make every manuscript-relevant figure or table traceable to a Run_Record.

### Requirement 22: Documentation set

**User Story:** As a reviewer, I want a complete, current documentation set, so that every choice and limitation can be traced.

#### Acceptance Criteria

1. THE Pipeline SHALL provide `README.md`, `docs/methodology.md`, `docs/data_catalog.md`, `docs/limitations.md`, `docs/decision_log.md`, `docs/IP_REGISTER.md` and `docs/RESEARCH_CONTRIBUTIONS.md`, all non-empty.
2. THE README SHALL state the research question, scope, setup and the smoke and reproduction commands.
3. THE README SHALL give copy-pasteable commands for each objective and `scripts/run_all.py` as a convenience wrapper.
4. THE `docs/limitations.md` SHALL have one heading per objective and SHALL include the retrospective-features statement.
5. WHEN a milestone completes, THE Pipeline SHALL update `docs/methodology.md`, `docs/limitations.md` and the Decision_Log.
6. THE `docs/methodology.md` SHALL record each choice with its alternatives, rationale and date.
7. THE `docs/data_catalog.md` SHALL hold one entry per source, with "not yet verified" for unknown values.
8. THE Pipeline SHALL record each verified source value with its URL and verification date.
9. THE Pipeline SHALL mark each designed but unexecuted analysis "not executed" in the documentation.

### Requirement 23: Showcase usability and product-grade presentation (M5b)

**User Story:** As a visitor who knows nothing about the project, I want to understand what TrialShift AI does, why it matters and how it works, through a clear, interactive and professional site, so that it reads as a scientific idea that grew into a startup-grade product while staying an honest research project.

The owner called the earlier site "basic and confusing, no interactive maps, no i icon, old fashioned". On 2026-12-08 the Project_Owner approved (a) CARTO Positron basemap tiles (OpenStreetMap data) with visible attribution "© OpenStreetMap contributors © CARTO", for the local demo only, and (b) the download of the US Census cartographic boundary file `cb_2021_us_county_20m` for county shapes. Both approvals are recorded in the Decision_Log. This requirement extends Requirements 17 and 18 and does not remove any of their criteria.

#### Acceptance Criteria

1. THE Showcase landing SHALL tell the story in plain language: the problem (are today's crop trials preparing us for tomorrow's climate), why it matters, and how it works in three steps, "Where to test", "What to select" and "What to test next", each step linking to its route, while still showing "Research project | U.S. maize case study" and the limitations at 1280 by 720.
2. THE Showcase landing SHALL show stat cards whose values come only from exports and their manifests, each with its unit, its Evidence_Label and an InfoTip, and a card whose export is missing or not computed SHALL show "Not evaluated yet".
3. THE Showcase landing SHALL offer call-to-action buttons to "Where to test" and to "Methods and evidence" that are operable by keyboard.
4. THE Showcase SHALL place an (i) InfoTip beside every technical term and metric, and WHEN a visitor hovers, focuses or clicks it, THE InfoTip SHALL show a plain-language definition from the central glossary, SHALL close on Escape and outside click, and SHALL be reachable by keyboard and announced to assistive technology.
5. THE Showcase SHALL provide a Glossary section on Methods and evidence that lists every term and metric used on the site with a plain-language definition and SHALL contain no result values, and every InfoTip key SHALL resolve to a Glossary entry.
6. THE Showcase SHALL render county-level choropleths with MapLibre GL on the approved CARTO Positron basemap, using county shapes from `cb_2021_us_county_20m` joined by FIPS to the exported county-level gap, candidate and allocation values, covering the analysis counties only.
7. THE MapPanel SHALL support hover popups with county name, FIPS, value, unit and Evidence_Label, click-to-select with a detail panel, zoom and pan with on-screen and keyboard controls, a legend whose minimum and maximum equal the plotted data range, and a switch between precomputed scenarios.
8. IF the basemap style or tiles fail to load or the county-boundary export is unavailable, THEN THE MapPanel SHALL fall back to plain county shapes on a neutral background with a visible notice (or "Not evaluated yet" when no shapes exist), SHALL stay interactive and SHALL raise no uncaught error.
9. THE ChartPanel SHALL render interactive ECharts charts with tooltips that show the value, unit and Evidence_Label, axis titles that carry units, and a text or table alternative.
10. THE Showcase SHALL use a Tailwind CSS card-based design system that is responsive at 1280 and 375 px, keeps the project's design tokens, meets WCAG AA contrast, respects reduced motion and gives the product-grade look of a scientific idea turned startup without implying a commercial service.
11. THE Showcase SHALL show one "key takeaway" sentence per section, built from a template and values read from exports, SHALL show "Not evaluated yet" when a value is missing, and SHALL pass the same wording rules as Requirement 15.
12. THE Methods and evidence route SHALL show a visual methods pipeline (data, covariates, coverage distance, gap, prediction, allocation, exports) and data-source cards for each source, with each card stating the source's role, version or release, and license status as recorded in the project documents.
13. THE Showcase SHALL show the basemap attribution "© OpenStreetMap contributors © CARTO" on every map using the basemap and the county-boundary source in the provenance, and SHALL send no request to any host other than the local origin and the CARTO tile and style hosts, with no API key.
14. THE Showcase SHALL show no invented result and no number that is not read from an export or manifest, SHALL contain no ROI or dollar text, SHALL label costs hypothetical, SHALL contain no G2F record-level data, SHALL keep "Research project | U.S. maize case study" and the limitations on the landing, SHALL keep Evidence_Labels (which MAY sit behind an (i) ProvenancePopover that is reachable by keyboard), SHALL contain no code or assets copied from VulneraSafe AI, and SHALL run locally only with no push or deployment.
15. THE Showcase checks SHALL cover the five routes at 1280 and 375 px with no console error and no WCAG 2.1 A or AA violation, SHALL allow external requests only to the CARTO tile and style hosts, SHALL test the tile-failure fallback, SHALL test that stat-card, legend and cross-page values equal the exports, and SHALL test that every InfoTip key resolves to a Glossary entry.
### Requirement 24: Visual polish and imagery (M5c)
**User Story:** As a visitor, I want a visually rich, professional Showcase with real photographs and original illustrations, so that the project looks as polished as a product site while staying an honest research project.
On 2026-12-09 the Project_Owner reviewed the redesigned Showcase (tasks 16 and 17) and approved (a) real photographs (maize fields, field trials, farmland, weather and climate) from public-domain or free-licence sources only (USDA ARS and NRCS image libraries, Wikimedia Commons PD or CC0, Unsplash or Pexels licence), and (b) original custom SVG and CSS illustrations made for this site. VulneraSafe AI (`E:\VulneraSafe_AI\web`) is a layout and quality reference only; no code or asset is copied from it. This requirement extends Requirements 18 and 23 and does not remove any of their criteria.
#### Acceptance Criteria
1. THE Showcase landing SHALL have a photo-led hero with a local maize or field-trial photograph, an overlay that keeps the headline and the "Research project | U.S. maize case study" pill legible, and the limitations still visible at 1280 by 720.
2. THE Showcase SHALL use local photographs as section imagery on each of the five routes, and every photograph SHALL have meaningful alt text, or an empty alt when purely decorative.
3. THE Showcase SHALL include original SVG illustrations made for this site: a pipeline or how-it-works illustration, problem and why-it-matters illustrations, and illustrated empty states, with no third-party illustration asset.
4. THE Pipeline SHALL record every photograph's source URL, author and licence in `docs/IP_REGISTER.md`, in the Decision_Log and in `web/public/img/credits.json`, and SHALL use only public-domain, CC0, USDA, Unsplash-licence or Pexels-licence images.
5. THE Showcase SHALL serve every image from a local file in `web/public/`, SHALL NOT hotlink any image, and SHALL send no request to any host other than the local origin and the approved CARTO tile and style hosts.
6. THE Showcase SHALL serve optimized images (WebP or AVIF) with a size limit per image, lazy loading below the fold, explicit width and height, and responsive `srcset` and `sizes`.
7. THE Showcase SHALL fix known polish defects: ECharts markLine labels SHALL NOT overlap bar values, publication figures SHALL be readable at 1280 and 375 px, and card titles SHALL fit without clipping or overflow.
8. THE Showcase SHALL use a consistent visual hierarchy: section headers with eyebrow labels, larger display type, generous spacing, feature grids, one icon set and subtle gradients or patterns, using the existing design tokens.
9. THE Showcase SHALL add micro-interactions (hover, focus and reveal transitions) that are disabled or reduced under `prefers-reduced-motion`.
10. THE Showcase SHALL have a polished footer and an about section for this research project that uses no personal data beyond the Project_Owner name already in the project documents, and SHALL show the image credits in a Credits section on Methods and evidence.
11. THE Showcase SHALL meet WCAG AA contrast (4.5:1 for normal text, 3:1 for large text) for every text element placed over a photograph, verified by an automated check.
12. THE Showcase SHALL keep total image weight per route under 1.5 MB, SHALL keep all existing Requirement 23 hard rules (no invented number, no ROI or dollar text, costs hypothetical, no G2F record-level data, local only, no push or deployment), and SHALL keep all existing tests green.
### Requirement 25: Professional product redesign (M5d)
**User Story:** As a visitor, I want the Showcase to look and read like a professional product that solves a clearly stated problem, with full-width layouts, a formal palette, self-explanatory pages and a complete US map, so that I understand the problem, the evidence and the next step without help, and the project still reads as an honest research project.
On 2026-12-15 the Project_Owner reviewed the Showcase after task 19 and found it childish and not professional. The named problems were: too much empty space on both sides (a narrow centred column), pages that are not self-explanatory, a map that draws only the 997 analysis counties so most of the US looks blank, and a separate Methods and evidence page. The Project_Owner approved (a) a deep forest green and gold formal theme, (b) four pages: Overview, Climate Gap Map, Variety Prediction and Trial Planner, (c) moving methods, glossary, evidence register and photo credits into `docs/showcase_methods.md` with only key "How we know" points on each page and a short "Data and methods" footer section on the site, and (d) drawing all US counties as outlines from the already-downloaded Census file `cb_2021_us_county_20m` (no new download), with non-analysis counties in light grey labelled "Not in analysis (outside top 95% of production)", plus state borders. The look should be that of a startup solving a problem. VulneraSafe AI (`E:\VulneraSafe_AI\web`) is a layout and quality reference only; no code or asset is copied from it. This requirement extends Requirements 18, 23 and 24. It supersedes the five-route structure, the Methods route, the illustration criterion (24.3) and the narrow-column layout, and it removes no other criterion.
#### Acceptance Criteria
1. THE Showcase SHALL use a formal design system of design tokens: a deep forest green primary (about #0f3d2e), a gold accent, neutral greys and a formal type scale, with no pastel mint, no playful or rounded-cartoon styling, and WCAG AA contrast for every token pair used for text.
2. THE Showcase SHALL use a full-width layout: a full-bleed header bar, full-bleed page headers and section bands, and a content grid at least 80rem wide on large screens, so that no large empty side gutters remain at 1440 px.
3. THE Showcase SHALL have exactly four pages, Overview, Climate Gap Map, Variety Prediction and Trial Planner, at the routes `#/overview`, `#/map`, `#/prediction` and `#/planner`, and SHALL redirect the old hash routes `#/where` to `#/map`, `#/select` to `#/prediction`, `#/next` to `#/planner` and `#/methods` to `#/overview` or to the footer "Data and methods" anchor.
4. WHEN a page loads, THE Showcase SHALL open it with three labelled blocks, "The problem", "What this page answers" and "How to use it", written in plain language and using only terms defined in the page or behind an (i) popover.
5. THE Showcase SHALL show a "How we know" strip on each page with the key evidence points for that page, each taken from the exports or manifests, with the evidence label (retained or not evaluated) kept and allowed behind an (i) popover.
6. THE Pipeline SHALL move the methods, glossary, evidence register and photo credits to `docs/showcase_methods.md`, and THE Showcase SHALL keep a short "Data and methods" footer section with a link or summary of the methods, and SHALL keep the photo credits reachable from the site through a footer link or a credits block, listing every image from `web/public/img/credits.json` with author, licence and source link.
7. THE Pipeline SHALL export every county from `cb_2021_us_county_20m`, already downloaded, with no new download and no overwrite of the existing file, as simplified outlines with an `in_analysis` flag, and SHALL export a derived, simplified state-border layer, both through the export and manifest path and `scripts/build_showcase_data.py`.
8. THE Climate Gap Map SHALL draw all US counties as outlines with state borders, SHALL show the 997 analysis counties with their data, SHALL show non-analysis counties in light grey, and SHALL label them in the legend and tooltip as "Not in analysis (outside top 95% of production)" with no value invented for them.
9. THE Climate Gap Map SHALL provide a county search, a state zoom, a side-by-side or swipe compare of two scenarios, a rich hover tooltip and a county profile panel, all keyboard-operable, with every value read from the exports.
10. THE Showcase SHALL remove the childish illustrations (the pipeline, problem, why-it-matters and empty-state SVG components of Requirement 24.3) and SHALL use one consistent icon set and the existing local photographs instead, keeping meaningful alt text and the Requirement 24 image rules.
11. THE Showcase SHALL be usable at 375 px with no horizontal overflow, no clipped text, touch targets of at least 44 px, and the header navigation collapsing to a menu.
12. THE Showcase SHALL meet WCAG 2.1 AA on the four pages at 1440, 1280 and 375 px, including visible focus, keyboard operation, text alternatives for the map, reduced-motion support, and AA contrast for text over photographs, verified by an automated check.
13. THE Showcase SHALL keep every hard rule: no invented number (every number from exports or manifests), no ROI or dollar text, every cost labelled hypothetical, no G2F record-level data, the "Research project | U.S. maize case study" pill and the limitations visible on the landing, evidence labels kept, local only, no request to any host other than the local origin and the approved CARTO tile and style hosts, no code or asset copied from VulneraSafe AI, and nothing pushed or deployed.
14. THE Showcase checks SHALL be updated to the four pages, the redirects, the full-US outlines and the new interactions, SHALL keep the stat-card, legend and cross-page export equality tests and the InfoTip key test, and ALL existing pipeline tests (`pytest -q`) and `npm run check` SHALL stay green.

### Requirement 26: Showcase refinement and test robustness (M5e)

**User Story:** As a visitor and as the Project_Owner, I want a shorter, easier-to-scan Trial Planner, a baseline map that shows real spread instead of a mostly pale surface, a map that works well on a phone, and browser tests that run offline, fast and with visual checks, so that the Showcase reads as polished and its tests stay reliable.

After task 21 the Project_Owner reviewed the Showcase and asked to fix five weak points: (1) the Trial Planner page is very long and dense (about 8,700 px at 1440 px); (2) the baseline Climate Gap map is mostly pale because 947 of the 997 analysis counties have gap score 0, which is the data, so the fix is presentation only; (3) at 375 px the map is a small frame above a dense legend; (4) only about half of the screenshots were inspected closely; (5) the browser tests need internet and take about 13 minutes. This requirement extends Requirements 18, 23, 24 and 25 and removes none of their criteria. No export value, model or analysis changes.

#### Acceptance Criteria

1. THE Trial Planner SHALL group its content into section tabs (for example ranked locations, coverage gain, hypothetical costs, table and download) with a sticky sub-navigation that stays visible while scrolling, is keyboard-operable (arrow keys, Home and End, visible focus), exposes the tab semantics to assistive technology, keeps the active tab in the hash query so a tab can be deep-linked, and keeps every existing Planner panel, value and export-table row available.
2. THE Trial Planner SHALL meet a page-length target: at 1440 px no single tab SHALL be taller than about 3,500 px (the opener, `KpiStrip` and `HowWeKnow` included), and the checks SHALL measure the document height per tab and fail above the target.
3. THE Climate Gap Map SHALL open the baseline view on a measure that has spread across the analysis counties (coverage distance), SHALL keep gap score selectable, and WHEN gap score is selected SHALL show a note explaining that most analysis counties have a score of 0 because they are already covered by a trial site in the matched climate, with the counts read from the exports.
4. THE Climate Gap Map legend SHALL explain zero values: it SHALL show a separate "0 = covered" swatch (and the count of zero-score analysis counties read from the exports) next to the continuous scale, SHALL keep the "Not in analysis (outside top 95% of production)" entry, and SHALL keep the minimum and maximum equal to the plotted data range.
5. WHEN the viewport is 375 px wide, THE Climate Gap Map SHALL give the map a taller frame (at least 60 percent of the viewport height, and no less than 420 px), SHALL render the legend as a collapsible control that is collapsed by default, operable by keyboard and touch with a target of at least 44 px, and SHALL keep the attribution, the zoom controls and the county profile bottom sheet usable with no horizontal overflow.
6. THE Pipeline SHALL review ALL screenshots of the four pages at 1440, 1280 and 375 px (twelve views, plus each Planner tab and the map legend states), SHALL fix every defect found, and SHALL record in `docs/milestones/M5.md` (M5e section) the list of views inspected, the defects found and fixed, the effort hours, the checks passed or failed, and any "not executed" items.
7. THE Showcase checks SHALL add Playwright screenshot (visual-regression) checks for the four pages at 1440 px and 375 px, with committed baseline images, a fixed viewport, disabled animation, a stubbed basemap and a documented update procedure, and the checks SHALL fail on a pixel difference above a stated threshold.
8. THE default browser test run SHALL be offline and deterministic: it SHALL stub the CARTO style and tile hosts with a local fixture (a minimal style and blank tiles), SHALL send no request to any non-local host, and SHALL keep one opt-in live test, enabled only when the environment variable `LIVE_CARTO=1` is set, that loads the real CARTO style and tiles and checks attribution and the tile-failure fallback against the live hosts.
9. THE default browser test run SHALL finish well under the current 13 minutes (target: under 6 minutes on the development machine), SHALL use parallel Playwright workers where tests do not share state, and SHALL record the measured time before and after in the M5 report.
10. THE Showcase SHALL keep every hard rule (no invented number, every value from exports or manifests, no ROI or dollar text, costs labelled hypothetical, no G2F record-level data, evidence labels kept, local only, no request to any host other than the local origin and the approved CARTO tile and style hosts, nothing pushed or deployed), and ALL existing checks (`pytest -q`, `npm run check`, the export-equality tests, the InfoTip key test, axe A and AA, no overflow, the redirects) SHALL stay green.

### Requirement 27: Map no-data styling and remaining layout fixes (M5f)

**User Story:** As a visitor, I want counties with no data to look clearly different from counties with a low value, and I want the phone map, the county profile, the long pages, the leaderboard and the Planner tabs to fit their content, so that I never mistake "no data" for "low" and never scroll through empty space or sideways.

After task 23 the Project_Owner reviewed the Showcase and asked for two things. (A) Counties outside the analysis are drawn light grey, which looks too much like the pale colours of counties that have data, so they are to be drawn white (a shade of white such as #fbfbf9) with clearly visible thin outlines. (B) Five weak points left open by M5e are to be fixed: at 375 px the Climate Gap Map frame is taller than the lower-48 outline and leaves empty bands above and below; with a county profile open at 1440 px the profile is taller than the map beside it; Overview and Variety Prediction are still about 5,600 px tall at 1440 px; the Variety Prediction leaderboard table scrolls sideways inside its card at 375 px; and the Planner "Table and download" tab is 3,523 px tall against a 3,500 px target. Part (A) is done first, then part (B). This requirement extends Requirements 18, 23, 24, 25 and 26 and removes none of their criteria, except that it replaces the light-grey no-data colour of 25.8 with white. Presentation and tests only: no export, model or analysis change.

#### Acceptance Criteria

1. THE Climate Gap Map SHALL draw counties outside the analysis with a near-white fill (one design token, for example #fbfbf9, CIE L* of at least 97) and a thin outline (about 0.5 to 0.75 px) whose contrast against that fill is at least 3:1 (WCAG 1.4.11, non-text graphics), with an optional subtle hatch that is never the only cue, and SHALL NOT invent any value for these counties.
2. THE Climate Gap Map SHALL choose the lowest colour of the data ramp so that it differs from the no-data fill by a CIEDE2000 colour difference of at least 15 and a contrast ratio of at least 1.3:1, SHALL draw a zero-valued analysis county ("0 = covered") and the "no published value" colour so that each also differs from the no-data fill by a CIEDE2000 of at least 15, and SHALL keep the "no published value" colour distinct from the zero colour by a CIEDE2000 of at least 15; the measured values SHALL be asserted by a unit test and recorded in `docs/milestones/M5.md`.
3. THE legend swatch, tooltip, county profile wording, MapPanel and SVG fallback SHALL show non-analysis counties consistently: the same fill and outline read from the one design token (no remaining reference to the old grey value or token in the source or in the e2e checks) and the same wording "Not in analysis (outside top 95% of production)".
4. WHEN the viewport is 375 px wide, THE Climate Gap Map SHALL fit the lower-48 outline to the map frame so that the empty band above and below the outline is at most 5 percent of the frame height each, SHALL keep the frame at least 420 px tall, and SHALL keep the controls, attribution and legend button usable and the map readable.
5. WHEN a county profile is open at 1440 px, THE Climate Gap Map page SHALL make the profile no taller than the map frame beside it (a compact layout or an internally scrollable profile with a keyboard-focusable scroll area), with every profile value still reachable.
6. THE Overview and Variety Prediction pages SHALL each be at most about 4,000 px tall at 1440 px (tighter sections, tabs or collapsed detail), keeping every value, label and evidence label reachable, and the checks SHALL measure the document height per page and fail above 4,000 px.
7. THE Variety Prediction leaderboard SHALL render as stacked cards at 375 px, each card showing every column value of the table row, with no sideways scroll inside the card or the page (scrollWidth equal to clientWidth, verified by a check), and SHALL keep the table at larger widths.
8. THE Trial Planner SHALL keep every tab, including "Table and download" (3,523 px before this change), under 3,500 px at 1440 px, and the height check SHALL fail above 3,500 px with no tolerance; any tab that cannot meet it SHALL be recorded in the M5 report with its measured height.
9. THE Pipeline SHALL regenerate the eight visual baselines (four pages at 1440 and 375 px), SHALL review every changed image by eye before committing it, SHALL review all four pages at 1440, 1280 and 375 px (twelve views, plus the county profile open and the legend states), and SHALL record in `docs/milestones/M5.md` (M5f section) the views inspected, the defects found and fixed, the measured colour distances and heights, the effort hours, the checks passed or failed, and any "not executed" items.
10. THE Showcase SHALL keep every hard rule (no invented number, every value from exports, no ROI or dollar text, costs hypothetical, no G2F record-level data, evidence labels kept, local only, no request to any host other than the local origin and the approved CARTO hosts, which the default test run stubs, nothing pushed or deployed), and ALL existing checks (`pytest -q`, `npm run check`, export equality, the InfoTip key test, axe A and AA, no overflow, the redirects) SHALL stay green.
### Requirement 28: Product features and real-data layers (M5g)
**User Story:** As a visitor, I want the Showcase to lead with a plain count of new trial sites, show where U.S. maize is grown and what climate each county has now and later, let me compare two counties, take away a one-page report for a county, and guide me through the page on my first visit, so that it feels like a finished product and every number still comes from the exported data.
After task 25 the Project_Owner reviewed the finished Showcase and asked for product-feel additions: (1) lead the cost presentation with a count of new trial sites, keeping cost multipliers as an optional "what if" view; (2) more real-data layers (a "Where U.S. maize is grown" layer and a county climate profile); (3) a downloadable one-page county report; (4) a first-visit guided tour; (5) smaller polish (compare two counties, loading skeletons, a print stylesheet, a short FAQ and an About section). No real or proxy trial-cost data exists. The NASS land-rent proxy was NOT approved and needs a separate owner approval, so no dollar figure is added anywhere. This requirement extends Requirements 18, 23, 24, 25, 26 and 27 and removes none of their criteria.
#### Acceptance Criteria
1. THE Trial Planner SHALL lead its cost presentation with a count view, labelled "number of new trial sites", that is the default view, treats every new site as equal cost (a count, not a hypothetical dollar value), and shows only values read from the existing exports, such as the coverage after the first k selected counties derived from the `step` rows of `selected_counties.csv`; WHERE an existing allocation export already holds an equal-cost scenario, THE count view SHALL read it, and OTHERWISE it SHALL derive k and the coverage only from the existing exported rows and SHALL NOT invent any value.
2. THE Trial Planner SHALL keep the existing cost multipliers as an optional "what if" view that is off by default, whose every cost is labelled hypothetical, and SHALL NOT add any real or proxy cost data (including the NASS land-rent proxy, which needs a separate owner approval) and SHALL NOT show any dollar sign, dollar amount, ROI or return text anywhere in the Showcase, verified by the existing text check.
3. THE Climate Gap Map SHALL offer a "Where U.S. maize is grown" metric, read from `production_weight_normalized` in the observed county export, whose legend minimum and maximum equal the minimum and maximum of the plotted data, and WHERE the processed NASS data holds a mean annual production column THE metric SHALL also show it with the unit read from the data, and OTHERWISE SHALL use the weight only and say so in the legend note.
4. THE Pipeline SHALL build a NEW aggregate county-level export `county_climate_profile` from covariate data already computed in `data/processed`, through the existing path (`ExportWriter`, `Manifest`, `Run_Record`, `exports_index.json` and the validation in `scripts/build_showcase_data.py`), with the observed season climate (`tmax_mean`, `tmin_mean`, `precip_total`, `gdd_monthly_approx`) and the projected change for SSP245 and SSP585 (ensemble mean across the two models), units read from the data, one row per county, and no G2F record-level data; WHEN the needed covariate tables are not available in `data/processed`, THE task report SHALL say so and the Showcase SHALL show a "Not evaluated yet" state for that part instead of a value.
5. THE county panel SHALL show a climate profile section with the observed season climate next to the projected change for SSP245 and SSP585, where every displayed value, unit and label equals the `county_climate_profile` export (verified by a test against the file), with evidence labels kept and a "Not evaluated yet" state where the export has no row.
6. THE Showcase SHALL generate in the browser, from the already loaded exports and with no server and no new request, a one-page county report downloadable as CSV and containing the county name, state, FIPS, in-analysis flag, gap score, coverage distance, candidate rank, production weight, climate profile, evidence labels, run ids, sources and limitations, where every CSV value equals the corresponding export value (verified by a test) and a county that is not in the analysis shows "Not in analysis (outside top 95% of production)" with no value invented.
7. THE county report SHALL also be available as a print-styled HTML page (or PDF) with the same content as the CSV, the limitations visible, one A4 or Letter page, and no external request.
8. THE Showcase SHALL show a first-visit guided tour of 3 to 4 steps pointing at the map, the scenario switch, the metric switch and the Trial Planner, that is dismissible, stores its state under exactly one localStorage key, can be replayed from the footer or the header, is fully keyboard-operable (Tab, Enter, Escape, visible focus, focus returned on close), uses accessible dialog semantics, and respects `prefers-reduced-motion`, and the offline test run SHALL start with the tour dismissed so existing checks and baselines are unaffected.
9. THE county panel SHALL let the visitor compare two counties side by side, with every compared value read from the exports, keyboard operable, usable at 375 px (stacked), and with a way to clear the comparison.
10. THE Showcase SHALL replace every bare "Loading" text with a loading skeleton that is hidden from assistive technology or announced once, respects reduced motion, and causes no layout shift above the existing thresholds, verified by a check that no bare "Loading" text remains in the source or the rendered pages.
11. THE Showcase SHALL provide a print stylesheet for the four pages that hides the navigation, controls, tour and map interaction chrome, keeps the headings, values, evidence labels and limitations, and avoids breaking cards across pages, verified by a print-media check.
12. THE Showcase SHALL provide a short FAQ and an About section reachable from the footer (a section or dialog on the Overview, or a small fifth route with redirects and updated navigation tests), using only text already in the project docs and no personal data beyond the Project_Owner name and Cornell already shown.
13. THE implementation SHALL follow these process rules: (a) `docs/TASK_TRACKER.md` is never rewritten wholesale or regenerated by a script that overwrites it, and exactly one row is added or updated by a precise single-line edit, after which the row count and the unique IDs are verified; (b) nothing under `.kiro/specs/` is deleted, moved or overwritten; (c) all edits are UTF-8-safe (the © in `MapPanel.tsx` was corrupted once, so check it after edits); (d) no PowerShell Format-* cmdlets are used.
14. THE Showcase SHALL keep every hard rule (no invented number, every value from exports or manifests, no ROI or dollar text, costs labelled hypothetical, no G2F record-level data, evidence labels kept, the "Research project | U.S. maize case study" pill and the limitations visible on the landing, local only, accessibility AA, no request to any host other than the local origin and the approved CARTO tile and style hosts, no new external host, offline default tests, nothing pushed or deployed), and ALL existing checks (`pytest -q`, `npm run check`, the export-equality tests, the InfoTip key test, axe A and AA, no overflow, the redirects, the visual baselines after review) SHALL stay green.
