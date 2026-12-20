import { useMemo, useState, type ReactNode } from "react";
import { fmt, num } from "../data/csv";
import { SLUG } from "../data/exports";
import {
  Band,
  HowWeKnow,
  IconAlert,
  KpiStrip,
  LimitationsPanel,
  NotEvaluatedYet,
  PageHero,
  ProblemCards,
  ProvenancePopover,
  Term,
  imageSpecOf,
  type EvidencePoint,
} from "../ui";
import { Skeleton } from "../ui/Skeleton";
import { Calibration, Findings, Leaderboard, Ranking, type PartitionSummary, type RankRow } from "./prediction/sections";
import { METRICS_SLUG, SPLIT_SLUG, bestMl, calRowsOf, distinct, modelName, modelRowsOf, partitionLabelOf, usePredictionData } from "./prediction/data";
import type { Option } from "./select/parts";

function SectionLead({ eyebrow, title, children }: { eyebrow: string; title: string; children?: ReactNode }) {
  return (
    <div className="min-w-0">
      <p className="eyebrow mb-1">{eyebrow}</p>
      <h2 className="m-0 text-2xl font-bold tracking-[-0.02em] text-forest">{title}</h2>
      {children ? <p className="mb-0 mt-2 text-[0.9375rem] leading-relaxed text-ink-700">{children}</p> : null}
    </div>
  );
}

