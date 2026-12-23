# Design Document

## Overview

This design completes the `design/codex-revision` branch of the TrialShift AI static site in `web/`. It adds no scientific computation. Every new view arranges numbers that the pipeline already exported, and every new Export reader checks its input at build time.

The work splits into five items, plus one shared validation layer:

| Item | What changes | New pure modules |
|---|---|---|
| Requirement 1 | Finish the four-statistic Study_Summary; remove the 27 px phone overflow by layout only | none (existing `landingSummary.ts`) |
| Requirement 2 | "Agreement" view on the Climate_Map | `src/data/agreement.ts` |
| Requirement 3 | Paired-scenario comparison and Comparison_CSV in the Planner | `src/pages/next/pairing.ts`, `toCsv` in `src/data/csv.ts` |
| Requirement 4 | Difference-from-ridge table and interval graphic on the Yield_Benchmark | `src/pages/prediction/ridgeDiff.ts` |
| Requirement 5 | Methods_Page regrouped into eight sections | `src/pages/methods/sections.ts` (section map) |
| Requirement 7 | Build-time validation of every new Export | `vite/exportValidationPlugin.mjs` |

Key design decisions:

1. **Pure modules, thin components.** All rules (classification, distances, overlaps, CSV, difference checks, validators) live in pure TypeScript functions that take parsed data. Components only call them. This follows `landingSummary.ts` and `plan.ts` and lets `web/unit/*.unit.ts` test them with `fast-check` without a browser.
2. **Validate at build, keep data lazy.** Existing code has two patterns. The Landing_Plugin (`vite/landingSummaryPlugin.mjs`) reads Exports in Node, validates them with a pure `.ts` validator and embeds a small result as `virtual:landing-summary`. Everything else loads Exports at runtime through `useSlice` and `loadExport`, behind `React.lazy` page chunks in `App.tsx`. The new data is large (997 counties by pathway by model, allocation rows), so it must not be embedded. A new `exportValidationPlugin` therefore validates the new Exports at `buildStart` and embeds nothing. At runtime the same pure validators run again inside the `useSlice` parse step, so a bad file fails the page's slice and shows the existing "not available" state.
3. **Reuse before adding.** The map already treats the exported ensemble flag 0.5 as "the two climate models disagree" and draws a hatch (`MapPanel.tsx`). The Agreement_View reuses that hatch, extends the legend and adds the other classes. The allocation export `allocation/selected_counties.csv` is already in `SLUG.selected` and is already read by the Planner, so the comparison adds no new Export fetch.
4. **Language.** TypeScript, React 19, Vite, Tailwind, Playwright test runner, `fast-check`. This matches the repository.

## Architecture

```mermaid
flowchart LR
  subgraph Build["Build (Node, vite buildStart)"]
    E[web/public/data exports + manifests] --> P1[landingSummaryPlugin]
    E --> P2[exportValidationPlugin]
    P1 --> V1[validateLandingSummary]
    P2 --> V2[validateAgreementInputs]
    P2 --> V3[validateAllocation]
    P2 --> V4[validatePairedRidge]
    V1 --> VM[virtual:landing-summary]
    V2 & V3 & V4 --> F{any error?}
    F -- yes --> X[build fails, names export, row, check]
  end
  subgraph Run["Runtime (browser)"]
    L[lazy page chunk] --> U[useSlice + same validators]
    U --> M[pure modules: agreement, pairing, ridgeDiff, toCsv]
    M --> C[components]
  end
  E -.same static files.-> U
```

Data flow per item:

- Requirement 2: `coverage_projected.csv` (per-model rows) and `county_gap_*.geojson` (per-county `n_models_above`, `n_models`) feed `buildAgreement()`, which returns a map from county ID to class. `WhereToTest.tsx` passes the class to `MapPanel` as one more selectable colour layer.
- Requirement 3: `selected_counties.csv` feeds `scenariosOf()` (distinct pathway, cost assumption, budget) and `compareScenarios(a, b)`. `PairedComparison.tsx` renders the result and calls `comparisonCsv()` for the export.
- Requirement 4: `paired_uncertainty_site_clustered.csv` feeds `selectRidgeRows()`; `RidgeDifference.tsx` renders the table and an inline SVG interval graphic.
- Requirement 5: no data flow change; `MethodsView.tsx` is reorganised by a section map.

