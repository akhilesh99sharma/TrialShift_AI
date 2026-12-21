# Design Document

## Overview

This design implements the approved requirements in `requirements.md` for spec `trialshift-revision`. It is written against the code at local revision `2cfa3df` (Python package `src/trialshift`, Showcase in `web/`). Phases 1 and 2 execute now and are designed to the level of files, functions and work units. Phases 3, 4 and 5 are authorized but deferred until the Project_Owner reviews Phase 2, so they appear only as component and interface sketches in the section "Deferred phases".

Owner decisions applied (2026-12-20):

- The footer wording "Public research prototype · Precomputed results · U.S. maize case study." is a wording change only. No deployment step is added.
- Count_Mode stays hidden until the Phase 1 Equal_Cost_Experiment export validates. No interim relabelled version ships.
- The Phase 5 Pilot_Region defaults to the 15 New York counties and is confirmed in Phase 5.

### Facts from the code that shaped the design

| Fact | Where | Consequence |
|---|---|---|
| The Tour opens itself when `trialshift.tour.v1` is not `"done"`, redirects to `#/map` with `window.location.replace`, sets `inert` on `#root`, and restores the hash but not the scroll position. | `ui/tour/Tour.tsx`, `tourState.ts` | The Tour becomes a per-route, request-only state machine with its own placement function (Requirement 1). |
| The e2e fixture stores `"done"` under the tour key before every load, so no test ever sees a first visit. | `e2e/helpers.ts` lines 41 to 60 | The default fixture stops preseeding (Requirement 1.8). |
| The Planner default budget is `Math.min(1, budgets.length - 1)`, which is index 1 (budget 10), not 20. The default cost is the middle cost (medium). The default view is Count_Mode, built by `cellForCount` from rows of the budget grid (`n_selected` equals k, first cost by value, smallest budget). | `WhatToTestNext.tsx` lines 107 to 116, `next/countView.ts` | A `DEFAULT_PLAN` constant and a `PlanResult` replace index defaults. The old count helpers are retired after the new Count_Mode lands (Requirement 5). |
| `matched_budget_comparison.csv` has no `run_id` column. Random rows have no `n_selected` and no `total_cost`. The Manifest has `scenario` (pathways) but no cost list. | `outputs/allocation/` | The Keyed_Lookup takes the run from the Manifest for legacy files and checks cost assumptions against `assumptions.json` (Requirement 7.4). |
| `ExportWriter.write` refuses an export unless `output_dir/run_records/{run_id}.json` exists. | `export/writer.py` | A Revision_Run is a `RunRecord` whose `output_dir` is `outputs/revision/{run_id}/`. |
| `validate_grid_inputs` demands 2 to 5 costs and 3 to 7 budgets. | `allocation/sensitivity.py`, `runner.py` | The Equal_Cost_Experiment builds `Cell` objects directly (one per k) and does not call `build_sensitivity_grid`. |
| `build_pathway` already creates the weighted problem with unit costs (`np.ones`), and `Cell` multiplies costs by `cval * mult[i]`. | `allocation/forward.py` | An equal-cost cell is `Cell(pw, "unit", 1.0, k, mult=1.0 for every county, seeds, note)`. Same pool, weights and objective by construction (Requirement 6.1). |
| `docs/TASK_TRACKER.md` uses CRLF line endings and `docs/decision_log.md` uses LF. The tracker rows are `\| id \| work item \| classification \| milestone \| status \|`. Decision rows are `\| ID \| Date \| Decision \| Alternatives \| Rationale \| Status \|`, last ID `D-029`. | `docs/` | The append helper detects the newline style per file and verifies the prefix bytes (Requirement 2). |
| `metrics.csv` carries evaluated counts (`n_test` 35,808, `n_test_hybrids` 4,596, `n_test_envs` 54) and `split_metadata.json` carries the full holdout (35,836, 4,615, 54). `VarietyPrediction.tsx` mixes `firstBase.nTest` with `firstMeta.n_test_hybrids` from the first split. | `public/data/prediction/` | A `populations.ts` module returns the two populations per partition (Requirement 8). |
| The element `#data-and-methods` lives inside `Footer.tsx`, so the long methods text is on every page. | `ui/Footer.tsx` | The Methods_View becomes a lazily loaded view of the `overview` route, selected by the URL anchor (Requirement 19.5). |
| `web/` has Playwright only. There is no unit test runner and no property-test library. | `web/package.json` | Add a second Playwright config (`playwright.unit.config.ts`, no browser, no web server) and the dev dependency `fast-check` (flagged for owner approval). |
| `build_showcase_data.py` reads only `outputs/exports_index.json` and maps `outputs/x` to `web/public/data/x`. | `scripts/build_showcase_data.py` | Revision exports use a separate `revision_index.json` with a stable `publish_as` slug per file (Requirement 3.1 and 6.7). |
| The repository already has a remote `origin`. | `git remote -v` | The spec never pushes. This is a process rule, recorded in the Decision_Log (Requirement 3.3). |

### Main design decisions

1. **Frozen originals.** Every new result goes to `outputs/revision/{run_id}/`. An `OriginalsGuard` snapshots sha256 for every file under `outputs/` except `outputs/revision/` and the append-only `outputs/decision_log.jsonl`, refuses writes into that set, and re-verifies after each revision run. The snapshot is 606 files and 39 MB, so a full pass is cheap.
2. **Equal-cost experiment by reuse.** Unit-cost cells reuse `Cell`, `greedy_select`, `run_baselines` and `fairness_check` unchanged. The new code is a thin function plus row builders. A parity test proves the setup equals the original setup.
3. **One keyed lookup.** `web/src/data/keyed.ts` is the only way the Planner reads an exported planner value. Python validates the same contract where exports are built (`export_contract.py`).
4. **One `PlanResult`.** The Planner resolves one `PlanResult` per view state and passes it to cards, chart, map, table and download. A `data-plan-key` attribute on each of the five makes the browser assertion of Requirement 4.2 direct.
5. **The Overview route has two views.** `#/overview` shows the Landing_Route. `#/overview#data-and-methods` (and the legacy anchors `faq`, `about`, `credits`) shows the Methods_View. Both are lazy chunks. There are four hash routes and five Navigation items.
6. **Tour on request, per route.** The Tour holds steps for the page the visitor is on. It never changes the hash unless the visitor presses a step action that names another route.
7. **Generated text from exports.** Benchmark claims, population counts, the 50 of 997 count and the Planner sentences are pure functions of export values. Tests recompute them from the real exports and from perturbed fixtures.
8. **Landing summary at build time.** A Vite plugin reads and validates a small summary and exposes it as a virtual module. The build fails when the summary is missing or invalid. The Landing_Route fetches nothing from `/data/`.
9. **Revision exports published under stable slugs.** `build_showcase_data.py` reads the revision index and copies each file to `web/public/data/{publish_as}`. A slug that collides with an original export fails the build.
10. **Work sized for tasks.** Phases 1 and 2 are cut into 90 work units of 15 to 45 minutes (see "Work Units and Estimates").

## Architecture

### System context

```mermaid
flowchart LR
  subgraph Frozen["Original runs (read only)"]
    O["outputs/allocation, climate_gap, prediction, exports, run_records"]
  end
  subgraph Rev["outputs/revision/{run_id}/"]
    RR["run_records/{run_id}.json"]
    EX["allocation/equal_cost_*.csv + manifests"]
    CK["equal_cost_checks.json, originals_guard.json"]
  end
  O -->|inputs, sha256 snapshot| G["OriginalsGuard"]
  G --> RUN["revision_runner.py"]
  RUN --> RR
  RUN --> EX
  RUN --> CK
  EX --> IDX["build_revision_index.py -> revision_index.json"]
  IDX --> SHOW["build_showcase_data.py (plan + validate)"]
  O --> SHOW
  SHOW --> PUB["web/public/data/ (static)"]
  PUB --> WEB["React site: keyed.ts, plan.ts, pages"]
```

### Revision_Run layout and the originals guard

```text
outputs/revision/
  revision_index.json                      index of revision exports (publish_as, run_id, manifest)
  {run_id}/                                run_id = new_run_id() (uuid + git suffix; safe for paths)
    run_records/{run_id}.json              RunRecord(output_dir = this folder)
    logs/{run_id}.log
    allocation/equal_cost_comparison.csv   + equal_cost_comparison.manifest.json
    allocation/equal_cost_selection.csv    + manifest
    allocation/first_pick_beneficiaries.csv + manifest
    allocation/equal_cost_checks.json      invariants, shortfalls, overlap report
    originals_guard.json                   before and after sha256 summary and verdict
    analysis_plan.md                       Phase 3 only, dated, written before the run
```

`OriginalsGuard` (module `trialshift/revision/layout.py`) works in four steps:

