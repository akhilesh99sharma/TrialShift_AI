# Requirements Document

## Introduction

This spec implements the owner-approved response to the independent review of TrialShift AI dated 2026-12-20. The review is in `E:\for_Akhilesh\TrialShift_review\`. Its primary guide is `KIRO_BRIEF.md` (sections A to E). The roadmap is `SITE_AND_STARTUP_PLAN.md`. The project's own independent check is `VERIFICATION_REPORT.md` (local revision `2cfa3df`). That report reproduced both reviewer scripts exactly and recorded 45 CONFIRMED, 2 DISPUTED and 1 UNVERIFIABLE claims. These requirements follow the report wherever it differs from the brief.

Revision notes 2026-12-20: the Project_Owner approved the design and accepted wording changes to criteria 3.7, 5.3, 5.6, 9.5 and 9.8.

The revision has five phases. Phases 1 and 2 are authorized for execution now. Phases 3, 4 and 5 are authorized but execution is deferred until the Project_Owner reviews the result of Phase 2.

| Phase | Name | Effort (hours) | Execution status |
|---|---|---|---|
| 1 | Scientific and technical corrections | 10 to 14 | Authorized, execute now |
| 2 | Professional website redesign | 16 to 24 | Authorized, execute now |
| 3 | Strengthen the research | 20 to 30 | Authorized, execution deferred until owner review after Phase 2 |
| 4 | Manuscript improvement | 10 to 14 | Authorized, execution deferred until owner review after Phase 2 |
| 5 | Advanced site selection and startup pilot | 15 to 25 | Authorized, execution deferred until owner review after Phase 2 |

The total planning envelope is 70 to 105 hours.

Standing rules for every requirement:

- Nothing is published, deployed or pushed. The repository keeps no remote that this spec writes to.
- Original runs, exports, manifests and Run_Records are preserved. Every new analysis gets a new run ID and a new output location.
- The four hash routes `#/overview`, `#/map`, `#/prediction` and `#/planner`, their aliases, the static GitHub Pages model, the hidden-label safeguards and the 2024 label exclusion stay in force.
- No number, reference, customer, site or site-suitability statement is invented. Every number comes from an export, a manifest or code run on verified data.
- Commercial extensions stay separate from the academic study.
- No exact private location, farm or partner datum appears on the public site, in the public repository, in logs or in link query strings.
- Cornell IP, data licences and privacy rules apply to every data source and every partner input.
- The manuscript stays local and gitignored.
- The old spec `.kiro/specs/trialshift-ai/` is not edited. Where this spec changes an old requirement, the change is listed in "Superseded requirements".

## Glossary

- **Project_Owner**: Akhilesh Sharma, who approves Decision_Gates and reviews each phase.
- **Showcase**: The static React, Vite, TypeScript site in `web/`, built from precomputed exports.
- **Landing_Route**: The Showcase route `#/overview` opened at the site root with no query.
- **Tour**: The optional guided walkthrough in `web/src/ui/tour/Tour.tsx`.
- **Planner**: The Showcase route `#/planner` ("Trial planner").
- **Climate_Map**: The Showcase route `#/map` ("Climate map").
- **Benchmark_Page**: The Showcase route `#/prediction`, labelled "Yield benchmark" in navigation.
- **Methods_View**: The focused view opened at `#/overview#data-and-methods`, reached through the navigation item "Methods" and the alias `#/methods`.
- **Navigation**: The five items Overview, Climate map, Trial planner, Yield benchmark and Methods, in that order.
- **Hash_Alias**: An old hash route that redirects to a current route (`#/where`, `#/select`, `#/next`, `#/methods`, and the existing FAQ, About, credit and county aliases).
- **Matched_Budget_Result**: A row of `outputs/allocation/matched_budget_comparison.csv` for one pathway, cost assumption and budget.
- **Equal_Cost_Experiment**: A new allocation run with unit costs, exactly k distinct sites for every comparator and at least 100 seeded random draws per setting.
- **Count_Mode**: The Planner view keyed by number of new sites k, available only after Equal_Cost_Experiment exports validate.
- **Result_Key**: The tuple (run, mode, pathway, cost assumption, budget or count, strategy) that identifies one exported planner value.
- **Keyed_Lookup**: The function that returns an exported value by Result_Key and never by row position.
- **Own_Gap**: A county's own coverage gap, meaning its distance to the nearest trial climate above the cutoff.
- **Marginal_Contribution**: The additional coverage a selected county provides to other counties.
- **Weighted_Share**: The share of study-area maize production in counties above the climate-distance cutoff, using 1995 to 2014 production weights.
- **Revision_Run**: A new pipeline run created by this spec, with its own run ID and output directory under `outputs/revision/`.
- **Revision_Tracker**: The set of appended rows in `docs/TASK_TRACKER.md` and `docs/decision_log.md` that record this spec's work.
- **Evidence_Label**: One of OBSERVED, PROJECTED, PREDICTED, SIMULATED, ILLUSTRATIVE, as defined in the old spec.
- **Manifest / Run_Record / Decision_Gate / Decision_Log**: As defined in the old spec Glossary.
- **Manuscript_Builder**: `manuscript/build_manuscript.py` with `manuscript/make_figures.py` and `manuscript/manuscript_template.md`.
- **Traceability_Table**: `manuscript/traceability.csv`.
- **Site_Screening_Module**: The Phase 5 code that scores agricultural zones and candidate fields.
- **Zone**: A group of adjoining cropland areas with similar historical growing conditions and soil properties, with its own ID separate from any target county ID.
- **Pilot_Region**: The one region used for Phase 5 evaluation. The existing study contains 15 New York counties, which is the default candidate.
- **Private_Planning_Tool**: The offline local workflow that imports a coordinator's site CSV. It is never part of the public site.
- **Fictional_Fixture**: Synthetic sites and fields labelled as examples, used for all Phase 5 prototyping.
- **Pilot_Evidence**: Interview notes, partner data and site lists. It is never committed to the repository.

## Decision gates satisfied by this spec

The Project_Owner approved the following gates on 2026-12-20. Each is recorded in `docs/decision_log.md` by appending a row.

| Gate | Date | Scope of approval | Limit |
|---|---|---|---|
| `revision-phase3-compute-increase` | 2026-12-20 | Repeated grouped folds and rolling years 2021 to 2023 in Phase 3, about 2 to 4 times the prediction compute of the original run | A projected increase above 4 times the original prediction compute raises a new gate |
| `revision-phase5-public-data-evaluation` | 2026-12-20 | Evaluation of USDA Cropland Data Layer, USDA Crop Sequence Boundaries, NRCS SSURGO and Census Places for one Pilot_Region | Each source is still verified under the data-provenance steering, and a download above the 5 GB storage threshold or an unknown size still raises a gate. Partner data, commercialization and any public release stay pending. |

Not approved by these gates, so still pending: acquiring partner or private data, interviews that involve named people, any commercial use, public deployment, any push to a remote, and any release of Cornell-owned material.

## Superseded requirements

The old spec stays unedited. The requirements below replace the listed old requirements where they conflict. Where an old requirement is not listed, it stays in force.