### Lazy loading

- `WhereToTest`, `WhatToTestNext` and `VarietyPrediction` are already `React.lazy` chunks in `App.tsx`, and `scripts/check-bundle.mjs` forbids them (and the map and chart vendor chunks) in the landing import closure. New components are imported only from those pages, so they stay out of the landing closure.
- `PairedComparison` is loaded with `React.lazy` inside the Planner, so its code and CSV writer load only when the comparison section is opened. The agreement module is small and loads with the map chunk.
- No new Export is imported by the landing entry. The `FORBIDDEN` regex in `check-bundle.mjs` is not changed.

### Files inspected

`Landing.tsx`, `theme.css`, `landingSummary.ts`, `landingSummaryPlugin.mjs`, `vite.config.ts`, `data/loadExport.ts`, `data/useSlice.ts`, `data/csv.ts`, `pages/WhereToTest.tsx` (imports), `ui/MapPanel.tsx` (prop list), `pages/where/`, `pages/next/data.ts`, `pages/prediction/data.ts`, `pages/methods/MethodsView.tsx`, the unit-test config and `unit/` file list, `e2e/layout.spec.ts` (phone budget), `e2e/methods.spec.ts` (anchors), `scripts/check-bundle.mjs`. Files not read in full (for example `Candidates.tsx`, `sections.tsx`, `ExportMetadata.tsx`, `route.ts`) are named in tasks where the implementer must read them first.

## Components and Interfaces

### Requirement 1: Landing statistics

No new interface. The Landing_Validator and Landing_Plugin already accept `usableLocations`, `usableLocationYears` and `shareAboveWeighted`. The remaining work is layout.

- The phone page is 27 px over the 1,800 px budget. The fix touches `Landing.tsx` class names and `theme.css` rules only. Levers, in order of preference: tighter vertical padding and gaps around the `<dl aria-label="Study summary">`; a smaller statistic value size at 390 px; merging the label and note lines of a statistic onto fewer lines; reducing section padding below the hero on phone only (`py-7` and `gap-3` on the demo section are candidates).
- The budget constant `MAX_LANDING_PHONE_HEIGHT = 1800` in `e2e/layout.spec.ts` stays unchanged. No content item is removed.
- The `dl` keeps two columns at 390 px and shows four statistics on one row or two without overflow at 1440 px.

### Requirement 2: Agreement classes

```ts
// src/data/agreement.ts
export type Pathway = "ssp245" | "ssp585";
export const CLIMATE_MODELS = ["GFDL-ESM4", "ACCESS-CM2"] as const;
export type AgreementClass = "both_above" | "both_below" | "disagree" | "no_data";

/** Per-model side of the coverage threshold: true above, false at or below. */
export type ModelSide = { model: string; above: boolean };

export function classifyAgreement(sides: readonly ModelSide[]): AgreementClass;
export const AGREEMENT_LABEL: Record<AgreementClass, string>; // "Both above threshold" ...

export interface AgreementInputs {
  coverageRows: Record<string, string>[]; // coverage_projected.csv
  countyCounts: { id: string; pathway: Pathway; nModels: number; nModelsAbove: number }[]; // from geojson
  analysisIds: ReadonlySet<string>; // the 997 counties
}
export function validateAgreementInputs(x: unknown): { ok: true; value: AgreementInputs } | { ok: false; errors: string[] };
export function buildAgreement(v: AgreementInputs, p: Pathway): Map<string, AgreementClass>;
export function agreementCounts(m: Map<string, AgreementClass>): Record<AgreementClass, number>;
```

Rules (from Confirmed Definitions A):