1. `snapshot(root)` hashes every file under `outputs/` except `outputs/revision/**` and `outputs/decision_log.jsonl`.
2. `assert_writable(path)` raises `OriginalWriteRefused(path)` when `path` resolves inside the snapshot set. `RevisionRun.write_path(rel)` is the only function that returns a write location, and it always resolves under the run folder.
3. `verify(root)` re-hashes and compares. Any added, removed or changed original file fails the run and is named in the error.
4. `decision_log.jsonl` is checked by prefix: the bytes present at snapshot time must still be the leading bytes.

### Route and navigation map

| Navigation item (order) | Hash | Route id | Content | Notes |
|---|---|---|---|---|
| Overview | `#/overview` | `overview` | Landing_Route | No query. Any unknown anchor shows the Landing_Route. |
| Climate map | `#/map` | `map` | Climate_Map | Query: `scenario`, `county`, `metric`, `compare`. |
| Trial planner | `#/planner` | `planner` | Planner | Query: `scenario`, `cost`, `budget`, `k`, `mode`, `tab`, `county`, `cmp`. |
| Yield benchmark | `#/prediction` | `prediction` | Benchmark_Page | Query: `task` (`across-years` or `2023`). |
| Methods | `#/overview#data-and-methods` | `overview` | Methods_View | Not a fifth route. Active when the anchor is a Methods anchor. |

Methods anchors: `data-and-methods`, `faq`, `about`, `credits`, `glossary`, `sources`, and `source-{id}` for the five sources. Hash_Alias table (query preserved, replaced in place so Back does not loop):

| Alias | Target |
|---|---|
| `#/where` | `#/map` |
| `#/select` | `#/prediction` |
| `#/next` | `#/planner` |
| `#/methods` | `#/overview#data-and-methods` (a given anchor is kept) |
| `#/overview#faq`, `#/overview#about`, `#/overview#credits` | stay as written and open the Methods_View at that section |
| unknown id | `#/overview` |

`route.ts` keeps `ROUTES` (four routes, used by `useRoute`) and adds `NAV` (five items, used by the header, footer and tests), `METHODS_ANCHORS`, and `useAnchor()`. `redirectTarget` stays idempotent: `redirectTarget(redirectTarget(h))` is `null`.

### Page component tree after Phase 2

```text
App
└─ AppShell                                   core chunk (no barrel import)
   ├─ AppHeader                               NAV (5 items), phone menu, "Take a tour"
   ├─ <main>  RouteBoundary > Suspense
   │   ├─ overview ─ Overview (lazy)
   │   │     ├─ Landing                       default
   │   │     │    ├─ LandingIntro (H1, 2 paragraphs, field photo + credit, one primary link, scope note)
   │   │     │    └─ LandingSources (5 sources, links to Methods anchors)
   │   │     └─ MethodsView (lazy, anchor)    sections, sources, FAQ, About, credits, glossary, citation
   │   ├─ map ─ ClimateMapPage (lazy)
   │   │     ├─ ToolHeader (question, one instruction)
   │   │     ├─ controls (scenario, county search) → MapPanel → share sentence
   │   │     └─ "More analysis" disclosures (metric and top ten, scenario charts, compare)
   │   ├─ planner ─ PlannerPage (lazy)
   │   │     ├─ ToolHeader, PlanControls, PlanSentence
   │   │     ├─ PlanCards (greedy vs random on one scale), PlanViews (map | list | table and download)
   │   │     └─ optional sections (costs, strategies, marginal gains, past seasons), feasibility note
   │   └─ prediction ─ BenchmarkPage (lazy)
   │         ├─ ToolHeader, task choice, main-model error chart, generated claims, sample line
   │         └─ "Explore the analysis" (ranking, uncertainty, ablations, failures, limitations)
   ├─ Footer                                  short: owner line, footer sentence, code, Methods, credits
   └─ TourHost (lazy on first open)           Tour dialog, spot ring, placement
```

### Files and components to delete only after a cross-route usage check

`web/scripts/usage-check.mjs` lists, for each candidate, every importer in `web/src` and `web/e2e`. A candidate is deleted only when all importers are themselves in the delete set (Requirement 16.4). Each deletion gets a Decision_Log row.

| Candidate | Current importers (from the code scan) | Expected outcome |
|---|---|---|
| `pages/overview/OverviewHero.tsx`, `sections.tsx` (ProblemSection, PlatformSection, FindingsSection, CtaBand, WhoBand) | `Overview.tsx` only | Delete. |
| `pages/overview/derive.ts` (`budgetCompare`, `modelPair`, `scenarioShare`, `pct`, `dec`) | `Overview.tsx` | `budgetCompare` is removed in Phase 1. `scenarioShare` moves to `pages/map/shares.ts`. File deleted in Phase 2. |
| `pages/overview/FaqAbout.tsx` | `Overview.tsx` | Content moves to `pages/methods/`. Old file deleted. |
| `ui/ProblemCard.tsx` | four pages | Delete after the four tool pages move to `ToolHeader`. |
| `ui/KpiStrip.tsx` | four pages | Delete after the tool pages stop using the statistic wall. |
| `ui/PageHero.tsx`, `ui/Hero.tsx`, `ui/PhotoBanner.tsx` | pages, `Picture.tsx` | Delete when only the delete set imports them. `PhotoBanner` types used by `Picture.tsx` move first. |
| `ui/HowWeKnow.tsx` | four pages, `ProvenancePopover.tsx` | Delete. Evidence text moves to the Methods_View evidence register. |
| `ui/StatsBand.tsx`, `ui/Timeline.tsx`, `ui/StepFlow.tsx`, `ui/FeatureGrid.tsx`, `ui/StatCard.tsx`, `ui/SectionCard.tsx` | `ui/index.ts` only | Delete. |
| `Footer.tsx` parts (`AboutBlock`, `DOCS`, `#data-and-methods`, credit list) | `Footer.tsx`, `index.ts` | Move to Methods_View. |

Kept: `MapPanel`, `ChartPanel`, `Panel`, `Picture`, `InfoTip`, `Term`, `ProvenancePopover`, `SectionTabs`, `Skeleton`, `StackedTable`, `LimitationsPanel`, `NotEvaluatedYet`, `EvidenceBadge`, `StaleShapesNote`.

### Lazy-loading boundaries and the Landing_Route network budget

| Chunk | Contents | Loaded when |
|---|---|---|
| `index` (core) | React, `route.ts`, `AppShell`, `AppHeader`, `Footer`, `Picture`, `images.ts`, `credits.json` | always |
| `Landing` | `Landing`, `LandingSources`, generated summary | `#/overview` with no Methods anchor |
| `MethodsView` | Methods sections, FAQ, glossary | Methods anchor |
| `ClimateMapPage`, `PlannerPage`, `BenchmarkPage` | page code | that route |
| `tour` | `Tour`, reducer, `placeDialog` | first "Take a tour" press |
| `vendor-maplibre`, `vendor-echarts` | libraries (already dynamic imports in `MapPanel` and `echartsSetup`) | first map or chart |

Rules enforced by checks: the core chunk and `Landing` import from specific files and never from the `ui/index.ts` barrel (the barrel re-exports `MapPanel` and `ChartPanel`). `vite.config.ts` sets `build.manifest: true` and names the two vendor chunks with `manualChunks`. `scripts/check-bundle.mjs` computes the static import closure of the `Landing` entry from `dist/.vite/manifest.json` and fails when it contains a vendor chunk, a page chunk or `MapPanel`.

Landing_Route request budget, asserted by a Playwright network log at 390 px and 1440 px:

- Zero requests whose path contains `/data/`.
- Zero requests to the CARTO hosts or any tile path.
- The only image is the `field-plots` photograph (one `srcset` candidate is fetched).
- Initial JavaScript is the `index` and `Landing` chunks only. The threshold is the measured size after W2.34 plus 10 percent, recorded in the tracker, so no number is invented here.

### Tour state machine

```mermaid
stateDiagram-v2
  [*] --> Closed
  Closed --> Open: START (button or footer or menu)
  note right of Open: store opener, start hash with query, scrollY
  Open --> Open: NEXT / BACK (hash unchanged)
  Open --> Closed: DONE or SKIP or ESC (restore hash, scroll, focus on opener)
  Open --> Closed: GO route (visitor chose the step action, no restore)
  Open --> Open: TARGET_MISSING (veil only, text still shown)
  Closed --> Closed: LOAD (storage empty, blocked, or done)
```

Reducer `tourReducer(state, event)` is pure. Effects (focus, scroll, `inert`) live in `TourView`. `markTourDone()` is still written on close, in a `try` block, and is never read to open the Tour. If storage throws, `START` still works from memory. The dialog position comes from `placeDialog(targetRect, dialogSize, viewport)`, a pure function that tries below, above, right, left and then a full-width bottom or top sheet on viewports under 640 px, and returns the first rectangle that does not overlap the target (8 px margin) and fits the viewport. A step whose target is taller than the free space names a smaller `data-tour-focus` element instead of the whole map.

## Components and Interfaces

Work-unit IDs (W1.nn, W2.nn) refer to the table in "Work Units and Estimates".

### A. Process helpers (Python, Phase 1)

