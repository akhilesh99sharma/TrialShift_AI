# Requirements Document

## Introduction

This spec completes the `design/codex-revision` branch (base commit 3169a36) of the TrialShift AI static site in `web/`. The site shows U.S. maize climate-shift results for 997 counties (observed baseline, SSP2-4.5, SSP5-8.5), a trial planner, yield benchmarks and a Methods page. It is built with React and Vite and deploys to GitHub Pages from `main`.

The work has five items:

1. Finish the landing statistics (code exists, uncommitted) and bring the phone layout back inside the 1,800 px budget.
2. Add an exploratory model-agreement view to the Climate map.
3. Add an exploratory paired-scenario comparison to the Planner.
4. Show each yield-benchmark model's difference from the ridge baseline with uncertainty.
5. Regroup the Methods page into clear sections.

Constraints that apply to every item: the site performs no scientific computation beyond reading and arranging exported results, offers no downloads except the planner CSV in Requirement 3, and leaves the manuscript untouched. No existing test budget is loosened.

Observations from the current exports that shape the requirements:

- `county_gap_*.geojson` already carries `n_models_above` and `n_models` per county. `coverage_projected.csv` carries one row per county, pathway and climate model with `coverage_distance` and `above_threshold`. Only two climate models (GFDL-ESM4 and ACCESS-CM2) exist per pathway, so agreement is coarse.
- `allocation/selected_counties.csv` carries `pathway`, `cost_assumption`, `budget`, `step`, `region_id`, `lat` and `lon` per selection step, which is enough to compute county overlaps and distances.
- `paired_uncertainty_site_clustered.csv` carries `model`, `reference`, `weighting`, `mae_model`, `mae_reference`, `mean_difference`, `ci_low`, `ci_high`, `n_sites` and `verdict`. Its `reference` column includes both `genomic_ridge` and `ridge`, and `partition` values other than `primary` may exist. Design must resolve which rows define "the ridge baseline".

Definitions confirmed by the user are recorded in the section "Confirmed Definitions" at the end of this document. Each task in `tasks.md` will carry a rough time estimate so the user can receive time-left updates.

## Glossary

- **Site**: The TrialShift AI static web application in `web/`.
- **Landing_Page**: The Site's landing page (`Landing.tsx`).
- **Study_Summary**: The four-statistic `<dl aria-label="Study summary">` on the Landing_Page.
- **Landing_Validator**: The `validateLandingSummary` function in `web/src/data/landingSummary.ts`.
- **Landing_Plugin**: The Vite plugin in `web/vite/landingSummaryPlugin.mjs` that reads exports at build time and exposes `virtual:landing-summary`.
- **Export**: A JSON, CSV or GeoJSON file under `web/public/data/` together with its `.manifest.json`.
- **Build_Boundary**: The point at which a Vite plugin or build-time loader reads an Export and passes it to the Site. Data validated here is trusted by the rest of the Site.
- **Climate_Map**: The Site's county map of the 997 analysis counties for the observed, SSP2-4.5 and SSP5-8.5 views.
- **Agreement_View**: The model-agreement display added to the Climate_Map by Requirement 2.
- **Agreement_Class**: The category assigned to a county by the Agreement_View (defined in Confirmed Definitions A).
- **Climate_Model**: One of the two climate models in the exports, GFDL-ESM4 and ACCESS-CM2.
- **Planner**: The Site's trial planner page, which presents county selections from `allocation/` Exports.
- **Scenario**: One planner selection set identified by pathway, cost assumption and budget.
- **Paired_Comparison**: The Planner view added by Requirement 3 that compares two Scenarios.
- **County_Overlap**: A county that appears in both Scenarios of a Paired_Comparison, matched by exact `region_id`.
- **Nearest_County_Distance**: For a county in one Scenario, the great-circle distance in kilometres to the nearest county of the other Scenario, computed from exported `lat` and `lon`.
- **Distance_Control**: The Planner control with the values 50 km, 100 km and 150 km used by the Paired_Comparison.
- **Comparison_CSV**: The CSV file produced by the Paired_Comparison export.
- **Yield_Benchmark**: The Site's yield prediction benchmark page (`VarietyPrediction.tsx` and `pages/prediction/`).
- **Ridge_Baseline**: The reference model against which Requirement 4 reports differences (defined in Confirmed Definitions C).
- **Paired_Difference**: The `mean_difference` with `ci_low` and `ci_high` from `paired_uncertainty_site_clustered.csv` for one model against the Ridge_Baseline.
- **Test_Year_Result**: The 2023 result already shown on the Yield_Benchmark.
- **Methods_Page**: The Site's Methods page, rendered by `MethodsView.tsx` and the components in `pages/methods/`.
- **Methods_Content**: Every heading, paragraph, table, figure, definition and link currently on the Methods_Page.
- **Phone_Viewport**: A browser viewport 390 px wide.
- **Desktop_Viewport**: A browser viewport 1440 px wide.
- **Height_Budget**: The existing limit that the Landing_Page overview height at a Phone_Viewport is at most 1,800 px (test `e2e/layout.spec.ts`, "two phone screens").
- **Test_Suites**: `npx playwright test`, `npx playwright test -c playwright.viewports.config.ts`, `npm run test:unit` (including `playwright.unit.config.ts`), `npm run build` and `npm run check:bundle`.