- Zero rows for the county and pathway gives `no_data`. Two rows, both `above_threshold = 1`, gives `both_above`; both 0 gives `both_below`; one of each gives `disagree`. `above` means `coverage_distance > threshold`.
- The result depends only on the multiset of sides, so swapping the models cannot change it. No size dimension, no probability.
- A county with exactly one row, a repeated model, or an unknown model name is invalid input (build error), not a class.
- Cross-check: for each county and pathway, `nModelsAbove` and `nModels` from the GeoJSON must equal the number of above rows and the number of rows. A mismatch is a build error naming the county and pathway. The existing ensemble flag 0.5 equals `disagree`.

Map integration: `WhereToTest.tsx` gets a view control "Model agreement (exploratory)" next to the existing metric switch (`MetricSwitch` in `pages/where/parts.tsx`), using the same keyboard behaviour. The legend lists four classes with a pattern each: solid for both above, light solid for both below, diagonal hatch for disagree (reusing the existing hatch), dotted grey for no data. Text beside the legend states that only two climate models exist per pathway and that agreement is not a probability. Selecting a county shows the two model rows (model name, coverage distance, side of the threshold) in the existing county detail panel. A table view (`MapTable`) lists the class per county, so colour is never the only channel. Palette contrast is checked in `e2e/contrast.spec.ts` style assertions using the existing helper functions.

### Requirement 3: Paired comparison

```ts
// src/pages/next/pairing.ts
export interface Scenario { pathway: string; cost: string; budget: number }
export interface CountyPoint { id: string; name: string; state: string; lat: number; lon: number }

export function scenarioKey(s: Scenario): string;
export function scenariosOf(rows: Record<string, string>[]): Scenario[];
export function countiesOf(rows: Record<string, string>[], s: Scenario): CountyPoint[];
export function greatCircleKm(a: CountyPoint, b: CountyPoint): number; // haversine, mean Earth radius 6371.0088 km

export interface Comparison {
  overlap: string[];                        // region_id in both
  aOnly: { c: CountyPoint; km: number }[];  // km = rounded nearest distance to B
  bOnly: { c: CountyPoint; km: number }[];
  sameScenario: boolean;
  emptySide: "A" | "B" | null;
}
export function compareScenarios(a: CountyPoint[], b: CountyPoint[]): Comparison;
export function withinCounts(c: Comparison, km: 50 | 100 | 150): { a: number; b: number; overlap: number };

export function validateAllocation(rows: Record<string, string>[]): { ok: true } | { ok: false; errors: string[] };
export function comparisonCsv(c: Comparison, a: Scenario, b: Scenario, km: number): string;
```

Rules (Confirmed Definitions B):

- A Scenario is exactly pathway, cost assumption and budget. `scenariosOf` returns the distinct triples present in the Export. Other fields are ignored.
- Overlap is matched by exact `region_id` string. Overlaps get distance 0 and are reported separately.
- For a non-overlapping county, the Nearest_County_Distance is the minimum haversine distance to any county of the other Scenario, **rounded to the nearest 1 km**. Within-counts use the rounded value with `<=` the control value, so a county displayed as 50 km counts as within 50 km. This keeps the display and the count consistent. Overlaps are excluded from `withinCounts.a` and `withinCounts.b`.
- Identical scenarios give `sameScenario = true`, every county an overlap and a message. An empty side gives `emptySide` and no distances.
- Sizes are small (one selection per scenario, at most the budget in counties), so a plain O(n*m) loop is adequate and no spatial index is added.
- `PairedComparison.tsx` renders two selects (A and B), a three-value radio group for 50, 100 and 150 km, a results table, a polite live region (`role="status"`, `aria-live="polite"`) with the overlap count, a message area, and an "Export comparison (CSV)" button. The heading, controls and accessible name contain "exploratory". Counties carry the existing "climate suitability only, operational status not assessed" wording.
- CSV writer: `toCsv(records: string[][]): string` in `src/data/csv.ts`, RFC 4180 (comma separator, CRLF line ends, a field is quoted when it contains a comma, quote, CR or LF, quotes doubled). `parseCsv` is refactored to build on a new `parseRecords(text): string[][]` so round trips test the same code the site uses. `comparisonCsv` writes a metadata record first (title with the word "exploratory", Scenario A, Scenario B, Distance_Control value), then the column header record (`region_id, county, state, membership, nearest_distance_km, within_selected_distance`), then one record per county of either Scenario. The file is created with `Blob` and an object URL and revoked after the click. No network is used.

