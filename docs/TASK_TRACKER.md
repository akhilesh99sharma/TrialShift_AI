# Task Tracker

Every work item has exactly one classification (REQUIRED, OPTIONAL or DEFERRED) and exactly one milestone assignment. Source of tasks: `.kiro/specs/trialshift-ai/tasks.md`. Status column reflects only what has been verified; update at each milestone.

Scope precedence: `docs/source/Kiro_Prompt.md` over `docs/source/project_brief.extracted.md` (see `docs/README_SOURCES.md`).

Priority when items compete: scientific novelty, reproducibility, meaningful comparisons and decision-level evaluation first; software complexity last. Rationale for each ordering decision is recorded in `docs/decision_log.md`.

Milestones: M0 audit, specs, verified sources, readiness decision. M1 climate-gap baseline. M2 yield-prediction baseline. M3 budget-aware prioritization. M4 integrated exports, figures, documentation. M5 optional Showcase. "Unscheduled" is used only for DEFERRED items, which are not scheduled under any milestone M0 to M4.

## Objectives and milestones

| id | work item | classification | milestone | status |
|----|-----------|----------------|-----------|--------|
| T-001 | Objective 1, WHERE: climate-gap assessment | REQUIRED | M1 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-002 | Objective 2, WHAT: yield-prediction benchmark | REQUIRED | M2 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-003 | Objective 3, WHAT NEXT: budget-aware trial allocation | REQUIRED | M3 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-004 | Milestone M0 | REQUIRED | M0 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-005 | Milestone M1 | REQUIRED | M1 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-006 | Milestone M2 | REQUIRED | M2 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-007 | Milestone M3 | REQUIRED | M3 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-008 | Milestone M4 | REQUIRED | M4 | report written (`docs/milestones/M4.md`); checkpoint task 13 passed (pytest 410 passed; all --smoke runs exit 0; required docs non-empty) |
| T-009 | Milestone M5: static research Showcase | OPTIONAL | M5 | not started |
| T-010 | Genotype-aware or uncertainty-aware allocation extension | OPTIONAL | M3 | not executed (optional, not approved) |

## M0 work items

| id | work item | classification | milestone | status |
|----|-----------|----------------|-----------|--------|
| T-101 | Repository layout, git init, ignore rules, pinned environment (task 1.1) | REQUIRED | M0 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-102 | Config loader and schemas (task 1.2) | REQUIRED | M0 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-103 | Run record, seeding, logging (task 1.3) | REQUIRED | M0 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-104 | Decision gate helper (task 1.4) | REQUIRED | M0 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-105 | Export layer: evidence labels, manifest, writer, figures (task 1.5) | REQUIRED | M0 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-106 | Steering docs, documentation skeletons, trackers (task 1.6) | REQUIRED | M0 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-107 | Property tests for shared layers (task 1.7) | OPTIONAL | M0 | not executed (optional; no property tests exist in tests/property) |
| T-108 | Audit module and data readiness gate (task 2.1) | REQUIRED | M0 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-109 | Property test for download gate (task 2.2) | OPTIONAL | M0 | not executed (optional; no property tests exist in tests/property) |
| T-110 | Verify candidate sources against primary sources (task 2.3) | REQUIRED | M0 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-111 | Run audit, readiness decision, M0 Milestone_Report (task 2.4) | REQUIRED | M0 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-112 | Checkpoint M0 (task 3) | REQUIRED | M0 | done (evidence: M0-M4 reports, tasks.md checked) |

## Ingest (needed by M1 to M3; assigned to M1)

| id | work item | classification | milestone | status |
|----|-----------|----------------|-----------|--------|
| T-201 | Raw guard, cache, ingest guards (task 4.1) | REQUIRED | M1 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-202 | Join validation and attrition accounting (task 4.2) | REQUIRED | M1 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-203 | Source adapters and DEMO fixture (task 4.3) | REQUIRED | M1 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-204 | Run ingest, acquire supported subset (task 4.4) | REQUIRED | M1 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-205 | Property tests: raw guard, hidden labels, join attrition (tasks 4.5, 4.6) | OPTIONAL | M1 | not executed (optional; no property tests exist in tests/property) |
| T-206 | Checkpoint, ingest complete (task 5) | REQUIRED | M1 | done (evidence: M0-M4 reports, tasks.md checked) |

## M1 work items

| id | work item | classification | milestone | status |
|----|-----------|----------------|-----------|--------|
| T-301 | Season windows, covariates, baseline alignment (task 6.1) | REQUIRED | M1 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-302 | Coverage distance, threshold calibration, weighting (task 6.2) | REQUIRED | M1 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-303 | Sensitivity and uncertainty range (task 6.3) | REQUIRED | M1 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-304 | Climate-gap run script and exports (task 6.4) | REQUIRED | M1 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-305 | Property tests: coverage distance, threshold, weighting (tasks 6.5, 6.6) | OPTIONAL | M1 | not executed (optional; no property tests exist in tests/property) |
| T-306 | Run Objective 1, M1 Milestone_Report (task 6.7) | REQUIRED | M1 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-307 | Checkpoint M1 (task 7) | REQUIRED | M1 | checkpoint not formally closed in tasks.md; full pytest and smoke commands run at M4 (see docs/milestones/M4.md) |

## M2 work items

| id | work item | classification | milestone | status |
|----|-----------|----------------|-----------|--------|
| T-401 | Grouped splits and prediction tasks (task 8.1) | REQUIRED | M2 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-402 | Metrics and intervals (task 8.2) | REQUIRED | M2 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-403 | Models and ablations (task 8.3) | REQUIRED | M2 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-404 | Leakage checks (task 8.4) | REQUIRED | M2 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-405 | Prediction run script and exports (task 8.5) | REQUIRED | M2 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-406 | Property tests: splits, leakage, metrics (tasks 8.6, 8.7) | OPTIONAL | M2 | not executed (optional; no property tests exist in tests/property) |
| T-407 | Run Objective 2, M2 Milestone_Report (task 8.8) | REQUIRED | M2 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-408 | Checkpoint M2 (task 9) | REQUIRED | M2 | checkpoint not formally closed in tasks.md; full pytest and smoke commands run at M4 (see docs/milestones/M4.md) |