## Requirements

### Requirement 1: Landing statistics within the phone height budget

**User Story:** As a visitor on a phone, I want the landing statistics to show study size and the share of production-weighted area above the coverage threshold, so that I see the headline results without scrolling past a long stack of numbers.

#### Acceptance Criteria

1. THE Landing_Validator SHALL accept `usableLocations`, `usableLocationYears` and `shareAboveWeighted` with the keys `observed`, `ssp245` and `ssp585`, in addition to the existing fields.
2. IF any field passed to the Landing_Validator is missing, non-finite, or outside its valid range, THEN THE Landing_Validator SHALL return an error that names the field, and THE Landing_Plugin SHALL fail the build with that error.
3. IF a count field (`usableLocations`, `usableLocationYears`, `nCounties`) is not a positive integer, THEN THE Landing_Validator SHALL reject the value.
4. IF a `shareAboveWeighted` value is not within 0 to 1 inclusive, THEN THE Landing_Validator SHALL reject the value.
5. THE Landing_Plugin SHALL read every landing statistic from `summary_metrics.json`, `gap_map_ssp245.manifest.json` and `methodology_metadata.json` at the Build_Boundary and SHALL NOT embed result numbers in source code.
6. THE Landing_Page SHALL render the Study_Summary as a `<dl>` with the accessible name "Study summary" and four statistics.
7. WHILE the viewport is a Phone_Viewport, THE Study_Summary SHALL lay out its statistics in two columns.
8. WHILE the viewport is a Desktop_Viewport, THE Study_Summary SHALL show all four statistics without horizontal overflow.
9. WHEN the Landing_Page is loaded at a Phone_Viewport, THE Landing_Page SHALL have an overview height of at most 1,800 px, with the Height_Budget value unchanged in `e2e/layout.spec.ts`.
10. THE Landing_Page SHALL meet the Height_Budget by changing layout and spacing only, and SHALL keep every Study_Summary statistic and every other landing content item.
11. THE landing summary unit test SHALL compare every rendered statistic against values read from the Exports at test time and SHALL NOT contain hard-coded result numbers.
12. WHEN the Landing_Page work is complete, THE Test_Suites SHALL pass.

### Requirement 2: Exploratory model-agreement view on the Climate map

**User Story:** As a researcher, I want to see where the climate models agree on a county's shift, so that I can tell robust patterns from patterns that depend on one model.

#### Acceptance Criteria