| Old requirement | Old behaviour | Replaced by |
|---|---|---|
| 28.8 (first-visit guided tour, the offline run starts with the tour dismissed) | Tour opens automatically on first visit | Requirement 1 (no automatic start, explicit "Take a tour" action, tests that do not preseed the tour key) |
| 17.6 and 25.3 (exactly five routes, then exactly four pages with a Methods route or footer anchor) | Page structure and navigation | Requirement 21 (four hash routes, five Navigation items, Methods_View as an anchor of `#/overview`) |
| 17.7, 23.1, 23.2, 23.3 and 24.1 (landing with stat cards, three-step story, call-to-action buttons, photo-led hero) | Landing content | Requirements 14 and 15 (short introduction, one photograph, one primary action, five source explanations, no stat cards) |
| 17.8 (Overview shows key findings, objectives, proposed versus completed) | Overview content | Requirements 16 and 17 (content moves to the tools and the Methods_View) |
| 25.4 (every page opens with three labelled blocks) | Repeated page introductions | Requirements 18 and 22 (one question, one short instruction, controls, primary result) |
| 25.5 (a "How we know" strip on each page) | Repeated evidence strip | Requirements 17 and 19 (evidence moves to the Methods_View, material limits stay beside the result they qualify) |
| 25.6 and 28.12 (FAQ and About on the Overview) | FAQ and About placement | Requirement 19 (FAQ, About, credits, citation and glossary move to the Methods_View) |
| 26.6 and 27.6 (Overview and Variety Prediction at most 4,000 px at 1440 px) | Page height targets | Requirement 20 (Landing_Route about two phone screens at 390 px, tool pages show one primary presentation of each number) |
| 24.3, 25.10, 23.12 and 24.10 (illustrations, methods pipeline and about section on pages) | Decorative and explanatory sections | Requirements 16 and 19 |
| 25.3 (the old redirect `#/methods` to `#/overview` or the footer anchor) | Methods redirect | Requirement 21 (alias target is `#/overview#data-and-methods`) |
| 28.1 (Count_Mode is the default Planner view and treats every site as equal cost using rows from the budget simulation) | Count-mode default and wording | Requirements 4, 5 and 6 (matched-budget default, Count_Mode only after validated Equal_Cost_Experiment exports) |
| 28.2 (cost multipliers are an optional off-by-default what-if view) | Cost view placement | Requirement 4 (cost assumption is a named setting on the default matched-budget view, varying costs are an advanced option) |
| 17.2, 25.13 and footer text "Local research demo. Nothing is published or deployed." | Footer statement | Requirement 13 (footer reads "Public research prototype · Precomputed results · U.S. maize case study.") |
| 25.1 and 25.8 gap-map legend notes that describe "0 = covered" and the baseline map choices | Map copy | Requirement 11 (kept, with model range already shown and the two means added) |
| 21.8 (write no manuscript text) | Manuscript prohibition | Requirements 35 to 39 (the manuscript is revised locally in Phase 4, never published) |
| 12.x and 14.x budget grid and Decision_Unit | Allocation grid | Kept. Requirement 6 adds a separate unit-cost Equal_Cost_Experiment and never alters the original grid. |
| 18.x and 26.8 (test runs and visual baselines for the old layout) | Existing e2e and visual tests | Requirement 26 (tests are updated to assert the new design, and the old layout assertions are removed with a Decision_Log row) |
| `scope-boundaries.md` exclusion "customer integrations" and "live commercial software" | Scope boundary | Not changed. Phase 5 is an offline, private, fixture-based pilot design. It builds no customer integration and no live service. |

## Requirements

## Part A: Cross-cutting process (all phases)

### Requirement 1: Guided tour on request only (Phase 1)

**User Story:** As a visitor, I want to land on the page I asked for and start a tour only when I choose to, so that the tour never hides or moves the content I came to see.

Source: KIRO_BRIEF A1. The verification report confirmed the auto-start, the redirect to `#/map` and the `inert` page behind the dialog. It left the 390 px obstruction UNVERIFIABLE and showed that the tour already restores the hash and query on close but not the scroll position.

#### Acceptance Criteria

1. WHEN the Showcase loads and the Tour storage key `trialshift.tour.v1` is absent, THE Tour SHALL remain closed.
2. THE Showcase SHALL provide a "Take a tour" control in the header or footer that opens the Tour on activation.
3. WHILE the Tour is open, THE Tour SHALL leave the location hash unchanged by step transitions unless the visitor chose a step that names another route.
4. WHILE the Tour is open on a viewport of 390 px width, THE Tour dialog SHALL cover no part of the element that the current step describes, verified by comparing bounding boxes in a browser test.
5. WHEN the Tour closes, THE Tour SHALL restore the starting hash including the query string, the scroll position and the keyboard focus on the control that opened it.
6. IF reading or writing `localStorage` throws, THEN THE Tour SHALL stay closed on load and the "Take a tour" control SHALL still open the Tour using in-memory state.
7. WHEN the Showcase is opened directly at `#/overview`, `#/planner?tab=past`, `#/prediction` or `#/map?scenario=ssp245&county=19169`, THE Showcase SHALL show the requested route with the requested query and focus, with no dialog opened.
8. THE browser tests SHALL cover empty storage, blocked storage, a repeat visit and each direct entry in criterion 7, and the default run SHALL NOT preseed the Tour storage key.
9. THE Tour steps SHALL refer only to controls that exist in the new Navigation and tool pages.

### Requirement 2: Implementation tracker and decision log (all phases)

**User Story:** As the Project_Owner, I want every step of this revision recorded safely, so that the tracker is never overwritten again and every decision can be audited.

`docs/TASK_TRACKER.md` was overwritten twice before. This requirement extends old requirement 28.13(a).

#### Acceptance Criteria

1. WHEN a work item of this spec starts, completes or changes status, THE Pipeline SHALL append exactly one row to `docs/TASK_TRACKER.md` under a section headed "trialshift-revision" that is itself appended once.
2. THE Pipeline SHALL NOT write `docs/TASK_TRACKER.md` with a whole-file write, a regeneration script or a template rewrite, and SHALL use an append or a single-line replacement only.
3. WHEN a tracker row is written, THE Pipeline SHALL verify that the file's prior rows are byte-identical, that the row count rose by exactly one for an append, and that all task IDs are unique.
4. THE Pipeline SHALL copy `docs/TASK_TRACKER.md` and `docs/decision_log.md` to a timestamped backup outside the repository before the first revision edit, and SHALL record the backup path in the first appended row.
5. WHEN a decision, assumption or gate outcome arises, THE Pipeline SHALL append one row to `docs/decision_log.md` with an ISO 8601 date, the choice, the alternatives, the rationale and a review status, using IDs that continue the existing sequence.
6. THE Pipeline SHALL record the two gates in the section "Decision gates satisfied by this spec" in the Decision_Log with date 2026-12-20 and status approved.
7. THE Pipeline SHALL classify every revision work item exactly once as REQUIRED, OPTIONAL or DEFERRED and assign it to one phase, and SHALL tag Phase 3, 4 and 5 items "authorized, execution deferred until owner review after Phase 2" until the Project_Owner lifts the deferral in the Decision_Log.
8. THE Pipeline SHALL record actual hours per phase in the tracker and, WHEN cumulative effort reaches 84 hours, SHALL add an overrun-risk statement to the next report.
9. THE Pipeline SHALL NOT delete, move or overwrite any file under `.kiro/specs/trialshift-ai/`.
10. THE Pipeline SHALL write every edit as UTF-8 and SHALL check the character © in `MapPanel.tsx` after each edit to that file.

### Requirement 3: Hard rules and run isolation (all phases)

**User Story:** As the Project_Owner, I want original results and private boundaries protected, so that the revision cannot damage published evidence or release anything.

#### Acceptance Criteria

1. THE Pipeline SHALL write every new analysis to `outputs/revision/{run_id}/` with its own run ID, Manifest and Run_Record, and SHALL leave every file of the original runs byte-identical, verified by comparing sha256 before and after.
2. IF a write targets an existing original run file, THEN THE Pipeline SHALL refuse the write and name the file.
3. THE Pipeline SHALL NOT add a git remote, push, deploy, publish, select a licence or release a model, and SHALL prepare deployment or CI configuration without executing it.
4. THE Pipeline SHALL read no hidden-label file and SHALL keep the 2024 label exclusion in every new split and metric.
5. THE Pipeline SHALL label every new result with an Evidence_Label and SHALL keep negative results unchanged in the reports.
6. IF a new analysis cannot proceed because a data or approval dependency is missing, THEN THE Pipeline SHALL mark that item "pending" with the reason in the tracker and SHALL continue independent work.
7. THE Showcase SHALL contain no exact private location, partner datum, farm coordinate or personal contact, and a build check SHALL fail on any field name from a denylist, any Fictional_Fixture coordinate or any Manifest flagged `private: true` in `web/public/data/`.
8. THE Pipeline SHALL write the manuscript only under `manuscript/`, which stays gitignored, and a check SHALL fail if any manuscript file is tracked by git.
9. THE Pipeline SHALL separate commercial extensions from the academic study by placing them in files and sections that the manuscript and the public Showcase do not read.

## Part B: Phase 1, Scientific and technical corrections (10 to 14 hours, execute now)

### Requirement 4: Matched-budget Planner default (Phase 1)

**User Story:** As a trial coordinator, I want the Planner to open on one clearly named comparison, so that I can read the result without guessing which budget and cost assumption it uses.

Source: KIRO_BRIEF A2 items 1 and 3. The verification report confirmed 39.60% greedy against 19.26% mean random at SSP2-4.5, medium cost, budget 20, with 10 selections and spend 20.0.

#### Acceptance Criteria

