# Implementation Plan: codex-design-completion

## Overview

All work happens in `web/` on branch `design/codex-revision`. Requirement 1 is finished and committed alone first. Requirements 2 to 5 follow in order, each ending with a checkpoint that runs the Test_Suites. A final task commits Requirements 2 to 5 as a second commit. Nothing is pushed.

Test_Suites, run from `web/`: `npm run build`, `npm run check:bundle`, `npm run test:unit`, `npx playwright test`, `npx playwright test -c playwright.viewports.config.ts`.

Language: TypeScript. Property tests use `fast-check` with at least 100 runs and a comment `Feature: codex-design-completion, Property N: <title>`. Time estimates are rough. Total: about 1,760 min (about 29 h 20 min).

## Tasks

- [ ] 1. Finish Requirement 1: landing statistics within the phone height budget (~105 min)
  - [x] 1.1 Reproduce and measure the overflow (~15 min)
    - Run `npx playwright test e2e/layout.spec.ts -g "two phone screens"` and record the height (27 px over 1,800 px)
    - Read `Landing.tsx` around `<dl aria-label="Study summary">` and the matching rules in `theme.css`
    - _Requirements: 1.9, 1.10_
  - [x] 1.2 Fix the overflow by layout and spacing only (~45 min)
    - Edit `Landing.tsx` class names and `theme.css` only, at 390 px width: tighter padding and gaps, smaller statistic value size, fewer label lines
    - Keep two columns on phone, four statistics, every other landing content item, and `MAX_LANDING_PHONE_HEIGHT = 1800`
    - Check 1440 px has no horizontal overflow
    - _Requirements: 1.6, 1.7, 1.8, 1.9, 1.10, 6.4_
  - [x] 1.3 Run unit tests, build and bundle check (~10 min)
    - `npm run test:unit` (including `unit/landingSummary.unit.ts`, which reads values from the Exports), `npm run build`, `npm run check:bundle`
    - _Requirements: 1.11, 1.12, 8.4_
  - [x] 1.4 Run the full Playwright and viewport suites (~25 min)
    - `npx playwright test` and `npx playwright test -c playwright.viewports.config.ts`; fix any layout regression by layout only
    - Note any intended visual snapshot change for the delivery notes
    - _Requirements: 1.12, 6.2, 6.3, 8.1, 8.3_
  - [-] 1.5 Commit Requirement 1 alone on `design/codex-revision` (~10 min)
    - Confirm the branch with `git branch --show-current`; stage only the Requirement 1 files by name; commit; do not push
    - _Requirements: 8.7_

- [ ] 2. Requirement 2: exploratory model-agreement view (~445 min)
  - [ ] 2.1 Create `src/data/agreement.ts` core (~40 min)
    - `CLIMATE_MODELS`, `AgreementClass`, `AGREEMENT_LABEL`, `classifyAgreement`, `agreementCounts`
    - _Requirements: 2.1, 2.3, 2.16_
  - [ ] 2.2 Write property test for classification idempotence and symmetry (~20 min)
    - File `unit/agreementIdempotence.unit.ts`
    - **Property 1: Agreement classification is idempotent and model-order symmetric**
    - **Validates: Requirements 2.16**
  - [ ] 2.3 Write property test for class versus model counts (~20 min)
    - File `unit/agreementCounts.unit.ts`
    - **Property 2: Agreement class matches the per-county model counts**
    - **Validates: Requirements 2.1, 2.4, 2.5**
  - [ ] 2.4 Add `validateAgreementInputs` and `buildAgreement` (~45 min)
    - Checks: `n_models_above <= n_models`, only the two known models, IDs within the 997 analysis counties, one row per model, counts agree with rows, `above_threshold` agrees with `coverage_distance > threshold`
    - Return every failed check, naming export, row and check
    - _Requirements: 2.1, 2.13, 2.14, 7.4, 7.5, 7.6_
  - [ ] 2.5 Create `vite/exportValidationPlugin.mjs` and register it (~60 min)
    - Follow `landingSummaryPlugin.mjs`: read files with `node:fs`, check manifest `status === "computed"`, parse with `src/data/csv.ts`, run validators at `buildStart`, throw one error listing all failures, embed nothing
    - Add `checkManifest` and wire the agreement Exports; add a `.d.mts` file like the landing plugin; register in `vite.config.ts`
    - _Requirements: 2.13, 7.1, 7.2, 7.3, 7.8_
  - [ ] 2.6 Write property test for validator idempotence (~25 min)
    - File `unit/validatorIdempotence.unit.ts`, covering `validateLandingSummary` and `validateAgreementInputs`
    - **Property 8: Validators accept their own accepted output**
    - **Validates: Requirements 7.9**
  - [ ] 2.7 Write property test for single-field corruption (~30 min)
    - File `unit/validatorCorruption.unit.ts`, covering `validateLandingSummary` and `validateAgreementInputs`
    - **Property 9: Validators reject a single corrupted field and name it**
    - **Validates: Requirements 1.2, 1.3, 1.4, 2.14, 7.4, 7.10**
  - [ ] 2.8 Add the agreement view to the Climate_Map (~120 min)
    - Read `pages/where/parts.tsx` (`MetricSwitch`) and `ui/MapPanel.tsx` first; add "Model agreement (exploratory)" control with the same keyboard behaviour
    - Colour counties by class with a pattern per class (reuse the existing hatch for "Models disagree"), four-class legend with definitions, visible text that two models exist and agreement is not a probability, per-model values in the county detail, class column in the map table
    - Load the Exports through `useSlice` with the validators; no animation under `prefers-reduced-motion`
    - _Requirements: 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 2.10, 2.11, 6.5, 6.6, 6.7, 6.8, 6.9, 7.7_
  - [ ] 2.9 Write unit test with class counts read from the Exports (~25 min)
    - File `unit/agreementReal.unit.ts`: read `coverage_projected.csv` and the GeoJSON at test time; compare `agreementCounts` with an independent count; no hard-coded numbers
    - _Requirements: 2.15, 8.2_
  - [ ] 2.10 Write e2e spec for the Agreement_View (~60 min)
    - Legend with four classes, "exploratory" in control, legend and accessible name, keyboard operation, table, 200 percent text, contrast, axe, 390 px and 1440 px overflow
    - _Requirements: 2.2, 2.8, 2.9, 2.10, 2.12, 6.1, 6.2, 6.3_