## M3 work items

| id | work item | classification | milestone | status |
|----|-----------|----------------|-----------|--------|
| T-501 | Candidate pool and budget guard (task 10.1) | REQUIRED | M3 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-502 | Greedy selection (task 10.2) | REQUIRED | M3 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-503 | Matched-budget baselines (task 10.3) | REQUIRED | M3 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-504 | Retrospective panels (task 10.4) | REQUIRED | M3 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-505 | Cost and budget sensitivity grid (task 10.5) | REQUIRED | M3 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-506 | Allocation run script and exports (task 10.6) | REQUIRED | M3 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-507 | Property tests: budget, panels, greedy, random baseline (tasks 10.7, 10.8) | OPTIONAL | M3 | not executed (optional; no property tests exist in tests/property) |
| T-508 | Run Objective 3, M3 Milestone_Report (task 10.9) | REQUIRED | M3 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-509 | Checkpoint M3 (task 11) | REQUIRED | M3 | checkpoint not formally closed in tasks.md; full pytest and smoke commands run at M4 (see docs/milestones/M4.md) |

## M4 work items

| id | work item | classification | milestone | status |
|----|-----------|----------------|-----------|--------|
| T-601 | Integrated exports and publication figures (task 12.1) | REQUIRED | M4 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-602 | Complete methodology, limitations, literature and novelty documentation (task 12.2) | REQUIRED | M4 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-603 | Repository-wide lint, contract and integration tests (task 12.3) | REQUIRED | M4 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-604 | Finalize README commands, contributions, M4 report (task 12.4) | REQUIRED | M4 | done (evidence: M0-M4 reports, tasks.md checked) |
| T-605 | Checkpoint M4 (task 13) | REQUIRED | M4 | checkpoint task 13 passed: pytest -q 410 passed, 1 warning; run_all --smoke exit 0; required docs non-empty; exports_index.json present, no G2F record-level data in outputs/exports |

## M5 work items (OPTIONAL)

| id | work item | classification | milestone | status |
|----|-----------|----------------|-----------|--------|
| T-701 | Showcase data pipeline (task 14.1) | OPTIONAL | M5 | done; `scripts/build_showcase_data.py` (D-022) |
| T-702 | Vite + React + TypeScript scaffold (task 14.2) | OPTIONAL | M5 | done; typecheck passes; `npm run build` passes once the Application Control block on native .node files is lifted (D-023) |
| T-703 | Five Showcase routes (task 14.3) | OPTIONAL | M5 | done locally; routes in `web/src/pages`, no new libraries, no map tiles; `npm run build` passes (Smart App Control was temporarily off); automated UI, accessibility and contract checks are task 14.4 (T-704) |
| T-705 | Static fallback page (task 14.5) | OPTIONAL | M5 | done locally; `scripts/build_static_fallback.py` writes `outputs/static_fallback/` (D-024); requested by the owner because of the D-023 build block; not pushed or deployed |
| T-704 | Showcase checks and docs (task 14.4) | OPTIONAL | M5 | done locally; `web/e2e` Playwright + axe-core suite at 1280 and 375 px in Edge, 73 passed, 1 skipped (desktop-only check), 0 failed; `npm run check` builds then tests; README documents build, preview and test commands; static-deployment config not created and nothing deployed |

| T-707 | Showcase redesign M5b: design system, app shell, five redesigned pages (tasks 16.1 to 16.6, Req 23) | OPTIONAL | M5 | done locally by earlier tasks (Tailwind, MapLibre, ECharts, UI kit in `web/src/ui`); approvals in D-025; nothing pushed or deployed |
| T-708 | Showcase redesign checks, README and M5b report (task 16.7) | OPTIONAL | M5 | done locally; `npm run build` passes; `npm run check` 125 passed, 1 skipped, 0 failed (1280 and 375 px, Edge); `pytest -q` 627 passed; external requests limited to the two CARTO hosts; the console 404 was `/favicon.ico` (fixed); weak points listed in `docs/milestones/M5.md` (M5b section) |
| T-709 | Showcase redesign checkpoint and visual fixes (task 17) | OPTIONAL | M5 | done locally; quantile choropleth legend, collapsed full-width figures, two-line card titles, calibration label moved, stale-text note; `npm run check` 133 passed, 1 skipped, 0 failed (Edge, 1280 and 375 px); `pytest -q` 627 passed; no remote, no commits, no deploy config; details in `docs/milestones/M5.md` |
| T-710 | Showcase visual polish and imagery, M5c (tasks 18.1 to 18.5, Req 24) | OPTIONAL | M5 | done locally; nine local WebP photographs with credits, original SVG illustrations, five pages rebuilt on one visual system; new `web/e2e/images.spec.ts` (alt and credits, srcset and lazy loading, no external images, weight under 1.5 MB per route, AA contrast over photos, reduced motion); `npm run check` 197 passed, 1 skipped, 0 failed (Edge, 1280 and 375 px); `pytest -q` 627 passed; no remote, no commits, no deploy config; weak spots listed in `docs/milestones/M5.md` |
| T-713 | Professional redesign checks, screenshot review and docs (task 20.7, M5d, Req 25) | OPTIONAL | M5 | done locally; four pages (Overview, Climate Gap Map, Variety Prediction, Trial Planner), full-US county outlines and state borders, `docs/showcase_methods.md`; `npm run check` 243 passed, 0 failed, 9 skipped (Edge, 1280 and 375 px, 1440 px layout checks); `pytest -q` 643 passed; screenshots reviewed at 1440, 1280 and 375 px; nothing pushed, committed or deployed; details in `docs/milestones/M5.md` (M5d section) |
| T-706 | Final checkpoint (task 15) | REQUIRED | M5 | passed: `pytest -q` 582 passed, 1 warning (collected: contract 321, unit 244, integration 17; testpaths=tests, no node_modules/outputs/.venv collection; the rise from 420 is not from stray paths; 321 contract tests sit in one parametrized file). `build_showcase_data.py` and `build_static_fallback.py` exit 0; static_fallback/index.html has no external URLs and no env_level or DEMO content (the word 'restricted' appears only in a caveat naming the restricted folder). `run_all.py --smoke` exit 0. No remote, no commits, no deploy config, no push. Playwright suite not built (D-023). Checkpoints 7, 9 and 11 (T-307, T-408, T-509) are covered by this run (full pytest plus per-objective smoke). |