1. THE Agreement_View SHALL derive every Agreement_Class from existing Exports only, using per-model rows in `coverage_projected.csv` and the per-county model counts in `county_gap_*.geojson`, with no new computation of climate or coverage results.
2. THE Agreement_View SHALL be labelled "exploratory" in its control, its legend and its accessible name.
3. THE Agreement_View SHALL show a legend that lists every Agreement_Class with its definition wording as confirmed in Confirmed Definitions A.
4. WHEN the user selects the Agreement_View for a pathway, THE Climate_Map SHALL colour each of the 997 counties by Agreement_Class for that pathway.
5. WHEN a county has no per-model data for the selected pathway, THE Climate_Map SHALL show that county in a distinct "no model data" class and SHALL list that class in the legend.
6. WHEN the user selects a county in the Agreement_View, THE Climate_Map SHALL show the per-model values that determined the Agreement_Class, naming each Climate_Model.
7. THE Agreement_View SHALL state in visible text that only two Climate_Models are available per pathway and that agreement between them is not a probability.
8. THE Agreement_View SHALL be operable by keyboard with the same focus order and activation keys as the existing Climate_Map view controls.
9. THE Agreement_View SHALL encode each Agreement_Class with a pattern, label or symbol in addition to colour.
10. THE Agreement_View SHALL use a palette whose adjacent classes and text meet WCAG 2.2 AA contrast (3:1 for map fills against their neighbours and the background, 4.5:1 for text).
11. WHILE the user's system setting is `prefers-reduced-motion: reduce`, THE Climate_Map SHALL change between views without animated transitions.
12. WHEN text is zoomed to 200 percent, THE Agreement_View controls and legend SHALL remain readable and operable without horizontal scrolling or overlapping content.
13. IF an Export needed by the Agreement_View fails validation at the Build_Boundary, THEN THE build SHALL fail with a message that names the Export and the failed check.
14. THE build-time validation SHALL check that every county has `n_models_above` not greater than `n_models`, that per-model rows name only the two known Climate_Models, and that every county ID in the per-model rows appears among the 997 analysis counties.
15. THE unit tests for the Agreement_View SHALL compute expected Agreement_Class counts from the Exports at test time and SHALL NOT contain hard-coded result numbers.
16. FOR ALL county inputs, classifying a county and then re-classifying the same inputs SHALL produce the same Agreement_Class (idempotence), and swapping the order of the two Climate_Models SHALL NOT change the Agreement_Class.

### Requirement 3: Exploratory paired-scenario comparison in the Planner

**User Story:** As a trial planner, I want to compare two scenarios by shared counties and by how close their counties are, so that I can see how much two plans would differ in practice.

#### Acceptance Criteria

1. THE Paired_Comparison SHALL be labelled "exploratory" in its heading, its controls and its accessible name.
2. THE Paired_Comparison SHALL let the user choose Scenario A and Scenario B, each defined by exactly pathway, cost assumption and budget, from the values present in the allocation Exports.
3. WHEN two Scenarios are chosen, THE Paired_Comparison SHALL list each County_Overlap, matched by exact `region_id`, and SHALL show the count of overlapping counties.
4. WHEN two Scenarios are chosen, THE Paired_Comparison SHALL show, for each county in Scenario A that is not a County_Overlap, the Nearest_County_Distance to Scenario B, and the same for each county in Scenario B against Scenario A.
5. THE Paired_Comparison SHALL provide a Distance_Control with exactly the values 50 km, 100 km and 150 km.
6. WHEN the user selects a Distance_Control value, THE Paired_Comparison SHALL show the count of counties in each Scenario whose Nearest_County_Distance is at most that value, where a distance of exactly the selected value is included, and SHALL exclude County_Overlaps from these counts and report them separately.
7. THE Paired_Comparison SHALL compute distances from the exported `lat` and `lon` of the Planner Exports using the great-circle formula, displayed rounded to the nearest 1 km.
8. IF Scenario A and Scenario B are identical, THEN THE Paired_Comparison SHALL show a message saying the two Scenarios are the same and SHALL show every county as a County_Overlap.
9. IF either Scenario contains no counties, THEN THE Paired_Comparison SHALL show a message naming the empty Scenario and SHALL NOT show distance results.
10. WHEN the user activates the export control, THE Planner SHALL generate a Comparison_CSV in the browser containing one row per county of either Scenario, with columns for `region_id`, county name, state, membership (A only, B only, both), Nearest_County_Distance in km, and the selected Distance_Control status.
11. THE Comparison_CSV SHALL escape commas, quotes and line breaks in text fields according to RFC 4180.
12. THE Comparison_CSV SHALL include a header row naming both Scenarios, the Distance_Control value and the word "exploratory".
13. THE Paired_Comparison SHALL be operable by keyboard, including Scenario selection, the Distance_Control and the export control, each with a visible focus indicator and an accessible name.
14. THE Paired_Comparison results SHALL be available as text and a table, and SHALL NOT depend on colour alone.
15. WHEN the Distance_Control value or a Scenario changes, THE Paired_Comparison SHALL announce the updated overlap count through a polite live region.
16. WHILE the user's system setting is `prefers-reduced-motion: reduce`, THE Paired_Comparison SHALL update results without animation.
17. WHILE the viewport is a Phone_Viewport or a Desktop_Viewport, THE Paired_Comparison SHALL show its controls and results without horizontal overflow of the page, and SHALL keep the existing Planner phone layout budgets.
18. IF an allocation Export has a missing column, a non-numeric `lat` or `lon`, a latitude outside -90 to 90, a longitude outside -180 to 180, or a duplicate county within one Scenario, THEN THE build SHALL fail with a message that names the Export, the row and the failed check.
19. THE Paired_Comparison SHALL label counties as climate suitability only, with operational status not assessed, matching the existing Planner labels.
20. FOR ALL pairs of Scenarios, the count of County_Overlaps SHALL equal the size of the intersection of the two `region_id` sets, and the overlap count SHALL be the same when Scenario A and Scenario B are swapped (symmetry).
21. FOR ALL pairs of Scenarios, the Nearest_County_Distance of a County_Overlap SHALL be 0 km, and the count of counties within a Distance_Control value SHALL not decrease when the value increases from 50 to 100 to 150 km (monotonicity).
22. FOR ALL generated Comparison_CSV content, parsing the CSV and re-serialising it SHALL produce an equivalent table (round-trip).
23. THE unit tests for the Paired_Comparison SHALL compute expected overlaps and distances from the Exports or from generated inputs at test time and SHALL NOT contain hard-coded result numbers.