**C1 Tracker helper** `scripts/revision_tracker.py` (W1.01, W1.02, W1.05)

```python
class AppendVerificationError(RuntimeError): ...

def backup_docs(repo: Path, dest_root: Path | None = None) -> Path
    # copies docs/TASK_TRACKER.md and docs/decision_log.md to <dest_root>/revision-<UTC stamp>/ ; default dest is the repo's parent folder + "TrialShift_AI_backups"
def ensure_section(tracker: Path, title: str = "trialshift-revision") -> bool
    # appends the heading and the table header once; returns False if already present
def append_tracker_row(tracker: Path, *, item: str, classification: Literal["REQUIRED","OPTIONAL","DEFERRED"],
                       phase: Literal["P1","P2","P3","P4","P5"], status: str) -> str   # returns "R-NNN"
def update_tracker_status(tracker: Path, row_id: str, status: str) -> None   # single-line replacement
def append_effort_row(tracker: Path, phase: str, hours: float, note: str) -> str
def cumulative_hours(tracker: Path) -> float
def overrun_statement(tracker: Path, limit_hours: float = 84.0) -> str | None
def append_decision_row(log: Path, *, date: str, decision: str, alternatives: str, rationale: str, status: str) -> str  # "D-NNN"
```

Algorithm for every append: read the bytes `before`, detect CRLF or LF from the majority style, build one row (a `|` inside a cell becomes `\|`, a newline in a cell is rejected), add a leading newline only if `before` lacks a final newline, write with `open(..., "ab")`, flush and fsync, re-read, and verify (a) `after[:len(before)] == before`, (b) the appended bytes equal the row, (c) for the tracker, the row count rose by exactly one and every first-cell ID is unique across the whole file. On any failure the file is truncated back to `len(before)` and `AppendVerificationError` is raised. IDs use the prefix `R-` for tracker rows so they cannot collide with `T-nnn`. Decision IDs continue the existing `D-nnn` sequence (next is `D-030`). Phase 3 to 5 rows get the status text "authorized, execution deferred until owner review after Phase 2" until a Decision_Log row lifts the deferral. A whole-file write is never used; the module exposes no such function.

**C2 and C3 RevisionRun and OriginalsGuard** `src/trialshift/revision/layout.py` (W1.03, W1.04)

```python
@dataclass
class RevisionRun:
    root: Path; record: RunRecord; guard: OriginalsGuard
    @classmethod
    def start(cls, root: Path, task: str) -> "RevisionRun"      # new id, RunRecord(output_dir=outputs/revision/{id}), snapshot
    @property
    def out_dir(self) -> Path                                   # outputs/revision/{run_id}
    def write_path(self, rel: str) -> Path                      # under out_dir only; raises OriginalWriteRefused otherwise
    def finish(self) -> None                                    # guard.verify(), write originals_guard.json, record.complete()
class OriginalWriteRefused(PermissionError): ...                # message names the file
class OriginalsChanged(RuntimeError): ...                       # message lists changed, added, removed files
```

**C4 Public data privacy check** `scripts/check_public_data.py`, called from `build_showcase_data.py` before any copy and from a pytest (W1.05; Requirement 3.7, 47.8). It fails on (a) property or column names that match `partner|host|farm|grower|cooperator|contact|email|phone|owner|parcel|address|field_boundary` (case-insensitive) in any file under `web/public/data/`, (b) any coordinate within 1e-4 degrees of a Fictional_Fixture site from `tests/fixtures/pilot/` once that file exists, and (c) any Manifest that carries `private: true`. Public G2F trial locations in `trial_map.geojson` are already-cleared aggregates and are covered by the existing builder contract, so they are not matched by these patterns.

**C5 Encoding check** `tests/unit/test_revision_encoding.py` (W1.05; Requirement 2.10). Reads every file under `web/src` as strict UTF-8, fails on the mojibake sequences `Â©` and `â€`, and asserts that `MapPanel.tsx` still contains the character `©` in `BASEMAP_ATTRIBUTION`.

### B. Equal-cost experiment and export contract (Python, Phase 1)

**C11 Equal-cost API** in `src/trialshift/allocation/forward.py` (W1.16 to W1.18)

```python
def build_studies(tables, covs, raw_weights, state_of) -> dict[str, PathwayStudy]
    # extracted from runner.run: ensemble_table + build_pathway per pathway; runner.py is NOT edited
def validate_equal_cost_config(cfg: Mapping, n_candidates: int) -> tuple[int, ...]   # sorted unique positive ints, each <= pool size
def run_equal_cost(pw: PathwayStudy, k_values: Sequence[int], seeds: Sequence[int]) -> dict[int, Cell]
    # one Cell per k: cost assumption "unit", cval 1.0, multiplier 1.0 for every county, budget float(k)
def equal_cost_rows(pw, cells, run_id) -> list[dict]
def equal_cost_selection_rows(pw, cells, regions, run_id, label, status) -> list[dict]
```

Each row carries `meets_k` and `shortfall_reason`. Greedy and coverage-only can stop before k when no candidate adds gain (`GreedyResult.stop_reason == "no_affordable_gain"`); that is recorded, never hidden (Requirement 6.2). Stratified and random always reach k because costs are 1 and the pool has 997 counties. For random, `n_selected` is exported as `k` with `n_seeds`, and `equal_cost_checks.json` records that every draw has `len == k` (the unit-cost draw takes the first k of a shuffled pool). Configuration in `configs/allocation.yaml`:

```yaml
equal_cost:
  k_values: [1, 2, 5, 10, 20, 40]
  overlap_k_values: [5, 10, 20]
  beneficiaries_top_n: 5
```

The seed list and the draw count are the existing `seeds.allocation` and `random_baseline_seeds` (at least 100, enforced by `MIN_RANDOM_SEEDS`). `tests/unit/test_no_hardcoded_params.py` keeps these values out of code.

**C12 Overlap and beneficiaries** in `forward.py` (W1.19)

```python
def displayed_low_cost_set(selected_counties: pd.DataFrame, pathway: str, k: int, cost_order: Sequence[str]) -> list[str] | None
    # same rule as the retired TypeScript cellForCount: lowest cost value first, then smallest budget, greedy rows with exactly k steps
def overlap(equal_cost_ids: Sequence[str], displayed_ids: Sequence[str]) -> dict   # {"shared": n, "k": k, "jaccard": x}
def first_pick_beneficiaries(pw: PathwayStudy, step1: str, regions: pd.DataFrame, top_n: int) -> list[dict]
    # per target county: weight * max(base_distance - distance_from_pick, 0), sorted, top_n, plus n_targets_improved
```

The overlap is reported in `equal_cost_checks.json` as a consistency check, not asserted (Requirement 6.8). The beneficiaries export exists because "which climates the first pick helps cover" (Requirement 5.6) is not in the current exports. The sum of all target reductions equals the first step's `marginal_gain`, which is a tested invariant.

**C10 Export contract** `src/trialshift/allocation/export_contract.py` (W1.14, W1.15)

```python
class ExportContractError(ValueError): ...
def validate_result_table(df: pd.DataFrame, manifest: Mapping, *, mode: Literal["budget","count"],
                          key_cols: Sequence[str], declared_pathways: set[str], declared_costs: set[str]) -> None
```

Raises with every violation: missing columns, duplicate keys (naming the key), a `run_id` column that differs from `manifest["run_id"]`, a pathway not in `manifest["scenario"]`, a cost not in `declared_costs`, a `mode` column that differs from `mode`. The TypeScript `keyed.ts` implements the same rules and shares a golden fixture with the Python test.

**C13 Revision runner** `src/trialshift/allocation/revision_runner.py` and `scripts/run_equal_cost.py` (W1.20, W1.23)

`run(root, smoke)` starts a `RevisionRun`, loads inputs exactly as `runner.run` does (`gi.load_real` or `gi.load_demo`, `pl.build_tables`, `_clean_weights`), calls `build_studies`, runs `run_equal_cost` per pathway, writes the three CSVs through `ExportWriter` with Manifests (evidence label `SIMULATED`, `scenario` `ssp245,ssp585`, `period` `2041-2060`, `assumptions` stating unit cost and equal cost), writes `equal_cost_checks.json`, then calls `finish()`. `--smoke` uses the DEMO fixture and writes under `outputs/smoke/revision/` with `ILLUSTRATIVE` labels, as the original allocation script does.

**C14 Revision index and showcase build** (W1.24, W1.25)

`scripts/build_revision_index.py` scans `outputs/revision/*/` for completed runs (Run_Record status `completed`, guard verdict `ok`) and writes `outputs/revision/revision_index.json`:

```json
{ "entries": [ { "path": "outputs/revision/{run_id}/allocation/equal_cost_comparison.csv",
                 "files": ["..."], "manifest": "...", "publish_as": "allocation/equal_cost_comparison.csv",
                 "evidence_type": "SIMULATED", "status": "computed", "run_id": "...", "generated_at": "..." } ] }
```