## Deferred items

Described in `FUTURE_RESEARCH_ROADMAP.md`. No REQUIRED or OPTIONAL item above depends on any of these. They are not scheduled under M0 to M4.

| id | work item | classification | milestone | status |
|----|-----------|----------------|-----------|--------|
| T-901 | Foundation models | DEFERRED | unscheduled | not started |
| T-902 | Causal discovery | DEFERRED | unscheduled | not started |
| T-903 | Graph neural networks | DEFERRED | unscheduled | not started |
| T-904 | LLM evidence assistants | DEFERRED | unscheduled | not started |
| T-905 | Exhaustive deep learning | DEFERRED | unscheduled | not started |
| T-906 | Multi-crop and global analysis | DEFERRED | unscheduled | not started |
| T-907 | Detailed enterprise economics | DEFERRED | unscheduled | not started |
| T-908 | Live commercial software | DEFERRED | unscheduled | not started |

## Roadmap separation check (M4, task 12.4)
Checked 2026-12-07. No REQUIRED row above (T-001 to T-008, T-101 to T-604 marked REQUIRED) names `FUTURE_RESEARCH_ROADMAP.md` or any of T-901 to T-908; the only mentions of the roadmap are in the Deferred section and in the note under it. No Git remote is configured (`git remote -v` prints nothing) and no deployment workflow exists in the repository; none has been run.

## Blocked or declined items
None recorded. Items blocked by a pending Decision_Gate are marked "blocked (gate id)" here; declined gates are marked "declined".