### Requirement 4: Difference from the ridge baseline

```ts
// src/pages/prediction/ridgeDiff.ts
export interface RidgeDiffRow {
  model: string; maeModel: number; maeReference: number;
  meanDifference: number; ciLow: number; ciHigh: number;
  nSites: number; nValidDraws: number; verdict: string;
}
export const RIDGE = { reference: "ridge", weighting: "plot_weighted", partition: "primary" } as const;
export function selectRidgeRows(rows: Record<string, string>[]): Record<string, string>[];
export function validatePairedRidge(rows: Record<string, string>[]): { ok: true; value: RidgeDiffRow[] } | { ok: false; errors: string[] };
export function roundingTolerance(a: string, b: string, c: string): number; // from decimals in the text
```

Rules (Confirmed Definitions C):

- Keep rows with `reference == "ridge"`, `weighting == "plot_weighted"`, `partition == "primary"`. The `genomic_ridge` reference rows, other weightings and other partitions are not shown. Exactly one row per model must remain, otherwise a build error names the model.
- Required columns: `model, reference, weighting, partition, mae_model, mae_reference, mean_difference, ci_low, ci_high, n_sites, n_valid_draws, verdict`. All six numbers must be finite; `ci_low <= mean_difference <= ci_high`; `n_sites` and `n_valid_draws` positive integers.
- Tolerance: with `d` the smallest number of decimal places among the three text values `mae_model`, `mae_reference` and `mean_difference`, `tolerance = 2 * 10^-d`. `|mean_difference - (mae_model - mae_reference)| <= tolerance`. This uses text decimals, so no result number is typed in.
- The verdict is shown exactly as exported; the site assigns no label. When the interval includes 0 the verdict text is shown with the same style as any other.
- `RidgeDifference.tsx` shows: a table (model, MAE model, MAE ridge, difference, interval low and high, verdict), an inline SVG interval graphic (one row per model, dot at the difference, bar for the interval, labelled zero line, `role="img"` with an `aria-label` listing every model, difference and interval, and `<title>` per row), and a text line naming reference ridge, plot-weighted, primary partition, "site-clustered bootstrap that resamples sites", `n_sites` and `n_valid_draws`. The graphic is plain SVG so it needs no animation and no new chart chunk. The Test_Year_Result block is untouched. The component is added next to the existing paired-uncertainty usage in `pages/prediction/sections.tsx` (the file that already reads `PAIRED_SLUG`). `pairedContract` in `prediction/data.ts` gains the extra required columns through `validatePairedRidge`.
- The table sits in a `role="region"` scroll container with `tabIndex={0}` and an accessible name, so a 200 percent zoom scrolls the table, not the page.

### Requirement 5: Methods sections

`MethodsView.tsx` keeps one H1 (`methods-title`) and renders eight sections in the confirmed order, each `<section id="…" aria-labelledby="…">` with one H2:

| Order | H2 | Group id | Existing content moved in |
|---|---|---|---|
| 1 | Data and sources | `data-and-sources` | `DataAndMethods` and the Data sources list (`sources`, `source-*`) |
| 2 | Methods and definitions | `methods-and-definitions` | the four `m-*` answers and documents content |
| 3 | Uncertainty and limitations | `uncertainty-and-limitations` | `m-limits` and the limitation text now elsewhere on the page |
| 4 | Export metadata | `export-metadata` | `ExportMetadata` |
| 5 | Glossary | `glossary` | `Glossary` |
| 6 | FAQ | `faq` | `Faq` |
| 7 | How to cite | `how-to-cite` | `HowToCite` |
| 8 | About and credits | `about-and-credits` | `About` and `Credits` |

