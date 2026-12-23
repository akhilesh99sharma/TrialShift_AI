# Implementation Plan: codex-design-completion

## Overview

All work happens in `web/` on branch `design/codex-revision`. Requirement 1 is finished and committed alone first. Requirements 2 to 5 follow in order, each ending with a quick check (`npm run build`, `npm run test:unit` and the Playwright specs touching that page). One full checkpoint runs all Test_Suites before a second commit covers Requirements 2 to 5. Nothing is pushed.

Test_Suites, run from `web/`: `npm run build`, `npm run check:bundle`, `npm run test:unit`, `npx playwright test`, `npx playwright test -c playwright.viewports.config.ts`.

Language: TypeScript. Property tests use `fast-check` with at least 100 runs and a comment `Feature: codex-design-completion, Property N: <title>`. Each item has one unit file holding its property tests, validator idempotence and single-field corruption cases. Time estimates are rough. Requirements 2 to 5 plus the final check and commit: about 485 min (about 8 h). Including finished Requirement 1 (105 min): about 590 min.

## Tasks

- [x] 1. Finish Requirement 1: landing statistics within the phone height budget (~105 min)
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
  - [x] 1.5 Commit Requirement 1 alone on `design/codex-revision` (~10 min)
    - Confirm the branch with `git branch --show-current`; stage only the Requirement 1 files by name; commit; do not push
    - _Requirements: 8.7_

- [x] 2. Requirement 2: exploratory model-agreement view (~120 min)
  - [x] 2.1 Create agreement core, validator and the shared minimal validation plugin (~35 min)
    - `src/data/agreement.ts`: `CLIMATE_MODELS`, `AgreementClass`, `AGREEMENT_LABEL`, `classifyAgreement`, `agreementCounts`, `validateAgreementInputs` (counts within `n_models`, two known models, IDs within the 997 counties, `above_threshold` agrees with `coverage_distance > threshold`); return every failed check naming export, row and check
    - `vite/exportValidationPlugin.mjs` plus `.d.mts`, registered in `vite.config.ts` after `landingSummaryPlugin()`: structure, ranges and manifest `status === "computed"` only; `buildStart`; one error listing all failures; embeds nothing; add shared `checkManifest`
    - _Requirements: 2.1, 2.3, 2.13, 2.14, 2.16, 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.8_
  - [x] 2.2 Add the agreement view to the Climate_Map (~45 min)
    - Read `pages/where/parts.tsx` (`MetricSwitch`) and `ui/MapPanel.tsx` first; "Model agreement (exploratory)" control with the same keyboard behaviour; class colours with a pattern per class, four-class legend with definitions, visible text that two models exist and agreement is not a probability, per-model values in the county detail, class column in the map table
    - Load Exports through `useSlice` with the validator; no animation under `prefers-reduced-motion`
    - _Requirements: 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 2.10, 2.11, 6.5, 6.6, 6.7, 6.8, 6.9, 7.7_
  - [x] 2.3 Write `unit/agreement.unit.ts` with the property tests (~20 min)
    - **Property 1: Agreement classification is idempotent and model-order symmetric**
    - **Property 2: Agreement class matches the per-county model counts**
    - **Property 8: Validators accept their own accepted output** (agreement validator and `validateLandingSummary`)
    - **Property 9: Validators reject a single corrupted field and name it** (same validators)
    - Real-Export case: read `coverage_projected.csv` and the GeoJSON at test time and compare `agreementCounts` with an independent count; no hard-coded numbers
    - **Validates: Requirements 1.2, 1.3, 1.4, 2.1, 2.4, 2.5, 2.14, 2.15, 2.16, 7.4, 7.9, 7.10, 8.2**
  - [x] 2.4 Write the e2e spec and run the item quick check (~20 min)
    - Four-class legend, "exploratory" in control, legend and accessible name, keyboard, table, 200 percent text, contrast, axe, 390 px and 1440 px overflow
    - Run `npm run build`, `npm run test:unit` and the Playwright specs for the Where page
    - _Requirements: 2.2, 2.8, 2.9, 2.10, 2.12, 6.1, 6.2, 6.3_

