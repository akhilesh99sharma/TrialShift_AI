# Phase 5 report: advanced site selection and private planning pilot

Date: 2026-12-21. Scope: task 21 (21.1 to 21.6), Requirements 40 to 48. Region: the 15 New York study counties. Phase 5 is a proposal and a working prototype. It makes no yield claim, no customer claim, no savings claim and no market claim.

## 1. Data evaluated

Full detail is in `docs/phase5_data_evaluation.md`. Four public sources were read from their primary pages, 4.856 GB of the 5 GB limit (D-053):

| Source | Release used | Terms found |
|---|---|---|
| USDA NASS Cropland Data Layer | 2022 and 2023, New York file | Public domain, quoted from the 2023 metadata |
| USDA NASS Crop Sequence Boundaries (CSB) | 2016-2023 | **No licence or terms text found** on the NASS pages or in the metadata |
| NRCS SSURGO | 15 survey areas, 2026 | **NRCS pages were blocked (HTTP 403).** Terms come from the metadata inside each download: "public information", acknowledge NRCS |
| Census Places and 1:500,000 boundaries | 2026 gazetteer, 2021 boundaries | Federal work; the terms page was not located |

Licence gaps are open: CSB terms are unconfirmed and the NRCS terms page was never read. CSB fields are estimated boundaries from satellite data. They show neither ownership, permission nor availability.

## 2. Pilot summary (15 counties, 2023 unless stated)

| Measure | Value |
|---|---|
| Cropland (CDL 2023) | 7,802 km2 |
| Corn (CDL 2023) | 2,812 km2 |
| CSB fields | 150,256 (8,271 km2) |
| Fields with corn as majority crop in 4 or more of 8 years (2016-2023) | 47,279 (3,281 km2) |
| Fields never in corn | 48,976 |
| Median distance, corn field to the nearest Census place boundary | 3.2 km across counties (range 2.1 to 5.8) |

Source file: `data/processed/phase5_ny/pilot_summary.csv` (not tracked).

## 3. Zones (run ceacbaca)

- 47,279 eligible corn fields. 122 water, urban or non-soil fields were excluded. 44 fields have unknown soil and are marked "needs review".
- 1,634 zones of at least 40 ha of contiguous usable land. 30,454 fields (170,897 ha) sit in components too small to form a zone and are not in any zone.
- Each zone keeps its own identity: soil class, county, and a place label by distance to a Census place boundary. Five zones, all in county 36101, have "no useful nearby place" (more than 15 km) rather than an invented pin.
- **Climate-tie caveat.** Every field takes its county's Daymet point, so climate cannot separate fields inside a county. Each county has exactly one climate class, and 11 of the 15 counties fall into one shared class at the 0.5 SD tolerance. A zone's difference from its neighbours therefore comes from soil and land, not weather.
- **Pending, needs approval:** field-level Daymet (about 1 km cells) downloads. Until then the climate of every zone is county-level only ("County analysis only. Local conditions have not been evaluated.").
- Failed run: d432945f (KeyError on the gazetteer column `INTPTLONG`). It was superseded by ceacbaca.

## 4. Portfolio demo on fictional sites (run a31f5b44)

Fictional_Fixture: 16 invented sites, 40 invented target conditions, 2 existing trials. Budget 14 hypothetical cost units, rainfed drought target, cutoff 2026-12-31.

- Hard constraints are checked first and separately from ranking. FX-011 fails (host said no). FX-013, FX-014 and FX-016 need review (blank or late approval, unknown maturity or crew). FX-015 fails (irrigated) and FX-007 fails (suits heat only, not a drought site).
- Plan: 2 locked sites (FX-001, FX-002) plus 4 added (FX-003, FX-012, FX-010, FX-008), cost 13 of 14. Gain vs the locked network: 0.684 (drop in production-weighted standardized climate distance).
- Comparisons: matched random mean 0.597 (5th to 95th percentile 0.428 to 0.675); geographic spread 0.663.
- **The coordinator plan scores higher (0.743) but is flagged for a constraint failure:** it contains FX-007, which does not suit a rainfed drought target. A higher gain does not make an infeasible plan usable.
- Backups recompute the plan from scratch after one site is lost.

## 5. Prior-climate selector (A11, run d3ae6417)

