# TrialShift AI: final project summary

Date: 2026-12-21. Owner: Akhilesh Sharma, Cornell University (Semlitz Family Sustainability Fellowship). U.S. maize case study. Every number below is from recorded runs; details and run identifiers are in the linked reports.

## 1. Scientific contributions

Central question: how well does the public Genomes to Fields maize network represent projected growing climates, and does better climate coverage give better prediction?

- **Emerging gaps.** Counties beyond the historical climate-distance cutoff held 2.8% of study-area production historically, 7.0% (SSP2-4.5) and 8.1% (SSP5-8.5) under 2041-2060 scenarios with fixed weights. New gaps carry 76.2% of the flagged production share (8.48% of 11.12%).
- **Seasonal definition matters.** The increase is +4.8 points with the original windows but +1.1 with county-year seasons ("window-dependent").
- **Allocation is scenario-dependent.** Greedy plans beat random and stratified plans on climate coverage, but a plan chosen for one pathway loses up to 4.6 points under the other; a single robust plan did not do better.
- **Coverage does not translate cleanly into prediction.** No consistent association between climate distance and prediction error; lower distance in the retrospective study did not consistently give lower error.
- **Model performance depends on validation design.** Neither full model beat ridge on the original split; genomic ridge was lower across ten repeated grouped splits; ridge was best in all three rolling years.
- **Hybrid ranking.** Models did not rank hybrids better than a training-mean baseline, except genotype-only gradient boosting on 2023.
- **Prior-climate selector (retrospective benchmark).** Beat historical placement, random and geographic spread in 10 of 10 seasons under three production-weight periods; only 5-6 of 10 against a last-season rule. Climate coverage only; weight-period discrepancy documented.

All negative and contradictory results are reported unchanged. The analysis plan was a dated internal plan, not a public preregistration; its addenda are disclosed.

## 2. Manuscript and supplementary files (local, gitignored)

- Current: `manuscript/revised/manuscript_revised.pdf` (15 pages) and `.docx`, `.html`; `manuscript/revised/supplementary.pdf` (with Section S11, the selector) and `.docx`.
- Traceability: `manuscript/revised/traceability.csv` (1,139 traced numbers, 0 failures); notes in `manuscript/revised/REVISION_NOTES.md`.
- Previous versions: `manuscript/revised_v1_2026-12-21/` (before the selector supplement) and the original `manuscript/manuscript.pdf`.

## 3. Website

Live at https://akhilesh99sharma.github.io/TrialShift_AI/ from commit 5c3c05c (redesign, corrected planner and benchmark, split-dependent wording from validated exports). Phase 5 work is not on the site and is not intended to be. Local commit cc576e4 (Phase 5) is not pushed; it does not change the site.

## 4. Startup capabilities

| Capability | Status |
|---|---|
| County-level climate-gap and allocation analysis | Demonstrated, public |
| New York pilot: 1,634 agricultural zones from crop field boundaries and soils, labelled by nearby place | Demonstrated, local |
| Constraints, locked sites, backups and plan comparisons | Demonstrated on fictional sites only |
| Offline private planning tool with one-page brief and CSV (`scripts/plan_trials.py`) | Demonstrated on fictional sites only |
| Zone-level weather (Cayuga, Steuben; 240 Daymet cells, 64 MB) | Exploratory pilot. Ranking: county weather gives every zone in a county the same gain, so it cannot order zones within a county; cell weather does (Spearman 0.249 between the two individual rankings). Selection: the county-weather greedy selection stopped after three positive-gain choices; seven more were added by zone ID only for an equal-size comparison with the ten cell-weather choices, and the two sets of ten share no zones. Not a field-precision claim and no claim of better site quality |
| Real coordinator data, interviews, paid pilot | Proposed only; nobody contacted |
| Yield, savings, customer or market results | Not claimed |

## 5. Outstanding limitations

- Monthly GDD approximation; bias direction uncertain and not shared equally across groups.
- County points stand in for fields; Daymet about 1 km and LOCA2 about 6 km; no field-specific precision.
- Yield models use realized season weather (retrospective); one held-out year carries the allocation check.
- Selector production weights included later years; retrospective benchmark, not prospective.
- Weather pilot: the ranking and selection differences are partly by construction. Descriptive follow-up from the existing A12 zone and selection tables: 46 of 243 zones are flagged as too large or heterogeneous for one cell; they hold 1,970 of 3,382 fields and 57.7% of mapped zone area. Four of the ten jointly selected cell-weather zones are flagged, against none of the first ten ranked individually. These counts do not show improved site quality.
- Licences: crop field boundary (CSB) terms not found; NRCS terms page not read; G2F, LOCA2 and NASS terms not fully confirmed.
- Cornell IP review not completed.

## 6. Remaining owner decisions

1. Push cc576e4 and the local weather-pilot commit.
2. Title, author contributions, funding, conflicts, data availability and AI-use statement in the manuscript.
3. Pending methodological decisions D-010, D-012, D-016 to D-021 and D-M1-01.
4. Cornell technology licensing review; licence confirmation for CSB, SSURGO, G2F, LOCA2 and NASS.
5. Whether to extend the weather pilot (full 0.74 GB) after reviewing the two-county result.
6. Permission from the competition organizers before any use of the 2026 archive (not opened).
7. Whether to run the planned private coordinator conversations.

Reports: `docs/revision_phase1_2_summary.md`, `docs/revision_phase3_report.md`, `docs/revision_phase5_report.md`.