`build_showcase_data.plan()` reads `exports_index.json` as before, then the revision index. For a revision entry it runs the manifest schema check, `export_contract.validate_result_table` for the three known tables, the record-level column check, and `check_public_data`. `_dest()` uses `publish_as` for the data file and the stem of `publish_as` plus `.manifest.json` for the manifest, which is the name `loadExport` looks for. A `publish_as` that equals the destination of any original entry fails the build. The existing cleanup of files copied by an earlier run still works because `showcase_index.json` lists the revision files too. No new Decision_Gate is needed: the three tables are aggregates of already-cleared sources, written through the same writer and contract as the allocation exports.

### C. Web data layer (TypeScript, Phase 1 and 2)

**C9 Keyed_Lookup** `web/src/data/keyed.ts` (W1.11 to W1.13)

```ts
export type Mode = "budget" | "count";
export interface ResultKey { run: string; mode: Mode; pathway: string; cost: string; level: number; strategy: string; item?: string }
export const keyString = (k: ResultKey): string   // run|mode|pathway|cost|level|strategy|item ; level normalised with Number()

export class DuplicateKeyError extends Error { readonly key: ResultKey; readonly rows: [number, number] }
export class ManifestMismatchError extends Error { readonly field: "run" | "pathway" | "cost" | "mode"; readonly row: number; readonly expected: string; readonly actual: string }
export class MalformedRowError extends Error { readonly row: number; readonly column: string }

export type Lookup<V> =
  | { status: "found"; value: V }
  | { status: "not_evaluated"; key: ResultKey; reason: "no_row" | "empty_value" };

export interface KeyedTable<V> { readonly run: string; get(key: ResultKey): Lookup<V>; keys(): ResultKey[]; readonly size: number }

export interface BuildContext<V> {
  manifest: Manifest; mode: Mode;
  declared: { pathways: readonly string[]; costs: readonly string[] };
  toKey(row: Record<string, string>, index: number): Omit<ResultKey, "run">;
  toValue(row: Record<string, string>): V | null;      // null means an empty exported value
  rowRun?(row: Record<string, string>): string | null; // the row's own run_id column, when the file has one
}
export function buildKeyedTable<V>(rows: Record<string, string>[], ctx: BuildContext<V>): KeyedTable<V>   // throws the errors above
```

The table never indexes by position, never interpolates, and never returns zero or a neighbouring row for an absent key. `matchedAdapter` (legacy `matched_budget_comparison.csv`, run from the Manifest, costs declared by `assumptions.json`) and `equalCostAdapter` (run from the `run_id` column, which must equal the Manifest run, cost `unit`) turn CSV tables into `KeyedTable`s. `selectionAdapter` keys `selected_counties.csv` and `equal_cost_selection.csv` by `item = "step:{n}"`.

**C15 Plan module** `web/src/pages/next/plan.ts` (W1.26)

```ts
export const DEFAULT_PLAN = { pathway: "ssp245", cost: "medium", budget: 20 } as const;
export interface PlanKey { pathway: string; cost: string; level: number; mode: Mode }
export interface PlanResult {
  key: ResultKey; costLabel: "hypothetical"; period: string | null;            // from the Manifest
  greedy: { nSelected: number; spend: number; fraction: number; steps: SelectionStep[] };
  random: { meanFraction: number; p5: number; p95: number; nSeeds: number };
  stratified: Lookup<number>; coverageOnly: Lookup<number>;
  baselineWeightedDistance: number;
}
export function resolvePlan(t: PlanTables, k: PlanKey): { status: "ready"; plan: PlanResult } | { status: "not_evaluated"; missing: ResultKey[] }
export const horizonLabel = "Simulation of a 2041 to 2060 network";
export const reductionSentence = (p: PlanResult): string   // names the denominator: "of the pathway's starting weighted climate distance"
```

A test asserts that `DEFAULT_PLAN` resolves in the real export and that the displayed values equal 39.6 percent greedy and 19.3 percent random mean (one decimal), spend 20.0 and 10 selections. Fractions are read from `coverage_fraction_of_baseline_distance`.

**C17 Count_Mode** `web/src/pages/next/countMode.ts` (W1.35, W1.36). `useEqualCost()` loads `allocation/equal_cost_comparison.csv` and `equal_cost_selection.csv`. `countModeAvailable` is true only when both slices are `ready`, the Manifest status is `computed`, and `buildKeyedTable` did not throw. Otherwise the toggle is not rendered at all and no message mentions it. When available, the label is "equal cost, unit cost per site" and every strategy at every k shows a value or "Not evaluated yet" with the exported `shortfall_reason`. When this module lands, `countView.ts` (`greedyCounts`, `valueAtCount`, `seriesByCount`, `cellForCount`) is deleted after the usage check, and the explanation of the cost multiplier (Requirement 5.3) lives in the header comment of `countMode.ts`.

**C18 Populations** `web/src/pages/prediction/populations.ts` (W1.38, W1.39)

```ts
export interface Population { plots: number; hybrids: number; envs: number }
export interface TaskPopulations { full: Population; evaluated: Population }
export function populations(split: SplitMeta, metrics: Row[], partition: string): TaskPopulations | { status: "not_evaluated"; reason: string }
export const TASK_LABEL = { primary: "Across years", future_like: "2023 only" }
```

`full` comes from `split_metadata.json` (`n_records.test`, `n_test_hybrids`, `n_groups.test`). `evaluated` comes from the `metrics.csv` rows of the partition, and the function returns `not_evaluated` when the rows of one partition disagree on `n_test`, `n_test_hybrids` or `n_test_envs`. The unseen-hybrid task keeps its "Not evaluated yet" tile, with the reason from `task_definitions.json` when that file is published, otherwise the fixed sentence already on the page.

**C19 Benchmark claims** `web/src/pages/prediction/claims.ts` (W1.40)

```ts
export interface ModelMetric { key: string; role: "baseline" | "ml" | "ablation"; mae: number }
export interface Claim { id: "full_vs_ridge" | "env_only_vs_ridge" | "holdout_2023"; text: string }
export function benchmarkClaims(primary: ModelMetric[], holdout: ModelMetric[] | null, baselineKey = "ridge"): Claim[]
export const mae3 = (v: number): string   // one precision (3 decimals) for every model and every difference
```

Rules: the full genotype-plus-environment models are the `ml` role rows. `full_vs_ridge` says "Neither full genotype-plus-environment model beat ridge on primary plot MAE" when both have MAE at or above ridge, "Both beat" when both are below, and names the one that did otherwise. `env_only_vs_ridge` states the signed difference to 3 decimals and says that no paired uncertainty has been computed, so no improvement is claimed (see "Requirement adjustments"). `holdout_2023` states which full models beat ridge on the 2023 holdout. Every sentence is a pure function of the arrays passed in.

**C21 Share wording** `web/src/pages/map/shares.ts` (W1.42, W1.43)

```ts
export function unweightedCount(s: Summary): { n: number; of: number } | null
    // n = round(share_above_unweighted * n_regions); returns null unless |share*n - n| < 1e-6
export function projectedMeans(s: Summary): { ssp245: number; ssp585: number; historical: number } | null
export const SHARE_LABEL = "Share of study-area maize production in counties above the climate distance cutoff"
```

**C22 Shared colour scale** (W1.44). `MapPanel` gets one optional prop `scaleValues?: number[]`. When present, the quantile and linear ranges are computed from it instead of the panel's own `values`. The compare view passes the union of both scenarios' values and prints the shared scale in the legend.

**C28 View state** `web/src/data/viewState.ts` (W2.29)

```ts
export interface ViewState { route: RouteId; scenario?: string; county?: string; metric?: string; mode?: Mode; budget?: number; k?: number; cost?: string; tab?: string; cmp?: string; task?: string }
export function parseView(hash: string): ViewState          // unknown keys ignored, invalid values dropped
export function serializeView(v: ViewState): string          // fixed key order
```

`serializeView(parseView(h))` is idempotent and `parseView(serializeView(v))` equals `v` for every valid `v`.

**C25 Landing summary plugin** (W2.06). `vite.config.ts` registers `landingSummaryPlugin()` that resolves `virtual:landing-summary`. At config time it reads `web/public/data/climate_gap/summary_metrics.json` (`observed_baseline.n_regions`), `gap_map_ssp245.manifest.json` (`period`), and `methodology_metadata.json` (`baseline.years`), validates them with `validateLandingSummary()` (integer `nCounties > 0`, `projectedPeriod` matching `^\d{4}-\d{4}$`, baseline years as two integers with start before end), and throws, which fails the build. `src/vite-env.d.ts` declares the module so `tsc --noEmit` passes.

### D. Web UI components

