# Implementation Plan: trialshift-revision

## Overview

This plan implements the approved design in `design.md` for Phases 1 to 3. Each leaf task is one work unit (W1.xx or W2.xx) of 15 to 45 minutes. Phase 3 (task 19) is executable since 2026-12-21 (D-047). Phase 4 and 5 work and the units cut by the owner on 2026-12-20 stay in the last sections as optional tasks, labelled "deferred until owner review after Phase 2". The queue does not run them.

Owner cuts applied: compare plans (W2.31), one-page brief (W2.32), Count_Mode data gate and UI (W1.35, W1.36) and print layout (W2.28) are deferred. Count_Mode stays hidden. The Phase 1 Python equal-cost experiment and its export stay in scope. `fast-check` and a second Playwright unit config are approved.

### Estimates

| Phase | Leaf tasks | Checkpoint | Total minutes | Total hours |
|---|---|---|---|---|
| Phase 1 (tasks 1 to 8) | 43 | 30 min | 1,595 | 26.6 |
| Phase 2 (tasks 9 to 17) | 40 | 40 min | 1,480 | 24.7 |
| Phases 1 and 2 | 83 | 70 min | 3,075 | 51.3 |
| Deferred cut units (task 18) | 5 | none | 175 | 2.9 |
| Phase 3 (task 19) | 31 | included (19.31, 40 min) | 1,200 | 20.0 |
| Deferred Phases 4 and 5 (tasks 20 and 21) | 9 | none | not sized | not scheduled |

## Tasks

### Phase 1: Scientific and technical corrections (26.6 h)

- [ ] 1. Process safeguards, tracker and run isolation (175 min)
  - [x] 1.1 Implement the append-only tracker and decision-log helper and take the backup (~40 min)
    - Work unit W1.01. Create `scripts/revision_tracker.py` with `backup_docs`, `ensure_section`, `append_tracker_row`, `update_tracker_status`, `append_effort_row`, `cumulative_hours`, `overrun_statement`, `append_decision_row` as in design C1. Detect CRLF or LF per file, verify the prefix bytes after every append, truncate back on failure. Expose no whole-file write.
    - Run `backup_docs` for `docs/TASK_TRACKER.md` and `docs/decision_log.md` to a timestamped folder outside the repository before any other edit, and keep the printed path for task 1.3.
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.8_
  - [x] 1.2 Test the helper on temporary copies (~30 min)
    - Work unit W1.02. Hypothesis tests in `tests/unit/test_revision_tracker.py` using temp copies only, never the real docs.
    - **Property 12: Tracker appends preserve the file and add one row**
    - **Property 13: Decision IDs continue the sequence**
    - **Property 14: Revision rows are classified once and effort overrun is reported**
    - **Validates: Requirements 2.1, 2.2, 2.3, 2.5, 2.7, 2.8**
  - [x] 1.3 Append the revision section, the two gates and the owner decisions (~35 min)
    - Work unit W1.05. With the verified helper, append the "trialshift-revision" section and first tracker row (with the backup path from 1.1). Append the two gates (`revision-phase3-compute-increase`, `revision-phase5-public-data-evaluation`, date 2026-12-20, approved) and the owner decisions of 2026-12-20 as D-030 onward: footer wording only, Count_Mode hidden, Pilot_Region default of 15 New York counties, the five cuts, approval of `fast-check` and the unit config, the five requirement adjustments.
    - Add `scripts/check_public_data.py` (field-name denylist, Fictional_Fixture coordinates, `private: true`) and `tests/unit/test_revision_encoding.py` (strict UTF-8 and mojibake check, `ÃƒÂ¯Ã‚Â¿Ã‚Â½` in `MapPanel.tsx`).
    - **Property 15: Public data never carries private fields**
    - **Validates: Requirements 3.7**
    - _Requirements: 2.4, 2.6, 2.7, 2.10, 3.7_
  - [x] 1.4 Implement `RevisionRun` and `OriginalsGuard` (~40 min)
    - Work unit W1.03. Create `src/trialshift/revision/layout.py` with `RevisionRun.start/write_path/finish`, `OriginalsGuard.snapshot/assert_writable/verify`, `OriginalWriteRefused`, `OriginalsChanged`, and the prefix check on `outputs/decision_log.jsonl`.
    - _Requirements: 3.1, 3.2, 3.4, 3.5_
  - [x] 1.5 Test the guard (~30 min)
    - Work unit W1.04. Tests in `tests/unit/test_revision_layout.py` on a synthetic outputs tree.
    - **Property 10: A revision run leaves original files byte-identical**
    - **Property 11: Writes into originals are refused and name the file**
    - **Validates: Requirements 3.1, 3.2, 6.7, 12.4, 13.3**

- [ ] 2. Guided tour on request only (195 min)
  - [x] 2.1 Implement `tourReducer` and safe storage, remove the auto-start (~40 min)
    - Work unit W1.06. Pure reducer with events START, NEXT, BACK, DONE, SKIP, ESC, GO, TARGET_MISSING, LOAD. Storage reads and writes inside `try`; `markTourDone` never opens the Tour. Remove the redirect to `#/map` and the `inert` auto-start path.
    - **Property 16: The Tour reducer never navigates or opens by itself**
    - **Validates: Requirements 1.1, 1.3, 1.5, 1.6**
    - _Requirements: 1.1, 1.3, 1.6_
  - [x] 2.2 Per-route Tour steps, `data-tour` hooks and "Take a tour" entries (~35 min)
    - Work unit W1.07. Add `TOURS` per route, `data-tour` and `data-tour-focus` hooks, and the "Take a tour" control in the footer and the phone menu.
    - _Requirements: 1.2, 1.9_
  - [x] 2.3 Implement `placeDialog` and integrate `TourView` (~45 min)
    - Work unit W1.08. Pure placement function (below, above, right, left, full-width sheet under 640 px) and its use in the view.
    - **Property 17: The Tour dialog never covers its target**
    - **Validates: Requirements 1.4**
    - _Requirements: 1.4_
  - [x] 2.4 Restore hash, query, scroll and focus on close (~30 min)
    - Work unit W1.09. Store start hash with query, `scrollY` and opener id on START and restore them on DONE, SKIP and ESC.
    - _Requirements: 1.5_
  - [x] 2.5 Tour browser specs and fixture change (~45 min)
    - Work unit W1.10. Remove the Tour storage preseed from `e2e/helpers.ts`. Specs for empty, blocked and repeat storage, the four direct entries, bounding boxes at 375 and 390 px, and restore of hash, scroll and focus.
    - _Requirements: 1.4, 1.5, 1.7, 1.8_