1. WHEN the Planner loads with no query, THE Planner SHALL select pathway SSP2-4.5, the medium cost assumption and budget 20.
2. THE Planner SHALL read the cards, chart, map, table and download from one Matched_Budget_Result, and a browser test SHALL assert that all five show the same pathway, cost assumption and budget.
3. THE Planner SHALL display the actual spend and the number of selected counties from the Matched_Budget_Result.
4. THE Planner SHALL display weighted climate distance reduction as a percentage of that pathway's starting distance, with one plain-language sentence that names the denominator.
5. THE Planner SHALL display the greedy and random-mean values of the selected Matched_Budget_Result, and a test SHALL assert that the displayed values equal the exported values at the default setting.
6. THE Planner SHALL remove the planner comparison "50.3% vs 31.1%" and the `budgetCompare` helper in `web/src/pages/overview/derive.ts`, because that figure averages three cost cells at the top budget.
7. WHEN the visitor changes pathway, cost assumption or budget, THE Planner SHALL show the Matched_Budget_Result for that exact combination and SHALL label the cost assumption "hypothetical".
8. WHERE the visitor opens the advanced option, THE Planner SHALL allow varying costs across the exported cost assumptions.

### Requirement 5: Count-mode labelling and gap concepts (Phase 1)

**User Story:** As a trial coordinator, I want the Planner to say exactly what each number means, so that I never read a cost-weighted selection as an equal-cost one.

Source: KIRO_BRIEF A2 items 1 and 4. The verification report found the count view mislabeled rather than materially wrong: at default k = 5 the selections are identical, at k = 10 they share 9 of 10 counties in both pathways, and at k = 20 they share 18 of 20.

#### Acceptance Criteria

1. WHILE no validated Equal_Cost_Experiment export exists, THE Planner SHALL NOT offer Count_Mode.
2. THE Showcase source SHALL contain no text "Every site counts the same" and no glossary entry that makes that claim, verified by a source check.
3. THE comment at `web/src/pages/next/countView.ts` line 45, or its successor in `countMode.ts`, SHALL state that the greedy order is identical across cost cells only because costs scale uniformly, and that the 1.5 times multiplier for states without a trial changes the order.
4. THE Planner SHALL explain the 1.5 times multiplier for counties in states without a recorded trial, and the Planner SHALL state that "trial states" come from the nearest trial point to each county centroid.
5. THE Planner SHALL present Own_Gap and Marginal_Contribution as separate labelled concepts, and SHALL give the count of counties eligible (997), the count flagged in at least one projection (201) and the count flagged in all four model and pathway combinations (78), each read from exports.
6. WHEN the first selected county is shown, THE Planner SHALL show its Marginal_Contribution and the climates it helps cover, read from the exported selection steps and the first-pick beneficiaries export.

### Requirement 6: Equal-cost experiment (Phase 1)

**User Story:** As a researcher, I want a true equal-cost comparison with exactly k sites for every method, so that the count view rests on its own evidence.

Source: KIRO_BRIEF A2 item 2.

#### Acceptance Criteria

1. THE Allocation_Module SHALL run an Equal_Cost_Experiment in `src/trialshift/allocation/forward.py` with unit costs, the same Candidate_Pool, the same weights and the same objective as the original run.
2. THE Allocation_Module SHALL evaluate k values 1, 2, 5, 10, 20 and 40, and SHALL record any k that cannot be met with the reason.
3. THE Allocation_Module SHALL give every comparator exactly k distinct sites at each k.
4. THE Allocation_Module SHALL run the random comparator for at least 100 seeded draws per setting, with the seed and draw count read from `configs/allocation.yaml`.
5. THE Allocation_Module SHALL include greedy, random and stratified comparators for both pathways.
6. THE Allocation_Module SHALL export the greedy selection order, the marginal gain per step, the random mean, the 5th and 95th percentiles, and the counts, each with a Manifest and the label SIMULATED.
7. THE Allocation_Module SHALL write the export to a new Revision_Run and SHALL leave the original budget-grid exports unchanged.
8. THE Allocation_Module SHALL report, as a consistency check and not as an assertion, the county overlap between each equal-cost greedy set and the displayed low-cost set at k = 5, 10 and 20.
9. WHEN the export validates against its Manifest, THE Planner SHALL offer Count_Mode and SHALL label it "equal cost, unit cost per site".
10. WHILE Count_Mode is active, THE Planner SHALL show a value for greedy, random and stratified at every k in the export, and WHERE a value is absent THE Planner SHALL show "Not evaluated yet" with the reason.

### Requirement 7: Keyed lookup and data-integrity tests (Phase 1)

**User Story:** As a maintainer, I want exported values found by key and not by row position, so that reordering or truncating an export can never change a displayed number.

Source: KIRO_BRIEF A2 acceptance test.

#### Acceptance Criteria

1. THE Keyed_Lookup SHALL return a value by Result_Key and SHALL NOT depend on row order.
2. IF an export contains two rows with the same Result_Key, THEN THE Keyed_Lookup SHALL reject the export and name the key.
3. IF a requested Result_Key has no row, THEN THE Keyed_Lookup SHALL return "not evaluated" and SHALL NOT return zero or a neighbouring row.
4. IF a row's run, pathway or cost assumption does not match its Manifest, THEN THE Keyed_Lookup SHALL reject the row and name the mismatch.
5. WHEN a fixture export is reordered, THE Keyed_Lookup SHALL return identical values for every Result_Key.
6. THE test suite SHALL include a fixture in which an expensive candidate loses under cost weighting and wins under unit costs, and a test SHALL assert the two selections differ.
7. THE test suite SHALL include a fixture with truly missing data and SHALL assert that the Planner shows "Not evaluated yet" for it.

### Requirement 8: Benchmark population alignment (Phase 1)

**User Story:** As a reader of the Yield benchmark, I want each number to describe the population it was scored on, so that plots and hybrids are counted from the same split.

Source: KIRO_BRIEF A3. The verification report confirmed that the page pairs 35,808 scored plots with 4,615 hybrids taken from the first split.

#### Acceptance Criteria

1. THE Benchmark_Page SHALL drive every top card, count and table from the selected task and partition, using the matching task entry in `split_metadata.json` or an equivalent validated source.
2. THE Benchmark_Page SHALL show for the primary task the full holdout (plots, hybrids, environments) and the evaluated previously observed hybrids, and for the 2023 task the same two populations, each read from `split_metadata.json`.
3. WHEN the visitor selects the 2023 task, THE Benchmark_Page SHALL replace every count, including "Hybrids in test", with the 2023 values.
4. A test SHALL fail if any card count comes from the first split while a different split is selected.
5. THE Benchmark_Page SHALL keep the unseen-hybrid task visibly marked "Not evaluated yet".

### Requirement 9: Benchmark model roles and honest comparisons (Phase 1)

**User Story:** As a breeder, I want the benchmark to say which models actually beat the baseline, so that small margins are not read as improvements.

Source: KIRO_BRIEF A3. The verification report confirmed ridge 2.3920, environment-only 2.3862, genomic ridge 2.3995 and HGB 2.4437 on primary MAE, and 2023 values of 2.310 and 2.160 for the two full models against 2.451 for ridge.

#### Acceptance Criteria

1. THE Benchmark_Page SHALL carry the navigation label "Yield benchmark" and SHALL lead with the question "Which models generalize to held-out trials?".
2. THE Benchmark_Page SHALL compare every model to the same baseline at the same displayed precision.
3. THE Benchmark_Page SHALL label each model's role (baseline, ablation, full genotype-plus-environment model).
4. THE Benchmark_Page SHALL state, derived from the exported metrics, whether each full genotype-plus-environment model has lower primary MAE than ridge, and WHEN neither does THE text SHALL say that neither full model beat ridge on primary plot MAE.
5. THE Benchmark_Page SHALL NOT present the environment-only model as an improvement over ridge and SHALL state that their 0.006 Mg/ha difference is not claimed as an improvement and that no paired uncertainty has been computed yet (see Requirement 31).
6. WHEN the primary result is shown, THE Benchmark_Page SHALL show beside it that both full models beat ridge on the 2023 holdout, with the values read from the metrics export.
7. THE Benchmark_Page SHALL keep the warning that realized-season weather features are not available before planting.
8. THE statements in criteria 4 to 6 SHALL be generated by a pure function of the exported metrics and verified against the real exports by `npm run check`, and a test SHALL fail if the generated text contradicts the exported values.

### Requirement 10: Baseline and share wording (Phase 1)

**User Story:** As a reader, I want the percentages explained with their denominators, so that a designed 5% frequency is not confused with a production share.

Source: KIRO_BRIEF A4 first bullet. The verification report confirmed 50 of 997 counties (0.05015) and a historical Weighted_Share of 2.77%.

#### Acceptance Criteria

1. THE Landing_Route and the tool pages SHALL NOT describe the weighted 2.8% as "set by design".
2. THE Showcase SHALL describe the percentile as setting the unweighted share of counties near 5%, with the count 50 of 997 read from `summary_metrics.json`.
3. THE Showcase SHALL label the Weighted_Share "Share of study-area maize production in counties above the climate distance cutoff".
4. THE Showcase SHALL state that weights use 1995 to 2014 production and that future percentages are exposure under fixed weights and not an estimate of lost yield.
5. A source check SHALL fail if the string "set by design" appears next to a weighted percentage.

