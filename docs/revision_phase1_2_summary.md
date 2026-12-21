# Revision summary for owner review: Phases 1 and 2

Status: local only. Nothing is committed, pushed or deployed. Phases 3 to 5 and the deferred tasks 18 to 21 have not been started.

## What changed

Phase 1 (tasks 1 to 8; tracker R-001 to R-044, effort H-001 7 h)
- New equal-cost experiment in Python (`outputs/revision/<run>/allocation/`): unit-cost site counts k = 1, 2, 5, 10, 20, 40 over a 997-county pool, both pathways, with a revision index and an originals guard.
- Planner: one plan object (`plan.ts`) drives cards, chart, map, table and download. Hypothetical and horizon labels, varying-costs option, Own_Gap and Marginal_Contribution panel, first-pick beneficiaries explanation.
- Benchmark: cards follow the selected task, model roles, same-baseline deltas, `claims.ts`.
- Map: share wording from `shares.ts`, per-model means beside the existing range, one shared colour scale, footer and stale-polygon notes.
- Docs: README, `docs/methodology.md` and stale statements corrected. Visual baselines regenerated (D-042).

Phase 2 (tasks 9 to 16; tracker R-045 to R-084, effort H-002 6 h)
- Five-item navigation, lazy route chunks with a build manifest, short footer, new Landing route, Methods view (sources, FAQ, About, credits, glossary, citation, document links), legacy anchors.
- Tool pages restructured with a common `ToolHeader`. The map is visible in the first screen at 390 x 850. County profile on click, tabular alternatives for maps and charts, in-context unavailable states.
- URL state and copy link, county-to-planner carry, per-route title, description and sharing image.
- Landing request budget and bundle check, viewport projects with axe, photo contrast, 200 percent text, tour steps versus navigation.
- Unused ui-kit components deleted (D-043). Layout tests rewritten (D-044). CI workflow file and the newcomer and coordinator pilot protocols prepared, not run.
- Visual-review fix: random 5th and 95th percentile shown on the same scale as the mean (D-045). Task 12.2 is done (D-046): eight Overview-only files deleted; KpiStrip kept because pages/next still imports it.

## Key numbers (checked against exports)
- Greedy coverage 39.60% against mean random 19.26% at SSP2-4.5, medium cost, budget 20 (reviewer figure, reproduced).
- Random range on the planner scale: 10.9% to 25.4% against a mean of 19.3% (D-045, unit test on the real export).
- Equal-cost run: pool 997 counties, 48 of 48 strategy rows reach k, 0 shortfalls, 7 of 7 invariants pass.
- Overlap with the displayed low-cost set, shared out of k (`equal_cost_checks.json`, rule (i)): SSP2-4.5 5/5, 9/10, 18/20; SSP5-8.5 5/5, 8/10, 17/20.
- First pick: county 18157 (Tippecanoe, IN) for SSP2-4.5 and 18017 for SSP5-8.5, in every cost cell (D-041).
- Landing JS: 253,481 bytes (252,971 before 12.2 rebuild) against a 278,268 byte limit.

## Tests (2026-12-21)
- `pytest -q`: 770 passed, 3 deselected (`test_prediction_smoke.py`), 1 warning.
- `npx tsc --noEmit`: clean.
- `npm run check` (SHOWCASE_PORT=4190): 535 passed, 53 skipped, 0 failed.
- `npm run test:viewports` (4195): 120 passed.
- `npm run test:visual` (4190): 8 passed, 8 skipped (the 1440 px tests are skipped on the mobile project).
- Originals guard: 529 original files under `outputs/` rehashed against the latest guard, 0 changed. Files new since the guard are only run logs and run records. No tracked file under `outputs/` or `manuscript/` appears in `git status`.
- Screenshots: `%TEMP%\trialshift_shots\after`, comparison at `%TEMP%\trialshift_shots\compare.html`.

## Disagreements with the reviewer
- Map range: the map already showed the per-model range (5.3% to 8.7% and 6.1% to 10.1%). Only the two means were missing, and those are added.
- No-GDD check: it already existed (+1.43 percentage points), and the fixed-calendar cutoff was already re-derived.
- Count view: it was mislabeled, not materially wrong. At k = 5 the selections are identical, and at k = 10 and 20 they share 9 of 10 and 18 of 20 counties.
- GDD bias: the monthly floor and cap act in opposite directions. The cap binds more in hot and projected counties, so the bias is not shared across groups, and "always an underestimate" is not stated.
- "24 of 24": `build_manuscript.py:242` traces it to the fairness check in `checks.json`, not to the p95 comparison. It is a grid summary of 12 pathway and budget combinations with 12 unique greedy scores. The fix is deferred (task 20.2).
- Overlap definitions (D-040): both are reported. Rule (i) is the displayed rule. Rule (ii) is the reviewer's low-cost cell with budget equal to k. Under (ii) the reviewer's 9/10 and 18/20 reproduce for both pathways. SSP5-8.5 differs by one county at k = 10 and 20 under (i).

## Open owner decisions
- Count_Mode UI: deferred (D-033, D-035).
- Compare plans and the one-page brief: deferred (D-035).
- Print layout: deferred (D-035). The footer Print test stays skipped.
- CI python lockfile: pinned on Windows. Confirm it resolves on the CI runner. The workflow file has not been run.
- D-044: removed layout assertions need your review. Each has a replacement test.
- Sharing image: `og:image` points to `https://akhilesh99sharma.github.io/TrialShift_AI/share-field-plots-1200x630.jpg`. Confirm this URL.
- Earlier decisions still pending: D-010, D-012, D-016 to D-021 and D-M1-01.
- Pilot participants: none recruited. The newcomer and coordinator protocols are ready.
- Nothing is committed (about 159 changed paths in `git status`). A local commit is recommended before Phase 3.
- Nothing is pushed or deployed (D-032).

## Phase 3 would do next
- Authorized by D-038, execution waits for your review.
- Repeated grouped folds and rolling years 2021 to 2023 for prediction, about 2 to 4 times the original compute (limit 4x, D-030).
- Then the manuscript traceability fixes (including task 20.2), and the Phase 5 public-data evaluation for the 15-county New York pilot region (D-031, D-034).
- The deferred units from D-035 start only on your instruction.