export function VarietyPrediction() {
  const { models, calib, metrics, split, limits } = usePredictionData();
  const [partition, setPartition] = useState("");
  const [metric, setMetric] = useState<"mae" | "rmse">("mae");

  const table = models.status === "ready" ? models.data : null;
  const splitMeta = split.status === "ready" ? split.data : null;
  const partitions = table ? distinct(table.rows, "partition") : [];
  const active = partitions.includes(partition) ? partition : (partitions[0] ?? "");
  const labelOf = (p: string) => partitionLabelOf(splitMeta, p);

  const options: Option[] = partitions.map((p) => ({ value: p, label: labelOf(p) }));
  const rows = useMemo(() => (table ? modelRowsOf(table, active) : []), [table, active]);

  const parts: PartitionSummary[] = partitions.map((p) => ({
    partition: p,
    label: labelOf(p),
    rows: table ? modelRowsOf(table, p) : [],
    cal: calib.status === "ready" ? calRowsOf(calib.data, p) : [],
  }));
  const calRows = calib.status === "ready" ? calRowsOf(calib.data, active) : [];

  const rankRows: RankRow[] =
    metrics.status === "ready"
      ? metrics.data.rows
          .filter((r) => r.partition === active)
          .map((r) => ({
            key: r.model,
            name: modelName(r.model),
            role: rows.find((x) => x.key === r.model)?.role ?? "ml",
            spearman: num(r.spearman_within_env_mean),
            topk: num(r.topk_precision_mean),
          }))
      : [];
  const roleOrder = ["baseline", "ml", "ablation"];
  rankRows.sort((a, b) => roleOrder.indexOf(a.role) - roleOrder.indexOf(b.role));

  // KPI figures: the first (primary) split.
  const first = parts[0];
  const firstBase = first?.rows.find((r) => r.role === "baseline");
  const firstBest = first ? bestMl(first.rows) : undefined;
  const firstMeta = splitMeta?.partitions[first?.partition ?? ""];
  const maeVs =
    firstBest?.mae != null && firstBase?.mae != null ? `${fmt(firstBest.mae)} vs ${fmt(firstBase.mae)}` : null;

  const modelManifest = models.status === "ready" ? models.manifest : null;
  const ready = models.status === "ready" && partitions.length > 0;

  // HowWeKnow points, every number from an export.
  const leak = metrics.status === "ready" ? metrics.data.rows : [];
  const leakOk = leak.filter((r) => r.leakage_checks_passed.toLowerCase() === "true").length;
  const labels2024 = limits.status === "ready" ? limits.data.find((l) => /2024/.test(l)) : undefined;
  const target = calRows.find((r) => r.target !== null)?.target ?? null;
  const points: EvidencePoint[] = [
    {
      text: splitMeta
        ? `Test sets keep whole location-years together (grouped by ${splitMeta.group_key.replace("_", "-")}), so a model never sees a test season in training. The primary split tests on ${firstMeta?.n_groups.test ?? "no"} location-years; ${
            parts[1] ? `the ${labelOf(parts[1].partition)} tests on ${splitMeta.partitions[parts[1].partition]?.n_groups.test ?? "no"}.` : "no second test set was exported."
          }`
        : "Not evaluated yet: split definition.",
      evidence: split.status === "ready" ? split.manifest.evidence_type : null,
      provenance: split.status === "ready" ? <ProvenancePopover manifest={split.manifest} exportId={SPLIT_SLUG} /> : undefined,
    },
    {
      text:
        leak.length > 0
          ? `Leakage checks passed for ${leakOk} of ${leak.length} model runs. Each check tests that no test record or hybrid label reached training.`
          : "Not evaluated yet: leakage checks.",
      evidence: metrics.status === "ready" ? metrics.manifest.evidence_type : null,
      provenance: metrics.status === "ready" ? <ProvenancePopover manifest={metrics.manifest} exportId={METRICS_SLUG} /> : undefined,
    },
    {
      text: labels2024 ?? "Not evaluated yet: hidden labels statement.",
      evidence: limits.status === "ready" ? limits.manifest.evidence_type : null,
      provenance: limits.status === "ready" ? <ProvenancePopover manifest={limits.manifest} exportId={SLUG.limitations} /> : undefined,
    },
    {
      text:
        target !== null
          ? `Prediction ranges are conformal intervals with a ${fmt(+(target * 100).toPrecision(3))}% target, calibrated on a separate tune partition. The calibration table shows how often they held on test data.`
          : "Not evaluated yet: interval calibration.",
      evidence: calib.status === "ready" ? calib.manifest.evidence_type : null,
      provenance: calib.status === "ready" ? <ProvenancePopover manifest={calib.manifest} exportId={SLUG.calibration} /> : undefined,
    },
  ];

  return (
    <>
      <PageHero
        priority
        breadcrumb={[{ label: "Home", href: "#/overview" }, { label: "Variety Prediction" }]}
        title="Variety Prediction"
        subtitle="Can models predict how maize hybrids yield in trials and climates they have not seen, and how far can we trust them?"
        status="Research project | Retrospective benchmark"
        image={imageSpecOf("corn-ears", "100vw")}
      />

      <ProblemCards
        problem={
          <p className="m-0">
            Breeders choose which hybrids to put into expensive field trials. If a model could predict yield in new
            trials, it could help narrow that choice, but only if its errors and its stated uncertainty are known.
          </p>
        }
        answers={
          <p className="m-0">
            How closely models track measured yield on test data kept out of training, whether they beat a plain{" "}
            <Term k="baseline">baseline</Term>, whether their uncertainty ranges hold, and whether they rank hybrids in
            the right order.
          </p>
        }
        howTo={
          <p className="m-0">
            Pick a test set and an error measure in the leaderboard. The calibration and ranking sections follow the
            same test set. Open <em>View as table</em> under any chart for its values.
          </p>
        }
      />

      <KpiStrip
        tone="surface"
        label="Prediction key figures"
        items={[
          { label: "Test records", term: "holdout", value: firstBase?.nTest ?? null, unit: "records", source: `primary split, ${SLUG.modelCmp.split("/").pop()}`, manifest: modelManifest },
          { label: "Test environments", value: firstBase?.nEnvs ?? null, unit: "environments", source: `primary split, ${SLUG.modelCmp.split("/").pop()}`, manifest: modelManifest },
          { label: "Hybrids in test", value: firstMeta?.n_test_hybrids ?? null, unit: "hybrids", source: "split_metadata.json, primary split", manifest: split.status === "ready" ? split.manifest : null },
          {
            label: "Best model vs baseline, MAE",
            term: "mae",
            value: maeVs,
            unit: "Mg/ha",
            source: firstBest && firstBase ? `${modelName(firstBest.key)} vs ${modelName(firstBase.key)}, primary split` : undefined,
            manifest: modelManifest,
          },
        ]}
      />

      <Band tone="alt" labelledBy="leaderboard-title-wrap" id="model-leaderboard">
        <span id="leaderboard-title-wrap" className="sr-only">Model leaderboard</span>
        {models.status === "loading" ? (
          <Skeleton label="prediction benchmark" height="18rem" />
        ) : !ready || !modelManifest ? (
          <NotEvaluatedYet label="prediction benchmark" reason="The data for this slice is unavailable." />
        ) : (
          <Leaderboard
            rows={rows}
            partition={active}
            partitionLabel={labelOf(active)}
            partitionOptions={options}
            onPartition={setPartition}
            metric={metric}
            onMetric={setMetric}
            manifest={modelManifest}
          />
        )}
      </Band>

      <Band tone="surface" labelledBy="findings-title">
        <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,0.7fr)_minmax(0,2fr)]">
          <SectionLead eyebrow="Key findings" title="What the benchmark shows">
            Stated as measured, including where the models did not help.
          </SectionLead>
          <span id="findings-title" className="sr-only">Key findings</span>
          {ready ? <Findings parts={parts} /> : <NotEvaluatedYet label="key findings" />}
        </div>
      </Band>

      <Band tone="alt" id="uncertainty" label="Uncertainty and ranking">
        <div className="grid items-stretch gap-5 lg:grid-cols-2">
        <div className="min-w-0 [&>section]:h-full">
        {calib.status === "loading" ? (
          <Skeleton label="calibration" height="14rem" />
        ) : calib.status === "ready" ? (
          <Calibration rows={calRows} partitionLabel={labelOf(active)} manifest={calib.manifest} />
        ) : (
          <NotEvaluatedYet label="interval calibration" />
        )}
        </div>
        <div className="min-w-0 [&>section]:h-full" id="ranking-band">
        {metrics.status === "loading" ? (
          <Skeleton label="ranking metrics" height="10rem" />
        ) : metrics.status === "ready" ? (
          <Ranking rows={rankRows} partitionLabel={labelOf(active)} manifest={metrics.manifest} />
        ) : (
          <NotEvaluatedYet label="ranking metrics" />
        )}
        </div>
        </div>
      </Band>

      <Band tone="alt" label="Limitations">
        <LimitationsPanel id="prediction-limits" title="What this does not show">
          <div className="grid items-stretch gap-4 lg:grid-cols-[1fr_1.4fr]">
          <div className="flex items-center gap-3 rounded-lg border border-risk-3/50 bg-white/60 p-3">
            <IconAlert className="mt-0.5 size-5 shrink-0 text-risk-3" />
            <p className="m-0">
              <strong>Retrospective, not a recommendation.</strong> Most models use the season&apos;s real weather, which is not
              known before planting (<Term k="retrospective_features">retrospective features</Term>), so they show what was
              possible on past seasons. This page does not recommend any hybrid or variety.
            </p>
          </div>
          {limits.status === "ready" ? (
            <ul className="m-0 grid gap-2 pl-5">
              {limits.data.slice(0, 4).map((l) => (
                <li key={l}>{l}</li>
              ))}
            </ul>
          ) : limits.status === "loading" ? (
            <Skeleton label="limitations" height="8rem" lines={2} />
          ) : (
            <NotEvaluatedYet label="benchmark limitations" />
          )}
          </div>
          {limits.status === "ready" && limits.data.length > 4 ? (
            <details className="mt-3">
              <summary className="cursor-pointer font-semibold text-forest-700">All {limits.data.length} limitations</summary>
              <ul className="mt-2 grid gap-2 pl-5 leading-relaxed">
                {limits.data.slice(4).map((l) => (
                  <li key={l}>{l}</li>
                ))}
              </ul>
            </details>
          ) : null}
        </LimitationsPanel>
      </Band>

      <HowWeKnow tone="surface" points={points} />
    </>
  );
}