### Requirement 11: Map shares and model agreement (Phase 1)

**User Story:** As a coordinator, I want the map to show whether the climate models agree and what the headline shares are, so that a single number is not read without its range.

Source: KIRO_BRIEF A4 second bullet, adjusted by VERIFICATION_REPORT: the map already shows the per-model range (5.3% to 8.7% and 6.1% to 10.1%), so only the two means are missing.

#### Acceptance Criteria

1. THE Climate_Map SHALL keep the existing display of the range across climate models and SHALL NOT duplicate it.
2. THE Climate_Map SHALL add the two projected means, 7.0% for SSP2-4.5 and 8.1% for SSP5-8.5, and the historical 2.8%, each read from `summary_metrics.json`.
3. THE Climate_Map SHALL explain that a county flagged by one model counts as 0.5 in the ensemble map, and that the ensemble map therefore averages the per-model flags and does not flag the mean climate.
4. WHEN two scenario maps are shown together, THE Climate_Map SHALL use one colour scale for both and SHALL state that scale.
5. THE Climate_Map SHALL explain what white areas mean.
6. THE Climate_Map SHALL pair each pathway name with its SSP code.

### Requirement 12: Time-horizon label (Phase 1)

**User Story:** As a trial coordinator, I want the Planner to say which time horizon it simulates, so that a mid-century network is never read as next-season field placement.

Source: SITE_AND_STARTUP_PLAN §1. The verification report confirmed that `build_pathway` passes the same projected array as candidates and targets (`forward.py:81-82`).

#### Acceptance Criteria

1. THE Planner SHALL label the existing allocation "Simulation of a 2041 to 2060 network" wherever a result is shown.
2. THE Planner SHALL state that each candidate county is represented by its projected mid-century climate and that the result is not a recommendation for next-season field placement.
3. THE Planner SHALL show the period and the hypothetical cost assumption beside every selection list and every download.
4. THE Planner SHALL keep the existing results unchanged.
5. THE README and `docs/methodology.md` SHALL state the same time-horizon statement.

### Requirement 13: Footer text and stale statements (Phase 1)

**User Story:** As the Project_Owner, I want the footer and project documents to describe the current status accurately, so that no stale statement contradicts the Showcase.

Source: KIRO_BRIEF A4 third bullet. The verification report located the stale polygon statement in `outputs/climate_gap/limitations.md`, `methodology_metadata.json` and `*.manifest.json`, and the stale "local only" wording in `README.md`.

#### Acceptance Criteria

1. THE Showcase footer SHALL read exactly "Public research prototype · Precomputed results · U.S. maize case study." and SHALL no longer contain "Nothing is published or deployed".
2. THE Pipeline SHALL correct the stale "local only" statement in `README.md`.
3. THE Pipeline SHALL leave every archived run record, manifest and `methodology_metadata.json` unchanged.
4. THE Showcase SHALL show a current display note wherever historical metadata still says that county polygons are unavailable, and the note SHALL state that county polygons are now provided.
5. THE Showcase SHALL keep the underlying source IDs reachable in the Methods_View, and SHALL remove raw file names and run IDs from hero banners and repeated card footers.
6. THE Showcase SHALL keep concise Evidence_Labels, hypothetical cost labels and feasibility limits beside the result they qualify.

## Part C: Phase 2, Professional website redesign (16 to 24 hours, execute now)

### Requirement 14: Landing introduction (Phase 2)

**User Story:** As a first-time visitor, I want to understand the problem in 30 seconds, so that I know why corn trials matter and where to go next.

Source: KIRO_BRIEF B1 and the target design `homepage.html`, `new1390.png` and `new390.png`.

#### Acceptance Criteria

1. THE Landing_Route SHALL contain one visible H1, one primary task link "Explore the climate map →", one field photograph with a short credit, two paragraphs of introduction, a source section and a short footer.
2. THE Landing_Route SHALL use the headline "Will today's corn trials reflect tomorrow's climate?" and the introductory text of KIRO_BRIEF B1, edited only to correct facts.
3. THE Landing_Route SHALL generate the county count and the study period from a small validated summary at build time, and SHALL fail the build if the summary is missing or invalid.
4. THE Landing_Route SHALL use "corn" in the introduction and SHALL define "maize" as the same crop at its first use in technical material.
5. THE Landing_Route SHALL keep a one-line scope note that states "Research project, U.S. maize case study" with a link to the limitations.
6. THE Landing_Route SHALL contain no map, scenario switch, performance score, decision control, repeated summary, statistic card or automatically opened dialog.
7. THE Landing_Route footer SHALL name Akhilesh Sharma, Cornell University and the Semlitz Family Sustainability Fellowship, and SHALL link to the project code, the Methods_View and the credits.
8. THE Landing_Route SHALL use the credited Iowa field photograph, the ivory background, forest-green type and the field-row mark of the target design.

### Requirement 15: Landing source section (Phase 2)

**User Story:** As a visitor, I want to see where the data come from in plain language, so that I can judge the evidence.

#### Acceptance Criteria

1. THE Landing_Route SHALL list exactly five sources: Genomes to Fields, Daymet, LOCA2, USDA NASS and U.S. Census Bureau, each with the sentence of KIRO_BRIEF B1.
2. THE Landing_Route SHALL make each source name a link to its entry in the Methods_View.
3. WHERE a source has an official page or dataset DOI that was verified under the data-provenance steering, THE Methods_View entry SHALL link to it with the verification date.
4. WHERE an official link is not verified, THE Methods_View entry SHALL say "link not yet verified" and SHALL NOT show an invented URL.
5. WHEN the viewport is 390 px wide, THE Landing_Route SHALL show the five sources as one stacked list.

### Requirement 16: Removals and lazy loading (Phase 2)

**User Story:** As a visitor on a slow connection, I want the landing page to load only what it needs, so that the introduction appears quickly.

Source: KIRO_BRIEF B2 and B4.

#### Acceptance Criteria

1. THE Landing_Route SHALL NOT render ProblemCards, KpiStrip, PlatformSection, insight tabs, FindingsSection, a map preview, CtaBand, WhoBand or FaqAbout.
2. THE Landing_Route SHALL NOT import the full map, the chart library or the export hooks of other routes, and a bundle check SHALL fail if the Landing_Route chunk includes them.
3. WHEN the Landing_Route loads, THE Showcase SHALL request no map tile, no full county file and no prediction CSV, and a browser test SHALL record the network log and fail on any such request.
4. THE Showcase SHALL remove unused components only after a repository search shows that no other route imports them.
5. THE Showcase SHALL lazy-load the full map and the charts by route.
6. THE Showcase SHALL hide nothing with CSS that should be absent from the bundle.

### Requirement 17: Content moved off the old Overview (Phase 2)

**User Story:** As a maintainer, I want every removed Overview section to have a defined new home or a defined removal, so that no content is lost by accident.

#### Acceptance Criteria

1. THE Pipeline SHALL record in the tracker, for each section removed from the old Overview, whether it was deleted or moved and its destination.
2. THE Pipeline SHALL move the long shared background, the technical glossary, the source lists, the export metadata, the photo register, the citation and the general FAQ to the Methods_View.
3. THE Pipeline SHALL keep source links and material limitations beside the result they qualify.
4. THE Pipeline SHALL preserve all credits and Evidence_Labels.
5. THE Showcase SHALL show key findings only on the tool page where the finding is computed.

### Requirement 18: Simplified tool pages (Phase 2)

**User Story:** As a coordinator, I want each tool page to start with one question and the controls that answer it, so that I do not read a wall of explanation first.

Source: KIRO_BRIEF B2 and B3.

#### Acceptance Criteria

1. THE Climate_Map, Planner and Benchmark_Page SHALL each replace the oversized PageHero, the repeated three-card explanation and the introductory statistic wall with one question, one short instruction, the controls and the primary result.
2. THE tool pages SHALL explain each result once and SHALL show one primary presentation of each number.
3. WHERE a figure is a chart or map, THE tool page SHALL provide the same data in an accessible alternate table.
4. THE tool pages SHALL NOT show a blank card for an unavailable analysis and SHALL explain the reason in context.
5. THE tool pages SHALL keep the main result visible in print.

### Requirement 19: Methods view (Phase 2)

**User Story:** As a reviewer, I want one place for methods, evidence and credits, so that detail is available without cluttering the tools.

#### Acceptance Criteria