| Component | Responsibility | Units |
|---|---|---|
| `TourView` and `tourReducer`, `placeDialog`, per-route `TOURS` | Request-only Tour, per-route steps, non-obstructing placement, restore on close | W1.06 to W1.10, W2.38 |
| `PlannerPage` with `usePlanner` | One `PlanKey`, one `PlanResult`, five bound views, labels, advanced costs, Count_Mode gate, explanations | W1.27 to W1.36, W2.22, W2.23 |
| `BenchmarkPage` | Task choice, populations, three-model error, generated claims, "Explore the analysis" | W1.39 to W1.41, W2.24, W2.25 |
| `ClimateMapPage` | Question, controls, map before first scroll at 390 by 850, share sentence, county profile, extras behind actions | W1.43, W1.44, W2.19 to W2.21 |
| `Landing`, `LandingSources` | Introduction, one photo, one link, five sources | W2.06 to W2.08 |
| `MethodsView` | Methods, sources with verification dates, FAQ, About, credits, glossary, citation, evidence register | W2.09 to W2.14 |
| `AppHeader`, `Footer` | Five items, menu with Escape and focus return, short footer | W2.04, W2.05, W1.45 |
| `ToolHeader` | One question and one instruction | W2.18 |
| `ComparePlans`, `PlanBrief` | Shared and different counties, printable brief | W2.31, W2.32 |

### Deferred phases (component and interface level only)

Not scheduled. Each starts only after the Decision_Log row that lifts the deferral. Every analysis writes a Revision_Run, reads no 2024 label, and writes `analysis_plan.md` before it runs; `RevisionRun.start(..., plan=path)` refuses to start when the plan file is absent or undated.

| Phase | Module (new unless stated) | Interface sketch |
|---|---|---|
| 3 (Req 27) | `gap/transitions.py` | `flag_transitions(county_flags, hist_status, weights) -> DataFrame` (5-by-2 counts and weighted shares). Test reproduces `aggregate_checks.txt`. |
| 3 (Req 28) | `allocation/transfer.py` | `transfer_matrix(plans, receiving_studies, budgets) -> DataFrame` with Jaccard, region overlap, climate similarity and performance change as separate columns. Test: 2-by-2 within 1e-6. |
| 3 (Req 29) | `allocation/retro_matched.py` | `matched_count_comparison(...)` persists `stop_reason`, spend, site-years, hybrid and plot counts. Test reproduces `no_affordable_gain` and 28 selections from the stored 196-by-27 matrix. |
| 3 (Req 30, 34) | `gap/equivalent_window.py` | `score_county_seasons(...)`, `cutoff_sweep(...)`, `gdd_bias_by_group(...)` with scaling and cutoff re-derived per alternative and frozen for projections. |
| 3 (Req 31 to 33) | `prediction/climate_distance_error.py`, `prediction/repeated_cv.py`, `prediction/hybrid_ranking.py` | Out-of-fold predictions, site-clustered paired uncertainty, rolling years 2021 to 2023, hybrid-level ranking with predefined ties and rounding. Uses the existing leakage checker for each new split. |
| 3 (Req 32.5) | `revision/compute_ledger.py` | `ComputeLedger.project(plan) -> ratio`; ratio above 4 raises `DecisionGate.halt` and stops that analysis. Baseline is read from original Run_Record `elapsed_seconds`. |
| 4 (Req 35 to 39) | edits to `manuscript/build_manuscript.py`, `make_figures.py`, `manuscript_template.md`; new `manuscript/references.csv` | Build fails when an abstract or Results number differs from the run bundle. The "24 of 24" row (line 242 now points at `outputs/allocation/checks.json`) is traced to `n_gt_p95` and `n_cells` and to 12 unique greedy scores. A pytest asserts no manuscript file is tracked. |
| 5 (Req 40 to 48) | package `trialshift/siteselect/` (`zones.py`, `labels.py`, `constraints.py`, `portfolio.py`, `private_tool.py`), `tests/fixtures/pilot/` | `reproduce_horizon_table() -> DataFrame` (8 rows within 1e-6); `build_zones(...)`; `label_zone(...)`; `plan_portfolio(locked, candidates, constraints, budget)`; private CSV import with the Req 47.2 columns. Pilot_Evidence lives in a folder named by the environment variable `TRIALSHIFT_PRIVATE_DIR`, outside the repository. |

### Requirement coverage map

| Requirements | Components |
|---|---|
| 1 | C6 to C8, per-route `TOURS`, e2e fixture change |
| 2 | C1, C5 |
| 3 | C2 to C4, privacy and manuscript pytest checks |
| 4, 5, 12 | C15, C16 (PlannerPage), C12, README and methodology edits |
| 6 | C11, C12, C13, C14 |
| 7 | C9, C10, fixture tests |
| 8, 9 | C18, C19, BenchmarkPage |
| 10, 11 | C21, C22, ClimateMapPage |
| 13 | Footer, StaleShapesNote, README, Methods_View |
| 14 to 17 | C24, C25, MethodsView, usage-check, deletion list, lazy chunks |
| 18, 22 | ToolHeader and the three tool pages |
| 19 | MethodsView, route anchors |
| 20, 24 | Landing and tool layouts, viewport and axe specs, contrast and 200 percent specs |
| 21 | `route.ts`, AppHeader |
| 23 | C28, ComparePlans, PlanBrief |
| 25, 26 | CI workflow file, per-route metadata, updated tests, pilot protocol documents |
| 27 to 48 | Deferred phases table |

## Data Models

### `equal_cost_comparison.csv` (one row per pathway, k and strategy)

| Column | Type | Meaning |
|---|---|---|
| `run_id` | string | Equals `manifest.run_id`. |
| `mode` | `count` | Fixed. |
| `pathway` | string | `ssp245` or `ssp585`. |
| `cost_assumption` | `unit` | Fixed. |
| `cost_value` | float | 1.0. |
| `cost_label` | string | "equal cost, unit cost per site". |
| `k` | int | Requested number of sites (1, 2, 5, 10, 20, 40). |
| `strategy` | string | `greedy`, `stratified`, `random`, `coverage_only`. |
| `n_selected` | int | Sites chosen. For `random` equal to `k`. |
| `meets_k` | bool | `n_selected == k`. |
| `shortfall_reason` | string or empty | For example `no_affordable_gain`. |
| `coverage`, `coverage_p5`, `coverage_p95` | float or empty | Objective value. Percentiles only for `random`. |
| `n_seeds` | int or empty | At least 100 for `random`. |
| `baseline_weighted_distance` | float | Pathway starting distance. |
| `coverage_fraction_of_baseline_distance` | float or empty | `coverage / baseline_weighted_distance`. |
| `greedy_minus_strategy` | float or empty | Difference in `coverage`. |
| `fairness_passed` | bool | From `fairness_check`. |
| `status` | string | `computed` or `invalid`. |

Key: (`run`, `mode`, `pathway`, `cost_assumption`, `k`, `strategy`). Manifest: `evidence_type` `SIMULATED`, `scenario` `ssp245,ssp585`, `period` `2041-2060`, `status` `computed`, `sample_size` equal to the row count.

### `equal_cost_selection.csv` (greedy steps for every k)

`run_id, mode, pathway, cost_assumption, k, step, region_id, region_name, state, lat, lon, marginal_gain, cumulative_coverage, label, operational_status`. Key adds `item = step:{n}`. Under unit costs and a deterministic tie rule the greedy order is prefix-stable across k, and a test asserts it.

### `first_pick_beneficiaries.csv`

`run_id, pathway, plan_cost, plan_budget, step, region_id, target_region_id, target_name, target_state, weighted_reduction, share_of_pick_gain, base_distance, new_distance, n_targets_improved`. One block per pathway for step 1 of the default plan, `beneficiaries_top_n` rows each.

### Other records

| Record | Shape |
|---|---|
| `revision_index.json` | `{"entries": [{path, files, manifest, publish_as, evidence_type, status, run_id, generated_at}]}` |
| `originals_guard.json` | `{"run_id", "n_files", "before_sha256_of_hashes", "after_sha256_of_hashes", "changed": [], "added": [], "removed": [], "verdict": "ok" or "failed"}` |
| Tracker row | `\| R-nnn \| work item \| REQUIRED/OPTIONAL/DEFERRED \| P1..P5 \| status \|` under `## trialshift-revision`, CRLF as in the file |
| Decision row | `\| D-nnn \| ISO date \| decision \| alternatives \| rationale \| status \|`, LF as in the file |
| `LandingSummary` | `{nCounties: number, projectedPeriod: string, baselineYears: [number, number]}` |
| `ResultKey` | see `keyed.ts` |
| `TourState` | `{status: "closed"} \| {status: "open", step: number, startHash: string, scrollY: number, openerId: string \| null}` |
| `ViewState` URL grammar | `#/{route}?{k=v&...}#{anchor}` with a fixed key order per route |

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

Reflection on the prework: it showed that several criteria reduce to the same universal statement, so they are combined. Row-order independence (7.1, 7.5) is one property. Cardinality and shortfall (6.2, 6.3) are one property. The checks that originals stay byte-identical (3.1, 6.7, 12.4, 13.3) are one property. The benchmark statements (9.2, 9.4 to 9.6, 9.8) are one property. Criteria that are fixed-value reproductions (27.2, 28.1, 30.4, 33.4, 40.1) stay example tests. Properties 29 to 31 belong to deferred phases and are not scheduled.

