# TrialShift AI

Academic research project, Semlitz Family Sustainability Fellowship, Cornell University. U.S. maize case study. Target completion: May 2027. Project owner: Akhilesh Sharma.

**Status: the code and the static Showcase are public on GitHub.** The live site is https://akhilesh99sharma.github.io/TrialShift_AI/ (deployed via GitHub Actions). Raw data, pipeline outputs and private source documents are not in the repository. Results are research outputs; licence and IP reviews are still pending. Full runs of the three objectives exist (run ids under Commands). Each contribution is linked to its run in `docs/RESEARCH_CONTRIBUTIONS.md` or marked "not yet computed". Open licence and owner reviews are listed in `docs/milestones/M4.md`.

## Research question

Are today's crop trials preparing us for tomorrow's climate?

Three objectives:

1. **WHERE**: Are the trial environments the right ones? Climate-gap assessment of trial coverage against historical and projected U.S. maize-growing environments.
2. **WHAT**: Which varieties could perform well? Leakage-safe genotype-by-environment yield-prediction benchmark.
3. **WHAT NEXT**: Which trials are worth conducting? Budget-constrained trial allocation with matched-budget baselines and retrospective validation.

## Scope

- Current scope is defined by `docs/source/Kiro_Prompt.md`. It takes precedence over `docs/source/project_brief.extracted.md` (long-term vision). See `docs/README_SOURCES.md`.
- REQUIRED: milestones M0 to M4 and the three objectives. OPTIONAL: M5 static research Showcase and the genotype-aware allocation extension. DEFERRED: see `FUTURE_RESEARCH_ROADMAP.md`. Classification of every work item is in `docs/TASK_TRACKER.md`.
- This is a research demonstrator, not a commercial product, and not decision support for any company or farm.
- Candidate data sources (G2F, Daymet or PRISM, LOCA2 or LOCA, USDA NASS, soil) are unverified until recorded as verified in `docs/data_catalog.md`.
- G2F is a public trial network. It does not represent all commercial or public maize trials.
- Projections are scenarios, not forecasts. Models that use realized growing-season weather are retrospective and are not available before planting.

## Talk deck

The talk deck is `docs/source/Semlitz.pptx`. Its extracted text is `docs/source/Semlitz.extracted.md`. The prompt files refer to an older filename, `TrialShift_AI_Semlitz_10_Minute_v6.pptx`. Every schematic slide in the deck carries the Evidence_Label ILLUSTRATIVE and presents no result.

## IP, privacy and publication

This repository is public and holds code, documentation and the static Showcase only (no raw data, pipeline outputs or private source documents). Nothing further is pushed, deployed or released without explicit written authorization from the project owner and a completed Cornell IP and data review (currently PENDING; see `docs/IP_REGISTER.md`).

**Academic publication does not make source code, data, model weights or inventions commercially reusable.** No open-source license has been selected.

## Setup (Windows, PowerShell)

Project root: `E:\TrialShift_AI`. Python 3.12 (detected in task 1.1).

```powershell
cd E:\TrialShift_AI
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.lock.txt
python -m pip install -e .
python -m pytest -q
```

Dependencies are pinned in `requirements.lock.txt`. Research parameters (seeds, scenarios, thresholds, budgets, cost assumptions) live in `configs/` and are not hardcoded.

Raw data goes in `data/raw/` (immutable, ignored by Git). No download of a large or restricted archive happens without a recorded Decision_Gate approval (`docs/decision_log.md`).

## Commands

All commands run from `E:\TrialShift_AI` in PowerShell. `.venv\Scripts\python.exe` is the project interpreter (or activate `.venv` and use `python`). Every analysis run writes a Run_Record to `outputs\run_records\<run_id>.json` and a log to `outputs\logs\<run_id>.log`.

### Smoke commands