## Final checkpoint (task 19)
| T-712 | Checkpoint visual polish complete (task 19; row was a duplicate "T-701", renumbered) | REQUIRED | M4 | checkpoint task 19 passed: npm run check 197 passed, 1 skipped, 0 failed; pytest -q 627 passed, 1 warning; no git remote, no commits, no deploy config; web/dist fresh; spec backed up to E:\TrialShift_AI_spec_backup |
| T-714 | Checkpoint professional redesign complete (task 21) | OPTIONAL | M5 | passed locally: `npm run check` 243 passed, 0 failed, 9 skipped (viewport-specific); `pytest -q` 643 passed, 1 warning; no git remote, no commits, no deploy config; web/dist fresh; spec backed up to E:\TrialShift_AI_spec_backup; nothing pushed, committed or deployed |
| T-715 | Trial Planner section tabs, M5e (task 22.1, Req 26.1, 26.2) | OPTIONAL | M5 | done locally; reusable `SectionTabs` with sticky sub-nav and `?tab=` deep link; Planner panels moved into tabs; tab-height check added to `web/e2e/planner-tabs.spec.ts`; Decision_Log gate `m5e-showcase-refinement` approved 2026-12-16; presentation only |
| T-716 | Map readability and phone layout, M5e (task 22.2, Req 26.3 to 26.5) | OPTIONAL | M5 | done locally; baseline map opens on coverage distance, gap score keeps a note and a "0 = covered" legend swatch with counts computed from the export, collapsible legend and taller map frame at 375 px; presentation only |
| T-717 | Offline tests, screenshot baselines and checkpoint, M5e (tasks 22.3 and 23, Req 26.6 to 26.10) | OPTIONAL | M5 | passed locally: CARTO stub for the default browser run, opt-in `live-carto.spec.ts` (`LIVE_CARTO=1`), parallel workers, eight visual baselines; `npm run check` 350 passed, 0 failed, 34 skipped, about 4.9 min; `npm run test:visual` 8 passed; `pytest -q` 643 passed, 1 warning; no git remote, no commits, no deploy config |
| T-718 | Map no-data counties in white, M5f (task 24.1, Req 27.1 to 27.5) | OPTIONAL | M5 | done locally; no-data fill `#fbfbf9` with a 3.99:1 outline, ramp start and "no published value" tan at CIEDE2000 distance at least 15 from it; `web/src/ui/map/colours.ts` and `web/e2e/colours.spec.ts`; `npm run check` 368 passed, 0 failed, 34 skipped; `npm run test:visual` 8 passed twice; `pytest -q` 643 passed; Decision_Log D-027; presentation only |
| T-719 | Phone map fit, profile balance, page length, stacked cards, Planner limit, M5f (task 24.2, Req 27.6 to 27.10) | OPTIONAL | M5 | done locally (reported by the 24.2 run; see docs/milestones/M5.md, M5f task 24.2): phone map bands 1.0 and 1.6 percent at 375 px with frames at least 420 px, profile no taller than the map, Overview 3,903 px and Variety Prediction 3,941 px at 1440 px, leaderboard and other tables as stacked cards on a phone, every Planner tab at most 3,439 px with a strict 3,500 check; new `web/e2e/layout.spec.ts`; `npm run check` 379 passed, 0 failed, 45 skipped; `npm run test:visual` 8 passed twice; presentation only; nothing pushed, committed or deployed |
| T-720 | Checkpoint, M5f complete (task 25) | OPTIONAL | M5 | passed locally: `npx tsc --noEmit` clean; `npm run check` 379 passed, 0 failed, 45 skipped, about 4.8 min wall clock (SHOWCASE_PORT=4190); `npm run test:visual` 8 passed; `pytest -q` 643 passed, 1 warning, about 1.7 min; `web/e2e/layout.spec.ts` checks pass (phone map bands, stacked cards, page heights, Planner tabs at most 3,500 px with no tolerance); web/dist built after the last web/src change; no git remote, no commits, no deploy config; spec backed up to E:\TrialShift_AI_spec_backup; nothing pushed, committed or deployed |
| T-721 | Lead with trial-site counts, costs as a hypothetical what-if, M5g (task 26.2, Req 28.1, 28.2, 28.14) | OPTIONAL | M5 | done locally; Trial Planner opens on "How many new trial sites?" (slider restricted to the exported greedy site counts, every site equal, no cost assumed); values read only from rows of `coverage_vs_budget_table.csv` and `selected_counties.csv`, a baseline with no exported row at that count shows "Not evaluated yet"; cost multipliers and budget slider kept behind a closed "What if costs differ?" toggle with hypothetical badges; new `web/src/pages/next/countView.ts`, `SiteCountControl.tsx`, glossary entry `new_trial_site`; Planner e2e specs updated and count-view equality checks added (140 passed, 10 skipped, SHOWCASE_PORT=4192, Planner-related specs only); every tab at most 3,493 px at 1440 px; presentation only, no real or proxy cost data, no dollar or ROI text; visual baselines not regenerated (26.5); nothing pushed, committed or deployed |
| T-722 | Guided tour, loading skeletons, print stylesheet, FAQ and About, M5g (task 26.4, Req 28.8, 28.10, 28.11, 28.12, 28.14) | OPTIONAL | M5 | done locally; first-visit tour (4 steps, one localStorage key `trialshift.tour.v1`, replay from the footer), `Skeleton` replaces bare "Loading" text (only `MapPanel.tsx` "Loading map" remains, owned by 26.3), `print.css` with print-media checks, FAQ (8 questions) and About on the Overview behind `#/overview#faq` and `#/overview#about` (no fifth route); `web/e2e/product.spec.ts` passed on desktop-1280 and mobile-375; visual baselines not regenerated (26.5); nothing pushed, committed or deployed |
| T-723 | County climate profile and production exports, M5g (task 26.1, Req 28.3, 28.4, 28.13, 28.14) | OPTIONAL | M5 | done locally; `scripts/build_county_profile_exports.py` writes `outputs/climate_gap/county_climate_profile.csv` (997 counties; observed season climate, SSP245 and SSP585 change as the two-model mean, units in the manifest) and `county_production.csv` (mean annual bushels 1995-2014 and the Production_Weight) through ExportWriter with manifests and a Run_Record; indexed in `exports_index.json`, validated and copied by `scripts/build_showcase_data.py` (216 KB combined), slugs added in `web/src/data/exports.ts`; covariates rebuilt with the pipeline's `build_tables` from the processed monthly tables (the run does not write them), matching the exported distances to 5e-7; Decision_Log D-028 and gate `m5g-product-features-real-data`; `pytest -q` 673 passed, 1 warning; no new data, no dollar or ROI text; nothing pushed, committed or deployed |
| T-909 | Production layer, county climate profile, compare two counties and county report, M5g (task 26.3, Req 28.3, 28.5, 28.6, 28.7, 28.9, 28.14) | OPTIONAL | M5 | done locally; fourth map measure "Maize production" (mean annual bushels from `county_production.csv`, quantile scale, legend min and max equal the data), county panel climate profile (observed season climate and SSP245 and SSP585 change with manifest units and evidence labels, "Not evaluated yet" for a null), compare two counties (search or map click, hash query `compare=`), county report as CSV and print-styled HTML built in the browser from the loaded exports (no request); MapPanel "Loading map" replaced by `Skeleton` and the exception removed from the "no bare Loading" check; new `web/src/pages/where/countyData.ts`, `CountyExtras.tsx`, `countyReport.ts`, additive MapPanel props `profileExtras`, `interceptPick`, `tooltipNote`; glossary entry `maize_production`; `web/e2e/county.spec.ts` 23 passed, 3 skipped and map, layout, colours, fixes, product, pages specs passed (SHOWCASE_PORT=4192); presentation only, no dollar or ROI text; visual baselines not regenerated (26.5); nothing pushed, committed or deployed |
| T-910 | Update checks, visual baselines and docs, M5g (task 26.5, Req 28.13, 28.14) | OPTIONAL | M5 | done locally; full `npm run check` 439 passed, 49 skipped, 0 failed (5.3 min, SHOWCASE_PORT=4190), `pytest -q` 673 passed, eight visual baselines reviewed, regenerated and stable over two runs, Overview 3,995 px and every Planner tab at most 3,500 px at 1440 px; no flaky test seen; README, `docs/milestones/M5.md` (M5g) and `docs/showcase_methods.md` updated; Planner count-view data gaps (equal spread, coverage only, random picks) documented; no new external host, no dollar or ROI text; nothing pushed, committed or deployed |
| T-911 | Checkpoint, M5g complete (task 27) | OPTIONAL | M5 | done locally; `npx tsc --noEmit` clean, full `npm run check` 439 passed, 49 skipped, 0 failed (9.8 min wall clock, SHOWCASE_PORT=4190), `npm run test:visual` 8 passed, `pytest -q` 673 passed, 1 warning (3.5 min); Overview 3,995 px and every Planner tab at most 3,493 px at 1440 px; guided tour closed in the default run; `web/dist` fresh; `web/public/data` holds `county_climate_profile.csv` and `county_production.csv` with manifests and no record-level G2F file; no remote, no commits, no deploy config; nothing pushed, committed or deployed |
| T-912 | Public GitHub Pages release prepared | OPTIONAL | M5 | done locally; .gitignore excludes outputs/, docs/source/, data/; .github/workflows/deploy.yml added (Node 22, npm ci, npm run build, deploy-pages); README status updated; one local commit on main; no remote added, nothing pushed |