- [ ] 3. Keyed lookup and export contract (160 min)
  - [x] 3.1 Add the unit-test config and `fast-check` (~20 min)
    - Work unit W1.12. Add `playwright.unit.config.ts` (no browser, no web server), the dev dependency `fast-check` and `npm run test:unit`. Approved by the owner.
    - _Requirements: 7.1_
  - [x] 3.2 Implement `keyed.ts` (~40 min)
    - Work unit W1.11. `ResultKey`, `buildKeyedTable`, `Lookup`, the three error classes, and the `matchedAdapter`, `equalCostAdapter` and `selectionAdapter`.
    - _Requirements: 7.1, 7.2, 7.3, 7.4_
  - [x] 3.3 Keyed lookup fixtures and property tests (~35 min)
    - Work unit W1.13. Include the truly-missing-data fixture that shows "Not evaluated yet".
    - **Property 1: Keyed lookup is independent of row order**
    - **Property 2: Duplicate keys are rejected**
    - **Property 3: An absent key is "not evaluated", never zero or a neighbour**
    - **Property 4: Rows that disagree with the Manifest are rejected**
    - **Validates: Requirements 7.1, 7.2, 7.3, 7.4, 7.5, 7.7**
  - [x] 3.4 Implement `export_contract.py` (~35 min)
    - Work unit W1.14. `validate_result_table` and `ExportContractError` as in design C10.
    - _Requirements: 7.2, 7.4_
  - [x] 3.5 Contract tests and shared golden fixture (~30 min)
    - Work unit W1.15. Python test writes the golden CSV and Manifest pair that the TypeScript test reads.
    - **Property 2: Duplicate keys are rejected** (Python side)
    - **Validates: Requirements 7.2**

- [ ] 4. Equal-cost experiment and export (370 min)
  - [x] 4.1 Add the `equal_cost` block and its validation (~20 min)
    - Work unit W1.16. Add `equal_cost` to `configs/allocation.yaml` and `validate_equal_cost_config`. Keep values out of code (`test_no_hardcoded_params.py`).
    - _Requirements: 6.2, 6.4_
  - [x] 4.2 Extract `build_studies` with a parity test (~40 min)
    - Work unit W1.17. Extract from `runner.run` into `forward.py` without editing `runner.py`. The parity test shows the same candidate ids, weights and base distances.
    - _Requirements: 6.1_
  - [x] 4.3 Implement `run_equal_cost` and row builders (~45 min)
    - Work unit W1.18. Unit-cost `Cell` per k, `equal_cost_rows`, `equal_cost_selection_rows`, `meets_k` and `shortfall_reason`.
    - _Requirements: 6.2, 6.3, 6.4, 6.5, 6.6_
  - [x] 4.4 Implement overlap and first-pick beneficiaries (~40 min)
    - Work unit W1.19. `displayed_low_cost_set`, `overlap`, `first_pick_beneficiaries`, with their property tests.
    - **Property 8: Overlap with the displayed set is bounded**
    - **Property 9: First-pick beneficiaries add up to the marginal gain**
    - **Validates: Requirements 5.6, 6.8**
    - _Requirements: 5.6, 6.8_
  - [x] 4.5 Implement the revision runner and script (~45 min)
    - Work unit W1.20. `revision_runner.py` and `scripts/run_equal_cost.py` with `--smoke` writing under `outputs/smoke/revision/`. Write the three CSVs, Manifests (label SIMULATED) and `equal_cost_checks.json` through `ExportWriter`.
    - _Requirements: 6.5, 6.6, 6.7_
  - [x] 4.6 Equal-cost invariant property tests (~45 min)
    - Work unit W1.21. Use small synthetic problems and the DEMO fixture.
    - **Property 5: Every comparator has exactly k distinct sites or a recorded shortfall**
    - **Property 6: A unit-cost cell equals direct greedy selection**
    - **Property 7: Equal-cost greedy results are consistent in k**
    - **Validates: Requirements 6.1, 6.2, 6.3, 6.4, 6.6**
  - [x] 4.7 Expensive-candidate fixture and unit-versus-cost parity (~35 min)
    - Work unit W1.22. Three candidates where the expensive one wins under unit costs and loses under cost weighting. Assert the two selections differ.
    - _Requirements: 6.1, 7.6_
  - [x] 4.8 Run the real Equal_Cost_Experiment and record it (~30 min)
    - Work unit W1.23. Run `scripts/run_equal_cost.py`, review `equal_cost_checks.json` and shortfalls, confirm `originals_guard.json` verdict is ok, append the tracker row through the helper.
    - _Requirements: 6.2, 6.6, 6.7_
  - [x] 4.9 Implement `build_revision_index.py` (~30 min)
    - Work unit W1.24. Index completed runs with guard verdict ok, with `publish_as` slugs.
    - _Requirements: 6.7_
  - [x] 4.10 Revision path in `build_showcase_data.py` (~40 min)
    - Work unit W1.25. Read the revision index, validate with `export_contract` and `check_public_data`, publish under `publish_as`, fail on a slug collision with an original export. Add tests.
    - _Requirements: 3.7, 6.7_