### Property 1: Keyed lookup is independent of row order

*For any* valid result table and *for any* permutation of its rows, building a `KeyedTable` and looking up every `ResultKey` returns identical values.

**Validates: Requirements 7.1, 7.5**

### Property 2: Duplicate keys are rejected

*For any* valid result table in which one `ResultKey` is repeated, `buildKeyedTable` throws `DuplicateKeyError` carrying that key, and the Python `validate_result_table` raises `ExportContractError` naming the same key.

**Validates: Requirements 7.2**

### Property 3: An absent key is "not evaluated", never zero or a neighbour

*For any* keyed table and *for any* `ResultKey` that is not in the table, `get` returns `not_evaluated`. *For any* row whose exported value is empty, `get` returns `not_evaluated` with reason `empty_value`. Every rendered cell of a view built from the table is either a found value or the text "Not evaluated yet" with a reason.

**Validates: Requirements 7.3, 6.10, 7.7**

### Property 4: Rows that disagree with the Manifest are rejected

*For any* valid result table and *for any* single row whose run, pathway, cost assumption or mode differs from the Manifest or the declared sets, `buildKeyedTable` throws `ManifestMismatchError` naming the field and row.

**Validates: Requirements 7.4**

### Property 5: Every comparator has exactly k distinct sites or a recorded shortfall

*For any* generated coverage problem, *for any* k not above the pool size, and *for any* strategy among greedy, stratified, random (every draw) and coverage-only, the selection has distinct candidate ids and length k, or `meets_k` is false and `shortfall_reason` is non-empty.

**Validates: Requirements 6.2, 6.3**

### Property 6: A unit-cost cell equals direct greedy selection

*For any* generated coverage problem and *for any* k, the greedy selection of the equal-cost cell equals `greedy_select(problem_with_unit_costs, budget=k)`, and the equal-cost study uses the same candidate ids, weights and base distances as the study built for the budget grid.

**Validates: Requirements 6.1**

### Property 7: Equal-cost greedy results are consistent in k

*For any* generated problem, the marginal gains along the greedy order are non-increasing, the greedy order for a smaller k is a prefix of the order for a larger k, greedy coverage is non-decreasing in k, and the random 5th percentile is at most the random mean and the mean is at most the 95th percentile, with at least 100 draws.

**Validates: Requirements 6.4, 6.6**

### Property 8: Overlap with the displayed set is bounded

*For any* two selections of size k, the overlap count is between 0 and k, equals k when the sets are equal, and is symmetric.

**Validates: Requirements 6.8**

### Property 9: First-pick beneficiaries add up to the marginal gain

*For any* generated problem, the sum over all target counties of the weighted distance reduction caused by the first greedy pick equals that step's `marginal_gain` within 1e-9, and the exported top rows are sorted in descending order.

**Validates: Requirements 5.6**

### Property 10: A revision run leaves original files byte-identical

*For any* set of files in the originals snapshot and *for any* revision run that writes through `RevisionRun.write_path`, the sha256 of every original file is the same before and after, and `outputs/decision_log.jsonl` only gains bytes at its end.

**Validates: Requirements 3.1, 6.7, 12.4, 13.3**

### Property 11: Writes into originals are refused and name the file

*For any* path that resolves inside the originals snapshot, `RevisionRun.write_path` raises `OriginalWriteRefused` and the message contains that path.

**Validates: Requirements 3.2**

### Property 12: Tracker appends preserve the file and add one row

*For any* existing tracker text (either newline style) and *for any* valid row, after `append_tracker_row` the old bytes are an exact prefix, the section row count rose by exactly one, all IDs are unique, and a cell containing `|` was escaped.

**Validates: Requirements 2.1, 2.2, 2.3**

### Property 13: Decision IDs continue the sequence

*For any* decision log whose highest ID is `D-n`, `append_decision_row` returns `D-(n+1)` and leaves earlier rows byte-identical.

**Validates: Requirements 2.5**

### Property 14: Revision rows are classified once and effort overrun is reported

*For any* sequence of appended revision rows, each row has one classification in {REQUIRED, OPTIONAL, DEFERRED} and one phase in P1 to P5, rows of phases P3 to P5 carry the deferral text, and `overrun_statement` is not `None` exactly when the summed hours reach 84.

**Validates: Requirements 2.7, 2.8**

### Property 15: Public data never carries private fields

*For any* generated public file (CSV header, GeoJSON properties or Manifest) that contains a denylisted field name, a Fictional_Fixture coordinate within 1e-4 degrees, or `private: true`, `check_public_data` reports a violation naming the file and field.

**Validates: Requirements 3.7, 47.8**

### Property 16: The Tour reducer never navigates or opens by itself

*For any* storage state (empty, blocked, "done") the `LOAD` event leaves the Tour closed. *For any* sequence of `START`, `NEXT` and `BACK` events, the emitted effects contain no navigation. A `SKIP`, `ESC` or `DONE` after `START` emits a restore record equal to the stored start hash (with query), scroll and opener. When storage throws, `START` still opens the Tour.

**Validates: Requirements 1.1, 1.3, 1.5, 1.6**

### Property 17: The Tour dialog never covers its target

*For any* target rectangle and viewport (widths 375 to 1440) for which at least one non-overlapping placement exists, `placeDialog` returns a rectangle that does not intersect the target, lies inside the viewport, and does not exceed the viewport height.

**Validates: Requirements 1.4**

### Property 18: Aliases keep the query and are stable

*For any* alias id and *for any* query string, `redirectTarget` returns a hash with the same query and the current destination, and `redirectTarget(redirectTarget(h))` is `null`. The `methods` alias always ends in a Methods anchor.

**Validates: Requirements 21.3**

### Property 19: View state survives a round trip through the URL

*For any* valid `ViewState`, `parseView(serializeView(v))` equals `v`, and for any hash `h`, `serializeView(parseView(h))` is a fixed point of `parseView` then `serializeView`.

**Validates: Requirements 23.1, 23.4, 23.5**

### Property 20: A plan resolves to exactly the requested export row

*For any* pathway, cost assumption and budget present in the export, `resolvePlan` returns a result whose spend equals the exported `total_cost`, whose selected count equals `n_selected`, and whose reduction percentage equals `coverage / baseline_weighted_distance` times 100. *For any* combination absent from the export it returns `not_evaluated`. Every download header names the period, the horizon label and "hypothetical".

**Validates: Requirements 4.3, 4.4, 4.7, 12.3**

### Property 21: Count_Mode is offered only for a validated export

*For any* state of the equal-cost slices other than "both ready, Manifest computed, keyed table built without error", `countModeAvailable` is false and the toggle is not rendered.

**Validates: Requirements 5.1, 6.9**

### Property 22: Compare-plans and membership are set-consistent

*For any* two plans and *for any* county, "shared" equals the intersection of the selected ids, "different" equals the symmetric difference, shared and different partition the union, and the in-plan status equals membership in the selection steps.

**Validates: Requirements 23.2, 23.3**

### Property 23: Benchmark counts follow the selected task

*For any* partition among the exported ones, every displayed count (plots, hybrids, environments, full and evaluated) equals the value of that partition in `split_metadata.json` or `metrics.csv`, and no value of another partition appears.

**Validates: Requirements 8.1, 8.3, 8.4**

### Property 24: Benchmark statements agree with the exported metrics

*For any* metrics table, `benchmarkClaims` states "Neither full genotype-plus-environment model beat ridge" exactly when both full-model MAE values are at or above the ridge MAE, never describes an ablation as an improvement, prints every MAE and every difference at the same 3-decimal precision against the same baseline, and its 2023 statement matches the holdout ordering.

**Validates: Requirements 9.2, 9.4, 9.5, 9.6, 9.8**

### Property 25: Share and count derivations match their sources

*For any* summary block, the unweighted count equals `round(share_above_unweighted * n_regions)` and is reported only when the product is within 1e-6 of an integer. The count of counties flagged by all models equals the number of true values in `above_threshold_in_all_scenario_models`. The projected mean equals the mean of the per-model weighted shares.

**Validates: Requirements 5.5, 10.2, 11.2**

### Property 26: Two maps shown together share one colour scale

*For any* two value sets, the scale breaks passed to both maps equal the breaks computed from their union, and the legend text states that scale.

**Validates: Requirements 11.4**

### Property 27: The landing summary validator accepts exactly valid summaries

*For any* summary object, `validateLandingSummary` accepts it if and only if `nCounties` is a positive integer, `projectedPeriod` matches `YYYY-YYYY` with start before end, and `baselineYears` are two integers with start before end. A rejected summary makes the plugin throw.

**Validates: Requirements 14.3**

### Property 28: Source entries never invent a link

*For any* source entry, a `url` is present only when `verifiedOn` is a date, and an entry without `verifiedOn` renders the text "link not yet verified" and no anchor to an external URL.

**Validates: Requirements 15.3, 15.4**

### Property 29: Compute gate and disjoint groups (deferred, Phase 3)