- Existing heading IDs stay (`data-and-methods-title`, `faq-title`, `about-title`, `credits-title`, `sources-title`, `source-*`). `goToAnchor` already focuses the first `h2, h3` inside the target, or the element; headings that lose H2 status become H3 so no level is skipped. Where an existing component's own H2 would become a second H2 in a group, it is demoted to H3 with the same `id`.
- `e2e/methods.spec.ts` expects `#/overview#faq`, `#about`, `#credits`, `#data-and-methods` and the legacy `#/methods` aliases to land on headings with fixed IDs. Those anchors and IDs are kept. New group anchors are registered where anchor names are recognised (`src/route.ts`, tested by `unit/route.unit.ts`), read before editing. A group anchor focuses its H2.
- An `<nav aria-label="On this page">` list of eight anchor links sits under the H1. It wraps on phone and has no horizontal scroll.
- No section is collapsible, so criterion 5.8 holds trivially. If an existing component uses native `<details>`, it is left as is.
- Content retention: `src/pages/methods/sections.ts` exports the section map (group to component ids). The unit test reads `SOURCES` from `sources.ts`, the entries of `verifiedLinks.ts` and the rendered page's link destinations and heading text, and compares them before and after (the "before" list comes from those files and from a snapshot taken from `git show 3169a36:web/src/pages/methods/...` during the task, not typed in).

### Requirement 7: Validation plugin

```js
// vite/exportValidationPlugin.mjs  (same shape as landingSummaryPlugin.mjs)
export function exportValidationPlugin(root = process.cwd()): Plugin
```

At `buildStart` it reads each required file under `public/data/` with `node:fs`, reads the `.manifest.json` beside it, checks `status === "computed"`, parses with the same `parseCsv` and `JSON.parse` the site uses, runs the pure validators and throws one `Error` that lists every failed check as `"<export path>: row <n>: <check>"`. It embeds nothing and makes no network call. It is added to `vite.config.ts` plugins after `landingSummaryPlugin()`. Validators:

- `validateAgreementInputs` (Requirement 2.14), `validateAllocation` (Requirement 3.18), `validatePairedRidge` (Requirement 4.10), and a shared `checkManifest(manifest)`.
- Every validator returns `{ ok, errors[] }` listing all failures, treats input as untrusted data, never evaluates it and never builds HTML from it. React escapes rendered text; no `dangerouslySetInnerHTML` is added.
- Plugin scope is minimal: structure (required columns, counts agree), ranges and manifest status. Cross-file semantic checks stay in the runtime validators and unit tests.
- Allocation checks: required columns present, `lat` and `lon` finite and in range (-90..90, -180..180), no duplicate `region_id` within one Scenario, `budget` finite.

## Data Models

```ts
type AgreementClass = "both_above" | "both_below" | "disagree" | "no_data";
interface ModelSide { model: string; above: boolean }
interface Scenario { pathway: string; cost: string; budget: number }
interface CountyPoint { id: string; name: string; state: string; lat: number; lon: number }
interface RidgeDiffRow { model: string; maeModel: number; maeReference: number;
  meanDifference: number; ciLow: number; ciHigh: number; nSites: number; nValidDraws: number; verdict: string }
```

Export columns used (all read, none written):

- `climate_gap/coverage_projected.csv`: `region_id, pathway, model, coverage_distance, above_threshold, threshold`.
- `climate_gap/county_gap_{observed,ssp245,ssp585}.geojson`: `n_models, n_models_above` per county.
- `allocation/selected_counties.csv`: `pathway, cost_assumption, budget, step, region_id, region_name, state, lat, lon`.
- `paired_uncertainty_site_clustered.csv`: `model, reference, weighting, partition, mae_model, mae_reference, mean_difference, ci_low, ci_high, n_sites, n_valid_draws, verdict`.

Agreement class labels: "Both above threshold", "Both below threshold", "Models disagree", "No model data".

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Agreement classification is idempotent and model-order symmetric