- [ ] 5. Matched-budget Planner and gap wording (360 min)
  - [x] 5.1 Implement `plan.ts` and `DEFAULT_PLAN` (~40 min)
    - Work unit W1.26. `resolvePlan`, `reductionSentence`, `horizonLabel`. Unit test against the real export: 39.6% greedy, 19.3% random mean, spend 20.0, 10 selections.
    - **Property 20: A plan resolves to exactly the requested export row**
    - **Validates: Requirements 4.3, 4.4, 4.7, 12.3**
    - _Requirements: 4.1, 4.5_
  - [x] 5.2 Extract `usePlanner` and URL state without visual change (~45 min)
    - Work unit W1.27. One `PlanKey` and one `PlanResult` per view state.
    - _Requirements: 4.2_
  - [x] 5.3 Plan cards and sentence with `data-plan-key` (~40 min)
    - Work unit W1.28.
    - _Requirements: 4.3, 4.4, 4.5_
  - [x] 5.4 Bind chart, map, table and download to the plan (~45 min)
    - Work unit W1.29. Remove the what-if default. Browser test that all five views show the same plan key.
    - _Requirements: 4.2, 4.6, 4.7_
  - [x] 5.5 Hypothetical and horizon labels, download header (~35 min)
    - Work unit W1.30.
    - _Requirements: 4.7, 12.1, 12.2, 12.3_
  - [x] 5.6 Advanced varying-costs option (~25 min)
    - Work unit W1.31.
    - _Requirements: 4.8_
  - [x] 5.7 Multiplier explanation, Own_Gap and Marginal_Contribution panel with counts (~40 min)
    - Work unit W1.32. Counts 997, 201 and 78 read from exports.
    - _Requirements: 5.3, 5.4, 5.5_
  - [x] 5.8 First-pick beneficiaries explanation (~30 min)
    - Work unit W1.33. Read from `first_pick_beneficiaries.csv` through the revision publish path.
    - _Requirements: 5.6_
  - [x] 5.9 Correct the `countView.ts` comment, remove `budgetCompare`, swap the Overview figure (~35 min)
    - Work unit W1.34. Leave `countView.ts` in place and add no Count_Mode toggle. Add source checks for "Every site counts the same" and "50.3%".
    - _Requirements: 4.6, 5.1, 5.2, 5.3_
  - [x] 5.10 README, `docs/methodology.md` and stale statements (~25 min)
    - Work unit W1.37. Add the time-horizon statement. Edit docs, never regenerate the tracker.
    - _Requirements: 12.5, 13.1_

- [ ] 6. Benchmark page corrections (155 min)
  - [x] 6.1 Implement `populations.ts` (~35 min)
    - Work unit W1.38. Full and evaluated populations per partition.
    - **Property 23: Benchmark counts follow the selected task**
    - **Validates: Requirements 8.1, 8.3, 8.4**
    - _Requirements: 8.1, 8.2, 8.5_
  - [x] 6.2 Drive the benchmark cards by the selected task (~35 min)
    - Work unit W1.39. Replace the mixed first-split counts.
    - _Requirements: 8.3, 8.4_
  - [x] 6.3 Implement `claims.ts` (~40 min)
    - Work unit W1.40. Pure functions, verified against the real exports in `npm run check`.
    - **Property 24: Benchmark statements agree with the exported metrics**
    - **Validates: Requirements 9.2, 9.4, 9.5, 9.6, 9.8**
    - _Requirements: 9.4, 9.5, 9.6, 9.8_
  - [x] 6.4 Model roles, same-baseline deltas, precision, lead question, navigation label (~45 min)
    - Work unit W1.41. Keep the realized-weather warning.
    - _Requirements: 9.1, 9.2, 9.3, 9.7_

- [ ] 7. Map wording, shares and footer (150 min)
  - [x] 7.1 Implement `shares.ts` and replace the share wording (~35 min)
    - Work unit W1.42. Add a source check for "set by design" near a percentage.
    - **Property 25: Share and count derivations match their sources**
    - **Validates: Requirements 5.5, 10.2, 11.2**
    - _Requirements: 10.1, 10.2, 10.3, 10.4, 10.5_
  - [x] 7.2 Map figures: means, historical share, ensemble note, white areas, SSP pairing (~40 min)
    - Work unit W1.43.
    - _Requirements: 11.1, 11.2, 11.3, 11.5, 11.6_
  - [x] 7.3 Shared colour scale (~40 min)
    - Work unit W1.44. Optional `scaleValues` prop on `MapPanel`. Check `ÃƒÂ¯Ã‚Â¿Ã‚Â½` stays after the edit.
    - **Property 26: Two maps shown together share one colour scale**
    - **Validates: Requirements 11.4**
    - _Requirements: 2.10, 11.4_
  - [x] 7.4 Footer text, stale-polygon note, remove raw file names and run IDs (~35 min)
    - Work unit W1.45. Footer reads "Public research prototype ÃƒÂ¯Ã‚Â¿Ã‚Â½ Precomputed results ÃƒÂ¯Ã‚Â¿Ã‚Â½ U.S. maize case study." No deployment step.
    - _Requirements: 13.1, 13.2_

- [x] 8. Phase 1 checkpoint (~30 min)
  - Work unit W1.46. Run `pytest -q` and `npm run check` in `web/`, writing output to files under `%TEMP%` (for example `$env:TEMP\trialshift_p1_pytest.txt` and `$env:TEMP\trialshift_p1_web.txt`). Do not run watchers.
  - Verify the originals guard: latest `originals_guard.json` verdict is ok and the sha256 comparison of the original `outputs/` files shows no change.
  - Capture "before redesign" screenshots of the four routes at 375, 390, 768, 1280 and 1440 px into `$env:TEMP\trialshift_shots\before` (outside `web/public`).
  - Append the actual hours for Phase 1 with `append_effort_row` and report a progress summary. Ensure all tests pass, ask the user if questions arise. No push, no deploy.
  - _Requirements: 2.8, 25_

### Phase 2: Professional website redesign (24.7 h)