*For any* projected-to-original compute ratio, the gate is raised exactly when the ratio exceeds 4. *For any* generated split, the fitting, calibration and test groups are pairwise disjoint and no 2024 label is read.

**Validates: Requirements 32.2, 32.5**

### Property 30: Constraints and locks hold in every plan (deferred, Phase 5)

*For any* candidate set, constraint set and locked set, a plan never contains a candidate that fails a hard constraint, always contains every locked site, and reports an infeasible plan when the constraints conflict. Candidate inputs dated after the planning date are never read.

**Validates: Requirements 45.1, 45.5, 46.1**

### Property 31: Zones keep their own identity (deferred, Phase 5)

*For any* generated zone set, no zone ID equals a county ID, and the production weight of a county is not copied to each of its zones (the zone weights of a county sum to at most the county weight).

**Validates: Requirements 43.3**

## Error Handling

| Condition | Behaviour |
|---|---|
| An export file or its Manifest is missing, or status is not `computed` | `loadExport` returns `{ok:false}`. The slice shows "Not evaluated yet" with the reason (existing behaviour). |
| `buildKeyedTable` throws (duplicate key, Manifest mismatch, malformed row) | `useSlice` marks the slice unavailable with `data contract check failed: ...`. The Planner shows "Not evaluated yet" with the reason and no value. A failure of the equal-cost export only hides Count_Mode. |
| `DEFAULT_PLAN` is absent from a changed export | The Planner selects the first valid combination in sorted order and shows the note "The default plan is not in this export." A test fails the build when the real export lacks the default. |
| A strategy cannot reach k (for example `no_affordable_gain`) | The row has `meets_k` false and a reason. Count_Mode shows "Not evaluated yet" with that reason for that cell. |
| `k` above the pool size in `allocation.yaml` | `validate_equal_cost_config` raises and names the k. Nothing is written. |
| `OriginalsGuard.verify` finds a change | The run is marked failed, `originals_guard.json` lists the files, and `build_revision_index.py` skips the run. |
| A write targets an original file | `OriginalWriteRefused` names the file. Nothing is written. |
| A tracker or decision-log append fails verification | The file is truncated back to its previous length, `AppendVerificationError` is raised, and the work item stops. |
| `publish_as` equals an original export slug | `build_showcase_data.py` prints the collision and exits 1 with nothing copied. |
| The landing summary is missing or invalid | The Vite build throws and fails. |
| `localStorage` throws | The Tour still opens from memory. Closing never raises. |
| A Tour target is not found | The veil shows, the text still shows, and the step is not skipped. A test asserts that no real step has a missing target. |
| An unknown route id | `redirectTarget` returns `#/overview`. An unknown anchor on `#/overview` shows the Landing_Route. |
| A lazy chunk fails to load | `RouteBoundary` shows "Not evaluated yet" and the other routes keep working (existing behaviour). |
| A source link is not verified | The Methods_View shows "link not yet verified" and no URL. |
| Compute above 4 times the original (Phase 3) | `DecisionGate.halt` is raised and that analysis stops. Independent work continues and the item is marked pending. |

## Testing Strategy

**Why property-based testing applies.** The keyed lookup, the equal-cost selection, the append helpers, the guard, the URL and alias functions and the generated text are pure functions with large input spaces. Page layout, accessibility, visual design and the manuscript text are not, and use example, browser and snapshot tests. The deferred phases add three properties only (29 to 31) and are not scheduled.

**Libraries.** Python: `hypothesis` (already used; the repository has a `.hypothesis` folder) with `settings(max_examples=100)` at least. TypeScript: `fast-check`, added as one dev dependency of `web/` (needs owner approval and a lockfile update), with `numRuns` of at least 100. Neither is implemented from scratch. Each property is one test. Each test carries the tag `Feature: trialshift-revision, Property N: <title>`.

**Layers.**

| Layer | Tool | Scope |
|---|---|---|
| Python unit and property | `pytest`, `hypothesis` | `revision_tracker`, `layout.py`, `export_contract`, `forward.run_equal_cost` and row builders (small synthetic problems and the DEMO fixture), overlap, beneficiaries, `build_revision_index`, `build_showcase_data` revision path, privacy and encoding checks, manuscript-untracked check. Properties 5 to 15. |
| TypeScript unit and property | `playwright.unit.config.ts` (Playwright test runner, no browser, no web server), `fast-check` | `keyed`, `plan`, `countMode` gate, `populations`, `claims`, `shares`, `viewState`, `route`, `tourReducer`, `placeDialog`, `validateLandingSummary`, source entries. Properties 1 to 4, 16 to 28. Script `npm run test:unit`. |
| Golden and parity | Python and TypeScript read the same fixture files | One golden CSV and Manifest pair is produced by a Python test and read by the TypeScript `keyed` test. The real exports (`matched_budget_comparison.csv`, `metrics.csv`, `split_metadata.json`, `summary_metrics.json`) are read by unit tests to confirm the default plan (39.6 and 19.3 percent, spend 20, 10 sites), the four populations, the statements and 50 of 997. |
| Browser (Playwright) | existing config plus projects | Tour specs (empty, blocked and repeat storage, four direct entries, bounding boxes at 375 and 390 px, restore of hash, scroll and focus), the Planner five-view consistency check through `data-plan-key`, missing-data cases (truncated and reordered exports through `page.route`), Count_Mode hidden and shown, menu, Back and Escape, Methods anchors, print, tab order. |
| Viewport and accessibility | Playwright projects `w375`, `w390`, `w768`, `w1280`, `w1440` plus `@axe-core/playwright` | `viewports.spec.ts` and `a11y.spec.ts` run only in these projects, on all four routes and the Methods_View. Also the 200 percent text check and the photo contrast sampling. |
| Network and bundle | Playwright request log, `scripts/check-bundle.mjs` | Landing_Route requests (Requirement 16.3) and the chunk closure (16.2). `npm run check` becomes build, bundle check, unit tests, then Playwright. |
| Source checks | unit project scanning `web/src` | Forbidden strings: `Every site counts the same`, `set by design` near a percentage, `Nothing is published or deployed`, `Local research demo`, `budgetCompare`, `50.3%`. Barrel import in core files. Auto-start code in the Tour. `localStorage` read in the Tour load path. |
| Visual | existing `visual.spec.ts` | Baselines regenerated and reviewed by eye for four routes at 1440 and 390 px. Before and after screenshots saved outside `web/public`. |

**Playwright configuration.** The browser channel comes from `SHOWCASE_BROWSER` (default `msedge`, `chromium` in the prepared Linux CI job). The default run stays offline through `cartoStub`. The shared fixture no longer stores the Tour key. The `tourSeen` option is removed and each Tour spec sets storage itself.

**Python checks that run in the isolated workspace.** `pytest -q` (673 tests passed at the last tracker row), plus the new files. Parity tests use the DEMO fixture so a clean public checkout can run them (Requirement 25.4).

**Example and edge tests for requirements that are not universal.** Footer text, headline text, five source sentences, forbidden strings, the expensive-candidate fixture (Requirement 7.6: three candidates where the expensive one wins under unit costs and loses under cost weighting, and a test asserts the two selections differ), the stale-polygon note, the Methods anchors, the tracker backup path, the old-spec folder hash, the CI file content.

## Work Units and Estimates

Each unit is one task of 15 to 45 minutes for `tasks.md`. Durations are for implementation plus its own tests. IDs match the references above.

### Phase 1 (execute now)

