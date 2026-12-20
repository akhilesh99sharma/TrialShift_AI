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