## trialshift-revision

| id | work item | classification | phase | status |
|----|-----------|----------------|-------|--------|
| R-001 | Backup of docs/TASK_TRACKER.md and docs/decision_log.md written to E:\TrialShift_AI_backups\revision-20261220T174534317160Z | REQUIRED | P1 | completed 2026-12-20 (task 1.1) |
| R-002 | Task 1.1: Implement the append-only tracker and decision-log helper and take the backup | REQUIRED | P1 | completed 2026-12-20 |
| R-003 | Task 1.2: Test the helper on temporary copies | REQUIRED | P1 | completed 2026-12-20 |
| R-004 | Task 1.4: Implement `RevisionRun` and `OriginalsGuard` | REQUIRED | P1 | completed 2026-12-20 |
| R-005 | Task 2.1: Implement `tourReducer` and safe storage, remove the auto-start | REQUIRED | P1 | completed 2026-12-20 |
| R-006 | Task 3.1: Add the unit-test config and `fast-check` | REQUIRED | P1 | completed 2026-12-20 |
| R-007 | Task 3.2: Implement `keyed.ts` | REQUIRED | P1 | completed 2026-12-20 |
| R-008 | Task 3.4: Implement `export_contract.py` | REQUIRED | P1 | completed 2026-12-20 |
| R-009 | Task 4.1: Add the `equal_cost` block and its validation | REQUIRED | P1 | completed 2026-12-20 |
| R-010 | 4.8 real Equal_Cost_Experiment run 3d2025e4-6e09-4f30-876e-cd5abc53e063-2cfa3df-dirty | REQUIRED | P1 | completed |
| R-011 | Task 1.3: Append the revision section, the two gates and the owner decisions | REQUIRED | P1 | completed 2026-12-20 |
| R-012 | Task 1.5: Test the guard | REQUIRED | P1 | completed 2026-12-20 |
| R-013 | Task 2.2: Per-route Tour steps, `data-tour` hooks and "Take a tour" entries | REQUIRED | P1 | completed 2026-12-20 |
| R-014 | Task 2.3: Implement `placeDialog` and integrate `TourView` | REQUIRED | P1 | completed 2026-12-20 |
| R-015 | Task 2.4: Restore hash, query, scroll and focus on close | REQUIRED | P1 | completed 2026-12-20 |
| R-016 | Task 2.5: Tour browser specs and fixture change | REQUIRED | P1 | completed 2026-12-20 |
| R-017 | Task 3.3: Keyed lookup fixtures and property tests | REQUIRED | P1 | completed 2026-12-20 |
| R-018 | Task 3.5: Contract tests and shared golden fixture | REQUIRED | P1 | completed 2026-12-20 |
| R-019 | Task 4.2: Extract `build_studies` with a parity test | REQUIRED | P1 | completed 2026-12-20 |
| R-020 | Task 4.3: Implement `run_equal_cost` and row builders | REQUIRED | P1 | completed 2026-12-20 |
| R-021 | Task 4.4: Implement overlap and first-pick beneficiaries | REQUIRED | P1 | completed 2026-12-20 |
| R-022 | Task 4.5: Implement the revision runner and script | REQUIRED | P1 | completed 2026-12-20 |
| R-023 | Task 4.6: Equal-cost invariant property tests | REQUIRED | P1 | completed 2026-12-20 |
| R-024 | Task 4.7: Expensive-candidate fixture and unit-versus-cost parity | REQUIRED | P1 | completed 2026-12-20 |
| R-025 | Task 4.9: Implement `build_revision_index.py` | REQUIRED | P1 | completed 2026-12-20 |
| R-026 | Task 4.10: Revision path in `build_showcase_data.py` | REQUIRED | P1 | completed 2026-12-20 |
| R-027 | Task 5.1: Implement `plan.ts` and `DEFAULT_PLAN` | REQUIRED | P1 | completed 2026-12-20 |
| R-028 | Task 5.2: Extract `usePlanner` and URL state without visual change | REQUIRED | P1 | completed 2026-12-20 |
| R-029 | Task 5.3: Plan cards and sentence with `data-plan-key` | REQUIRED | P1 | completed 2026-12-20 |
| R-030 | Task 5.4: Bind chart, map, table and download to the plan | REQUIRED | P1 | completed 2026-12-20 |
| R-031 | Task 5.5: Hypothetical and horizon labels, download header | REQUIRED | P1 | completed 2026-12-20 |
| R-032 | Task 5.6: Advanced varying-costs option | REQUIRED | P1 | completed 2026-12-20 |
| R-033 | Task 5.7: Multiplier explanation, Own_Gap and Marginal_Contribution panel with counts | REQUIRED | P1 | completed 2026-12-20 |
| R-034 | Task 5.8: First-pick beneficiaries explanation | REQUIRED | P1 | completed 2026-12-20 |
| R-035 | Task 5.9: Correct the `countView.ts` comment, remove `budgetCompare`, swap the Overview figure | REQUIRED | P1 | completed 2026-12-20 |
| R-036 | Task 5.10: README, `docs/methodology.md` and stale statements | REQUIRED | P1 | completed 2026-12-20 |
| R-037 | Task 6.1: Implement `populations.ts` | REQUIRED | P1 | completed 2026-12-20 |
| R-038 | Task 6.2: Drive the benchmark cards by the selected task | REQUIRED | P1 | completed 2026-12-20 |
| R-039 | Task 6.3: Implement `claims.ts` | REQUIRED | P1 | completed 2026-12-20 |
| R-040 | Task 6.4: Model roles, same-baseline deltas, precision, lead question, navigation label | REQUIRED | P1 | completed 2026-12-20 |
| R-041 | Task 7.1: Implement `shares.ts` and replace the share wording | REQUIRED | P1 | completed 2026-12-20 |
| R-042 | Task 7.2: Map figures: means, historical share, ensemble note, white areas, SSP pairing | REQUIRED | P1 | completed 2026-12-20 |
| R-043 | Task 7.3: Shared colour scale | REQUIRED | P1 | completed 2026-12-20 |
| R-044 | Task 7.4: Footer text, stale-polygon note, remove raw file names and run IDs | REQUIRED | P1 | completed 2026-12-20 |
| H-001 | Effort P1: Phase 1 actual hours, elapsed agent time 17:45 to about 00:45 UTC on 2026-12-20/21, tasks 1 to 8 | EFFORT | P1 | hours=7 |
| R-045 | 15.1 landing JS budget measured 252971 bytes, threshold 278268 | REQUIRED | P2 | completed |
| R-046 | Task 9.1: Extend `route.ts` with `NAV`, Methods anchors, `useAnchor` and aliases | REQUIRED | P2 | completed 2026-12-21 |
| R-047 | Task 9.2: Route property tests | REQUIRED | P2 | completed 2026-12-21 |
| R-048 | Task 9.3: Lazy routes, `manualChunks` and build manifest | REQUIRED | P2 | completed 2026-12-21 |
| R-049 | Task 9.4: `AppHeader` with five items, menu focus and Escape, tour entry | REQUIRED | P2 | completed 2026-12-21 |
| R-050 | Task 9.5: Short footer content | REQUIRED | P2 | completed 2026-12-21 |
| R-051 | Task 10.1: Landing summary Vite plugin and validator | REQUIRED | P2 | completed 2026-12-21 |
| R-052 | Task 10.2: `Landing` introduction | REQUIRED | P2 | completed 2026-12-21 |
| R-053 | Task 10.3: `LandingSources` | REQUIRED | P2 | completed 2026-12-21 |
| R-054 | Task 11.1: `MethodsView` core and anchors | REQUIRED | P2 | completed 2026-12-21 |
| R-055 | Task 11.2: Source entries with link verification | REQUIRED | P2 | completed 2026-12-21 |
| R-056 | Task 11.3: FAQ, About, credits and photo register | REQUIRED | P2 | completed 2026-12-21 |
| R-057 | Task 11.4: Glossary, citation, export metadata, source versions, evidence register | REQUIRED | P2 | completed 2026-12-21 |
| R-058 | Task 11.5: Document links with readable labels | REQUIRED | P2 | completed 2026-12-21 |
| R-059 | Task 11.6: Legacy anchors, Back and focus | REQUIRED | P2 | completed 2026-12-21 |
| R-060 | Task 12.1: `usage-check.mjs` | REQUIRED | P2 | completed 2026-12-21 |
| R-061 | Task 12.3: Delete unused ui-kit components | REQUIRED | P2 | completed 2026-12-21 |
| R-062 | Task 13.1: `ToolHeader` | REQUIRED | P2 | completed 2026-12-21 |
| R-063 | Task 13.2: Map page restructure with the map before first scroll at 390 by 850 | REQUIRED | P2 | completed 2026-12-21 |
| R-064 | Task 13.3: Map: county profile on click, extras behind actions | REQUIRED | P2 | completed 2026-12-21 |
| R-065 | Task 13.4: Map: stable colours, excluded, close and disagreement legend | REQUIRED | P2 | completed 2026-12-21 |
| R-066 | Task 13.5: Planner restructure | REQUIRED | P2 | completed 2026-12-21 |
| R-067 | Task 13.6: Planner same-scale comparison | REQUIRED | P2 | completed 2026-12-21 |
| R-068 | Task 13.7: Benchmark restructure | REQUIRED | P2 | completed 2026-12-21 |
| R-069 | Task 13.8: Benchmark: remove the duplicate grid, keep the warning | REQUIRED | P2 | completed 2026-12-21 |
| R-070 | Task 13.9: Tabular alternatives for maps and charts | REQUIRED | P2 | completed 2026-12-21 |
| R-071 | Task 13.10: In-context unavailable states | REQUIRED | P2 | completed 2026-12-21 |
| R-072 | Task 14.1: `viewState.ts` and copy link | REQUIRED | P2 | completed 2026-12-21 |
| R-073 | Task 14.2: County to planner carry and in-plan reason | REQUIRED | P2 | completed 2026-12-21 |
| R-074 | Task 14.3: Per-route title, description, sharing image, citation | REQUIRED | P2 | completed 2026-12-21 |
| R-075 | Task 15.2: Viewport projects and axe | REQUIRED | P2 | completed 2026-12-21 |
| R-076 | Task 15.3: Photo contrast check | REQUIRED | P2 | completed 2026-12-21 |
| R-077 | Task 15.4: 200 percent text check | REQUIRED | P2 | completed 2026-12-21 |
| R-078 | Task 15.5: Tour steps versus the new navigation test | REQUIRED | P2 | completed 2026-12-21 |
| R-079 | Task 15.6: Update layout and content tests, log removals | REQUIRED | P2 | completed 2026-12-21 |
| R-080 | Task 15.7: Update images, tour, pages and product tests | REQUIRED | P2 | completed 2026-12-21 |
| R-081 | Task 15.8: Visual baselines | REQUIRED | P2 | completed 2026-12-21 |
| R-082 | Task 16.1: Prepare the CI workflow file, not executed | REQUIRED | P2 | completed 2026-12-21 |
| R-083 | Task 16.2: Newcomer test and coordinator pilot protocol documents | REQUIRED | P2 | completed 2026-12-21 |
| R-084 | Visual-review fixes after redesign (D-045) | REQUIRED | P2 | completed 2026-12-21 |
| H-002 | Effort P2: Phase 2 actual hours, elapsed agent time about 00:45 to 06:45 UTC on 2026-12-21, tasks 9 to 16 | EFFORT | P2 | hours=6 |
| R-085 | Task 12.2: Delete Overview-only components | REQUIRED | P2 | completed 2026-12-21 |
| R-086 | Task 19.1: Phase 3 analysis plan, run a9c487da-eb8a-49a5-8004-2b5c7b4d2306-61f2e9e-dirty | REQUIRED | P3 | completed 2026-12-21 |
| R-087 | Task 19.2: Compute ledger and the 4 times gate (compute_ledger.py) | REQUIRED | P3 | completed 2026-12-21 |
| R-088 | Task 19.3: Shared Phase 3 run harness (phase3_common.py) | REQUIRED | P3 | completed 2026-12-21 |
| R-089 | 19.4 Gap transitions module gap/transitions.py and 5x2 test | REQUIRED | P3 | completed 2026-12-21 |
| R-090 | 19.5 Gap transitions run 94747760-8baf-4bd2-b9e1-8be0d23565ed-61f2e9e-dirty (verdict mostly new) | REQUIRED | P3 | completed 2026-12-21 |
| R-091 | Task 19.6: Transfer matrix core (allocation/transfer.py) | REQUIRED | P3 | completed 2026-12-21 |
| R-092 | Task 19.7: Jaccard, region overlap and climate similarity columns (allocation/transfer.py) | REQUIRED | P3 | completed 2026-12-21 |
| R-093 | Task 19.28 horizon table (8 rows) and planner separation, run 7643fc0b-9322-4549-a34c-500287bd9e0c-61f2e9e-dirty | REQUIRED | P3 | completed 2026-12-21 |
| R-094 | 19.13 equivalent-window scoring (gap/equivalent_window.py) | REQUIRED | P3 | completed 2026-12-21 |
| R-095 | 19.14 fixed-calendar shift 7.56 to 9.41 and GDD/precip decomposition | REQUIRED | P3 | completed 2026-12-21 |
| R-096 | 19.24 hybrid-level ranking (prediction/hybrid_ranking.py): 24,042 and 11,538 pairs, rho 0.3982 and 0.3333 | REQUIRED | P3 | completed 2026-12-21 |
| R-097 | 19.25 hybrid ranking chance precision, baseline, top-k, coverage; A7 run for original split (run 24b871e3-a4fe-418b-ab34-8c443f1f5bde-61f2e9e-dirty) | REQUIRED | P3 | completed 2026-12-21 |
| R-098 | 19.15 cutoff sweep 90th to 99th percentile with change from corresponding historical share (gap/equivalent_window.py) | REQUIRED | P3 | completed 2026-12-21 |
| R-099 | 19.16 influential-site removal and two distance definitions (gap/equivalent_window.py) | REQUIRED | P3 | completed 2026-12-21 |
| R-100 | 19.17 equivalent-window run a557ad53-ac3e-4f05-a0ad-23f1235f3b96-61f2e9e-dirty, verdict window-dependent, GDD bias note | REQUIRED | P3 | completed 2026-12-21 |
| R-101 | Task 19.8: Fixed robust plan and omitted-model stress test (allocation/transfer.py) | REQUIRED | P3 | completed 2026-12-21 |
| R-102 | Task 19.9: Transfer and stability analysis run c9bc92d2-7ca1-4560-bb17-a37315a65b67-61f2e9e-dirty | REQUIRED | P3 | completed 2026-12-21 |
| R-103 | 19.18 climate distance vs error, training-only scaling (prediction/climate_distance_error.py), run 658f98f3-aa92-41b0-920f-8d022bf86446-61f2e9e-dirty | REQUIRED | P3 | completed 2026-12-21 |
| R-104 | 19.19 site-clustered bootstrap and env-only vs ridge paired difference (2.386193 vs 2.391982), run 658f98f3-aa92-41b0-920f-8d022bf86446-61f2e9e-dirty | REQUIRED | P3 | completed 2026-12-21 |
| R-105 | 19.10 retrospective stop reason no_affordable_gain, 28 selections, spend and counts (allocation/retro_matched.py), run 0bf6807e-2b8c-47e2-8a72-68bbbce6e9f2-61f2e9e-dirty | REQUIRED | P3 | completed 2026-12-21 |
| R-106 | 19.11 matched-28 comparison at budget 40, random 100 seeds and stratified, run 0bf6807e-2b8c-47e2-8a72-68bbbce6e9f2-61f2e9e-dirty | REQUIRED | P3 | completed 2026-12-21 |
| R-107 | 19.12 budget-10 MAE spike decomposition and retrospective run 0bf6807e-2b8c-47e2-8a72-68bbbce6e9f2-61f2e9e-dirty | REQUIRED | P3 | completed 2026-12-21 |
| R-108 | Phase 3 compute limit 13x recorded as D-049 (configs/revision.yaml, compute ledger reads it) | REQUIRED | P3 | completed 2026-12-21 |
| R-109 | 19.22 Rolling years 2021-2023 module (rolling_years.py) and DEMO unit test | REQUIRED | P3 | completed 2026-12-21 |
| R-110 | 19.20 repeated grouped folds, seeds 301-310, leakage check on every split (prediction/repeated_cv.py) | REQUIRED | P3 | completed 2026-12-21 |
| R-111 | 19.21 leave-location-out with stable physical site ID, 45 raw codes to 34 sites, leakage check on every fold (prediction/leave_location_out.py) | REQUIRED | P3 | completed 2026-12-21 |
| R-112 | 19.23 Plot-weighted vs equal-environment comparison and selector separation (validation_analyses.py; selector comparison not executed, no prior-climate selector defined), run 6fa8ee86-d49d-491b-be3a-61af81809a03-61f2e9e-dirty | REQUIRED | P3 | completed 2026-12-21 |
| R-113 | 19.27 Rolling (21 fits), repeated (70 fits) and leave-location-out (102 fits) validation with hybrid ranking on out-of-fold predictions, measured total 8.85x of baseline, run 6fa8ee86-d49d-491b-be3a-61af81809a03-61f2e9e-dirty | REQUIRED | P3 | completed 2026-12-21 |
| R-114 | 19.26 Climate distance vs error on repeated-fold and leave-location-out out-of-fold environments, run 6fa8ee86-d49d-491b-be3a-61af81809a03-61f2e9e-dirty | REQUIRED | P3 | completed 2026-12-21 |
| H-003 | Effort P3: Phase 3 actual hours, elapsed agent time about 07:30 to 12:00 UTC on 2026-12-21, tasks 19.1 to 19.31 | EFFORT | P3 | hours=4.5 |
| R-115 | 19.29 Phase 3 report docs/revision_phase3_report.md, every analysis A1 to A10 with run_id, evidence label and not-executed items | REQUIRED | P3 | completed 2026-12-21 |
| R-116 | 19.30 Publication decision: no publication needed, no change to web/public/data (reason in the report) | REQUIRED | P3 | completed 2026-12-21 |
| R-117 | 19.31 Phase 3 checkpoint: pytest 1150 passed, tsc and web unit tests pass, originals sha256 unchanged, effort recorded | REQUIRED | P3 | completed 2026-12-21 |
| R-118 | Phase 3 owner decisions applied (2026-12-21): benchmark exports published, selector deferred to Phase 5, reporting checks appended to the Phase 3 report | REQUIRED | P3 | completed 2026-12-21 |
| R-119 | Website split-dependent wording: validation summary and paired site-clustered exports, generated sentence in claims.ts, unit tests updated | REQUIRED | P3 | completed 2026-12-21 |
| R-120 | Phase 4: revised manuscript (manuscript/revised/manuscript_revised.md, .docx, .html, .pdf) built from existing outputs only; build fails on untraced or differing numbers (traceability.csv, 925 rows, 0 failures) | OPTIONAL | P4 | completed 2026-12-21 |
| R-121 | Phase 4: revised figures (4 main, 3 supplementary; vector PDF and 300-dpi PNG) and tables, plotted from existing CSVs | OPTIONAL | P4 | completed 2026-12-21 |
| R-122 | Phase 4: references_revised.bib and .ris (original DOI-verified list plus 5 entries verified against Crossref, arXiv and the JMLR page) | OPTIONAL | P4 | completed 2026-12-21 |
| R-123 | Phase 4: supplementary.md, .docx, .pdf, REVISION_NOTES.md and title_alternatives.md | OPTIONAL | P4 | completed 2026-12-21 |
| H-004 | Effort P4: Phase 4 revised manuscript, figures, references, supplement and notes; no refit or rerun | EFFORT | P4 | hours=1.1 |
| R-124 | Phase 5 job A: evaluate and download NY public layers (CDL 2022-2023, CSB 2016-2023, SSURGO 15 areas, Census Places 2026); docs/phase5_data_evaluation.md; 4.856 GB of 5 GB gate; SSURGO county summary | REQUIRED | P5 | completed 2026-12-21 |
| R-125 | Phase 5 job A: pilot clip of CDL, CSB, SSURGO and Places to the 15 NY counties (needs geopandas, rasterio, pyogrio, approx. 64 MB wheels) | REQUIRED | P5 | authorized, execution deferred until owner review after Phase 2; blocked: library install needs owner approval |
| R-126 | P5 job B: install geopandas/rasterio/pyogrio/shapely/pyproj (D-055) and pilot extract (CDL, CSB, places) for 15 NY counties | REQUIRED | P5 | completed 2026-12-21 |
| R-127 | P5 task 21.1: reproduce_horizon_table() entry point in siteselect (8 rows within 1e-6) | REQUIRED | P5 | completed 2026-12-21 |
| R-128 | P5 tasks 21.2-21.3: build_zones and label_zone, NY pilot zones run ceacbaca (Property 31) | REQUIRED | P5 | completed 2026-12-21 |
| R-129 | P5 task 21.4: constraints and portfolio on Fictional_Fixture, demo run a31f5b44 (Property 30) | REQUIRED | P5 | completed 2026-12-21 |
| R-130 | P5 task 21.6: prior-climate selector A11 pre-registered (D-056) and run d3ae6417 | REQUIRED | P5 | completed 2026-12-21 |
| R-131 | P5 task 21.5: offline private planning tool (scripts/plan_trials.py, siteselect/private_tool.py), CSV template and FICTIONAL example, 14 tests; property-7 test tolerance fix (test only) | REQUIRED | P5 | authorized, execution deferred until owner review after Phase 2; completed 2026-12-21 |
| R-132 | P5 task 21 and checkpoint: docs/revision_phase5_report.md, pytest, tsc, web unit tests, check_public_data, originals guard (no original changed) | REQUIRED | P5 | authorized, execution deferred until owner review after Phase 2; completed 2026-12-21 |
| H-005 | Effort P5: Phase 5 actual hours: jobs A and B 4.5 h plus job C 1.0 h | EFFORT | P5 | hours=5.5 |
| R-133 | Phase 5 closeout: A11 weight discrepancy documented, regression test, archive ignore rule, weather feasibility, interview plan | REQUIRED | P5 | completed 2026-12-21 |
| R-134 | Supplement S11 prior-climate selector (A11) with weight sensitivity; main-text pointer; v1 preserved | REQUIRED | P4 | completed 2026-12-21 |
| R-135 | Task 2: limited historical weather pilot, Cayuga and Steuben (A12, D-058): 243 zones, 240 Daymet cells, 64.5 MB downloaded, run f2c775e3 | REQUIRED | P5 | completed 2026-12-21 |