### Requirement 4: Yield benchmark differences from the ridge baseline

**User Story:** As a reader judging the yield models, I want each model's difference from the ridge baseline with its uncertainty, so that I can tell real improvements from differences within noise.

#### Acceptance Criteria

1. THE Yield_Benchmark SHALL show, for each model in `paired_uncertainty_site_clustered.csv` that has a row against the Ridge_Baseline, the Paired_Difference as `mean_difference` with `ci_low` and `ci_high`.
2. THE Yield_Benchmark SHALL show the model's MAE and the Ridge_Baseline MAE (`mae_model`, `mae_reference`) next to each Paired_Difference, in the export's units.
3. THE Yield_Benchmark SHALL show the `verdict` wording from the Export for each Paired_Difference and SHALL NOT assign its own significance label.
4. THE Yield_Benchmark SHALL state in visible text that the interval resamples sites (site-clustered bootstrap), with the `n_sites` and `n_valid_draws` values read from the Export.
5. WHEN the interval of a Paired_Difference includes 0, THE Yield_Benchmark SHALL show the "within noise" verdict from the Export with the same visual weight as any other verdict.
6. THE Yield_Benchmark SHALL keep the Test_Year_Result visible, in the same position or an equal-prominence position, and SHALL NOT remove or shorten its existing wording.
7. THE Yield_Benchmark SHALL show each Paired_Difference with an interval graphic and a table with the same values, so that the information is available without the graphic.
8. THE interval graphic SHALL include a text alternative that lists the model, the difference and the interval, and SHALL mark the zero line with a label.
9. THE Yield_Benchmark SHALL show only rows with `reference` equal to "ridge", `weighting` equal to "plot_weighted" and `partition` equal to "primary", and SHALL name the reference, weighting and partition in visible text next to the results.
10. IF `paired_uncertainty_site_clustered.csv` has a missing column, a non-finite number, `ci_low` greater than `mean_difference`, `ci_high` less than `mean_difference`, or a `mean_difference` that differs from `mae_model` minus `mae_reference` by more than the rounding tolerance, THEN THE build SHALL fail with a message that names the Export, the row and the failed check.
11. THE rounding tolerance in criterion 10 SHALL be derived from the number of decimal places in the Export and SHALL NOT be a hard-coded result number.
12. THE Yield_Benchmark SHALL be operable by keyboard, with each interval row reachable in reading order and with a visible focus indicator on any interactive element.
13. THE Yield_Benchmark SHALL meet WCAG 2.2 AA contrast for interval marks, zero line, labels and text.
14. WHEN text is zoomed to 200 percent, THE Yield_Benchmark SHALL keep the table and graphic readable, using a scrollable table region or stacked layout rather than clipped content.
15. WHILE the user's system setting is `prefers-reduced-motion: reduce`, THE Yield_Benchmark SHALL draw the interval graphic without animation.
16. THE unit tests for the Yield_Benchmark SHALL compare rendered values against rows read from the Export at test time, including the `genomic_ridge_env_only` row, and SHALL NOT contain hard-coded result numbers.
17. FOR ALL rows of the Export, the displayed difference SHALL equal the `mean_difference` of the row and SHALL lie within its displayed interval (invariant).