For any list of per-model sides (0, 1 or 2 entries with distinct known model names), classifying the list twice gives the same class, and classifying any permutation of the list gives the same class.

**Validates: Requirements 2.16**

### Property 2: Agreement class matches the per-county model counts

For any county with `n_models` and `n_models_above` consistent with its per-model rows, the class is `no_data` when `n_models` is 0, `both_above` when `n_models = 2` and `n_models_above = 2`, `both_below` when `n_models = 2` and `n_models_above = 0`, and `disagree` when `n_models = 2` and `n_models_above = 1`.

**Validates: Requirements 2.1, 2.4, 2.5**

### Property 3: Overlap equals the intersection and is symmetric

For any two lists of counties with unique IDs, the overlap count equals the size of the intersection of the two ID sets, and swapping Scenario A and Scenario B gives the same overlap set and the same count.

**Validates: Requirements 3.3, 3.20**

### Property 4: Distances are symmetric and zero for overlaps

For any two coordinates with valid latitude and longitude, the great-circle distance is non-negative and the same in both directions, and the distance from a coordinate to itself is 0. For any two Scenarios, every County_Overlap has Nearest_County_Distance 0.

**Validates: Requirements 3.7, 3.21**

### Property 5: Within-counts are monotonic and partition each Scenario

For any two Scenarios, the within-counts for 50, 100 and 150 km satisfy `count50 <= count100 <= count150` for each Scenario, and for each control value the overlap count plus the within-count plus the beyond-count equals the Scenario size. Overlaps never appear in the within-counts.

**Validates: Requirements 3.6, 3.21**

### Property 6: Identical scenarios overlap completely

For any Scenario compared with itself, every county is an overlap, no county has a distance, and the within-counts are 0.

**Validates: Requirements 3.8**

### Property 7: Comparison CSV round trip and escaping

For any table of text fields, including fields with commas, double quotes, CR, LF and non-ASCII characters, parsing the output of `toCsv` gives back the same table. For any generated comparison, the CSV has the same number of county records as the union of the two Scenarios plus the metadata and header records.

**Validates: Requirements 3.10, 3.11, 3.12, 3.22**

### Property 8: Validators accept their own accepted output

For any valid input, running a validator, then running it again on the returned value (re-serialised to the input shape), accepts it again with an equal value. This holds for the landing, agreement, allocation and paired-ridge validators.

**Validates: Requirements 7.9**

### Property 9: Validators reject a single corrupted field and name it

For any valid input and any single field removed, set to a non-finite number, moved out of its range, or replaced with a wrong type, the validator rejects the input and the error list names that field. Corrupting k independent fields gives at least k errors.

**Validates: Requirements 1.2, 1.3, 1.4, 2.14, 3.18, 4.10, 7.4, 7.10**

### Property 10: Ridge row selection returns only the confirmed rows, one per model

For any generated paired-uncertainty table that mixes references, weightings and partitions, `selectRidgeRows` returns exactly the rows with `reference = ridge`, `weighting = plot_weighted` and `partition = primary`, and `validatePairedRidge` accepts the result only when each model appears once.

**Validates: Requirements 4.1, 4.9**

### Property 11: Displayed difference equals the export and lies inside its interval

For any valid row, the displayed difference equals the row's `mean_difference`, the displayed interval equals `ci_low` and `ci_high`, `ci_low <= difference <= ci_high`, and `mean_difference` differs from `mae_model - mae_reference` by at most the text-derived rounding tolerance.

**Validates: Requirements 4.1, 4.2, 4.10, 4.11, 4.17**

## Error Handling

| Condition | Where caught | Result |
|---|---|---|
| Export file missing, unreadable or invalid JSON/CSV/GeoJSON | `exportValidationPlugin` | Build fails naming the file |
| Manifest missing or `status` not "computed" | plugin | Build fails naming the Export |
| Field-level failure (range, type, duplicate, mismatch) | pure validators | Build fails; message lists every check as `export: row: check` |
| Same failure at runtime (stale file served) | `useSlice` parse step | Slice becomes "unavailable" and the existing not-available panel shows; the rest of the page works |
| Scenario selects identical, or one side empty | `compareScenarios` | Message shown, no distance results |
| CSV export cannot create a Blob | `PairedComparison` | Inline error text; no throw |
| Anchor not found on Methods | `goToAnchor` | Falls back to the page heading (existing behaviour) |