| ID | Unit | Req | Min |
|---|---|---|---|
| W1.01 | Tracker and decision-log append helper, backup (C1) | 2 | 40 |
| W1.02 | Helper property tests | 2 | 30 |
| W1.03 | `RevisionRun` and `OriginalsGuard` (C2, C3) | 3 | 40 |
| W1.04 | Guard tests | 3 | 30 |
| W1.05 | Backup, first tracker rows, two gate rows, privacy and encoding checks (C4, C5) | 2, 3 | 35 |
| W1.06 | `tourReducer`, safe storage, remove auto-start | 1 | 40 |
| W1.07 | Per-route Tour steps, `data-tour` hooks, "Take a tour" in footer and menu | 1 | 35 |
| W1.08 | `placeDialog` and `TourView` integration | 1 | 45 |
| W1.09 | Restore hash, query, scroll and focus on close | 1 | 30 |
| W1.10 | Tour e2e specs, remove the storage preseed from the fixture | 1 | 45 |
| W1.11 | `keyed.ts` core and errors (C9) | 7 | 40 |
| W1.12 | Unit test config, `fast-check`, npm scripts | 7 | 20 |
| W1.13 | `keyed.ts` fixtures and properties | 7 | 35 |
| W1.14 | `export_contract.py` (C10) | 7 | 35 |
| W1.15 | `export_contract` tests and golden fixture | 7 | 30 |
| W1.16 | `equal_cost` block in `allocation.yaml` and validation | 6 | 20 |
| W1.17 | `build_studies` extraction and parity test with the original setup | 6 | 40 |
| W1.18 | `run_equal_cost` and row builders (C11) | 6 | 45 |
| W1.19 | Overlap and first-pick beneficiaries (C12) | 5, 6 | 40 |
| W1.20 | `revision_runner.py` and `run_equal_cost.py` (C13) | 6 | 45 |
| W1.21 | Equal-cost invariant tests (Properties 5 to 7) | 6 | 45 |
| W1.22 | Expensive-candidate fixture and unit-versus-cost parity (Property 6) | 6, 7 | 35 |
| W1.23 | Real run, review, record in tracker | 6 | 30 |
| W1.24 | `build_revision_index.py` | 6 | 30 |
| W1.25 | `build_showcase_data.py` revision path, collision guard, tests (C14) | 6 | 40 |
| W1.26 | `plan.ts`, adapters, `DEFAULT_PLAN` (C15) | 4 | 40 |
| W1.27 | Extract `usePlanner` and URL state, no visual change | 4 | 45 |
| W1.28 | Plan cards and sentence, `data-plan-key` | 4 | 40 |
| W1.29 | Chart, map, table and download bound to the plan; remove what-if default | 4 | 45 |
| W1.30 | Hypothetical and horizon labels, download header | 4, 12 | 35 |
| W1.31 | Advanced varying-costs option | 4 | 25 |
| W1.32 | Multiplier explanation, own-gap and marginal panel with counts | 5 | 40 |
| W1.33 | First-pick beneficiaries explanation | 5 | 30 |
| W1.34 | `countView.ts` comment, remove `budgetCompare`, Overview swap, source checks | 4, 5 | 35 |
| W1.35 | `countMode.ts` data and gate (C17) | 5, 6 | 30 |
| W1.36 | Count_Mode UI | 6 | 40 |
| W1.37 | README, `methodology.md`, stale statements | 12, 13 | 25 |
| W1.38 | `populations.ts` and tests (C18) | 8 | 35 |
| W1.39 | Benchmark cards by selected task | 8 | 35 |
| W1.40 | `claims.ts` and tests (C19) | 9 | 40 |
| W1.41 | Roles, same-baseline deltas, precision, lead question, nav label | 9 | 45 |
| W1.42 | `shares.ts`, wording replacements, source check (C21) | 10 | 35 |
| W1.43 | Map figures: means, historical share, ensemble note, white areas, SSP pairing | 11 | 40 |
| W1.44 | Shared colour scale (C22) | 11 | 40 |
| W1.45 | Footer text, stale-polygon note, remove raw file names and run IDs | 13 | 35 |
| W1.46 | Phase 1 checkpoint | 2, 25 | 30 |

Phase 1 groups: process 175 min, Tour 195, keyed lookup 160, equal-cost and export 370, Planner 430, Benchmark 155, wording and map 150, checkpoint 30. **Phase 1 total: 1,665 min, 27.75 hours.**

### Phase 2 (execute now)

| ID | Unit | Req | Min |
|---|---|---|---|
| W2.01 | `route.ts`: `NAV`, Methods anchors, `useAnchor`, aliases (C23) | 21 | 35 |
| W2.02 | Route and URL property tests (Properties 18, 19) | 21, 23 | 30 |
| W2.03 | Lazy routes, `manualChunks`, build manifest | 16 | 40 |
| W2.04 | `AppHeader`: five items, active state, menu focus and Escape, tour item | 21 | 40 |
| W2.05 | Short footer and landing footer content (C29) | 14, 13 | 35 |
| W2.06 | Landing summary plugin, validator, tests (C25) | 14 | 40 |
| W2.07 | `Landing` introduction (C24) | 14 | 45 |
| W2.08 | `LandingSources` | 15 | 30 |
| W2.09 | `MethodsView` core and anchors (C26) | 19 | 45 |
| W2.10 | Source entries with link verification (primary sources) | 15 | 45 |
| W2.11 | Methods: FAQ, About, credits, photo register | 17, 19 | 30 |
| W2.12 | Methods: glossary, citation, export metadata, source versions, evidence register | 17, 19 | 35 |
| W2.13 | Methods: document links with readable labels | 19 | 25 |
| W2.14 | Legacy anchors, Back and focus | 19, 21 | 30 |
| W2.15 | `usage-check.mjs` | 16 | 35 |
| W2.16 | Delete Overview-only components | 16 | 25 |
| W2.17 | Delete unused ui-kit components | 16 | 30 |
| W2.18 | `ToolHeader` | 18 | 35 |
| W2.19 | Map page restructure, map before first scroll at 390 by 850 | 20, 22 | 45 |
| W2.20 | Map: county profile on click, extras behind actions | 22 | 45 |
| W2.21 | Map: stable colours, excluded, close and disagreement legend | 22 | 40 |
| W2.22 | Planner restructure | 22 | 45 |
| W2.23 | Planner same-scale comparison | 22 | 35 |
| W2.24 | Benchmark restructure | 22 | 45 |
| W2.25 | Benchmark: remove duplicate grid, keep warning | 22 | 20 |
| W2.26 | Tabular alternatives for maps and charts | 18, 23 | 40 |
| W2.27 | In-context unavailable states | 18 | 25 |
| W2.28 | Print layout | 18, 24 | 25 |
| W2.29 | `viewState.ts`, copy link (C28) | 23 | 40 |
| W2.30 | County to planner carry, in-plan reason | 23 | 40 |
| W2.31 | Compare plans | 23 | 45 |
| W2.32 | One-page brief | 23 | 35 |
| W2.33 | Per-route title, description, sharing image, citation | 25 | 30 |
| W2.34 | Landing request budget and bundle check (C30) | 16 | 40 |
| W2.35 | Viewport projects and axe | 24 | 40 |
| W2.36 | Photo contrast check | 24 | 25 |
| W2.37 | 200 percent text check | 20 | 25 |
| W2.38 | Tour steps versus new navigation test | 1 | 25 |
| W2.39 | Update layout and content tests, log removals | 26 | 45 |
| W2.40 | Update images, tour, pages and product tests | 26 | 45 |
| W2.41 | Visual baselines, before and after screenshots | 24, 26 | 40 |
| W2.42 | CI workflow file prepared, not executed (C32) | 25 | 40 |
| W2.43 | Newcomer test and coordinator pilot protocol documents | 26 | 35 |
| W2.44 | Phase 2 checkpoint | 25 | 40 |

Phase 2 groups: shell 180 min, Landing 115, Methods 210, removal 90, tool pages 400, workflow 160, engineering and tests 430. **Phase 2 total: 1,585 min, 26.4 hours.**

**Phases 1 and 2 together: 3,250 min, about 54 hours** (plausible range 46 to 62 hours with 15 percent variance). The requirements estimate 10 to 14 hours for Phase 1 and 16 to 24 hours for Phase 2, 26 to 38 hours together.

## Requirement Adjustments Needed

1. **Effort envelope.** The bottom-up estimate for Phases 1 and 2 is about 54 hours, which is 1.4 to 2 times the 26 to 38 hours in the requirements. With the Phase 3 to 5 envelope (45 to 69 hours) the total would be about 99 to 123 hours, above the 70 to 105 hour planning envelope and past the 84-hour overrun warning of Requirement 2.8. The owner should raise the envelope or approve cuts. The cheapest cuts are W2.31 and W2.32 (compare plans and brief, 80 min), W1.35 and W1.36 (Count_Mode UI, 70 min), and W2.28 (print, 25 min).
2. **Requirement 5.6.** The exports hold marginal gain per step but not "the climates it helps cover". The design adds one revision export, `first_pick_beneficiaries.csv` (W1.19, W1.33). Suggested wording: "read from the exported selection steps and the first-pick beneficiaries export".
3. **Requirement 5.3.** The comment at `countView.ts` line 45 disappears when `countView.ts` is deleted. Suggested wording: "the comment, or its successor in `countMode.ts`". Until Count_Mode lands (Owner decision 2), the comment is corrected in place (W1.34).
4. **Requirement 9.5.** "Not distinguishable from noise" is an inference that needs an uncertainty estimate that Phase 3 produces later. The design says the 0.006 Mg/ha difference is not claimed as an improvement and that no paired uncertainty has been computed yet.
5. **Requirement 9.8.** "Generated at build time" is implemented as a pure function evaluated in the browser, verified against the real exports by `npm run check`. Requirement 14.3 does need a true build-time step and gets one (the Vite plugin).
6. **Requirement 3.7.** The public site already publishes cleared G2F trial locations and county centroids, so "exact private location" cannot be a coordinate test alone. The check uses a field-name denylist, the Phase 5 fixture coordinates and a `private: true` Manifest flag.
7. **New dev dependency.** `fast-check` (and one extra Playwright config) is needed for TypeScript property tests. Owner approval is requested before W1.12.
8. **Requirement 1.2.** "Take a tour" sits in the footer and in the phone menu, not in the desktop header, to keep the header at five items.

Nothing in the requirements is infeasible. Requirement 6.2 remains conditional: greedy and coverage-only may stop before k = 40 if no county adds gain, and that is recorded, not hidden.
