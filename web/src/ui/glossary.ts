/**
 * The single glossary for the Showcase (Req 23.4, 23.5).
 *
 * - Every InfoTip key must exist here; `InfoTip` takes a `GlossaryKey`, so a missing key is a type error,
 *   and the e2e check can iterate `GLOSSARY_KEYS`.
 * - Definitions are static plain-language prose written from docs/methodology.md and the spec glossary.
 *   They never contain result values. Numbers belong to exports and manifests only.
 * - Add a term by adding one entry; the Glossary section on Methods and evidence lists it automatically.
 */
export type GlossaryGroup = "Where to test" | "What to select" | "What to test next" | "Evidence and data";

export interface GlossaryEntry {
  /** Human-readable term as shown to visitors. */
  term: string;
  /** One to three plain sentences. No result values. */
  definition: string;
  group: GlossaryGroup;
}

export const GLOSSARY = {
  coverage_distance: {
    term: "Coverage distance",
    group: "Where to test",
    definition:
      "How far a county's growing-season climate is from the closest climate that field trials have actually sampled. Climate is described by temperature, rainfall and heat accumulation, put on a common scale. A small distance means trials already cover that kind of climate; a large distance means they do not.",
  },
  coverage_threshold: {
    term: "Coverage threshold",
    group: "Where to test",
    definition:
      "The cut-off on coverage distance. It is set from the distances seen in past, real trial data, so it marks what is ordinary for the existing trial network. A county beyond the cut-off counts as under-represented.",
  },
  gap_score: {
    term: "Gap score",
    group: "Where to test",
    definition:
      "A single number for how much a county's climate is missing from today's trials, weighted by how much maize the county grows. It is zero when the county is within the coverage threshold. It grows as the county moves further beyond the threshold and as its share of production rises.",
  },
  production_weight: {
    term: "Production weight",
    group: "Where to test",
    definition:
      "A county's share of total maize grain production over the baseline years, scaled so all counties in the analysis add up to one. It makes a gap in a major growing county count for more than the same gap in a minor one.",
  },
  maize_production: {
    term: "Maize production",
    group: "Where to test",
    definition:
      "The mean annual bushels of corn for grain a county produced over the baseline years that have a published value. Counties without a published value get no colour. It is the raw quantity behind the production weight; it is not a measure of how suitable the county is.",
  },
  candidate_region: {
    term: "Candidate region",
    group: "Where to test",
    definition:
      "A county ranked as a place where a new trial could help close a climate gap. A candidate is a climate suggestion only. Whether a trial could run there in practice has not been assessed.",
  },
  climate_space: {
    term: "Climate space",
    group: "Where to test",
    definition:
      "A chart-friendly view where each trial location and each county is a point placed by its growing-season climate. Points far from any trial point are climates the trials have not covered.",
  },
  covariate_set: {
    term: "Season covariates",
    group: "Where to test",
    definition:
      "The four growing-season climate summaries used to compare places: average daily high temperature, average daily low temperature, total rainfall and an approximate heat accumulation (growing degree days) for the season.",
  },
  gdd: {
    term: "Growing degree days",
    group: "Where to test",
    definition:
      "A running total of warmth that crops can use for growth. Warmer days add more. Here it is approximated from monthly averages rather than daily records.",
  },
  scenario: {
    term: "Scenario",
    group: "Where to test",
    definition:
      "A precomputed view of the climate: the observed recent past, or one of two future pathways. The site only switches between results that were already computed. Nothing is recalculated in your browser.",
  },
  ssp245: {
    term: "SSP245",
    group: "Where to test",
    definition:
      "A middle-of-the-road future pathway used in climate projections, where greenhouse gas emissions are moderate. It is one plausible future, not a prediction of what will happen.",
  },
  ssp585: {
    term: "SSP585",
    group: "Where to test",
    definition:
      "A high-emissions future pathway used in climate projections. It is a stress-test case for climate, not a prediction of what will happen.",
  },
  baseline_period: {
    term: "Baseline period",
    group: "Where to test",
    definition:
      "The stretch of recent past years that both the historical weather data and the climate projections cover. Projected changes are measured against it so the two sources line up.",
  },
  trial_location: {
    term: "Trial location",
    group: "Where to test",
    definition:
      "A place where a public maize field trial was grown. Only aggregate climate summaries per location are shown, never individual plot records.",
  },

  observed_vs_predicted: {
    term: "Observed versus predicted",
    group: "What to select",
    definition:
      "A comparison of what was measured in the field with what a model estimated for the same plots. Points near the diagonal line mean the model was close.",
  },
  prediction_task: {
    term: "Prediction task",
    group: "What to select",
    definition:
      "One named question a model is tested on, for example estimating yield for known hybrids in environments the model has not seen.",
  },
  holdout: {
    term: "Holdout",
    group: "What to select",
    definition:
      "Data kept out of training and tuning, such as a whole later year, and used only to score the models. It shows how a model behaves on conditions it has not learned from.",
  },
  split_definition: {
    term: "Split definition",
    group: "What to select",
    definition:
      "The written record of which groups of data went to training, tuning and testing, fixed before any model was scored so results cannot be steered.",
  },
  baseline: {
    term: "Baseline",
    group: "What to select",
    definition:
      "A simple reference method that a new method has to beat to be worth using, for example predicting the average. Reporting it shows whether the more complex model adds anything.",
  },
  mae: {
    term: "MAE (mean absolute error)",
    group: "What to select",
    definition:
      "The average size of the model's misses, ignoring direction. Lower is better. It is in the same unit as the quantity predicted.",
  },
  rmse: {
    term: "RMSE (root mean squared error)",
    group: "What to select",
    definition:
      "Like MAE, but large misses count extra. Lower is better. When RMSE is much larger than MAE, a few big errors are present.",
  },
  r2: {
    term: "R-squared",
    group: "What to select",
    definition:
      "The share of the variation in the measured values that the model accounts for. Higher is better. It can be below zero when a model does worse than simply predicting the average.",
  },
  spearman: {
    term: "Spearman rank correlation",
    group: "What to select",
    definition:
      "How well the model puts hybrids in the right order from best to worst, regardless of exact values. One means a perfect ordering, zero means no relation.",
  },
  top_k: {
    term: "Top-k overlap",
    group: "What to select",
    definition:
      "Of the k best hybrids according to the measurements, the share that the model also puts in its own top k. It matters when the aim is choosing a short list.",
  },
  conformal_interval: {
    term: "Conformal interval",
    group: "What to select",
    definition:
      "A range around a prediction built from the model's past errors on held-out data, so that it is meant to contain the true value at a stated rate. A narrower interval means more precise, and its observed coverage is checked, not assumed.",
  },
  calibration: {
    term: "Calibration",
    group: "What to select",
    definition:
      "Whether stated uncertainty can be trusted: when intervals are said to contain the truth a given share of the time, they do so about that often in held-out data.",
  },
  retrospective: {
    term: "Retrospective",
    group: "What to select",
    definition:
      "An evaluation done after the season using weather that had already happened. It shows what a method could have done in past data. It does not claim the method can be used before planting.",
  },
  retrospective_features: {
    term: "Retrospective features",
    group: "What to select",
    definition:
      "Climate inputs computed from the weather that actually occurred during the growing season. They are not known before planting, so models using them are judged as retrospective studies.",
  },

  allocation: {
    term: "Allocation",
    group: "What to test next",
    definition:
      "Choosing which candidate counties to add trials in, given a limited budget, so that the chosen set closes as much of the climate gap as possible.",
  },
  greedy_allocation: {
    term: "Greedy allocation",
    group: "What to test next",
    definition:
      "A step-by-step selection that, at each step, picks the county that closes the most remaining gap per unit of assumed cost, until the budget is used. It is simple and fast, and not guaranteed to be the best possible set.",
  },
  random_baseline: {
    term: "Random baseline",
    group: "What to test next",
    definition:
      "A comparison where counties are picked at random under the same budget, repeated many times. The shaded band shows the range of outcomes luck alone would give.",
  },
  stratified_baseline: {
    term: "Stratified baseline",
    group: "What to test next",
    definition:
      "A comparison that spreads picks evenly across regions or climate groups instead of targeting gaps, under the same budget.",
  },
  coverage_only_baseline: {
    term: "Coverage-only baseline",
    group: "What to test next",
    definition:
      "A comparison that targets under-covered climates but ignores how much maize each county produces.",
  },
  budget: {
    term: "Budget",
    group: "What to test next",
    definition:
      "The limit on how much testing can be added, expressed in the same relative units as the cost assumptions. It is a modelling input, not a real funding amount.",
  },
  new_trial_site: {
    term: "New trial site",
    group: "What to test next",
    definition:
      "One additional county chosen to host new trials. In the default Planner view every new site counts the same, so the choice is a plain count of sites and no cost is assumed. Costs only appear in the optional what-if view, where they are hypothetical.",
  },
  hypothetical_cost: {
    term: "Hypothetical cost",
    group: "What to test next",
    definition:
      "A made-up cost assumption used only to compare strategies. Costs are labelled hypothetical because no real trial costs were collected.",
  },
  decision_unit: {
    term: "Decision unit",
    group: "What to test next",
    definition:
      "The thing being chosen. Here it is a county centre paired with one projected season.",
  },

  models_agreeing: {
    term: "Climate models agreeing",
    group: "What to select",
    definition:
      "How many of the climate models in the projection place a county beyond the coverage threshold. A county that all models flag is a firmer candidate than one that only a single model flags.",
  },
  marginal_gain: {
    term: "Marginal gain",
    group: "What to test next",
    definition:
      "How much extra climate coverage one more county adds at the step it is chosen, given the counties already chosen. Gains usually shrink as the list grows.",
  },
  coverage_fraction: {
    term: "Coverage closed",
    group: "What to test next",
    definition:
      "The share of today's weighted climate distance to the existing trials that a set of new counties removes. Zero means no change; larger means more of the climate gap is covered.",
  },

  evidence_label: {
    term: "Evidence label",
    group: "Evidence and data",
    definition:
      "A tag on every result saying what kind of evidence it is: observed, projected, predicted, simulated or illustrative. When results are combined, the least-observed kind wins, so a label never overstates how real a number is.",
  },
  observed: {
    term: "OBSERVED",
    group: "Evidence and data",
    definition: "Measured values from real data, such as past weather and recorded trial results.",
  },
  projected: {
    term: "PROJECTED",
    group: "Evidence and data",
    definition: "Values from climate model projections of a future scenario. They describe a possible future, not a certain one.",
  },
  predicted: {
    term: "PREDICTED",
    group: "Evidence and data",
    definition: "Values estimated by a statistical or machine-learning model rather than measured.",
  },
  simulated: {
    term: "SIMULATED",
    group: "Evidence and data",
    definition: "Values produced by running a computer experiment under stated assumptions, such as a trial-allocation run.",
  },
  illustrative: {
    term: "ILLUSTRATIVE",
    group: "Evidence and data",
    definition: "Example values made up to show how something looks. They carry no research result.",
  },
  not_evaluated: {
    term: "Not evaluated yet",
    group: "Evidence and data",
    definition:
      "Shown when a result has not been computed or its file is missing. The site never fills the gap with an invented value.",
  },
  provenance: {
    term: "Provenance",
    group: "Evidence and data",
    definition:
      "Where a result came from: the data source, the run that produced it, when it was produced, and what to keep in mind when reading it.",
  },
  manifest: {
    term: "Manifest",
    group: "Evidence and data",
    definition:
      "A small file that travels with every exported result and records its evidence label, source, units, scenario, period, assumptions and limitations.",
  },
  run_id: {
    term: "Run ID",
    group: "Evidence and data",
    definition: "A unique code for one execution of the analysis, so any figure can be traced to the exact run that made it.",
  },
  daymet: {
    term: "Daymet",
    group: "Evidence and data",
    definition: "A gridded daily weather dataset of North America built from station measurements. It supplies the historical weather in this project.",
  },
  loca2: {
    term: "LOCA2",
    group: "Evidence and data",
    definition: "A set of climate-model projections downscaled to a fine grid across North America. It supplies the future scenarios in this project.",
  },
  nass: {
    term: "USDA NASS",
    group: "Evidence and data",
    definition: "The U.S. Department of Agriculture's statistics service. Its county records of maize grain production give each county's production weight.",
  },
  g2f: {
    term: "Genomes to Fields (G2F)",
    group: "Evidence and data",
    definition:
      "A public, multi-site maize field-trial network. It does not represent all commercial or public trials. Only aggregates are used here, never record-level data.",
  },
  research_project: {
    term: "Research project",
    group: "Evidence and data",
    definition:
      "This site presents academic research on a U.S. maize case study. It is not a commercial service and offers no advice for real planting or investment decisions.",
  },
} as const satisfies Record<string, GlossaryEntry>;

export type GlossaryKey = keyof typeof GLOSSARY;

export const GLOSSARY_KEYS = Object.keys(GLOSSARY) as GlossaryKey[];

export function isGlossaryKey(key: string): key is GlossaryKey {
  return Object.prototype.hasOwnProperty.call(GLOSSARY, key);
}

export function glossaryEntry(key: GlossaryKey): GlossaryEntry {
  return GLOSSARY[key];
}