### Requirement 5: Regrouped Methods page

**User Story:** As a reader, I want the Methods page organised into clearly named sections, so that I can find the data, methods, definitions, citation and credits quickly.

#### Acceptance Criteria

1. THE Methods_Page SHALL group the Methods_Content into named sections with one `<h2>` heading each, using these sections in this order: Data and sources; Methods and definitions; Uncertainty and limitations; Export metadata; Glossary; FAQ; How to cite; About and credits.
2. THE Methods_Page SHALL retain every item of Methods_Content, including every link and its destination.
3. THE Methods_Page SHALL provide an in-page navigation list that links to each section by anchor.
4. WHEN the user activates a section link, THE Methods_Page SHALL move keyboard focus to that section's heading.
5. WHEN the page is opened with a URL fragment that matches a section anchor, THE Methods_Page SHALL scroll to that section and show it.
6. THE Methods_Page SHALL keep existing anchors and routes that other pages or tests refer to, or SHALL redirect each old anchor to its new position.
7. THE Methods_Page SHALL use a heading hierarchy with no skipped levels.
8. WHERE a section is collapsible, THE Methods_Page SHALL render its content in the document for print and for assistive technology when collapsed content is opened, and SHALL support Enter and Space to toggle it.
9. THE Methods_Page SHALL meet WCAG 2.2 AA contrast for text, links and focus indicators.
10. WHEN text is zoomed to 200 percent, THE Methods_Page SHALL show the section navigation and content without horizontal scrolling or overlapping content.
11. WHILE the viewport is a Phone_Viewport or a Desktop_Viewport, THE Methods_Page SHALL show its content without horizontal overflow of the page.
12. WHILE the user's system setting is `prefers-reduced-motion: reduce`, THE Methods_Page SHALL scroll to sections and open collapsible content without animation.
13. THE unit tests for the Methods_Page SHALL verify content retention by extracting the set of link destinations and headings before regrouping and confirming that the same set exists afterwards, with the "before" set read from `sources.ts`, `verifiedLinks.ts` and the page components rather than typed into the test.
14. FOR ALL links in `verifiedLinks.ts` and `sources.ts`, each link SHALL appear on the Methods_Page at least once (content-retention invariant).
15. WHEN the Methods_Page work is complete, THE existing `e2e/methods.spec.ts` checks SHALL pass, with any change to them limited to updated selectors and anchors that preserve the checked behaviour.

### Requirement 6: Cross-cutting accessibility and layout

**User Story:** As a visitor using a keyboard, a zoomed browser, a phone or reduced motion, I want every new or changed view to work for me, so that I can use the Site on equal terms.

#### Acceptance Criteria

1. THE Site SHALL keep the axe checks (`@axe-core/playwright`) with zero violations for each new or changed view at the Phone_Viewport and the Desktop_Viewport.
2. THE Site SHALL pass the existing contrast checks (`e2e/contrast.spec.ts`) and the 200 percent text checks (`e2e/text200.spec.ts`) for each new or changed view, with no check weakened.
3. THE Site SHALL show each new or changed view at 390 px and at 1440 px wide without page-level horizontal overflow.
4. THE Site SHALL keep every existing viewport and layout budget at its current value, including the Height_Budget.
5. THE Site SHALL provide visible focus indicators on every new interactive element, with a contrast ratio of at least 3:1 against adjacent colours.
6. THE Site SHALL give every new interactive element an accessible name and a role that matches its behaviour.
7. WHERE the user's system setting is `prefers-reduced-motion: reduce`, THE Site SHALL disable any new animation or transition.
8. THE Site SHALL label every new exploratory definition, view or result as "exploratory" in visible text.
9. THE Site SHALL NOT present an exploratory result as a forecast, a probability or an operational recommendation.