1. THE Methods_View SHALL open at `#/overview#data-and-methods` and SHALL answer how sites and counties were compared, what counts as a gap, how historical production weights work and which limitations matter.
2. THE Methods_View SHALL offer dataset records, the research protocol, detailed results, release notes, the glossary and the credits through labelled links or expandable sections.
3. THE Methods_View SHALL use human-readable link labels and SHALL link only material cleared for public release.
4. THE Methods_View SHALL carry the FAQ, the About text, the photo register, the project citation and the source versions.
5. THE Showcase SHALL NOT append the methods text to any other page.
6. WHEN a visitor follows an existing link to FAQ, About, credits, a county or the planner, THE Showcase SHALL open the correct content and Back SHALL return to the previous page and focus.

### Requirement 20: Page length and phone layout (Phase 2)

**User Story:** As a phone user, I want a short, readable landing page, so that I reach the main action quickly.

#### Acceptance Criteria

1. WHEN the viewport is 390 px wide at default text size, THE Landing_Route SHALL be at most about two phone screens (1,800 px) tall, measured in a browser test.
2. WHEN the viewport is 390 by 850 px, THE Climate_Map SHALL show the map before the first scroll.
3. WHEN text size is enlarged to 200 percent, THE Showcase SHALL show no clipped or overlapping text on any of the four routes.
4. THE Showcase SHALL show one set of controls for the active task on each tool page.

### Requirement 21: Navigation and routes (Phase 2)

**User Story:** As a visitor, I want a consistent five-item menu that goes to the right places, so that I can move between pages without losing my place.

#### Acceptance Criteria

1. THE Showcase SHALL show the Navigation items in the order Overview, Climate map, Trial planner, Yield benchmark, Methods, with a visible active state.
2. THE Showcase SHALL keep exactly four hash routes `#/overview`, `#/map`, `#/prediction` and `#/planner`, and SHALL open Methods as `#/overview#data-and-methods` and not as a fifth route.
3. THE Showcase SHALL keep every Hash_Alias, including `#/where`, `#/select`, `#/next` and `#/methods`, and each alias SHALL open its current destination with its query preserved.
4. WHEN the viewport is narrower than the desktop breakpoint, THE Showcase SHALL show a keyboard-accessible menu that closes on Escape and returns focus to its button.
5. THE header and footer SHALL NOT repeat all page introductions or a large site directory.
6. THE browser tests SHALL cover direct entry, the menu, Back, Escape and the linked Methods_View sections.

### Requirement 22: Tool page content (Phase 2)

**User Story:** As a coordinator, I want each tool to show its core task as the visitor expects, so that I can finish the task without searching.

Source: KIRO_BRIEF B3.

#### Acceptance Criteria

1. THE Climate_Map SHALL ask "Which counties have gaps in testing?", SHALL explain that a county can have a climate gap even when a trial is geographically close, and SHALL place the scenario control, county search and map first.
2. THE Climate_Map SHALL use stable colours across views and SHALL distinguish excluded counties, close matches and model disagreement.
3. THE Climate_Map SHALL state the active Weighted_Share with its denominator in one sentence.
4. WHEN the visitor selects a county, THE Climate_Map SHALL open one county profile, and the metric switch, top-ten table, scenario charts and side-by-side comparison SHALL sit behind explicit actions.
5. THE Planner SHALL ask "Where could new trials help?", SHALL show one shared scenario selector, one budget control and one sentence with actual spend and county count.
6. THE Planner SHALL show the planner and the random comparison on the same scale beside the selected counties.
7. THE Planner SHALL group map, ranked list and download as views of one plan, SHALL move cost assumptions, alternative strategies, marginal gains and past-season validation into labelled optional sections, and SHALL keep the existing tab links.
8. THE Planner SHALL NOT repeat the scenario picker inside the map and SHALL add one feasibility note stating that field availability is not assessed.
9. THE Benchmark_Page SHALL explain how held-out trials work, SHALL offer a choice between trials across years and 2023 only, and SHALL show average absolute error for the three main models in tonnes per hectare with "lower is better" and one line for the scored sample.
10. THE Benchmark_Page SHALL place ranking, uncertainty, extra metrics, ablations and failure cases under "Explore the analysis" and SHALL NOT repeat the leaderboard as a card grid.

### Requirement 23: Compare-plans workflow and URL state (Phase 2)

**User Story:** As a coordinator preparing a network review, I want to carry a county from the map into the planner and take a one-page brief to a meeting, so that the product supports a real decision.

Source: KIRO_BRIEF B4 "One compelling workflow".

#### Acceptance Criteria

1. WHEN the visitor opens a county in the Climate_Map and chooses the planner link, THE Showcase SHALL carry the scenario and the county into the Planner.
2. THE Planner SHALL show whether that county is in the current plan and the exported reason, read from the selection steps.
3. THE Planner SHALL offer "Compare plans" that shows shared counties, different counties, gains, assumptions and a printable one-page brief.
4. THE Showcase SHALL keep scenario, county, metric, plan mode and tab in the URL and SHALL provide a copyable link.
5. WHEN a link is opened, THE Showcase SHALL restore the same view, verified by a round-trip test of state to URL to state.
6. THE Showcase SHALL provide a tabular alternative for each map.
7. THE brief SHALL carry the time-horizon label, hypothetical cost label, Evidence_Labels and limitations, and SHALL contain no savings or return claim.

### Requirement 24: Design, accessibility and viewport checks (Phase 2)

**User Story:** As any visitor, I want the site to be readable and operable on my device, so that the content is accessible.

#### Acceptance Criteria

1. THE Showcase SHALL pass browser checks at viewport widths 375, 390, 768, 1280 and 1440 px.
2. THE Showcase SHALL preserve keyboard access, visible focus, responsive tables, offline states, attribution and deep links on every route.
3. THE Showcase SHALL meet WCAG 2.1 A and AA with no axe violation on each route at each width in criterion 1.
4. THE Showcase SHALL meet the contrast requirement for text over the photograph, verified by an automated check.
5. THE Showcase SHALL provide a print layout that keeps the main result.
6. THE Showcase SHALL keep missing-data states for each route.
7. THE Pipeline SHALL capture before and after screenshots for each route at 1440 and 390 px and SHALL keep them outside the public data folder.

### Requirement 25: Engineering, CI and checks (Phase 2)

**User Story:** As a maintainer, I want automated checks that guard these changes, so that regressions are caught before release.

#### Acceptance Criteria

1. THE Showcase SHALL provide a page title, a description, a sharing image and the project citation on each route.
2. THE Pipeline SHALL run `npm ci`, `npm run check` in `web/` and the Python tests in an isolated workspace, and SHALL record the counts in the tracker.
3. THE Pipeline SHALL extend the CI workflow beyond the current build-only deploy workflow to run Python tests and the Chromium browser tests on Linux with the offline tile stub, SHALL keep the Edge check for Windows and SHALL keep restricted-data jobs local, and SHALL prepare the workflow file without executing it.
4. THE CI configuration SHALL require a clean public checkout to run the DEMO tests.
5. THE Showcase SHALL preserve the relative Pages base and every Hash_Alias.
6. THE default browser run SHALL be offline and SHALL send no request to a non-local host, with an opt-in live test behind `LIVE_CARTO=1`.

### Requirement 26: Updated tests and design acceptance (Phase 2)

**User Story:** As the Project_Owner, I want the old layout tests replaced by tests of the new design, so that the suite guards what ships.

#### Acceptance Criteria

1. THE Pipeline SHALL update the layout, content, image and Tour tests to assert the new design and SHALL record each removed assertion in the Decision_Log.
2. THE Pipeline SHALL keep the source checks, missing-data tests, accessibility checks and comparison-integrity tests.
3. THE Pipeline SHALL regenerate and review by eye the visual baselines for the four routes at 1440 and 390 px.
4. THE Pipeline SHALL prepare a three-task newcomer test and a coordinator pilot protocol (identify a county with model agreement, explain the 8.1% denominator, compare two plans without help) with the completion target of four of five completing all three tasks within three minutes.
5. THE coordinator pilot SHALL run only after the Project_Owner names the participants, and the Pipeline SHALL record its status as pending until then.
6. THE newcomer test SHALL record whether a participant can explain the problem, name a source of historical weather, find a county and say whether a planner result is a recommendation.
7. THE pilot results SHALL make no customer claim and no savings claim.
8. WHEN a text defect is found in the newcomer test, THE Pipeline SHALL revise the text before adding any feature.

## Part D: Phase 3, Strengthen the research (20 to 30 hours, authorized, execution deferred until owner review after Phase 2)

All Phase 3 analyses are exploratory additions. Each uses a Revision_Run, a dated analysis plan written before the run, and full-precision source tables. The original runs stay intact.

### Requirement 27: Climate-flag transitions (Phase 3)