- Pre-registered as A11 (D-056, analysis plan section 6 addendum, 2026-12-21) before it ran. It sees only seasons Y-10 to Y-1 and is scored on season Y, for 2014 to 2023. It is out-of-sample and kept apart from the in-sample A9 horizon table.
- Rule: supported if it beats historical placement and the matched-random median in at least 7 of 10 seasons. Result: **10/10 vs historical G2F trial placement and 10/10 vs matched random** (also 10/10 vs geographic spread). Mean distance 0.397 vs 0.621 (historical) and 0.468 (random median).
- **Only 6/10 vs the last-season selector** (0.401 mean), so it is not better than simply using last season's climate.
- It measures **climate coverage only, not yield**. No yield model was fitted.
- **Limitation:** historical G2F trial placement was never designed to cover target climate, so beating it is a low bar. It is a fair statement of how past placement scores on this metric, not a criticism of G2F.
- Verdict under the pre-registered rule: supported. Whether to mention it in the manuscript is an owner decision.

## 6. Private planning tool (task 21.5, run outside the repo)

`scripts/plan_trials.py` with `src/trialshift/siteselect/private_tool.py`. Offline, local, no network.

- Import: a CSV with the 13 template fields (`templates/private_planning/sites_template.csv`, documented in its README). Optional: climate, targets, existing trials, current plan, multi-season weather, yield, genotypes (yield and genotype files are recognised but not used).
- Validation: location format and ranges, units (hectares, not acres), seasons, yes/no fields, duplicate IDs. Each error names the site and the column.
- Controls: season, target (current market, heat near flowering, future scenario), budget, locks, revocations. Mandatory sites come first. A conflict is reported as "infeasible", with the reason.
- Output: three plans side by side (Current plan, Proposed plan, Backup): cost, crew travel, conditions gained or lost, weather sensitivity over past seasons, what is still to verify, and loss of any one site. The top choice is explained from computed numbers only.
- Export: one-page printable HTML brief and a CSV. Decisions and reasons go to a local JSON-lines log.
- Privacy: inputs, outputs and the log live under `TRIALSHIFT_PRIVATE_DIR` (default `%USERPROFILE%\TrialShift_private`). A private directory inside the repo is refused, every write is checked, and exact locations appear only in the private CSV. They never appear in the brief, the log, console output or any link.
- Every output about the example says FICTIONAL.
- Demo (fictional example, budget 14): proposed FX-001, FX-002 (locked), FX-003, FX-012, FX-007, FX-010, FX-009; backup if FX-003 is lost swaps in FX-006. On the "current market" target FX-007 passes (the drought rule does not apply), so the demo differs from section 4.
- Tests: 14 in `tests/unit/test_private_tool.py` (same-cell climate, station never confirmed, locks, revocation, no-budget, missing-data and no-feasible messages, traceability, nothing written in the repo).

## 7. Demonstrated and proposed

| Feature | Status |
|---|---|
| County aggregate analysis and horizon table (A9, in-sample) | DEMONSTRATED |
| Field zones for 15 NY counties, labels by place boundary | DEMONSTRATED |
| Hard constraints, locks, backups, comparisons on fictional sites | DEMONSTRATED |
| Prior-climate selector backtest, 10 seasons, climate coverage only | DEMONSTRATED |
| Offline private tool, brief and CSV, on fictional data | DEMONSTRATED |
| Field-level Daymet climate per zone | PROPOSED (needs approval) |
| Zone selection in the public county profile | PROPOSED |
| Real coordinator data or a real pilot | PROPOSED (needs permissions and approvals) |
| Harvest comparison of expected vs observed conditions (Requirement 47.6) | PROPOSED |
| Yield or genotype use in ranking | PROPOSED |
| Integration with an existing trial system | PROPOSED |
| Any yield, savings, customer or market result | NOT CLAIMED |

## 8. Business-test plan (proposal; SITE_AND_STARTUP_PLAN section 4)

Nobody has been contacted. The main user and the budget owner are hypotheses to test, not findings.

| Weeks | Action | Criterion to continue |
|---|---|---|
| 1-2 | Interview 6-10 trial managers, with permission, asking them to reconstruct last season's choice and last site cancellation | Several describe the same frequent, expensive decision and name the budget owner |
| 3-4 | With permission, recreate one past plan from a spreadsheet, historical weather and the usable candidate fields | A coordinator finds a useful trade-off or rejects a site for a reason that becomes a constraint |
| 5-8 | Side-by-side exercise: existing plan vs a budget-matched alternative, plus a simulated host loss | The manager can verify options, explain a change and name a viable backup |
| After approvals | One fixed-fee network review for one crop, region and season | A decision maker agrees to a paid pilot |

