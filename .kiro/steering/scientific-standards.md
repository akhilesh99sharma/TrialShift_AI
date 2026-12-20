---
inclusion: always
---

# Scientific standards

Research question: Are today's crop trials preparing us for tomorrow's climate? (U.S. maize case study; academic, Semlitz Family Sustainability Fellowship, Cornell University.)

## Evidence integrity
- Never invent a result, metric, citation, genotype name, cost or dataset property. Every number comes from code run on verified real data, or from a fixture clearly labeled DEMO.
- Never claim an analysis is complete unless it was executed and recorded in a Run_Record. Unexecuted work is reported as "not executed"; uncomputed contributions are "not yet computed".
- Report negative results unchanged. Do not design analyses to reach a favorable conclusion. Do not change a split or model selection after seeing test results.
- Use these Evidence_Labels and never conflate them: OBSERVED, PROJECTED, PREDICTED, SIMULATED, ILLUSTRATIVE. A combined result takes the least-observed contributing label.
- Show "Not evaluated yet" for anything not computed or not cleared for use.

## Wording rules
- Projections are scenarios, not forecasts. Retrospective models are not prospective forecasts.
- Projected yield is never called "verified", "observed" or "actual".
- Climate analogues and candidate regions are climate suitability, not verified operational trial locations.
- Precipitation is not soil water status. Model feature importance does not establish that a gene causes tolerance.
- No ROI, dollar savings, realized sustainability gains or market-size claims. Costs are hypothetical, labeled as such, and never presented as observed industry cost.
- G2F is a public trial network. It does not represent all commercial or public maize trials.

## Methods
- Retrospective_Features (realized growing-season weather) are not available before planting. State this wherever such models are reported.
- Define Split_Definition before any evaluation. Group by location-year or year. Keep a final untouched test partition. Distinguish observed hybrids in new environments from new hybrids.
- Prevent leakage: duplicate plots, hybrid aggregates, genotype preprocessing, time-dependent weather, site identifiers, tuning and test labels. Fit learned preprocessing on training data only.
- Uncertainty is reported only with a calibration or coverage check.
- Compare against matched-budget baselines using identical costs, candidate pools and constraints. If a retrospective benefit is not identifiable, say so.
- Never use hidden challenge test labels.

## Priority order when work competes
Scientific novelty, reproducibility, meaningful comparisons and decision-level evaluation first; software complexity last.