- [ ] 9. Routes, navigation, lazy chunks and footer (180 min)
  - [x] 9.1 Extend `route.ts` with `NAV`, Methods anchors, `useAnchor` and aliases (~35 min)
    - Work unit W2.01. Four routes, five Navigation items, idempotent `redirectTarget`.
    - _Requirements: 21_
  - [x] 9.2 Route property tests (~30 min)
    - Work unit W2.02.
    - **Property 18: Aliases keep the query and are stable**
    - **Validates: Requirements 21.3**
  - [x] 9.3 Lazy routes, `manualChunks` and build manifest (~40 min)
    - Work unit W2.03. Import from specific files, not the `ui/index.ts` barrel, in core files.
    - _Requirements: 16_
  - [x] 9.4 `AppHeader` with five items, menu focus and Escape, tour entry (~40 min)
    - Work unit W2.04.
    - _Requirements: 21_
  - [x] 9.5 Short footer content (~35 min)
    - Work unit W2.05.
    - _Requirements: 13, 14_

- [ ] 10. Landing route (115 min)
  - [x] 10.1 Landing summary Vite plugin and validator (~40 min)
    - Work unit W2.06. `virtual:landing-summary`, `validateLandingSummary`, build fails on a missing or invalid summary.
    - **Property 27: The landing summary validator accepts exactly valid summaries**
    - **Validates: Requirements 14.3**
  - [x] 10.2 `Landing` introduction (~45 min)
    - Work unit W2.07. One H1, two paragraphs, one photograph with credit, one primary link, scope note.
    - _Requirements: 14_
  - [x] 10.3 `LandingSources` (~30 min)
    - Work unit W2.08. Five sources linking to Methods anchors.
    - _Requirements: 15_

- [ ] 11. Methods view (210 min)
  - [x] 11.1 `MethodsView` core and anchors (~45 min)
    - Work unit W2.09.
    - _Requirements: 19_
  - [x] 11.2 Source entries with link verification (~45 min)
    - Work unit W2.10. Verify primary-source links on the web before adding a URL.
    - **Property 28: Source entries never invent a link**
    - **Validates: Requirements 15.3, 15.4**
  - [x] 11.3 FAQ, About, credits and photo register (~30 min)
    - Work unit W2.11.
    - _Requirements: 17, 19_
  - [x] 11.4 Glossary, citation, export metadata, source versions, evidence register (~35 min)
    - Work unit W2.12.
    - _Requirements: 17, 19_
  - [x] 11.5 Document links with readable labels (~25 min)
    - Work unit W2.13.
    - _Requirements: 19_
  - [x] 11.6 Legacy anchors, Back and focus (~30 min)
    - Work unit W2.14.
    - _Requirements: 19, 21_

- [ ] 12. Removal of replaced components (90 min)
  - [x] 12.1 `usage-check.mjs` (~35 min)
    - Work unit W2.15. List importers in `web/src` and `web/e2e` for each delete candidate.
    - _Requirements: 16_
  - [x] 12.2 Delete Overview-only components (~25 min)
    - Work unit W2.16. Delete only when the usage check shows all importers are in the delete set. Append a decision row per deletion.
    - _Requirements: 16_
  - [x] 12.3 Delete unused ui-kit components (~30 min)
    - Work unit W2.17. Same rule as 12.2.
    - _Requirements: 16_

- [ ] 13. Tool pages (375 min)
  - [x] 13.1 `ToolHeader` (~35 min)
    - Work unit W2.18.
    - _Requirements: 18_
  - [x] 13.2 Map page restructure with the map before first scroll at 390 by 850 (~45 min)
    - Work unit W2.19.
    - _Requirements: 20, 22_
  - [x] 13.3 Map: county profile on click, extras behind actions (~45 min)
    - Work unit W2.20.
    - _Requirements: 22_
  - [x] 13.4 Map: stable colours, excluded, close and disagreement legend (~40 min)
    - Work unit W2.21.
    - _Requirements: 22_
  - [x] 13.5 Planner restructure (~45 min)
    - Work unit W2.22.
    - _Requirements: 22_
  - [x] 13.6 Planner same-scale comparison (~35 min)
    - Work unit W2.23.
    - _Requirements: 22_
  - [x] 13.7 Benchmark restructure (~45 min)
    - Work unit W2.24.
    - _Requirements: 22_
  - [x] 13.8 Benchmark: remove the duplicate grid, keep the warning (~20 min)
    - Work unit W2.25.
    - _Requirements: 22_
  - [x] 13.9 Tabular alternatives for maps and charts (~40 min)
    - Work unit W2.26.
    - _Requirements: 18, 23_
  - [x] 13.10 In-context unavailable states (~25 min)
    - Work unit W2.27.
    - _Requirements: 18_

- [ ] 14. URL state and sharing (110 min)
  - [x] 14.1 `viewState.ts` and copy link (~40 min)
    - Work unit W2.29.
    - **Property 19: View state survives a round trip through the URL**
    - **Validates: Requirements 23.1, 23.4, 23.5**
  - [x] 14.2 County to planner carry and in-plan reason (~40 min)
    - Work unit W2.30.
    - _Requirements: 23_
  - [x] 14.3 Per-route title, description, sharing image, citation (~30 min)
    - Work unit W2.33.
    - _Requirements: 25_

- [ ] 15. Performance, accessibility and tests (275 min)
  - [x] 15.1 Landing request budget and bundle check (~40 min)
    - Work unit W2.34. `scripts/check-bundle.mjs` and the Playwright network log at 390 and 1440 px. Record the measured size plus 10 percent in the tracker.
    - _Requirements: 16_
  - [x] 15.2 Viewport projects and axe (~40 min)
    - Work unit W2.35. Projects w375, w390, w768, w1280, w1440.
    - _Requirements: 24_
  - [x] 15.3 Photo contrast check (~25 min)
    - Work unit W2.36.
    - _Requirements: 24_
  - [x] 15.4 200 percent text check (~25 min)
    - Work unit W2.37.
    - _Requirements: 20_
  - [x] 15.5 Tour steps versus the new navigation test (~25 min)
    - Work unit W2.38.
    - _Requirements: 1.9_
  - [x] 15.6 Update layout and content tests, log removals (~45 min)
    - Work unit W2.39. Append a decision row for removed layout assertions.
    - _Requirements: 26_
  - [x] 15.7 Update images, tour, pages and product tests (~45 min)
    - Work unit W2.40.
    - _Requirements: 26_
  - [x] 15.8 Visual baselines (~40 min)
    - Work unit W2.41. Regenerate baselines for four routes at 1440 and 390 px and review by eye.
    - _Requirements: 24, 26_

