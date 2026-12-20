// Overview: the startup-style landing page (Req 23, 24, 25). Every number is read from an export; prose carries none.
import { useState, type ReactNode } from "react";
import { SLUG, useCovBudget, useModelComparison, useSummary } from "../data/exports";
import type { EvidenceType, Manifest } from "../data/loadExport";
import { csvContract, jsonContract, useSlice } from "../data/useSlice";
import {
  Band,
  HowWeKnow,
  IconChart,
  IconLayers,
  IconMap,
  IconTarget,
  KpiStrip,
  MapPanel,
  Panel,
  ProblemCards,
  SectionTabs,
  ProvenancePopover,
  type Shapes,
} from "../ui";
import { budgetCompare, dec, modelPair, pct, scenarioShare } from "./overview/derive";
import { FaqAbout } from "./overview/FaqAbout";
import { OverviewHero } from "./overview/OverviewHero";
import { CtaBand, FindingsSection, PlatformSection, ProblemSection, WhoBand } from "./overview/sections";

const GAP_SLUG: Record<string, string> = {
  observed: "climate_gap/county_gap_observed.geojson",
  ssp245: "climate_gap/county_gap_ssp245.geojson",
  ssp585: "climate_gap/county_gap_ssp585.geojson",
};
const MAP_SCENARIOS = [
  { id: "observed", label: "Observed" },
  { id: "ssp245", label: "ssp245" },
  { id: "ssp585", label: "ssp585" },
];

const INSIGHT_TABS = [
  { id: "findings", label: "Key findings" },
  { id: "problem", label: "Why trial networks fall behind" },
] as const;
const SPLIT_NAME: Record<string, string> = { primary: "primary split", future_like: "future-like split" };
const splitName = (p: string) => SPLIT_NAME[p] ?? p;
const NE = "Not evaluated yet";
/** Links inside running text are underlined so they do not rely on colour alone (WCAG 1.4.1). */
const LINK = "font-semibold text-forest-700 underline underline-offset-2";