- [ ] 3. Checkpoint: Requirement 2 (~30 min)
  - Run the Test_Suites. Ensure all tests pass, ask the user if questions arise.

- [ ] 4. Requirement 3: exploratory paired-scenario comparison (~500 min)
  - [ ] 4.1 Add `parseRecords` and `toCsv` to `src/data/csv.ts` (~30 min)
    - `toCsv(records)` follows RFC 4180 (CRLF, quote on comma, quote, CR or LF, double the quotes); `parseCsv` builds on `parseRecords` with unchanged behaviour
    - _Requirements: 3.11, 3.12_
  - [ ] 4.2 Write property test for CSV round trip (~25 min)
    - File `unit/csvRoundTrip.unit.ts`; generators include commas, quotes, CR, LF and non-ASCII text
    - **Property 7: Comparison CSV round trip and escaping**
    - **Validates: Requirements 3.10, 3.11, 3.12, 3.22**
  - [ ] 4.3 Create `src/pages/next/pairing.ts` (~60 min)
    - `scenariosOf`, `countiesOf`, `greatCircleKm`, `compareScenarios`, `withinCounts` as in the design; overlap by exact `region_id`, distance rounded to 1 km, inclusive `<=`, overlaps excluded from within-counts, identical and empty cases
    - _Requirements: 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9_
  - [ ] 4.4 Write property test for overlap and swap symmetry (~20 min)
    - File `unit/pairingOverlap.unit.ts`
    - **Property 3: Overlap equals the intersection and is symmetric**
    - **Validates: Requirements 3.3, 3.20**
  - [ ] 4.5 Write property test for distance symmetry and zero overlap distance (~20 min)
    - File `unit/pairingDistance.unit.ts`
    - **Property 4: Distances are symmetric and zero for overlaps**
    - **Validates: Requirements 3.7, 3.21**
  - [ ] 4.6 Write property test for monotonic within-counts (~20 min)
    - File `unit/pairingCounts.unit.ts`
    - **Property 5: Within-counts are monotonic and partition each Scenario**
    - **Validates: Requirements 3.6, 3.21**
  - [ ] 4.7 Write property test for identical scenarios (~15 min)
    - File `unit/pairingIdentical.unit.ts`
    - **Property 6: Identical scenarios overlap completely**
    - **Validates: Requirements 3.8**
  - [ ] 4.8 Add `validateAllocation` and wire it into the plugin (~40 min)
    - Required columns, finite `lat` in -90..90 and `lon` in -180..180, finite budget, no duplicate `region_id` within one Scenario; errors name export, row and check
    - _Requirements: 3.18, 7.1, 7.4_
  - [ ] 4.9 Extend validator property tests to the allocation validator (~25 min)
    - File `unit/allocationValidator.unit.ts`, idempotence and single-field corruption
    - **Property 8: Validators accept their own accepted output**
    - **Property 9: Validators reject a single corrupted field and name it**
    - **Validates: Requirements 3.18, 7.9, 7.10**
  - [ ] 4.10 Build `PairedComparison.tsx` and mount it in the Planner (~120 min)
    - Read `pages/WhatToTestNext.tsx`, `pages/next/PlannerControls.tsx` and `e2e/planner-tabs.spec.ts` first; load with `React.lazy`
    - Scenario A and B selects, 50/100/150 km radio group, results table, overlap list, messages for identical and empty cases, polite live region, "exploratory" in heading, controls and accessible name, climate-suitability wording
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.8, 3.9, 3.13, 3.14, 3.15, 3.16, 3.17, 3.19, 6.5, 6.6, 6.7, 6.8, 6.9, 8.4_
  - [ ] 4.11 Add `comparisonCsv` and the export control (~45 min)
    - Metadata record with "exploratory", both Scenarios and the distance value; header record; one record per county of either Scenario; Blob download with the object URL revoked; inline error if creation fails
    - _Requirements: 3.10, 3.11, 3.12, 8.6_
  - [ ] 4.12 Write unit test on the real allocation Export (~20 min)
    - File `unit/pairingReal.unit.ts`: for two real scenarios, overlap equals the independent ID-set intersection; no hard-coded numbers
    - _Requirements: 3.23, 8.2_
  - [ ] 4.13 Write e2e spec for the Paired_Comparison (~60 min)
    - Selects, radio group, live-region text, CSV download content, keyboard, 200 percent text, contrast, axe, 390 px and 1440 px overflow, existing Planner phone budgets unchanged
    - _Requirements: 3.13, 3.14, 3.15, 3.17, 6.1, 6.2, 6.3, 6.4_