**User Story:** As a researcher, I want to separate emerging gaps from existing ones, so that the paper can say which projected gaps are new.

Source: KIRO_BRIEF C1. The verification report confirmed the 5-by-2 flag table (792, 39, 29, 34, 53 and 4, 7, 9, 5, 25) and that 53 of the 78 consistently flagged counties were within the cutoff historically while 25 were already outside.

#### Acceptance Criteria

1. THE Gap_Module SHALL split counties by historical status (at or below the cutoff, above the cutoff) and by number of flags (0 to 4) and SHALL export counts and production-weighted transitions in a Revision_Run.
2. THE Gap_Module SHALL reproduce the counts in `aggregate_checks.txt`, and a test SHALL fail if a recomputed count differs.
3. THE Gap_Module SHALL compute weights from full-precision source tables and SHALL NOT interpret the flags as probabilities.
4. THE Gap_Module SHALL label each result SIMULATED or PROJECTED according to its inputs.

### Requirement 28: Shortlist transfer (Phase 3)

**User Story:** As a researcher, I want to know how well a plan chosen for one pathway performs under another, so that the planner's robustness is known.

#### Acceptance Criteria

1. THE Allocation_Module SHALL hold county IDs fixed and evaluate each plan under the receiving pathway's projected climates and starting distances, and SHALL reproduce the 2-by-2 matrix of `aggregate_checks.txt` within 1e-6.
2. THE Allocation_Module SHALL extend the matrix to every non-redundant budget and to each individual climate model.
3. THE Allocation_Module SHALL report Jaccard overlap, region overlap, climate similarity and performance change as separate columns.
4. THE Allocation_Module SHALL compare one fixed plan that maximizes average gain across model scenarios with pathway-specific greedy, stratified and random plans, with costs fixed.
5. THE Allocation_Module SHALL evaluate the plans on an omitted model as a stress test.
6. THE Allocation_Module SHALL describe the greedy plans as heuristics with no proof of global optimality.
7. THE Manuscript and the Planner SHALL present "24 of 24" as a grid summary of 12 distinct pathway and budget combinations with 12 unique greedy scores, and not as 24 independent replications.

### Requirement 29: Retrospective stop reason and matched comparisons (Phase 3)

**User Story:** As a researcher, I want the retrospective study to record why greedy stopped and to compare strategies at the same selection count, so that the result is interpretable.

Source: KIRO_BRIEF C1. The verification report confirmed 196 by 27 matrix, stop reason `no_affordable_gain` and 28 selections.

#### Acceptance Criteria

1. THE Allocation_Module SHALL persist the stop reason, actual spend, site-years, hybrid counts and plot counts by strategy in a Revision_Run, and a test SHALL reproduce `no_affordable_gain` and 28 selections from the stored matrix.
2. THE Allocation_Module SHALL show, at budget 40, both the original budget-cap comparison and a random and stratified comparison matched to 28 selections.
3. THE Allocation_Module SHALL investigate the budget-10 MAE spike by environment and training composition and SHALL retain the original result.
4. THE reports SHALL state that the stop reason describes distance reduction only and says nothing about whether extra observations improve prediction.

### Requirement 30: Equivalent climate comparison and sensitivity (Phase 3)

**User Story:** As a researcher, I want trial seasons and county climates compared on equivalent terms, so that the climate-gap result does not depend on a window mismatch.

Source: KIRO_BRIEF C2 items 1 and 2, adjusted by VERIFICATION_REPORT: the no-GDD test already exists (+1.43 percentage points) and the fixed-calendar cutoff is already re-derived.

#### Acceptance Criteria

1. THE Gap_Module SHALL compare trial and county climates on a shared calendar and SHALL score individual historical and delta-adjusted county seasons against trial seasons, with explicit weights for county-year indicators.
2. THE Gap_Module SHALL derive scaling and cutoff for each alternative from its own historical reference and SHALL freeze them for projections.
3. THE Gap_Module SHALL report paired historical and future values and their difference, and SHALL keep the original as a reference.
4. THE Gap_Module SHALL reproduce the fixed-calendar shift from 7.56% to 9.41% and SHALL decompose how much accumulated GDD and precipitation contribute.
5. THE Gap_Module SHALL plot the change from the corresponding historical share across the 90th to 99th percentile cutoffs, SHALL pair it with the continuous weighted mean distance (0.298, 0.437, 0.465) and SHALL state that the four model and pathway results give a range and not confidence bounds.
6. THE Gap_Module SHALL treat the existing `no_gdd` result as already run and SHALL cite it, and the new robustness check SHALL rerun with influential trial sites removed.
7. THE Gap_Module SHALL distinguish the mean of per-model distances from distance computed on the mean climate used by the forward planner, and SHALL report both.

### Requirement 31: Climate distance and prediction error (Phase 3)

**User Story:** As a researcher, I want to test whether climate distance relates to prediction error, so that the paper makes only supported claims.

#### Acceptance Criteria

1. THE Prediction_Module SHALL, for each held-out location-year, fit distance scaling on training environments only and compute the distance to the nearest training climate.
2. THE Prediction_Module SHALL compare that distance with each environment's MAE and hybrid rank correlation.
3. THE Prediction_Module SHALL show all environments with sample sizes, repeated-site status and missing-weather exclusions, and SHALL compare climate distance with geographic distance.
4. THE Prediction_Module SHALL use out-of-fold predictions and SHALL report paired uncertainty clustered at the site level, including the environment-only against ridge difference of Requirement 9.
5. WHEN the association is weak, THE reports SHALL state the weak result and SHALL NOT claim that greater climate distance implies worse yield prediction.

### Requirement 32: Decision-closer validation (Phase 3)

**User Story:** As a researcher, I want repeated and rolling evaluations, so that results do not depend on one split.

Compute for this requirement is approved by the gate `revision-phase3-compute-increase`.

#### Acceptance Criteria

1. THE Prediction_Module SHALL keep the original splits and add repeated grouped folds, leave-location-out checks using a stable physical site ID, and rolling held-out years 2021, 2022 and 2023 trained on earlier years only.
2. THE Prediction_Module SHALL keep fitting, calibration and test groups disjoint and SHALL pass the leakage checker for each new split.
3. THE Prediction_Module SHALL separate the retrospective selector that uses realized evaluation weather from a selector that uses only prior climate information, and SHALL compare both with a fixed evaluator and matched training budgets.
4. THE Prediction_Module SHALL show plot-weighted and equal-environment results side by side, including the per-environment wins (genomic ridge 30 of 54, HGB 27 of 54, and 16 of 27 on 2023), and SHALL keep each year visible.
5. THE Pipeline SHALL record projected and measured compute against the original run, and IF the projected compute exceeds 4 times the original THEN THE Pipeline SHALL raise a Decision_Gate and halt that analysis.
6. THE Prediction_Module SHALL read no 2024 label.

### Requirement 33: Ranking unit and forecast boundary (Phase 3)

**User Story:** As a breeder, I want ranking evaluated at the hybrid level and the forecast boundary stated, so that metrics match the decision.

Source: KIRO_BRIEF C2 items 5 and 6, adjusted by VERIFICATION_REPORT: hybrid-mean ranking is descriptive, and design-adjusted means are preferred if the design data allow.

#### Acceptance Criteria

1. THE Prediction_Module SHALL keep plot-level MAE and SHALL add one-hybrid-per-environment ranking.
2. WHERE the field design data allow, THE Prediction_Module SHALL use design-adjusted means, and OTHERWISE SHALL use unadjusted hybrid means and SHALL label them descriptive with unequal replication noted.
3. THE Prediction_Module SHALL predefine ties, eligibility, missing-genotype handling, minimum unique hybrids and top-10% rounding before evaluation.
4. THE Prediction_Module SHALL report chance precision and a training-only hybrid-mean baseline, and SHALL reproduce 24,042 and 11,538 unique hybrid-environment pairs and the 2023 rho values 0.398 and 0.333 within rounding.
5. THE Prediction_Module SHALL report top-k precision, which the verification did not recheck.
6. THE Prediction_Module SHALL report realized-season, genotype-only and genuinely preplant feature sets separately, SHALL describe the 5 percentage point criterion as an empirical tolerance, and SHALL show interval width with coverage by environment and year.
7. THE Prediction_Module SHALL preserve the 2024 label exclusion.

### Requirement 34: Optional discrepancy and GDD checks (Phase 3)

**User Story:** As a researcher, I want the GDD approximation and the LOCA2 to Daymet discrepancy examined where data allow, so that bias claims are accurate.

#### Acceptance Criteria