- [ ] 16. CI file and pilot protocol documents (75 min)
  - [x] 16.1 Prepare the CI workflow file, not executed (~40 min)
    - Work unit W2.42. Write the file only. Do not run it, push it or change remotes.
    - _Requirements: 25_
  - [x] 16.2 Newcomer test and coordinator pilot protocol documents (~35 min)
    - Work unit W2.43. Documents only, no invented participants or data.
    - _Requirements: 26_

- [x] 17. Phase 2 checkpoint, then STOP for owner review (~40 min)
  - Work unit W2.44. Run `pytest -q` and `npm run check`, with output in `%TEMP%`. Verify the originals guard as in task 8.
  - Capture "after redesign" screenshots of the four routes and the Methods view at 375, 390, 768, 1280 and 1440 px into `$env:TEMP\trialshift_shots\after`, next to the "before" set from task 8.
  - Append actual Phase 2 hours and cumulative hours with the helper, add an overrun statement if the cumulative total reaches 84 hours, and report a progress summary.
  - STOP here for owner review. Do not start any task in the deferred section. Ensure all tests pass, ask the user if questions arise. No push, no deploy.
  - _Requirements: 2.8, 24, 25_

### Deferred until owner review after Phase 2

- [ ]* 18. Deferred cut units, deferred until owner review after Phase 2 (175 min)
  - [ ]* 18.1 Count_Mode data and gate (~30 min)
    - Work unit W1.35. `countMode.ts` and `countModeAvailable`.
    - **Property 21: Count_Mode is offered only for a validated export**
    - **Validates: Requirements 5.1, 6.9**
  - [ ]* 18.2 Count_Mode UI (~40 min)
    - Work unit W1.36. Label "equal cost, unit cost per site"; delete `countView.ts` after the usage check.
    - _Requirements: 6.9, 6.10_
  - [ ]* 18.3 Print layout (~25 min)
    - Work unit W2.28.
    - _Requirements: 18, 24_
  - [ ]* 18.4 Compare plans (~45 min)
    - Work unit W2.31.
    - **Property 22: Compare-plans and membership are set-consistent**
    - **Validates: Requirements 23.2, 23.3**
  - [ ]* 18.5 One-page brief (~35 min)
    - Work unit W2.32.
    - _Requirements: 23_

### Phase 3: Strengthen the research (20.0 h, executable since 2026-12-21, decision D-047)

Lifted by the Project_Owner on 2026-12-21 (D-047). Phases 4 and 5 and task 18 stay deferred. Compute is covered by the gate `revision-phase3-compute-increase`; the 4 times rule of Requirement 32.5 still halts any analysis that would exceed it.

Rules for every Phase 3 leaf task:

- Write to a new Revision_Run through `RevisionRun.start(..., plan=analysis_plan.md)` with the `OriginalsGuard`. Never write into `outputs/` originals.
- Read no 2024 label. Run the existing leakage checker on every new split.
- Export aggregates only. No record-level rows (plot, hybrid-plot, or per-record predictions) in any export.
- Label evidence (SIMULATED, PROJECTED, RETROSPECTIVE, or OBSERVED) in each Manifest. Report negative results unchanged.
- Do not repeat the existing `no_gdd` test. Cite it (+1.43 percentage points).
- Source briefs: `E:\for_Akhilesh\TrialShift_review\KIRO_BRIEF.md` (C1, C2), `SITE_AND_STARTUP_PLAN.md` section 1, adjusted by `VERIFICATION_REPORT.md`. Module sketches: design.md "Deferred phases".
- Append one tracker row on start and one on completion with `scripts/revision_tracker.py`. Use `E:\TrialShift_AI\.venv\Scripts\python.exe`.

#### Phase 3 estimate

| Group | Tasks | Leaf tasks | Minutes | Hours |
|---|---|---|---|---|
| Plan, compute ledger, run harness | 19.1 to 19.3 | 3 | 110 | 1.8 |
| Gap transitions (Req 27) | 19.4, 19.5 | 2 | 65 | 1.1 |
| Transfer matrix and plan stability (Req 28) | 19.6 to 19.9 | 4 | 155 | 2.6 |
| Retrospective (Req 29) | 19.10 to 19.12 | 3 | 120 | 2.0 |
| Equivalent-window sensitivity (Req 30, 34) | 19.13 to 19.17 | 5 | 190 | 3.2 |
| Climate distance vs error (Req 31) | 19.18, 19.19, 19.26 | 3 | 115 | 1.9 |
| Repeated, leave-location-out and rolling validation (Req 32) | 19.20 to 19.23, 19.27 | 5 | 215 | 3.6 |
| Hybrid-level ranking (Req 33) | 19.24, 19.25 | 2 | 85 | 1.4 |
| Horizon table and planner separation (Req 28) | 19.28 | 1 | 40 | 0.7 |
| Report and optional publication | 19.29, 19.30 | 2 | 65 | 1.1 |
| Phase 3 checkpoint | 19.31 | 1 | 40 | 0.7 |
| Total | 19.1 to 19.31 | 31 | 1,200 | 20.0 |