Smoke mode runs on the bundled DEMO fixture (`tests/fixtures/demo/`) and writes to `outputs\smoke\`. It checks wiring only. Its outputs are ILLUSTRATIVE and are not evidence.

```powershell
.\.venv\Scripts\python.exe scripts\run_climate_gap.py --smoke   # Objective 1, WHERE
.\.venv\Scripts\python.exe scripts\run_prediction.py --smoke    # Objective 2, WHAT
.\.venv\Scripts\python.exe scripts\run_allocation.py --smoke    # Objective 3, WHAT NEXT
.\.venv\Scripts\python.exe scripts\run_all.py --smoke           # the three above, in order
.\.venv\Scripts\python.exe -m pytest -q                         # full test suite
```

### Full reproduction commands

Full runs need the ingested data under `data/raw/` and `data/processed/` (not in Git). Parameters come from `configs\climate_gap.yaml`, `configs\prediction.yaml` and `configs\allocation.yaml`. Run the objectives in this order (Objective 3 uses Objective 1 inputs).

```powershell
.\.venv\Scripts\python.exe scripts\run_climate_gap.py   # outputs\climate_gap\
.\.venv\Scripts\python.exe scripts\run_prediction.py    # outputs\prediction\
.\.venv\Scripts\python.exe scripts\run_allocation.py    # outputs\allocation\
.\.venv\Scripts\python.exe scripts\run_all.py           # the three above, in order
```

Run ids of the current full runs: climate gap `e0b397f5-4348-4690-a75d-febd0a0047f4`, prediction `c571455a-f914-417c-9e20-2c5f2f140df3`, allocation `e82d1048-5f46-45f4-af74-01448247075b` (see `docs/RESEARCH_CONTRIBUTIONS.md`).

### Supporting commands

```powershell
.\.venv\Scripts\python.exe scripts\run_audit.py              # M0 audit, writes docs\m0_audit.md
.\.venv\Scripts\python.exe scripts\run_ingest.py             # all ingest stages; --only g2f soil nass regions weather projection; --smoke
.\.venv\Scripts\python.exe scripts\build_data_inventory.py   # outputs\data_inventory.json
.\.venv\Scripts\python.exe scripts\build_exports_index.py    # figures, tables and outputs\exports_index.json (--force regenerates)
```

Static Showcase fallback (task 14.5, used while `npm run build` is blocked, see D-023 and D-024): fill `web\public\data\` first, then build the page. The output `outputs\static_fallback\index.html` opens from disk, needs no network and is git-ignored.

```powershell
.\.venv\Scripts\python.exe scripts\build_showcase_data.py    # web\public\data\ from cleared exports
.\.venv\Scripts\python.exe scripts\build_static_fallback.py  # outputs\static_fallback\index.html
```

Interactive Showcase (task 14.3, M5; a public research prototype of static, precomputed files with no server code; county polygons are provided). Needs Node.js and a filled `web\public\data\` (command above):

```powershell
cd web
npm install        # exact pinned versions from package-lock.json
npm run build      # typecheck, then production build into web\dist
npm run preview    # serves web\dist at http://localhost:4173
npm run dev        # alternative: dev server with hot reload
```

Showcase checks (tasks 14.4 and 16.7, Req 18.7, 18.9, 18.10, 23.15). Playwright with axe-core drives the four pages at 1280 and 375 px (1440 px for layout checks) in the installed Microsoft Edge (no browser download). Checks: console, page and HTTP errors; external requests only to the two CARTO hosts (`basemaps.cartocdn.com`, `tiles.basemaps.cartocdn.com`), anything else fails; WCAG 2.1 A and AA violations; horizontal overflow; landing text and limitations at 1280 x 720; map legend range against the exported data; stat cards, takeaways and metrics shown on more than one page against the exports; budget control limited to precomputed levels; InfoTips by click, focus and Escape, with every key in the Glossary; missing data per route; basemap failure (CARTO hosts blocked, notice shown, county shapes still drawn); no ROI or dollar text; map attribution. The default run is offline: a fixture (`web\e2e\helpers\cartoStub.ts`) answers the two CARTO hosts with a minimal local style and blank tiles, so no request leaves the machine and `npm run check` needs no internet (M5e, Req 26.8).

```powershell
cd web
npm install        # first time only; exact pins, includes @playwright/test and @axe-core/playwright
npm run check      # npm run build, then the Playwright suite; exits non-zero on any failed check
npm run test:e2e   # suite only; needs a current web\dist (run npm run build first)
```

The suite starts its own preview server on `127.0.0.1:4173` (set `SHOWCASE_PORT` to use another port) and stops it afterward, so nothing else may be listening on that port. Reports and traces go to `web\test-results` and `web\playwright-report`, both git-ignored. If Edge is not installed, run `npx playwright install chromium` and change `channel` in `web\playwright.config.ts`.

Showcase refinement (task 22, M5e, Req 26). Presentation and test work only: no export, model or analysis changed.

- **Trial Planner tabs.** The Planner opens with the hero, opener, controls and KPI strip, then five tabs: Ranked locations, Coverage gain, Hypothetical costs, Past seasons and Table and download (WAI-ARIA tabs with a sticky list, arrow keys, Home and End). The active tab is kept in the hash (`#/planner?tab=past`; an unknown value opens the first tab). Each tab is at most 3,500 px tall at 1440 px, and the check fails above that with no tolerance.
- **Map defaults.** The baseline map opens on coverage distance. Gap score stays selectable and then shows a note (most analysis counties score 0 because a trial site in a matched climate already covers them; the counts are computed from the exports) and a separate "0 = covered" legend swatch with its count. At 375 px every map frame is `max(420px, 60svh)`, the map opens on the central states (it fills the frame height, and "Reset view" or a state choice shows the rest), the legend is a collapsed disclosure and the attribution is a collapsed (i) button. Wide tables become stacked cards below 768 px, and Overview and Variety Prediction stay under 4,000 px at 1440 px.
- **Offline default run.** Every Playwright test routes `basemaps.cartocdn.com` and `tiles.basemaps.cartocdn.com` to the local stub; any other external host fails the test. The basemap-failure tests add their own `route.abort()` for those hosts, which takes precedence over the stub.
- **Opt-in live check.** `npm run test:e2e:live` sets `LIVE_CARTO=1` and runs only `web\e2e\live-carto.spec.ts` against the real CARTO style and tiles (attribution, tile failure, style failure). It needs internet and a current `web\dist`. Without the variable the file is skipped.
- **Parallel run.** `fullyParallel` is on with about half of the CPU cores as workers (at most 6; set `SHOWCASE_WORKERS` to change). The visual file runs serially.
- **Visual baselines.** `web\e2e\visual.spec.ts` takes full-page screenshots of the four pages at 1440 and 375 px (eight images in `web\e2e\visual.spec.ts-snapshots\`) with the stubbed basemap, reduced motion, animations off and fonts, images and charts settled. A test fails when more than 1 percent of the pixels differ (`maxDiffPixelRatio` in `playwright.config.ts`). The images are platform-specific (Windows, Edge). After an intended visual change run `npm run test:visual:update` (from `web`), look at every changed image, and keep the images together with the change. `npm run test:visual` runs only these checks.

Product features and real-data layers (task 26, M5g, Req 28). Every number is still read from an export; no dollar, ROI or real cost figure exists anywhere.
- **Guided tour.** First visit opens a 4-step tour (map, scenario switch, metric switch, Trial Planner). Skip or Escape closes it; the choice is stored under one localStorage key (`trialshift.tour.v1`). Replay it with "Take the tour" in the footer Help list.
- **FAQ and About.** Closed sections at the bottom of the Overview, reachable from the footer Help list or directly at `#/overview#faq` and `#/overview#about`.
- **Print.** "Print this page" in the footer; a print stylesheet hides navigation, controls, the tour and map chrome and keeps headings, values, evidence labels and limitations.
- **Climate Gap Map.** A fourth colour measure, "Maize production" (mean annual bushels 1995-2014, `county_production.csv`). The county panel shows a climate profile (season climate now, change under SSP245 and SSP585, `county_climate_profile.csv`), "Compare with another county" (search or map click, shareable `compare=` hash query, Remove to clear) and "Download report": a one-page county report as CSV or a print-styled HTML page, built in the browser from the loaded exports. A county outside the analysis says "Not in analysis (outside top 95% of production)".
- **Time horizon.** The Trial Planner is a simulation of a 2041-2060 network. Each candidate county is represented by its projected mid-century climate. The result is not a recommendation for next-season field placement.
- **Trial Planner.** Opens on "How many new trial sites?" (a count of new sites; the greedy, equal-spread and coverage-only strategies are compared at the same number of sites, and exported greedy counts can be chosen). Costs are in the closed "What if costs differ?" toggle and stay hypothetical. Equal spread has values only at counts with an exported row, coverage-only only at some counts and random picks have no count rows, so those show "Not evaluated yet" rather than an interpolated value.
- **New exports.** `outputs/climate_gap/county_climate_profile.csv` and `county_production.csv` with manifests, built by `scripts/build_county_profile_exports.py` and copied to the site by `scripts/build_showcase_data.py`:
```powershell
.\.venv\Scripts\python.exe scripts\build_county_profile_exports.py
.\.venv\Scripts\python.exe scripts\build_showcase_data.py
```
Showcase photographs and visual checks (task 18, M5c, Req 24). Nine photographs (public domain or CC0 only) are served from `web\public\img\` as responsive WebP (640, 1024, 1280 and 1600 px widths). `credits.json` lists author, licence, licence URL and source page for each, and the site footer lists them in a Photo credits block (the full table is in `docs\showcase_methods.md`). The originals are not committed: they live in `web\img-src\` (git-ignored). The M5c cartoon illustrations were removed in M5d; pages use one line-icon set and these photographs.
```powershell
cd web
npm run images     # rebuild web\public\img\* and credits.json from web\img-src\ using scripts\images.manifest.json (needs sharp, a dev dependency)
npm run build      # typecheck and production build
npm run preview -- --host 127.0.0.1 --port 4191   # view the build at http://127.0.0.1:4191/#/overview
npm run dev        # or the dev server with hot reload
```
To swap a photo: put the new original in `web\img-src\`, edit its entry in `web\scripts\images.manifest.json` (`original`, `alt`, `author`, `licence`, `licence_url`, `source_url`; every field is required and the script fails if one is empty), run `npm run images`, then add the new source, author and licence to `docs\IP_REGISTER.md` and the Decision_Log. Use only public-domain, CC0, USDA, Unsplash-licence or Pexels-licence images. The script enforces per-width size limits (80 KB at 640 px, 130 KB at 1024 px, 150 KB at 1280 px and above, 250 KB for the hero at 1600 px).
`web\e2e\images.spec.ts` checks, per route and width: every `<img>` has alt text (or empty alt with `aria-hidden`) and a `credits.json` entry; no image request leaves the local origin; total image weight is under 1.5 MB; photographs have `srcset`, `sizes` and dimensions, and lazy-load below the fold; the Photo credits section lists every image; and every text and icon over a photograph meets WCAG AA contrast, measured against the lightest and darkest pixel behind it (axe runs as well).

The Showcase has four pages (M5d, Req 25), reached by hash links: `#/overview`, `#/map` (Climate Gap Map), `#/prediction` (Variety Prediction) and `#/planner` (Trial Planner). The old hashes `#/where`, `#/select` and `#/next` redirect to `#/map`, `#/prediction` and `#/planner`, and `#/methods` redirects to the "Data and methods" section in the footer of the Overview (`#/overview#data-and-methods`). The full methods, glossary, evidence register, sources, limitations and photo credits live in `docs\showcase_methods.md`; each page keeps a short "How we know" strip and the footer has a "Data and methods" section. The map draws all US counties as outlines (`us_counties.json`; 997 in analysis, the rest near white "Not in analysis (outside top 95% of production)" with a thin grey outline) with state borders (`us_states.json`), both derived from the already downloaded `cb_2021_us_county_20m`.

Viewing commands (from `web`): `npm run build`, then `npm run preview -- --host 127.0.0.1 --port 4191` and open `http://127.0.0.1:4191/#/overview`; or `npm run dev`. Checks: set `SHOWCASE_PORT` (for example 4190) and run `npm run check`; the suite covers the four pages at 1280 and 375 px, with 1440 px layout checks. The same build is published as the static public site (see Status above).

How to view the Showcase (M5b redesign with Tailwind, MapLibre and ECharts):
```powershell
.\.venv\Scripts\python.exe scripts\build_county_boundary_exports.py   # once: county shapes (Census cb_2021_us_county_20m, approved in D-025) joined to the exports
.\.venv\Scripts\python.exe scripts\build_showcase_data.py             # web\public\data\ from cleared exports
cd web
npm run build                                                          # typecheck and production build into web\dist
npm run preview                                                        # http://localhost:4173, or: npm run dev
```
Static file server alternative (no Node server; it needs no native binaries, so it also works with Smart App Control on). The build uses relative paths, so it works from any server root:
```powershell
cd web\dist
..\..\.venv\Scripts\python.exe -m http.server 8080 --bind 127.0.0.1   # then open http://127.0.0.1:8080/
```
Map tiles need an internet connection when you view the site (the test run does not, see above). The county maps use the approved CARTO Positron basemap (OpenStreetMap data, attribution "© OpenStreetMap contributors © CARTO", no API key; D-025). The only external hosts are `basemaps.cartocdn.com` and `tiles.basemaps.cartocdn.com`. Offline, or if CARTO is blocked, each map shows a notice and draws the county shapes on a plain background; everything else works. Fonts, scripts and styles are all local.

Ingest downloads only sources cleared by a Decision_Gate and the storage threshold. G2F record-level data is never exported (see `outputs\prediction\restricted\`, ignored by the export index).
## Repository layout

| Path | Purpose |
|------|---------|
| `configs/` | Versioned assumptions, seeds, scenarios, thresholds, budgets |
| `src/trialshift/` | ingest, features, gap, prediction, allocation, export |
| `scripts/` | CLI entry points |
| `notebooks/` | Optional exploration |
| `tests/` | unit, property, contract, integration, fixtures/demo |
| `data/raw/`, `data/processed/` | Data (ignored by Git except samples) |
| `outputs/` | Metrics, figures, run records, tables |
| `web/` | Optional static Showcase (M5) |
| `docs/` | Methodology, data catalog, limitations, decision log, IP register, trackers |
| `.kiro/specs/trialshift-ai/` | requirements.md, design.md, tasks.md |
| `.kiro/steering/` | Scientific standards, data provenance, scope boundaries, coding conventions |

## Documentation index

- `docs/methodology.md`, `docs/data_catalog.md`, `docs/limitations.md`
- `docs/decision_log.md`, `docs/IP_REGISTER.md`
- `docs/RESEARCH_CONTRIBUTIONS.md`, `docs/TASK_TRACKER.md`
- `FUTURE_RESEARCH_ROADMAP.md` (deferred long-term vision)