Measures to record: staff hours and the share of suggestions judged feasible. PhenomeOne and Doriane are existing tools to integrate with, and no unique position is claimed. Savings are not promised until customer costs are measured. Deferred: grower marketplace, automated host outreach, multi-crop expansion, standalone assistant. Cornell's Corn Grain Variety Testing Program is only a possible source of interviews, participation unverified. Every commercial step beyond preparation waits for Cornell IP review and owner approval.

## 9. Separation from the academic study

The manuscript's results come from the Phase 1 to 3 analyses on G2F data and are unchanged. Phase 5 adds no refit, no new yield result and no manuscript text. The selector backtest (A11) is out-of-sample and separate from the in-sample A9 table. Pilot evidence, plans and any partner data stay in the private directory. Nothing under `web/public` changed. The private tool is a planning prototype, not a research result.

## 10. Run IDs

| Run | What | State |
|---|---|---|
| a9c487da | Phase 3 analysis plan, including the A11 addendum | used as the plan of record |
| d432945f | zones, first attempt | **failed** (KeyError `INTPTLONG`), superseded by ceacbaca |
| ceacbaca | zones, labels, 15 NY counties | completed |
| a31f5b44 | portfolio demo on Fictional_Fixture (DEMO) | completed |
| d3ae6417 | prior-climate selector A11 | completed |
| (none) | private-tool demo | not a registered run: it writes only to the private directory |

Earlier failed or superseded runs of Phases 3 and 4 (for example 4f90eeb8, d8497dca, ca16644c) are described in `docs/revision_phase3_report.md`.

## 11. Open owner decisions

1. Field-level Daymet downloads for the pilot zones.
2. CSB licence confirmation with NASS (and a read of the NRCS terms page).
3. Interviews with named participants, and who may be named.
4. Cornell IP review before any commercial step.
5. Whether to mention the selector result in the manuscript, given it beats historical placement 10/10 but the last-season selector only 6/10, and measures climate coverage, not yield.
6. Whether to accept real private data. That needs access, retention, deletion, reuse and export permissions agreed and recorded first (Requirement 47.9).

## 12. Regression fixed during this job

`tests/unit/test_equal_cost_props.py::test_property7` failed on a Hypothesis case with distances near 9e15. At that size one float64 step is 0.5 to 1, so a fixed 1e-12 slack on "5th percentile <= mean <= 95th percentile" and on prefix gains was below rounding noise. This was a test tolerance problem. The test now uses 1e-12 scaled by the largest distance. No allocation code changed, so published results are unaffected.

## 13. Closeout: A11 production-weight discrepancy (2026-12-21)

**What happened.** `selector.season_tables` calls `gap.inputs.load_real` with 1995-2023 to get county weather. The same year range also sets the NASS mean production used as weights. The recorded A11 run (d3ae6417) therefore weighted counties by **1995-2023** production, not the **1995-2014** weights of the original climate-gap and allocation runs. All 997 weights differ. The A11 addendum did not state the weight period. The run and its outputs are kept unchanged.

**Consequence for interpretation.** The selector sees only seasons Y-10 to Y-1 of weather, but in early folds the production weights include years after Y. A11 is a retrospective benchmark against a fixed target, not a full recreation of information available before planting. It should not be described as prospective.

**Sensitivity check.** The owner's verification script (`audit_a11_weights.py`, exploratory, reuses project code, no model fits) was rerun once and reproduced the supplied output with 0 differing lines. It first confirms the recorded selections and scores in all 10 seasons. Mean weighted climate distance (lower is better):

| Weight years | Selector | Historical placement | Random median | Last-season selector | Wins vs last season |
|---|---:|---:|---:|---:|---:|
| 1995-2023 (as run) | 0.39687 | 0.62076 | 0.46775 | 0.40093 | 6/10 |
| 1995-2014 (original weights) | 0.39604 | 0.61952 | 0.46708 | 0.40075 | 5/10 |
| 1995-2013 (before evaluation) | 0.39466 | 0.61940 | 0.46713 | 0.39955 | 6/10 |

All three settings win 10/10 against historical placement, matched random and geographic spread. The comparison with a last-season rule is not robust: 5 or 6 of 10, depending on the weights. County identity is sensitive: in 2014 only 13 of 24 selected counties are retained when the weights use 1995-2013 production. Aggregate coverage and site identity are different outcomes. This is a sensitivity check, not independent validation, and it is not pre-registered.