The classification function never throws; invalid combinations are rejected earlier by validation.

## Testing Strategy

Property-based testing applies: the new modules are pure functions over structured input (classification, geometry, set operations, a CSV serializer and parser, validators). Components, the Vite plugin wiring, layout and the Methods regrouping are not property-tested; they use example, e2e and visual tests.

**Property tests** (`web/unit/*.unit.ts`, run with `npm run test:unit`):

- Library: `fast-check` (already a dev dependency). No custom generator framework.
- Each property above is implemented by one property test with at least 100 runs (`numRuns: 100` or more).
- Each test carries a comment: `Feature: codex-design-completion, Property N: <title>`.
- Expected values come from generated inputs or are read from the Exports in `public/data` at test time. No hard-coded result numbers.
- Planned files, one per item, each also holding that item's validator idempotence and single-field corruption cases (P8, P9) and its real-Export check: `agreement.unit.ts` (P1, P2, P8, P9), `pairedComparison.unit.ts` (P3 to P7, P8, P9), `ridgeDifference.unit.ts` (P10, P11, P8, P9), `methodsContent.unit.ts` (retention, no property).
- Generator notes: CSV generators avoid a table with a single column whose only value is the empty string, because the existing parser skips such blank lines. Coordinates are generated in valid ranges plus a separate edge generator at the poles and the antimeridian.

**Example and integration tests:**

- Landing: the existing `unit/landingSummary.unit.ts` compares rendered statistics with values read from the Exports. The phone height budget is checked by `e2e/layout.spec.ts -g "two phone screens"` with the limit left at 1,800 px.
- Agreement: a unit test counts classes from the real Exports and compares with `agreementCounts`; an e2e test checks the legend, the "exploratory" label, keyboard operation, the table, the 200 percent zoom (`e2e/text200.spec.ts`) and contrast (`e2e/contrast.spec.ts`).
- Planner: unit test on the real `selected_counties.csv` for overlap and distance sanity (overlap is the intersection of two real scenarios); e2e for selects, radio group, live-region text, CSV download content, phone and desktop overflow.
- Yield benchmark: unit test renders values against rows of the real Export, including `genomic_ridge_env_only`; e2e for the table region at 200 percent, zero-line label, axe.
- Methods: content-retention unit test (every link in `sources.ts` and `verifiedLinks.ts`, every heading, before and after); existing `e2e/methods.spec.ts` unchanged apart from selectors; heading-level check with no skipped levels; axe.
- Cross-cutting: `e2e/images.spec.ts` and `e2e/visual.spec.ts` for the touched views only. Intended visual changes are updated with `npm run test:visual:update` for those views and listed in the delivery notes.

**Quick check at the end of each item:** `npm run build`, `npm run test:unit` and the Playwright specs touching that page. **One full checkpoint before the final commit:** `npm run build`, `npm run check:bundle`, `npm run test:unit`, `npx playwright test`, `npx playwright test -c playwright.viewports.config.ts`.

The build-time plugin stays minimal: structure, ranges and manifest status only.

**Why some items are not properties:** layout budgets, contrast and focus order depend on rendering, not on a function of generated input, so they stay with Playwright example tests.

## Open Points for the Implementer

- Rounded display versus count: the design counts the rounded distance against the control value so display and count agree. If the user prefers the unrounded value, change one line in `withinCounts`; Properties 4 and 5 still hold.
- `src/route.ts` and `ExportMetadata.tsx` were not read; the Methods and anchor tasks start by reading them.
- The cross-check of `above_threshold` against `coverage_distance > threshold` is a build check. If the real Exports fail it, report the rows to the user; do not loosen the check.