- [ ] 5. Checkpoint: Requirement 3 (~30 min)
  - Run the Test_Suites. Ensure all tests pass, ask the user if questions arise.

- [ ] 6. Requirement 4: difference from the ridge baseline (~300 min)
  - [ ] 6.1 Create `src/pages/prediction/ridgeDiff.ts` (~50 min)
    - `RIDGE` filter (`reference == "ridge"`, `weighting == "plot_weighted"`, `partition == "primary"`), `selectRidgeRows`, `roundingTolerance` from text decimals, `validatePairedRidge` with all checks from the design
    - _Requirements: 4.1, 4.9, 4.10, 4.11_
  - [ ] 6.2 Write property test for ridge row selection (~20 min)
    - File `unit/ridgeSelect.unit.ts`
    - **Property 10: Ridge row selection returns only the confirmed rows, one per model**
    - **Validates: Requirements 4.1, 4.9**
  - [ ] 6.3 Write property test for displayed difference and interval (~25 min)
    - File `unit/ridgeDiff.unit.ts`
    - **Property 11: Displayed difference equals the export and lies inside its interval**
    - **Validates: Requirements 4.1, 4.2, 4.10, 4.11, 4.17**
  - [ ] 6.4 Wire `validatePairedRidge` into the plugin and the prediction data contract (~35 min)
    - Plugin check for `paired_uncertainty_site_clustered.csv`; extend `pairedContract` in `pages/prediction/data.ts` to the full column list; add idempotence and corruption property tests in `unit/ridgeValidator.unit.ts`
    - **Property 8: Validators accept their own accepted output**
    - **Property 9: Validators reject a single corrupted field and name it**
    - **Validates: Requirements 4.10, 7.9, 7.10**
  - [ ] 6.5 Build `RidgeDifference.tsx` and place it on the Yield_Benchmark (~100 min)
    - Read `pages/prediction/sections.tsx` first; table in a named, focusable scroll region; inline SVG interval graphic with labelled zero line, `role="img"` and a text alternative; text naming reference, weighting, partition, site-clustered bootstrap, `n_sites` and `n_valid_draws`; verdict wording exactly as exported; Test_Year_Result untouched; no animation
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8, 4.9, 4.12, 4.13, 4.14, 4.15, 6.5, 6.6, 6.7, 6.8, 6.9_
  - [ ] 6.6 Write unit test comparing rendered values with the Export (~25 min)
    - File `unit/ridgeReal.unit.ts`: read rows at test time, including `genomic_ridge_env_only`; no hard-coded numbers
    - _Requirements: 4.16, 8.2_
  - [ ] 6.7 Write e2e spec for the Yield_Benchmark differences (~45 min)
    - Table and graphic show the same values, zero-line label, verdict text, 200 percent scroll region, contrast, axe, 390 px and 1440 px overflow
    - _Requirements: 4.7, 4.8, 4.12, 4.13, 4.14, 6.1, 6.2, 6.3_

- [ ] 7. Checkpoint: Requirement 4 (~30 min)
  - Run the Test_Suites. Ensure all tests pass, ask the user if questions arise.