1. THE Gap_Module SHALL describe the monthly GDD floor and cap as acting in opposite directions and SHALL NOT state that the bias is shared by all groups, because the cap binds more in hot and projected counties.
2. WHERE observed daily data are available, THE Gap_Module SHALL quantify the bias by group (trial, historical county, projected county), and OTHERWISE SHALL state that the direction is uncertain.
3. WHERE time permits, THE Gap_Module SHALL assess historical LOCA2 to Daymet discrepancies by region and month on data independent of the correction fit.
4. THE Pipeline SHALL mark each unrun check "not executed" in the report.

## Part E: Phase 4, Manuscript improvement (10 to 14 hours, authorized, execution deferred until owner review after Phase 2)

### Requirement 35: Title, abstract and structure (Phase 4)

**User Story:** As an author, I want the manuscript framed around one central question, so that the paper has a clear argument.

#### Acceptance Criteria

1. THE Manuscript_Builder SHALL use the title "How well does the Genomes to Fields maize network cover projected U.S. growing climates?" unless the Project_Owner chooses another, and SHALL record the choice in the Decision_Log.
2. THE manuscript SHALL open the abstract with the direction of KIRO_BRIEF D, and SHALL state two precise questions at the end of the introduction.
3. THE manuscript SHALL replace limited-search novelty language with a direct comparison to prior work.
4. THE manuscript SHALL present the denominator trail 295, 272, 252 and 199 as partly different populations, and SHALL give separate counts for the benchmark and the retrospective study.
5. THE manuscript SHALL use "historical reference" for 1995 to 2014 county climates and SHALL not imply that the trial network existed unchanged in those years.
6. THE manuscript SHALL lead Results with continuous distance, weighted change, model agreement and sensitivity, followed by shortlist transfer and the retrospective test.
7. THE manuscript SHALL keep the yield link in the main paper and SHALL put detailed ablations and software checks in the supplement.

### Requirement 36: Results text and numbers (Phase 4)

**User Story:** As an author, I want every sentence in the abstract and results to match the run bundle, so that readers can verify each number.

#### Acceptance Criteria

1. THE Manuscript_Builder SHALL read every abstract and Results number from the same run bundle and SHALL fail the build if a number differs from its source.
2. THE manuscript SHALL give the Weighted_Share as 2.8% historical and the projected means 7.0% and 8.1%, with the sensitivity to window and cutoff stated, only after Phase 3 reruns confirm them.
3. THE manuscript SHALL state that simulated selection improved climate representation and that lower yield-prediction error did not consistently follow in the 2023 retrospective evaluation, when the Phase 3 results support it.
4. THE manuscript SHALL use percentages and percentage points in place of decimal fractions.
5. THE manuscript SHALL contain no customer claim, savings claim or commercialization claim in the scientific conclusions.

### Requirement 37: Figures (Phase 4)

**User Story:** As an author, I want figures that carry the argument and read at journal width, so that readers can follow the evidence.

#### Acceptance Criteria

1. THE Manuscript_Builder SHALL draw Figure 1 as the actual branching data flow or move the design diagram to the supplement, because the current arrows can imply that prediction drives the forward planner.
2. THE Manuscript_Builder SHALL move the Figure 2 legends clear of Texas and neighbouring states and SHALL distinguish excluded counties from within-cutoff counties.
3. THE Manuscript_Builder SHALL produce the four main figures of KIRO_BRIEF D: network footprint with county transitions, paired coverage curves with the common-window test in percentages, diminishing returns with the transfer matrix and a shared-versus-distinct county map, and held-out climate distance versus error with matched retrospective comparisons by year.
4. THE Manuscript_Builder SHALL label the budget-10 reversal and the actual 28 selections in the retrospective figure.
5. THE Manuscript_Builder SHALL use a neutral dash and a footnote for undefined ranks, vector figures where supported, readable labels, consistent pathway names and accessible colours, and SHALL keep model markers distinct from statistical intervals.
6. THE Manuscript_Builder SHALL move the dense current Figure 5 and the complete benchmark table to the supplement.
7. A check SHALL render the PDF at journal column width and fail on clipped labels.

### Requirement 38: Local build, traceability and placeholders (Phase 4)

**User Story:** As an author, I want the generated files and the trace table to stay synchronized and local, so that no unverified claim or private note leaves the repository.

Source: KIRO_BRIEF D. The verification report found that `build_manuscript.py:242` traces "24 of 24" to the fairness check in `outputs/allocation/checks.json:31` and not to the p95 comparison.

#### Acceptance Criteria

1. THE Manuscript_Builder SHALL edit `manuscript_template.md`, `build_manuscript.py` and `make_figures.py` and SHALL keep the generated Markdown, DOCX, HTML, PDF and Traceability_Table synchronized.
2. THE Manuscript_Builder SHALL trace the "24 of 24" figure to the p95 comparison in `matched_budget_comparison.csv`, and a test SHALL fail if the trace points at the fairness check.
3. THE Manuscript_Builder SHALL move title options, owner decisions, unexecuted-work inventories, test counts, file paths and run UUIDs out of the reading flow into internal notes or a reproducibility appendix.
4. THE manuscript SHALL explain the Evidence_Labels once in Methods.
5. THE manuscript SHALL list author, funding, conflict, availability and AI-use placeholders for the Project_Owner and SHALL fill none of them.
6. THE manuscript SHALL quantify the monthly GDD bias or describe its direction as uncertain, and SHALL NOT state that the bias is always an underestimate.
7. THE Pipeline SHALL keep the manuscript local, gitignored and unpublished, and SHALL NOT submit it anywhere.

### Requirement 39: References (Phase 4)

**User Story:** As an author, I want every reference verified against the claim it supports, so that no citation is invented.

#### Acceptance Criteria

1. THE Manuscript_Builder SHALL integrate the reviewer's listed references (crop growth models with whole-genome prediction, spatial design of maize trial sites, Prus and Piepho on multi-year allocation, Pedregosa et al., the scikit-learn estimator reference, and Lei et al. on conformal prediction) only after matching each to the precise claim it supports.
2. THE Pipeline SHALL record for each reference the authors, title, year, venue, DOI or URL and the verification date, and SHALL mark an unverifiable reference UNVERIFIED.
3. THE Pipeline SHALL reconcile the early unresolved checklist in `REVIEW_NOTES.md` with its later corrections.
4. THE Pipeline SHALL verify data citations, source versions and permissions.
5. THE manuscript SHALL state that the targeted reading supports no priority or systematic-review claim.

## Part F: Phase 5, Advanced site selection and startup pilot (15 to 25 hours, authorized, execution deferred until owner review after Phase 2)

All Phase 5 work is optional, offline and fixture-based. It stays separate from the public Showcase and the academic study. It uses the satisfied gate `revision-phase5-public-data-evaluation` and leaves partner data, commercialization and any public release pending.

### Requirement 40: Reproduce the time-horizon check (Phase 5)

**User Story:** As a researcher, I want the reviewer's time-horizon table reproduced as a versioned exploratory analysis, so that it can be cited honestly.

Source: SITE_AND_STARTUP_PLAN §1 and §5. The verification report confirmed all eight rows.

#### Acceptance Criteria

1. THE Site_Screening_Module SHALL reproduce `site_screen_results.txt` in a Revision_Run, with the fixed and reselected results for SSP2-4.5 and SSP5-8.5 across 2041 to 2060 projected and the three historical candidate windows, and a test SHALL fail on a difference above 1e-6.
2. THE Site_Screening_Module SHALL hold the trial network, standardization, 997 projected county targets, costs, weights and objective fixed and SHALL change only the candidate climate window.
3. THE reports SHALL label the table a sensitivity test on period averages and an in-sample comparison, and SHALL state that it does not measure realized field performance, return on investment, yield gain or stress probability.
4. THE Pipeline SHALL NOT replace any published number with these results.
5. THE reports SHALL describe the Tippecanoe County example only as county-level and SHALL state that physical site IDs and years must be resolved before counting distinct sites, with no claim of association, availability or permission for the named facility.

### Requirement 41: Separate the future network from next-season planning (Phase 5)

**User Story:** As a coordinator, I want the two planning questions kept apart, so that a mid-century simulation is not read as a next-season plan.

#### Acceptance Criteria

1. THE Site_Screening_Module SHALL keep the future-network question (2041 to 2060 projected climate) separate from the next-season question (eligible fields with recent observed seasons and management).
2. WHERE next-season planning is evaluated, THE Site_Screening_Module SHALL allow the target to be a current market, a stress such as heat near flowering, or a future scenario.
3. THE Site_Screening_Module SHALL score each site under multiple seasons and SHALL return an expected gain, its variation and a backup plan.
4. THE Site_Screening_Module SHALL NOT state certainty about next year's weather.
5. THE Site_Screening_Module SHALL label the period and cost assumptions on every result.