- [x] 19. Phase 3: strengthen the research (1,200 min)
  - [x] 19.1 Write and date `analysis_plan.md` before any analysis runs (~40 min)
    - Create `outputs/revision/<run>/analysis_plan.md` with the run date in its header, through `RevisionRun.start`, before any Phase 3 analysis starts. Pre-register each analysis (gap transitions, transfer matrix, retrospective, equivalent window, climate distance vs error, repeated and rolling validation, hybrid ranking, paired env-only vs ridge, horizon table, compute ledger) with its metric, its decision rule and its evidence label.
    - State that negative and weak results are reported unchanged and that no analysis is dropped after it runs. Predefine hybrid ties, eligibility, missing-genotype handling, minimum unique hybrids and top-10 percent rounding (Requirement 33.3). Name the unit tests that reproduce the verified figures.
    - Add a test that `RevisionRun.start` refuses a missing or undated plan.
    - _Requirements: 27, 28, 29, 30, 31, 32, 33, 34 (design "Deferred phases")_
  - [x] 19.2 Implement the compute ledger and the 4 times gate (~35 min)
    - Create `src/trialshift/revision/compute_ledger.py` with `ComputeLedger.project(plan) -> ratio`, reading the baseline from the original Run_Record `elapsed_seconds`. A ratio above 4 raises `DecisionGate.halt` and stops that analysis. Record projected and measured compute per analysis.
    - **Property 29: Compute gate and disjoint groups**
    - **Validates: Requirements 32.2, 32.5**
    - _Requirements: 32.5_
  - [x] 19.3 Implement the shared Phase 3 run harness (~35 min)
    - Create `src/trialshift/revision/phase3_common.py`: start a Revision_Run from the plan, assert no 2024 label is loaded, attach an evidence label to each Manifest, reject any export with record-level columns, and call the leakage checker for a new split. Reuse `ExportWriter`; add no whole-file writes.
    - Unit tests: a 2024 row raises; a record-level column raises; a missing evidence label raises.
    - _Requirements: 32.2, 32.6, 33.7 (design "Deferred phases")_
  - [x] 19.4 Implement gap transitions and the 5-by-2 test (~40 min)
    - Create `src/trialshift/gap/transitions.py` with `flag_transitions(county_flags, hist_status, weights) -> DataFrame` (historical status at or below or above the cutoff, by flags 0 to 4, counts and production-weighted transitions, new vs persistent gaps). Weights from full-precision source tables; flags are not probabilities.
    - Test reproduces `aggregate_checks.txt` (792, 39, 29, 34, 53 and 4, 7, 9, 5, 25; 53 of 78 within the cutoff historically, 25 already outside; 201 flagged in any projection) and fails on any difference.
    - _Requirements: 27.1, 27.2, 27.3, 27.4_
  - [x] 19.5 Run gap transitions into a Revision_Run (~25 min)
    - Run the module, write the aggregate tables with SIMULATED or PROJECTED labels, check `originals_guard.json` is ok, append the tracker row.
    - _Requirements: 27.1, 27.4_
  - [x] 19.6 Implement the transfer matrix core for all budgets and individual models (~45 min)
    - Create `src/trialshift/allocation/transfer.py` with `transfer_matrix(plans, receiving_studies, budgets) -> DataFrame`. Hold county IDs fixed and evaluate each plan under the receiving pathway's climates and starting distances, for every non-redundant budget and each individual climate model.
    - Test: the 2-by-2 matrix at SSP2-4.5 and SSP5-8.5 (39.600, 38.665 / 35.371, 40.124) within 1e-6.
    - _Requirements: 28.1, 28.2_
  - [x] 19.7 Add Jaccard, region overlap and climate similarity columns (~35 min)
    - Extend `transfer.py` so Jaccard overlap, region overlap, climate similarity and performance change are separate columns. Test known small sets and the budget-10 zero overlap of the low-cost plans (union 20).
    - _Requirements: 28.3_
  - [x] 19.8 Implement the fixed robust plan and the omitted-model stress test (~45 min)
    - In `transfer.py`, build one fixed plan that maximizes average gain across the model scenarios and compare it with pathway-specific greedy, stratified and random plans at fixed costs. Evaluate every plan on an omitted climate model. Label greedy plans heuristics with no proof of global optimality. Report "24 of 24" as 12 distinct pathway and budget combinations with 12 unique greedy scores.
    - _Requirements: 28.4, 28.5, 28.6, 28.7_
  - [x] 19.9 Run the transfer and stability analyses (~30 min)
    - Run through the harness and the ledger, write the aggregate tables, verify the guard and append the tracker row. Keep the original 2-by-2 result visible beside the extended matrix.
    - _Requirements: 28.1, 28.2, 28.3, 28.4, 28.5_
  - [x] 19.10 Persist the retrospective stop reason and spend (~35 min)
    - Create `src/trialshift/allocation/retro_matched.py` with `matched_count_comparison(...)`. Persist `stop_reason`, actual spend, site-years, hybrid counts and plot counts by strategy. Test reproduces `no_affordable_gain` and 28 selections from the stored 196-by-27 matrix.
    - _Requirements: 29.1_
  - [x] 19.11 Add the matched-28 comparison at budget 40 (~40 min)
    - In `retro_matched.py`, show the original budget-cap comparison and the random and stratified comparison matched to 28 selections side by side. The report states that the stop reason describes distance reduction only.
    - _Requirements: 29.2, 29.4_
  - [x] 19.12 Investigate the budget-10 MAE spike and run the retrospective (~45 min)
    - Decompose the budget-10 MAE spike by environment and training composition, from stored aggregates only. Retain the original result unchanged. Run into a Revision_Run, verify the guard, append the tracker row.
    - _Requirements: 29.3, 29.4_
  - [x] 19.13 Score shared-calendar and county-year seasons (~45 min)
    - Create `src/trialshift/gap/equivalent_window.py` with `score_county_seasons(...)`: a shared calendar and individual historical and delta-adjusted county-year seasons scored against trial seasons, with explicit county-year weights. Scaling and cutoff derived from each alternative's own historical reference and frozen for projections. Keep the original as the reference.
    - _Requirements: 30.1, 30.2, 30.3_
  - [x] 19.14 Reproduce the fixed-calendar shift and decompose GDD and precipitation (~40 min)
    - Test reproduces 7.56 percent to 9.41 percent (0.075636 to 0.094148, cutoff 0.510 vs 0.659). Decompose how much accumulated GDD and precipitation each contribute. Do not repeat the `no_gdd` test; cite its +1.43 point result.
    - _Requirements: 30.4, 30.6_
  - [x] 19.15 Add the cutoff sweep and the change-from-historical curve (~35 min)
    - Implement `cutoff_sweep(...)` over the 90th to 99th percentile cutoffs, plotting change from the corresponding historical share, paired with the weighted mean distance (0.298, 0.437, 0.465). State that the four results give a range and not confidence bounds.
    - _Requirements: 30.5_
  - [x] 19.16 Add influential-site removal and the two distance definitions (~40 min)
    - Rerun with influential trial sites removed. Report the mean of per-model distances and the distance on the mean climate used by the forward planner (0.4370 vs 0.4377 and 0.4655 vs 0.4650).
    - _Requirements: 30.6, 30.7_
  - [x] 19.17 Run the equivalent-window analyses and the GDD bias note (~30 min)
    - Run into a Revision_Run, verify the guard, append the tracker row. Describe the monthly GDD floor and cap as opposite directions and do not say the bias is shared by all groups. Where no observed daily data are available, state that the direction is uncertain. Mark each unrun check "not executed".
    - _Requirements: 30.1, 30.5, 34.1, 34.2, 34.4_
  - [x] 19.18 Distance to nearest training climate vs error, training-only scaling (~45 min)
    - Create `src/trialshift/prediction/climate_distance_error.py`. For each held-out location-year, fit scaling on training environments only, compute distance to the nearest training climate, and compare with each environment's MAE and hybrid rank correlation using out-of-fold predictions. Add geographic distance as a comparator. Show all environments with sample sizes, repeated-site status and missing-weather exclusions.
    - _Requirements: 31.1, 31.2, 31.3_
  - [x] 19.19 Site-clustered uncertainty and the env-only vs ridge paired difference (~40 min)
    - Add paired uncertainty clustered at the site level, including the genomic_ridge_env_only vs genomic_ridge difference (2.386193 vs 2.391982, 0.006 Mg/ha). Keep the 2023 result visible (both full models beat ridge). State a weak association as weak.
    - _Requirements: 31.4, 31.5_
  - [x] 19.20 Repeated grouped folds with the leakage check (~45 min)
    - Create `src/trialshift/prediction/repeated_cv.py`. Add repeated grouped folds beside the original splits. Fitting, calibration and test groups stay disjoint and each new split passes the leakage checker.
    - **Property 29: Compute gate and disjoint groups** (disjoint-groups side)
    - **Validates: Requirements 32.1, 32.2**
    - _Requirements: 32.1, 32.2, 32.6_
  - [x] 19.21 Leave-location-out with a stable physical site ID (~40 min)
    - In `repeated_cv.py`, derive a stable physical site ID, test that a renamed or repeated site maps to one ID, and add leave-location-out splits with the leakage check.
    - _Requirements: 32.1, 32.2_
  - [x] 19.22 Rolling years 2021, 2022 and 2023 on earlier years only (~45 min)
    - Add rolling held-out years trained on earlier years only. Test that no later-year or 2024 row enters training or any score.
    - _Requirements: 32.1, 32.6_
  - [x] 19.23 Plot-weighted vs equal-environment results and selector separation (~40 min)
    - Report both weightings side by side with each year visible, including per-environment wins (genomic ridge 30 of 54, HGB 27 of 54, 16 of 27 on 2023). Separate the retrospective selector (realized evaluation weather) from the prior-climate selector, with a fixed evaluator and matched training budgets.
    - _Requirements: 32.3, 32.4_
  - [x] 19.24 Hybrid-level ranking: unique hybrid-environment means (~45 min)
    - Create `src/trialshift/prediction/hybrid_ranking.py`. Keep plot-level MAE and add one-hybrid-per-environment ranking using the rules predefined in 19.1. Test reproduces 24,042 and 11,538 unique pairs and the 2023 rho values 0.398 and 0.333 within rounding.
    - _Requirements: 33.1, 33.3, 33.4_
  - [x] 19.25 Hybrid ranking: chance precision, baseline, top-k and design-adjusted means (~40 min)
    - Add chance precision, a training-only hybrid-mean baseline and top-k precision. Use design-adjusted means only where the design data allow; otherwise label unadjusted means descriptive with unequal replication noted. Report realized-season, genotype-only and preplant feature sets separately, with interval width and coverage by environment and year.
    - _Requirements: 33.2, 33.4, 33.5, 33.6_
  - [x] 19.26 Run climate distance vs error and the paired uncertainty (~30 min)
    - Run through the harness and the ledger into a Revision_Run, verify the guard, append the tracker row.
    - _Requirements: 31.1, 31.2, 31.3, 31.4_
  - [x] 19.27 Run repeated, leave-location-out, rolling and ranking analyses (~45 min)
    - Run through the ledger first. If the ratio exceeds 4, the gate halts that analysis and the report records "halted by gate". Otherwise run, write aggregate tables, verify the guard and append the tracker row.
    - _Requirements: 32.1, 32.2, 32.3, 32.4, 32.5, 33.1_
  - [x] 19.28 Reproduce the horizon table and planner separation (~40 min)
    - Reproduce the present-day analogue vs 2041 to 2060 planner horizon table from SITE_AND_STARTUP_PLAN section 1 (8 rows within 1e-6; 39.60 and 31.85 among them) in `src/trialshift/allocation/horizon_table.py`, without creating the Phase 5 `siteselect/` package. Report the separation of the two framings in a Revision_Run.
    - _Requirements: 28.1, 28.6_
  - [x] 19.29 Draft the Phase 3 report (~45 min)
    - Write `docs/revision_phase3_report.md` with every result, its run_id, its evidence label, negative results unchanged, and every unrun check marked "not executed". Edit through an append, never regenerate.
    - _Requirements: 27, 28, 29, 30, 31, 32, 33, 34_
  - [x] 19.30 Publish selected Phase 3 aggregates to `web/public/data` only if needed (~20 min)
    - Default: no website change; the results stay in the report. Publish only if the report shows a result the owner needs on the site, then use the revision index and publish path from tasks 4.9 and 4.10 and `check_public_data.py`. Otherwise record "no publication needed" in the tracker.
    - _Requirements: 3.7_
  - [x] 19.31 Phase 3 checkpoint, then STOP for owner review (~40 min)
    - Run `pytest -q` and `npm run check` with output in `%TEMP%`. Verify the originals guard (latest verdict ok, sha256 of originals unchanged). Append actual Phase 3 hours and cumulative hours, with an overrun statement if the cumulative total reaches 84 hours. Confirm the report lists every result with its run_id.
    - STOP for owner review. Do not start Phase 4, Phase 5 or task 18. Ensure all tests pass, ask the user if questions arise. No push, no deploy.
    - _Requirements: 2.8, 32.5_