- [ ] 8. Requirement 5: regrouped Methods page (~245 min)
  - [ ] 8.1 Inventory content, anchors and routes (~25 min)
    - Read `src/route.ts`, `unit/route.unit.ts`, `ExportMetadata.tsx`, `documents.tsx`, `DataAndMethods.tsx`; list every heading id, link and anchor used by tests; save the "before" snapshot from commit 3169a36 for the retention test
    - _Requirements: 5.2, 5.6, 5.13_
  - [ ] 8.2 Create `sections.ts` and regroup `MethodsView.tsx` (~90 min)
    - Eight sections in the confirmed order, one `<h2>` each, existing heading ids kept, other headings demoted to `<h3>`, no skipped levels, no content removed
    - _Requirements: 5.1, 5.2, 5.6, 5.7, 5.9, 5.11, 5.12_
  - [ ] 8.3 Add the on-page navigation and register new anchors (~45 min)
    - `<nav aria-label="On this page">` with eight anchor links; new anchors recognised in `route.ts`; focus moves to the section heading; fragment on load scrolls to the section; reduced motion respected
    - _Requirements: 5.3, 5.4, 5.5, 5.6, 5.10, 5.12_
  - [ ] 8.4 Write the content-retention unit test (~40 min)
    - File `unit/methodsRetention.unit.ts`: every link in `sources.ts` and `verifiedLinks.ts` appears on the page; the heading and link-destination sets match the "before" snapshot; no typed-in expected values
    - _Requirements: 5.13, 5.14_
  - [ ] 8.5 Update and extend e2e for Methods (~45 min)
    - `e2e/methods.spec.ts` changed only in selectors and anchors; add checks for section order, one H2 per section, heading levels, nav links, axe, 200 percent text, 390 px and 1440 px overflow
    - _Requirements: 5.4, 5.7, 5.10, 5.11, 5.15, 6.1, 6.2, 6.3_

- [ ] 9. Checkpoint: Requirement 5 (~30 min)
  - Run the Test_Suites. Ensure all tests pass, ask the user if questions arise.

- [ ] 10. Commit Requirements 2 to 5 on `design/codex-revision` (~45 min)
  - [ ] 10.1 Update visual snapshots for touched views and write delivery notes (~30 min)
    - Run `npm run test:visual:update` only for views changed by this spec; list each changed snapshot in the delivery notes; confirm no Export, manuscript or scientific code file changed and no download other than the Comparison_CSV was added
    - _Requirements: 8.5, 8.6_
  - [ ] 10.2 Run the Test_Suites once more and commit (~15 min)
    - Confirm the branch; stage files by name; commit Requirements 2 to 5 as one commit separate from Requirement 1; do not push
    - _Requirements: 8.1, 8.7_

## Notes

- Property-test sub-tasks are required, not optional. No sub-task is marked with `*`.
- Each property test lives in its own file so tasks in one wave do not write to the same file.
- Time estimates: Requirement 1 about 105 min, Requirement 2 about 445 min, Requirement 3 about 500 min, Requirement 4 about 300 min, Requirement 5 about 245 min, four checkpoints at 30 min each (120 min), final commit 45 min. Total about 1,760 min.
- Do not loosen any budget in `e2e/layout.spec.ts`, `contrast.spec.ts`, `text200.spec.ts` or `check-bundle.mjs`.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2"] },
    { "id": 2, "tasks": ["1.3"] },
    { "id": 3, "tasks": ["1.4"] },
    { "id": 4, "tasks": ["1.5"] },
    { "id": 5, "tasks": ["2.1"] },
    { "id": 6, "tasks": ["2.2", "2.3", "2.4"] },
    { "id": 7, "tasks": ["2.5"] },
    { "id": 8, "tasks": ["2.6", "2.7", "2.8"] },
    { "id": 9, "tasks": ["2.9", "2.10"] },
    { "id": 10, "tasks": ["4.1", "4.3"] },
    { "id": 11, "tasks": ["4.2", "4.4", "4.5", "4.6", "4.7", "4.8"] },
    { "id": 12, "tasks": ["4.9", "4.10", "4.12"] },
    { "id": 13, "tasks": ["4.11"] },
    { "id": 14, "tasks": ["4.13"] },
    { "id": 15, "tasks": ["6.1"] },
    { "id": 16, "tasks": ["6.2", "6.3", "6.4", "6.5"] },
    { "id": 17, "tasks": ["6.6", "6.7"] },
    { "id": 18, "tasks": ["8.1"] },
    { "id": 19, "tasks": ["8.2"] },
    { "id": 20, "tasks": ["8.3", "8.4"] },
    { "id": 21, "tasks": ["8.5"] },
    { "id": 22, "tasks": ["10.1"] },
    { "id": 23, "tasks": ["10.2"] }
  ]
}
```