**Fixed design features, stated for any later use.** The 997-county sampling frame and the realized annual G2F trial counts (k per season) are held fixed. Trial weather starts at each trial's planting date, whereas county weather uses a common May to September calendar. Historical placement is a descriptive reference; G2F did not place trials for this metric.

**Code change.** `season_tables` gains an optional `weight_years` argument and `production_weights(root, years)` (default unchanged, so the recorded run reproduces). `tests/unit/test_siteselect_weight_period.py` keeps the weight period separate from the weather period.

**For the manuscript supplement (approved for later).** Use a separate versioned table with the weight period stated, report all comparators, and claim no yield, ranking, feasibility or superiority over a one-year rule.

## 14. Field-level weather: feasibility estimate only (2026-12-21, nothing downloaded)

Approved for feasibility assessment only. Two contrasting pilot counties: Cayuga (36011, 148 zones, mean available water storage near the middle of the pilot range) and Steuben (36101, 95 zones, the lowest available water storage in the pilot, 11.6 cm).

| County | Eligible corn fields | Unique Daymet 1 km cells (field representative points) |
|---|---:|---:|
| Cayuga (36011) | 4,649 | 1,269 |
| Steuben (36101) | 4,653 | 1,459 |
| Total | 9,302 | 2,728 |

- Cell count: field representative points projected to the Daymet Lambert conformal conic grid and binned at 1 km. This is a lower bound for full field coverage; a polygon spanning two cells counts once. The two counties do not touch, so the cells do not overlap.
- Download size: the project's existing Daymet single-pixel files (997 county points, 1995-2023 daily tmax, tmin, prcp) average 269,620 bytes each (265,546 to 272,357). 2,728 cells x 269,620 B is about 0.74 GB, under the 5 GB storage threshold. Requests: 2,728 single-pixel calls with the same anonymous API as the earlier 1,216-point pull.
- Processing: the existing monthly aggregation and covariate code applies per cell, with no model fits. Expected run time is dominated by the downloads (about 1 to 2 s per request, so roughly 45 to 90 minutes).
- Planned test after separate approval: whether 1 km historical climate changes zone clusters, shortlists or expected stress exposure relative to county weather (stable-cluster and shortlist overlap). No interpolation to field precision; LOCA2 projections stay at about 6 km.
- Status: **not downloaded**. A download needs a separate owner approval.

## 15. Coordinator interviews: planning only (2026-12-21)

Approved for planning only. Nobody is contacted, no participant is identified publicly, and no farm location is requested. Three private conversations are planned, each using only the fictional plan: a public corn trial coordinator, a regional seed company manager and a field operations lead. Questions: the last site loss and how it was replaced; which constraints are fixed; which decisions took the most time; what would make a replacement unacceptable. The protocol, consent and privacy notes are in `docs/coordinator_pilot_protocol.md`. Notes would stay in the private directory, never in the repository.

## 16. 2026 G2F competition archive

The local archive `2026_G2F_GxE_Prediction_Competition_Data-*.zip` (462 MB) is kept separate from the original research pipeline and is ignored by git (`/2026_G2F_GxE_Prediction_Competition_Data*.zip` in `.gitignore`). It was not opened or ingested. No new model was trained and no excluded 2024 label was read. Use for an independent paper or product needs the organizers' permission first.

## 17. Weather pilot (Cayuga, Steuben) (2026-12-21)

Owner-approved pilot (D-058), pre-registered as addendum A12 in the analysis plan before any download. Run `f2c775e3-c98e-4aed-92fb-66436839b571-cc576e4-dirty`. Exploratory: no yield claim, no field-level precision.

**Data.** 243 zones (148 touching Cayuga, 95 in Steuben; 3,382 fields, all matched to their zone). One representative point per zone (inside a field for 243 of 243), 240 unique Daymet cells. None was in the existing cache (1,216 county and trial files), so 240 files were downloaded: 64,464,998 bytes (64.5 MB of the 100 MB limit), files under `data/raw/daymet_cells/`, sha256 in `outputs/raw_checksums.json`. The cell route reproduces the county pipeline on a county file to 4e-15. The full 0.74 GB download was not made.