### Still deferred: Phases 4 and 5 (tasks 20 and 21)

- [ ]* 20. Phase 4: manuscript improvement, deferred until owner review after Phase 2 (not sized)
  - [ ]* 20.1 Manuscript builder fails on numbers that differ from the run bundle
    - _Requirements: 35, 36, 37_
  - [ ]* 20.2 Trace the "24 of 24" row to `n_gt_p95`, `n_cells` and the 12 unique greedy scores
    - _Requirements: 38_
  - [ ]* 20.3 Pytest that no manuscript file is tracked by git
    - _Requirements: 3.8_
  - [ ]* 20.4 `manuscript/references.csv` and template edits
    - _Requirements: 39_

- [ ]* 21. Phase 5: advanced site selection and pilot, deferred until owner review after Phase 2 (not sized)
  - Uses Fictional_Fixture data only. Pilot_Evidence stays outside the repository (`TRIALSHIFT_PRIVATE_DIR`).
  - [ ]* 21.1 `reproduce_horizon_table()` (8 rows within 1e-6) in `siteselect/`
    - _Requirements: 40_
  - [ ]* 21.2 `build_zones` in `siteselect/zones.py`
    - **Property 31: Zones keep their own identity (deferred, Phase 5)**
    - **Validates: Requirements 43.3**
  - [ ]* 21.3 `label_zone` in `siteselect/labels.py`
    - _Requirements: 41, 42_
  - [ ]* 21.4 Constraints and portfolio in `siteselect/constraints.py` and `portfolio.py`
    - **Property 30: Constraints and locks hold in every plan (deferred, Phase 5)**
    - **Validates: Requirements 45.1, 45.5, 46.1**
  - [ ]* 21.5 Private planning tool and fictional fixtures
    - _Requirements: 47, 48_
  - [ ]* 21.6 Prior-climate selector as a proposed experiment: define a selector that uses only information available before a season, then score it on the following season (owner decision 2026-12-21; not run in Phase 3)