### Requirement 7: Build-time data validation at the trust boundary

**User Story:** As a maintainer, I want every Export checked when the site is built, so that bad data fails the build instead of reaching visitors.

#### Acceptance Criteria

1. WHEN the Site is built, THE Landing_Plugin and every new build-time loader SHALL read each required Export, validate its structure and value ranges, and pass only validated data to the Site.
2. IF a required Export file is missing, unreadable or not valid JSON, CSV or GeoJSON, THEN THE build SHALL fail with a message that names the file.
3. IF an Export's `.manifest.json` is missing, or its `status` is not "computed", THEN THE build SHALL fail with a message that names the Export.
4. THE validators SHALL return a result that lists every failed check rather than only the first failure.
5. THE validators SHALL be pure functions that take parsed data and return a result, so that they can be tested without file or network access.
6. THE validators SHALL treat all parsed Export content as untrusted input and SHALL NOT evaluate it as code or insert it into the page as raw HTML.
7. THE Site SHALL render no result number that was not read from a validated Export, with the exception of fixed interface values such as the 50, 100 and 150 km Distance_Control options.
8. THE build output SHALL contain no network request for result data to hosts other than the Site's own origin.
9. FOR ALL valid inputs, validating an input and then validating the validator's output value SHALL accept it again (idempotence).
10. FOR ALL invalid inputs generated by removing or corrupting one field of a valid input, THE validators SHALL reject the input and name that field.

### Requirement 8: Test integrity and delivery

**User Story:** As a maintainer, I want all tests green with no weakened budgets and no hard-coded results, so that I can merge the branch with confidence.

#### Acceptance Criteria

1. WHEN any requirement of this spec is implemented, THE Test_Suites SHALL pass before the work is reported complete.
2. THE tests added by this spec SHALL read expected results from the Exports at test time and SHALL NOT contain hard-coded result numbers.
3. THE existing budgets (Height_Budget of 1,800 px, AA contrast, 200 percent text, no horizontal overflow) SHALL keep their current values in the test files.
4. THE `npm run check:bundle` check SHALL pass with its current limits, and any new Export data used at runtime SHALL be loaded lazily, only on the page that needs it.
5. WHEN a visual snapshot in `e2e/visual.spec.ts` changes because of an intended layout change, THE change SHALL be limited to the views touched by this spec and SHALL be listed in the delivery notes.
6. THE implementation SHALL NOT modify the manuscript, scientific code, or Export files, and SHALL NOT add file downloads other than the Comparison_CSV.
7. THE implementation SHALL keep every change on the branch `design/codex-revision` and SHALL commit the Requirement 1 work as its own commit separate from the Requirements 2 to 5 work.

## Confirmed Definitions

The user confirmed the following definitions. They replace the former open items and are binding for design and tasks.

**A. Agreement_Class (Requirement 2).** Per county and pathway, using the two Climate_Models:

- "Both above threshold": both Climate_Models give a coverage distance above the coverage threshold.
- "Both below threshold": both give a distance at or below the coverage threshold.
- "Models disagree": one is above and one is at or below.
- "No model data": the county has no per-model rows for that pathway.

Direction means the same side of the coverage threshold. There is no size dimension. The visible text states that agreement is not a probability. The view is labelled "exploratory".

**B. Paired-comparison rules (Requirement 3).**

- "Within" a Distance_Control value is inclusive: a Nearest_County_Distance of at most 50, 100 or 150 km counts.
- Distances are displayed to the nearest 1 km.
- County_Overlaps are reported separately and are excluded from the "nearby" counts.
- A Scenario is a pathway, a cost assumption and a budget. Other fields, such as strategy, are out of scope.

**C. Ridge_Baseline (Requirement 4).** The Ridge_Baseline is the set of rows with `reference == "ridge"`. The Yield_Benchmark shows only rows with `weighting == "plot_weighted"` and `partition == "primary"`.

**D. Methods_Page sections (Requirement 5).** In order: Data and sources; Methods and definitions; Uncertainty and limitations; Export metadata; Glossary; FAQ; How to cite; About and credits.