- [x] 3. Requirement 3: exploratory paired-scenario comparison (~135 min)
  - [x] 3.1 Add CSV helpers, pairing logic and allocation validator (~35 min)
    - `src/data/csv.ts`: `parseRecords` and RFC 4180 `toCsv` (CRLF; quote on comma, quote, CR or LF; double quotes); `parseCsv` behaviour unchanged
    - `src/pages/next/pairing.ts`: `scenariosOf`, `countiesOf`, `greatCircleKm`, `compareScenarios`, `withinCounts`; overlap by exact `region_id`, distance rounded to 1 km, inclusive `<=`, overlaps excluded from within-counts, identical and empty cases
    - `validateAllocation` (columns, `lat` -90..90, `lon` -180..180, finite budget, no duplicate `region_id` per Scenario) wired into the plugin
    - _Requirements: 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9, 3.11, 3.12, 3.18, 7.1, 7.4_
  - [x] 3.2 Build `PairedComparison.tsx`, mount it in the Planner and add the CSV export (~45 min)
    - Read `pages/WhatToTestNext.tsx`, `pages/next/PlannerControls.tsx` and `e2e/planner-tabs.spec.ts` first; `React.lazy`
    - Scenario A and B selects, 50/100/150 km radio group, results table, overlap list, identical and empty messages, polite live region, "exploratory" in heading, controls and accessible name, climate-suitability wording
    - `comparisonCsv` with metadata record (exploratory, both Scenarios, distance), header and one record per county; Blob download with object URL revoked; inline error on failure
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.8, 3.9, 3.10, 3.11, 3.12, 3.13, 3.14, 3.15, 3.16, 3.17, 3.19, 6.5, 6.6, 6.7, 6.8, 6.9, 8.4, 8.6_
  - [x] 3.3 Write `unit/pairedComparison.unit.ts` with the property tests (~30 min)
    - **Property 3: Overlap equals the intersection and is symmetric**
    - **Property 4: Distances are symmetric and zero for overlaps**
    - **Property 5: Within-counts are monotonic and partition each Scenario**
    - **Property 6: Identical scenarios overlap completely**
    - **Property 7: Comparison CSV round trip and escaping**
    - **Property 8: Validators accept their own accepted output** (allocation validator)
    - **Property 9: Validators reject a single corrupted field and name it** (allocation validator)
    - Real-Export case: two scenarios from the real allocation Export, overlap equals the independent ID-set intersection; no hard-coded numbers
    - **Validates: Requirements 3.3, 3.6, 3.7, 3.8, 3.10, 3.11, 3.12, 3.18, 3.20, 3.21, 3.22, 3.23, 7.9, 7.10, 8.2**
  - [x] 3.4 Write the e2e spec and run the item quick check (~25 min)
    - Selects, radio group, live-region text, CSV download content, keyboard, 200 percent text, contrast, axe, 390 px and 1440 px overflow, existing Planner phone budgets unchanged
    - Run `npm run build`, `npm run test:unit` and the Playwright specs for the Planner
    - _Requirements: 3.13, 3.14, 3.15, 3.17, 6.1, 6.2, 6.3, 6.4_

- [x] 4. Requirement 4: difference from the ridge baseline (~100 min)
  - [x] 4.1 Create `ridgeDiff.ts`, validator and contract (~25 min)
    - `src/pages/prediction/ridgeDiff.ts`: `RIDGE` filter (`reference == "ridge"`, `weighting == "plot_weighted"`, `partition == "primary"`), `selectRidgeRows`, `roundingTolerance`, `validatePairedRidge`; extend `pairedContract` in `pages/prediction/data.ts`; wire the check into the plugin
    - _Requirements: 4.1, 4.9, 4.10, 4.11, 7.1_
  - [x] 4.2 Build `RidgeDifference.tsx` on the Yield_Benchmark (~35 min)
    - Read `pages/prediction/sections.tsx` first; table in a named, focusable scroll region; inline SVG interval graphic with labelled zero line, `role="img"` and text alternative; text naming reference, weighting, partition, site-clustered bootstrap, `n_sites`, `n_valid_draws`; verdict wording as exported; Test_Year_Result untouched; no animation
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8, 4.9, 4.12, 4.13, 4.14, 4.15, 6.5, 6.6, 6.7, 6.8, 6.9_
  - [x] 4.3 Write `unit/ridgeDifference.unit.ts` with the property tests (~20 min)
    - **Property 10: Ridge row selection returns only the confirmed rows, one per model**
    - **Property 11: Displayed difference equals the export and lies inside its interval**
    - **Property 8: Validators accept their own accepted output** (`validatePairedRidge`)
    - **Property 9: Validators reject a single corrupted field and name it** (`validatePairedRidge`)
    - Real-Export case: rendered values against rows read at test time, including `genomic_ridge_env_only`; no hard-coded numbers
    - **Validates: Requirements 4.1, 4.2, 4.9, 4.10, 4.11, 4.16, 4.17, 7.9, 7.10, 8.2**
  - [x] 4.4 Write the e2e spec and run the item quick check (~20 min)
    - Table and graphic show the same values, zero-line label, verdict text, 200 percent scroll region, contrast, axe, 390 px and 1440 px overflow
    - Run `npm run build`, `npm run test:unit` and the Playwright specs for the Yield_Benchmark
    - _Requirements: 4.7, 4.8, 4.12, 4.13, 4.14, 6.1, 6.2, 6.3_