**Flagged zones ("too large or heterogeneous for one cell": fields in more than 4 cells or more than 5 km apart).** 46 of 243 (27 Cayuga, 18 Steuben, 1 Onondaga-dominant zone): Z-C1-awsL-well-0003, Z-C1-awsL-well-0090, Z-C1-awsL-well-0101, Z-C1-awsM-well-0012, Z-C1-awsM-well-0014, Z-C1-awsM-well-0022, Z-C1-awsM-well-0025, Z-C1-awsM-well-0032, Z-C1-awsM-well-0035, Z-C1-awsM-well-0057, Z-C1-awsM-well-0282, Z-C1-awsM-well-0291, Z-C1-awsM-well-0296, Z-C1-awsM-well-0305, Z-C1-awsM-well-0322, Z-C1-awsM-well-0324, Z-C1-awsM-well-0328, Z-C1-awsM-well-0333, Z-C1-awsM-well-0336, Z-C1-awsM-well-0337, Z-C1-awsM-well-0339, Z-C1-awsM-well-0341, Z-C1-awsM-well-0344, Z-C1-awsM-well-0345, Z-C1-awsM-well-0352, Z-C1-awsM-well-0353, Z-C1-awsM-well-0355, Z-C1-awsM-well-0592, Z-C4-awsH-poor-0001, Z-C4-awsH-poor-0004, Z-C4-awsH-poor-0005, Z-C4-awsL-well-0001, Z-C4-awsL-well-0005, Z-C4-awsL-well-0022, Z-C4-awsL-well-0024, Z-C4-awsL-well-0027, Z-C4-awsL-well-0029, Z-C4-awsL-well-0031, Z-C4-awsL-well-0032, Z-C4-awsL-well-0035, Z-C4-awsL-well-0036, Z-C4-awsL-well-0037, Z-C4-awsL-well-0046, Z-C4-awsL-well-0063, Z-C4-awsM-poor-0001, Z-C4-awsM-well-0001. The largest zone spans 119 cells and 18 km. For these zones one cell is a weak stand-in.

**Climate grouping.** County scenario: 3 classes over the 3 counties that hold the zones' fields. Cell scenario: 1 class (single linkage at 0.5 SD chains the 240 cells together). 99 of 243 zones (40.7 percent) change class under the majority-mapping rule in A12. The cell-minus-county mean covariates differ by 0.5 C (tmax, tmin), 22 mm (precipitation) and 67 (GDD, monthly-sum approximation) on average per zone, at most 2.1 C, 81 mm and 317.

**Candidate ranking (997 targets, 1995-2014 weights, existing network as base).** Spearman 0.25. Top-10 overlap 0 of 10 and top-20 overlap 0 of 20 (expected 0.04 and 0.89 if the county ties were broken at random). County climate gives only 3 distinct gain values for 243 zones, cell climate 240.

**Selection (unit costs).** k = 5: 0 shared zones; the cell-picked set has gain 0.00510 and the county-picked set 0.00197 when both are scored under cell climate (change -0.00313). k = 10: 0 shared zones; 0.00609 against 0.00197 (change -0.00412). The county selection stops at 3 zones because the other zones add no gain at county level. Padding it to k by zone ID still gives 0 shared zones.

**Verdict (A12 rule, fixed beforehand): finer weather matters.** All three parts of the rule hold (Spearman below 0.9, top-10 overlap at most 7, k = 10 overlap at most 7). The result is large partly by construction: county climate cannot tell zones of one county apart, so county ranks are tied and the zone-level choice among tied zones is arbitrary. The pilot shows that a county point cannot place zones inside a county. It does not show that cell-level weather would pick better yielding sites.

**Caveats.** Daymet is about 1 km. A single cell does not represent a whole large zone (see the flags). LOCA2 projections stay at about 6 km, so projected climate is not field-specific. County and cell files come from the same Daymet product. Two counties only; one representative point per zone; zone membership of fields is by overlap with the zone footprint. The exports carry no field coordinates and no cell grid indices (cells are labelled cell_001 to cell_240).

**Files.** `outputs/revision/f2c775e3-c98e-4aed-92fb-66436839b571-cc576e4-dirty/`: `pilot_cells_summary.csv`, `zone_weather_comparison.csv`, `ranking_comparison.json`, `selection_comparison.csv`, `weather_pilot_checks.json`. Code: `src/trialshift/siteselect/weather_pilot.py`, `scripts/phase5_weather_pilot.py`, `scripts/phase5_weather_pilot_analyze.py`; test `tests/unit/test_weather_pilot.py`; parameters in `configs/revision.yaml` under `phase5.weather_pilot`.