export function Overview() {
  const summary = useSummary();
  const models = useModelComparison();
  const cov = useCovBudget();
  const candidates = useSlice(SLUG.candidates, csvContract(["operational_status", "label"]));
  const assumptions = useSlice(SLUG.assumptions, jsonContract<Record<string, unknown>>(["genotype_aware_extension"]));
  const [scenario, setScenario] = useState("ssp585");
  const [insightTab, setInsightTab] = useState("findings");
  const gap = useSlice<Shapes>(GAP_SLUG[scenario], (raw) => {
    const fc = raw as Shapes;
    if (!fc || fc.type !== "FeatureCollection" || !Array.isArray(fc.features) || fc.features.length === 0) {
      throw new Error("expected county shapes");
    }
    return fc;
  });

  const sum = summary.status === "ready" ? summary.data : null;
  const sumM: Manifest | null = summary.status === "ready" ? summary.manifest : null;
  const s245 = sum ? scenarioShare(sum, "ssp245") : null;
  const s585 = sum ? scenarioShare(sum, "ssp585") : null;
  const base = sum ? sum.observed_baseline.share_above_weighted : null;

  const primary = models.status === "ready" ? modelPair(models.data, "primary") : null;
  const holdout = models.status === "ready" ? modelPair(models.data, "future_like") : null;
  const modelM: Manifest | null = models.status === "ready" ? models.manifest : null;

  const budget = cov.status === "ready" ? budgetCompare(cov.data, "ssp245") : null;
  const covM: Manifest | null = cov.status === "ready" ? cov.manifest : null;

  const nCand = candidates.status === "ready" ? candidates.data.rows.length : null;
  const candM: Manifest | null = candidates.status === "ready" ? candidates.manifest : null;
  const candStatus = candidates.status === "ready" ? candidates.data.rows[0]?.operational_status : null;
  const candLabel = candidates.status === "ready" ? candidates.data.rows[0]?.label : null;
  const geno = assumptions.status === "ready" ? String(assumptions.data.genotype_aware_extension) : null;

  const prov = (m: Manifest | null, id: string) => (m ? <ProvenancePopover manifest={m} exportId={id} /> : null);
  const ev = (m: Manifest | null): EvidenceType | null => (m ? m.evidence_type : null);

  const greedyVsRandom = budget ? `${pct(budget.greedy)}% vs ${pct(budget.random)}%` : null;
  const mlVsBase = primary ? `${dec(primary.mlMae)} vs ${dec(primary.baselineMae)}` : null;

  const modelBody = primary ? (
    <>
      {primary.mlBeatsBaseline
        ? `On the ${splitName(primary.partition)}, the best machine-learning model (${primary.mlModel}) had a lower average error than the simple baseline (${primary.baselineModel}).`
        : `On the ${splitName(primary.partition)}, machine learning did not beat the simple baseline: the best model (${primary.mlModel}) had a higher average error than ${primary.baselineModel}.`}
      {holdout
        ? holdout.mlBeatsBaseline
          ? ` On the ${splitName(holdout.partition)} it was lower (${dec(holdout.mlMae)} against ${dec(holdout.baselineMae)} Mg/ha).`
          : ` On the ${splitName(holdout.partition)} it also did not (${dec(holdout.mlMae)} against ${dec(holdout.baselineMae)} Mg/ha).`
        : null}
    </>
  ) : (
    NE
  );

  const shiftBody: ReactNode =
    s585 && base !== null
      ? `Under ssp585, about ${pct(s585.mean)}% of production-weighted counties sit beyond the coverage threshold, against ${pct(base)}% in the observed baseline.`
      : NE;
  const budgetBody: ReactNode = budget
    ? `A network can add only so many sites. At the largest precomputed budget (${budget.budget} ${budget.costLabel} units), greedy selection covers ${pct(budget.greedy)}% of the baseline distance and random selection ${pct(budget.random)}%.`
    : NE;

  return (
    <>
      <OverviewHero />
      <ProblemCards
        problem={
          <>
            Maize varieties are chosen on trial evidence, but the trial sites were set up for the climate of past decades.
            Where a county&apos;s climate is unlike every trial site, the evidence says little, and a changing climate can
            move more counties into that position.
          </>
        }
        answers={
          <>
            Which counties no trial site represents, how well a model can predict yield on trials it has not seen, and
            which counties new trials would help most for a limited, hypothetical budget.
          </>
        }
        howTo={
          <>
            Read the key figures below, then open <a href="#/map" className={LINK}>Climate Gap Map</a>, <a href="#/prediction" className={LINK}>Variety Prediction</a> or{" "}
            <a href="#/planner" className={LINK}>Trial Planner</a>. Every figure has an (i) for its source and evidence label.
          </>
        }
      />

      <KpiStrip
        label="Headline figures"
        tone="surface"
        items={[
          {
            label: "Beyond threshold, ssp245",
            value: pct(s245?.mean),
            unit: "% of weighted counties",
            note: base !== null ? `Observed baseline: ${pct(base)}% (set by design)` : undefined,
            term: "coverage_threshold",
            manifest: sumM,
            icon: <IconMap />,
            source: "climate-gap summary",
            provenance: prov(sumM, SLUG.summary),
          },
          {
            label: "Beyond threshold, ssp585",
            value: pct(s585?.mean),
            unit: "% of weighted counties",
            note: s585 ? `Mean of ${s585.models} climate models` : undefined,
            term: "ssp585",
            manifest: sumM,
            icon: <IconMap />,
            source: "climate-gap summary",
            provenance: prov(sumM, SLUG.summary),
          },
          {
            label: "Candidate counties",
            value: nCand,
            unit: "counties",
            note: "Climate suitability only",
            term: "candidate_region",
            manifest: candM,
            icon: <IconTarget />,
            source: "candidate regions",
            provenance: prov(candM, SLUG.candidates),
          },
          {
            label: "Counties analysed",
            value: sum ? sum.observed_baseline.n_regions : null,
            unit: "counties",
            manifest: sumM,
            icon: <IconLayers />,
            source: "climate-gap summary",
            provenance: prov(sumM, SLUG.summary),
          },
          {
            label: "Greedy coverage",
            value: budget ? `${pct(budget.greedy)}%` : null,
            unit: "of baseline distance",
            note: budget ? `Random: ${pct(budget.random)}%. Largest budget, ${budget.pathway}, hypothetical units` : undefined,
            term: "greedy_allocation",
            manifest: covM,
            icon: <IconChart />,
            source: "coverage vs budget",
            provenance: prov(covM, SLUG.covBudget),
          },
        ]}
      />

      <PlatformSection
        items={[
          {
            title: "Climate Gap Map",
            question: "Which counties face a climate that no trial site has sampled?",
            href: "#/map",
            cta: "Open the map",
            image: "aerial-patchwork-fields",
            icon: <IconMap className="size-5" />,
            figure: {
              caption: "Beyond threshold, ssp585",
              value: s585 ? `${pct(s585.mean)}%` : null,
              unit: "of weighted counties",
              manifest: sumM,
            },
          },
          {
            title: "Variety Prediction",
            question: "How well can a model predict yield on held-out trials, and where does it fall short?",
            href: "#/prediction",
            cta: "See the evaluation",
            image: "field-plots",
            icon: <IconChart className="size-5" />,
            figure: {
              caption: "Best ML vs baseline error",
              value: mlVsBase,
              unit: "Mg/ha, primary split",
              manifest: modelM,
            },
          },
          {
            title: "Trial Planner",
            question: "Which counties would close the most gaps for a given, hypothetical budget?",
            href: "#/planner",
            cta: "Open the planner",
            image: "midwest-waterway",
            icon: <IconTarget className="size-5" />,
            figure: {
              caption: "Greedy vs random coverage",
              value: greedyVsRandom,
              unit: "of baseline distance",
              manifest: covM,
            },
          },
        ]}
      />

      <SectionTabs label="Findings and background" tabs={INSIGHT_TABS} active={insightTab} onSelect={setInsightTab} idPrefix="overview-insight">
      {insightTab === "problem" ? <ProblemSection shift={shiftBody} budget={budgetBody} /> : (
      <FindingsSection
        items={[
          {
            title: "Climate gap",
            value: s585 ? `${pct(s585.mean)}%` : null,
            unit: "of weighted counties beyond the threshold under ssp585",
            body: (
              <>
                {s245 ? `Under ssp245 the share is ${pct(s245.mean)}%. ` : null}
                The observed baseline is {pct(base) ?? NE}%. That baseline is set by design, so it is a reference, not a
                finding.
              </>
            ),
            manifest: sumM,
            provenance: prov(sumM, SLUG.summary),
          },
          {
            title: "Yield prediction",
            value: mlVsBase,
            unit: "Mg/ha, best ML vs baseline, primary split",
            body: modelBody,
            manifest: modelM,
            provenance: prov(modelM, SLUG.modelCmp),
          },
          {
            title: "Trial selection",
            value: greedyVsRandom,
            unit: "of baseline distance, greedy vs random",
            body: budget
              ? `At the largest precomputed budget (${budget.budget} ${budget.costLabel} units, ${budget.pathway}), averaged over ${budget.nCosts} hypothetical cost assumptions. The costs are assumptions, not prices.`
              : NE,
            manifest: covM,
            provenance: prov(covM, SLUG.covBudget),
          },
          {
            title: "Candidate counties",
            value: nCand === null ? null : String(nCand),
            unit: "counties beyond the threshold in some scenario",
            body: `They are climate candidates (${candLabel ?? "climate suitability"}) only. Practical feasibility: ${candStatus ?? NE}. Genotype-aware extension: ${geno ?? NE}.`,
            manifest: candM,
            provenance: prov(candM, SLUG.candidates),
          },
        ]}
      />
      )}
      </SectionTabs>

      <Band tone="surface" label="Map preview" id="preview">
        <Panel
          id="preview-panel"
          title="County climate distance from the nearest trial"
          footer="Darker counties have a climate further from any trial site. Switch the scenario to see how the picture changes."
          icon={<IconMap />}
          actions={
            <>
              {gap.status === "ready" ? <ProvenancePopover manifest={gap.manifest} exportId={GAP_SLUG[scenario]} /> : null}
              <a href="#/map" className="btn-primary !min-h-9 !px-3">
                Explore the full map
              </a>
            </>
          }
        >
          <MapPanel
            label="County climate distance from the nearest trial, preview"
            shapes={gap.status === "ready" ? gap.data : null}
            valueKey="coverage_distance"
            scale="quantile"
            valueLabel="Distance from nearest trial climate"
            valueTerm="coverage_distance"
            unit="standardized units"
            evidence={gap.status === "ready" ? gap.manifest.evidence_type : "PROJECTED"}
            scenarios={MAP_SCENARIOS}
            scenario={scenario}
            onScenarioChange={setScenario}
            fipsKey="region_id"
            nameKey="region_name"
            heightClass="h-80 sm:h-[26rem]"
            mobileHeightClass="max-sm:h-[max(420px,60svh)]"
          />
        </Panel>
      </Band>

      <HowWeKnow
        tone="alt"
        points={[
          {
            text: "Data sources are public U.S. county, climate and trial records, listed with their releases in the data catalogue.",
            evidence: ev(sumM),
            provenance: prov(sumM, SLUG.summary),
          },
          {
            text: "Models are scored on held-out trials, split so that no trial from the test period leaks into training.",
            evidence: ev(modelM),
            provenance: prov(modelM, SLUG.modelCmp),
          },
          {
            text: "Every figure carries an evidence label that says whether it is observed, retrospective, projected or hypothetical.",
            evidence: ev(candM),
            provenance: prov(candM, SLUG.candidates),
          },
          {
            text: "Budget results use hypothetical cost units. They show how selections compare, not what a trial costs.",
            evidence: ev(covM),
            provenance: prov(covM, SLUG.covBudget),
          },
        ]}
      />

      <WhoBand />
      <FaqAbout />
      <CtaBand />
    </>
  );
}