- [x] 5. Requirement 5: regrouped Methods page (~95 min)
  - [x] 5.1 Inventory anchors and regroup `MethodsView.tsx` (~35 min)
    - Read `src/route.ts`, `unit/route.unit.ts`, `ExportMetadata.tsx`, `documents.tsx`, `DataAndMethods.tsx`; save the "before" snapshot from commit 3169a36
    - Create `sections.ts`; eight sections in the confirmed order, one `<h2>` each, existing heading ids kept, other headings demoted to `<h3>`, no skipped levels, no content removed
    - _Requirements: 5.1, 5.2, 5.6, 5.7, 5.9, 5.11, 5.12, 5.13_
  - [x] 5.2 Add the on-page navigation and register new anchors (~20 min)
    - `<nav aria-label="On this page">` with eight anchor links; new anchors recognised in `route.ts`; focus moves to the section heading; fragment on load scrolls to the section; reduced motion respected
    - _Requirements: 5.3, 5.4, 5.5, 5.6, 5.10, 5.12_
  - [x] 5.3 Write `unit/methodsContent.unit.ts` (~20 min)
    - Every link in `sources.ts` and `verifiedLinks.ts` appears on the page; heading and link-destination sets match the "before" snapshot; no typed-in expected values
    - _Requirements: 5.13, 5.14_
  - [x] 5.4 Update the e2e spec and run the item quick check (~20 min)
    - `e2e/methods.spec.ts` changed only in selectors and anchors; add section order, one H2 per section, heading levels, nav links, axe, 200 percent text, 390 px and 1440 px overflow
    - Run `npm run build`, `npm run test:unit` and the Methods Playwright specs
    - _Requirements: 5.4, 5.7, 5.10, 5.11, 5.15, 6.1, 6.2, 6.3_

- [x] 6. Full checkpoint and commit of Requirements 2 to 5 (~35 min)
  - [x] 6.1 Run all Test_Suites and refresh visual baselines for touched pages (~25 min)
    - `npm run build`, `npm run check:bundle`, `npm run test:unit`, `npx playwright test`, `npx playwright test -c playwright.viewports.config.ts` (including viewport config and visual baselines)
    - View each changed screenshot first, then run `npm run test:visual:update` for touched pages only; list changes in the delivery notes; confirm no Export, manuscript or scientific code file changed and no download other than the Comparison_CSV was added
    - _Requirements: 6.2, 6.3, 8.1, 8.5, 8.6_
  - [x] 6.2 Commit Requirements 2 to 5 (~10 min)
    - Confirm the branch with `git branch --show-current`; stage files by name; one commit separate from Requirement 1; do not push
    - _Requirements: 8.7_

## Notes

- Property-test sub-tasks are required, not optional. No sub-task is marked with `*`.
- One unit file per item holds its properties, validator idempotence and corruption cases.
- Estimates: Requirement 2 about 120 min, Requirement 3 about 135, Requirement 4 about 100, Requirement 5 about 95, final check and commit 35. Total for Requirements 2 to 5 about 485 min (about 8 h); with Requirement 1 about 590 min.
- Do not loosen any budget in `e2e/layout.spec.ts`, `contrast.spec.ts`, `text200.spec.ts` or `check-bundle.mjs`. No hard-coded result numbers in tests or code.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["2.1"] },
    { "id": 1, "tasks": ["2.2", "2.3"] },
    { "id": 2, "tasks": ["2.4"] },
    { "id": 3, "tasks": ["3.1"] },
    { "id": 4, "tasks": ["3.2", "3.3"] },
    { "id": 5, "tasks": ["3.4"] },
    { "id": 6, "tasks": ["4.1"] },
    { "id": 7, "tasks": ["4.2", "4.3"] },
    { "id": 8, "tasks": ["4.4"] },
    { "id": 9, "tasks": ["5.1"] },
    { "id": 10, "tasks": ["5.2", "5.3"] },
    { "id": 11, "tasks": ["5.4"] },
    { "id": 12, "tasks": ["6.1"] },
    { "id": 13, "tasks": ["6.2"] }
  ]
}
```