### Requirement 42: Source verification and Pilot_Region (Phase 5)

**User Story:** As a data steward, I want each new public layer verified before use, so that no analysis rests on an unverified source.

#### Acceptance Criteria

1. THE Pipeline SHALL verify, for each of USDA Crop Sequence Boundaries, USDA corn frequency or multi-year Cropland Data Layers, NRCS SSURGO and Census Places Gazetteer, the current release, licence, access method, units and native grid from the primary source, and SHALL record each with its URL and date in the Data_Inventory.
2. IF a source cannot be verified or its size is unknown or above the 5 GB threshold, THEN THE Pipeline SHALL raise a Decision_Gate and continue independent work.
3. THE Pipeline SHALL evaluate one Pilot_Region and SHALL record its choice and reason in the Decision_Log.
4. THE Pipeline SHALL check the native grid of each Cropland Data Layer release before combining years.
5. THE Pipeline SHALL retrieve new Daymet cells for the pilot only after the source review and SHALL keep daily data for stress windows.
6. THE Pipeline SHALL revisit the native LOCA2 grid for subcounty work and SHALL NOT state that a fine field boundary makes the projection field-specific.
7. THE Pipeline SHALL record each source in `docs/IP_REGISTER.md`.

### Requirement 43: Zones and place labels (Phase 5)

**User Story:** As a coordinator, I want agricultural zones labelled with nearby towns, so that I can orient on the map without false precision.

#### Acceptance Criteria

1. THE Site_Screening_Module SHALL build Zones by grouping adjoining cropland with similar historical growing conditions and soil properties, across county lines where appropriate.
2. THE Site_Screening_Module SHALL exclude water, urban cover, areas below the minimum usable area and documented exclusions, and SHALL record data resolution, dates and missing values.
3. THE Site_Screening_Module SHALL keep candidate Zone IDs separate from target county IDs and SHALL NOT assign a county's whole production weight to each of its Zones.
4. THE Site_Screening_Module SHALL label a Zone with a nearby place, direction and approximate distance measured to a documented place reference point or boundary, and SHALL record the choice.
5. WHERE no useful nearby place exists, THE Site_Screening_Module SHALL show the Zone without a town name and SHALL NOT force one.
6. THE Site_Screening_Module SHALL NOT place a pin at a town centre.
7. THE Site_Screening_Module SHALL use area-preserving projections for land calculations and SHALL treat simplified web polygons as display only.
8. WHEN a Zone lacks evidence, THE Site_Screening_Module SHALL show "County analysis only. Local conditions have not been evaluated."

### Requirement 44: Resolution levels (Phase 5)

**User Story:** As a coordinator, I want each result tagged with its evidence level, so that an estimated field is never read as a confirmed site.

#### Acceptance Criteria

1. THE Site_Screening_Module SHALL tag every output as county, agricultural zone, potential field or confirmed trial site, and each level SHALL list its required evidence.
2. THE Site_Screening_Module SHALL NOT promote a known station or an estimated field boundary to a confirmed host automatically.
3. THE Site_Screening_Module SHALL describe cropland-layer fields as estimates that establish neither ownership, permission nor availability.
4. THE Site_Screening_Module SHALL show two adjacent fields with the same climate evidence the same climate signal, while soil or operation differences remain visible.

### Requirement 45: Constraints, portfolio and backups (Phase 5)

**User Story:** As a coordinator, I want hard feasibility kept separate from ranking, so that a site that fails a constraint is not ranked as if it passed.

#### Acceptance Criteria

1. THE Site_Screening_Module SHALL keep hard constraints (permission, maturity zone, irrigated versus rainfed treatment, planting window, minimum contiguous area, equipment, crew availability) separate from ranking, and SHALL keep unknowns as "needs review".
2. WHERE a target is a rainfed drought target, THE Site_Screening_Module SHALL not select a site that suits only a heat target.
3. THE Site_Screening_Module SHALL recompute contributions across all eligible Zones in the Pilot_Region and not only the current top counties.
4. THE Site_Screening_Module SHALL measure overlap with existing physical trial sites, SHALL treat a new trial at a returning farm and a new location as distinct decisions and SHALL prevent double-counting of shared climate cells.
5. WHILE a site is locked, THE Site_Screening_Module SHALL keep it in every plan and SHALL report an infeasible plan when constraints conflict.
6. THE Site_Screening_Module SHALL choose additional or replacement locations within the budget and SHALL report gain relative to the locked network, per-choice contribution, and comparison with the coordinator's actual plan, matched random and simple geographic spread, with no standalone scores for overlapping sites.
7. WHEN a backup is evaluated, THE Site_Screening_Module SHALL remove the unavailable field and recompute, and WHEN access is revoked THE Site_Screening_Module SHALL remove the candidate and update the backup.
8. THE Site_Screening_Module SHALL give explicit messages for no-budget, missing-data and no-feasible-site cases.
9. EVERY result SHALL be traceable to its candidate set, target, planning cutoff, data versions and constraints.

### Requirement 46: Backtest design (Phase 5)

**User Story:** As a researcher, I want any backtest to use only information available at the planning date, so that it does not leak the future.

#### Acceptance Criteria

1. THE Site_Screening_Module SHALL construct each season's choices from data available by that planning date, including crop maps, costs and host availability where known.
2. THE Site_Screening_Module SHALL validate actual stress occurrence and yield or hybrid-ranking usefulness separately.
3. WHERE candidate outcomes were never observed, THE reports SHALL state that limitation.
4. WHERE nearby areas cannot be distinguished at the available climate resolution, THE Site_Screening_Module SHALL show one Zone or a tie.
5. THE Pipeline SHALL prepare, but not run, a coordinator review of a sample of accepted and excluded fields, pending the Project_Owner naming participants.

### Requirement 47: Private planning workflow (Phase 5)

**User Story:** As a trial coordinator, I want an offline local workflow that imports my sites, so that my data never reaches a public service.

#### Acceptance Criteria

1. THE Private_Planning_Tool SHALL import a CSV of current sites and potential hosts and SHALL validate location, units and seasons.
2. THE Pipeline SHALL provide a CSV template with the columns site ID, location or field boundary reference, season, host approval, maturity range, irrigated status, usable area, plot capacity, cost, base travel time, must-keep flag, exclusions and data source, with yield and genotype files optional.
3. THE Private_Planning_Tool SHALL accept planning season, target, budget and locked sites, and SHALL test the impact of removing one.
4. THE Private_Planning_Tool SHALL compare "Current plan", "Proposed plan" and "Backup" including cost, crew travel, conditions gained or lost, weather sensitivity and what remains to verify, and SHALL explain the top choice in plain language from computed evidence.
5. THE Private_Planning_Tool SHALL export a one-page meeting brief and a CSV loadable into an existing trial system, and SHALL record decisions with reasons.
6. WHEN harvest data are loaded, THE Private_Planning_Tool SHALL compare expected and observed conditions and flag mismatches.
7. THE Pipeline SHALL prototype with the Fictional_Fixture, clearly labelled as examples.
8. THE Private_Planning_Tool SHALL write no exact location, partner datum or private field coordinate to the repository, the static site, the logs or any link query string, verified by a test that scans these for fixture coordinates.
9. THE Pipeline SHALL NOT accept private data until access, retention, deletion, reuse and export permissions are agreed and recorded.

### Requirement 48: Business validation plan (Phase 5)

**User Story:** As the Project_Owner, I want a defined, honest test of the commercial hypothesis, so that no market claim is made without evidence.

#### Acceptance Criteria

1. THE Pipeline SHALL write an eight-week validation plan with the stages of SITE_AND_STARTUP_PLAN §4 (interviews, past-plan recreation, side-by-side exercise, fixed-fee review), each with its stated criterion for continuing.
2. THE Pipeline SHALL prepare the interview questions listed in §4 and SHALL NOT contact anyone.
3. THE plan SHALL treat the main user and economic buyer as hypotheses to test.
4. THE plan SHALL record staff hours and the share of suggestions judged feasible as the measures to collect.
5. THE Pipeline SHALL describe PhenomeOne and Doriane only as existing tools that the plan must integrate with, and SHALL NOT claim a unique market position.
6. THE plan SHALL NOT promise savings until customer costs have been measured, and SHALL defer a grower marketplace, automated host outreach, multi-crop expansion and a standalone assistant.
7. THE Pipeline SHALL keep the plan and all Pilot_Evidence in a local folder outside the public repository and SHALL treat every commercial step beyond preparation as pending Cornell IP review and Project_Owner approval.
8. THE Pipeline SHALL mention Cornell's Corn Grain Variety Testing Program only as a possible source of discovery interviews, with participation unverified.