## Notes

- Every work item appends one tracker row on start and one on completion through `scripts/revision_tracker.py`. No task writes `docs/TASK_TRACKER.md` with a whole-file write.
- No task pushes, deploys, adds a remote or executes the CI file. The old spec folder `.kiro/specs/trialshift-ai/` is not edited.
- Property tests are required where listed. No test task in Phases 1 and 2 is optional because the design does not call any optional.
- Phase 3 is sized and split (task 19). Phase 4 and 5 references use the numbers in the design's deferred table; sizing and splitting happen at owner review.
- Task 1.1 comes before the first append to the tracker because the append must go through the verified helper.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "3.1", "4.1"] },
    { "id": 1, "tasks": ["1.2", "1.4", "2.1", "3.2", "3.4", "4.2", "9.1"] },
    { "id": 2, "tasks": ["1.3", "1.5", "2.2", "3.3", "3.5", "4.3", "6.1", "7.1", "9.2", "9.3"] },
    { "id": 3, "tasks": ["2.3", "4.4", "5.1", "6.3", "7.2", "10.1"] },
    { "id": 4, "tasks": ["2.4", "4.5", "5.2", "5.9", "6.2", "7.3", "9.4"] },
    { "id": 5, "tasks": ["2.5", "4.6", "4.7", "5.3", "6.4", "7.4", "10.2"] },
    { "id": 6, "tasks": ["4.8", "5.4", "9.5", "10.3", "11.2", "12.1"] },
    { "id": 7, "tasks": ["4.9", "5.5", "11.1"] },
    { "id": 8, "tasks": ["4.10", "5.6", "11.3"] },
    { "id": 9, "tasks": ["5.7", "11.4", "12.2"] },
    { "id": 10, "tasks": ["5.8", "5.10", "11.5"] },
    { "id": 11, "tasks": ["11.6", "13.1", "14.1"] },
    { "id": 12, "tasks": ["13.2", "13.5", "13.7", "14.3"] },
    { "id": 13, "tasks": ["13.3", "13.6", "13.8"] },
    { "id": 14, "tasks": ["13.4", "16.2"] },
    { "id": 15, "tasks": ["14.2"] },
    { "id": 16, "tasks": ["13.9"] },
    { "id": 17, "tasks": ["13.10"] },
    { "id": 18, "tasks": ["12.3"] },
    { "id": 19, "tasks": ["15.1", "15.2", "15.3", "15.5"] },
    { "id": 20, "tasks": ["15.4", "15.6", "16.1"] },
    { "id": 21, "tasks": ["15.7"] },
    { "id": 22, "tasks": ["15.8"] },
    { "id": 23, "tasks": ["18.1", "18.3", "20.3", "21.1"] },
    { "id": 24, "tasks": ["18.2", "20.1", "21.2"] },
    { "id": 25, "tasks": ["18.4", "20.2", "21.3"] },
    { "id": 26, "tasks": ["18.5", "20.4", "21.4"] },
    { "id": 27, "tasks": ["21.5"] },
    { "id": 28, "tasks": ["19.1"] },
    { "id": 29, "tasks": ["19.2", "19.3"] },
    { "id": 30, "tasks": ["19.4", "19.6", "19.10", "19.13", "19.18", "19.20", "19.24", "19.28"] },
    { "id": 31, "tasks": ["19.5", "19.7", "19.11", "19.14", "19.19", "19.21", "19.25"] },
    { "id": 32, "tasks": ["19.8", "19.12", "19.15", "19.22", "19.26"] },
    { "id": 33, "tasks": ["19.9", "19.16", "19.23"] },
    { "id": 34, "tasks": ["19.17", "19.27"] },
    { "id": 35, "tasks": ["19.29"] },
    { "id": 36, "tasks": ["19.30"] },
    { "id": 37, "tasks": ["19.31"] }
  ]
}
```
