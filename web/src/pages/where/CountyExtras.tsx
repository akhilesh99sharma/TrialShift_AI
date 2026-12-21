// County panel additions for the Climate Gap Map (task 26.3, Req 28.5 to 28.7): the climate profile, compare two counties
// and the county report. Everything shown is read from the loaded exports; this file only lays it out.
import { useId, useMemo, useState, type ReactNode } from "react";
import { fmt, num } from "../../data/csv";
import { SLUG } from "../../data/exports";
import type { Manifest } from "../../data/loadExport";
import { Skeleton, type ShapeProps } from "../../ui";
import {
  CLIMATE_VARS,
  PATHWAYS,
  PRODUCTION_KEY,
  fmtBushels,
  fmtClimate,
  productionUnit,
  unitFromManifest,
  type CountyRow,
  type CountyTables,
} from "./countyData";
import { formatViewState } from "../../data/viewState";
import { buildCountyReport, downloadText, metricUnit, printHtml, type ReportScenario } from "./countyReport";

/** What the map panel tells a page about the county in its profile. */
export interface ProfileInfo {
  fips: string;
  name: string;
  state: string;
  inAnalysis: boolean;
  props: ShapeProps | null;
}

export interface ScenarioData {
  id: string;
  label: string;
  byFips: Map<string, ShapeProps> | null;
  manifest: Manifest | null;
  exportId: string;
}

export interface CompareState {
  fips: string | null;
  armed: boolean;
  setArmed: (on: boolean) => void;
  setFips: (fips: string | null) => void;
}

export interface CountyExtrasProps {
  info: ProfileInfo;
  tables: CountyTables;
  scenarios: ScenarioData[];
  activeScenario: string;
  compare: CompareState;
}

const NOT_EVALUATED = "Not evaluated yet";
const normalizeLoose = (q: string) => q.trim().toLowerCase().replace(/\s+(county|parish|borough)\b.*$/, "");
const h4 = "m-0 text-xs font-bold uppercase tracking-[0.08em] text-forest";
const small = "m-0 text-xs leading-snug text-ink-500";
const btn =
  "inline-flex min-h-9 items-center justify-center rounded-md border border-border bg-surface px-3 py-1.5 text-sm font-semibold text-forest hover:bg-forest-100 max-sm:min-h-11";

function ev(label: string | undefined, kind: string): ReactNode {
  return (
    <span data-evidence-label={label || undefined} className="block text-[11px] font-bold uppercase tracking-wide text-gold-700" data-kind={kind}>
      {label || NOT_EVALUATED}
    </span>
  );
}


function SourceLine({ items }: { items: { exportId: string; manifest: Manifest | null }[] }) {
  return (
    <p className={`${small} break-words`} data-source-line>
      Source:{" "}
      {items.map((x, i) => (
        <span key={x.exportId}>
          {i > 0 ? "; " : ""}
          {x.exportId.includes("production") ? "county production export" : "county climate profile export"}
        </span>
      ))}
    </p>
  );
}

/** Mean annual production and the production weight, with the plain-language meaning of the weight. */
function ProductionBlock({ row, manifest }: { row: CountyRow | undefined; manifest: Manifest | null }) {
  const v = row ? num(row.raw[PRODUCTION_KEY]) : null;
  const weight = row?.raw.production_weight_normalized;
  const years = row?.raw.n_years_published;
  return (
    <section aria-label="Maize production" data-county-production className="grid gap-1">
      <h4 className={h4}>Maize production</h4>
      <p className="m-0 text-sm text-ink-900">
        {v === null ? (
          NOT_EVALUATED
        ) : (
          <>
            <strong className="tabular-nums text-forest" data-production-value>
              {fmtBushels(v)}
            </strong>{" "}
            {productionUnit(manifest)}
          </>
        )}
      </p>
      {ev(manifest?.evidence_type, "production")}
      <p className={small}>
        {years ? `Mean over ${years} baseline years with a published value. ` : ""}
        Production weight {weight || NOT_EVALUATED}: the county's share of the total production of the analysis counties (the
        weights add up to 1). The gap score multiplies by it, so a gap in a large producer counts for more.
      </p>
      <SourceLine items={[{ exportId: SLUG.countyProduction, manifest }]} />
    </section>
  );
}

/** Observed season climate next to the projected change under both pathways. */
function ClimateBlock({ row, manifest }: { row: CountyRow | undefined; manifest: Manifest | null }) {
  const r = row?.raw;
  return (
    <section aria-label="Season climate profile" data-county-climate className="grid gap-1.5">
      <h4 className={h4}>Season climate profile</h4>
      {!r ? (
        <p className="m-0 text-sm text-ink-700">{NOT_EVALUATED}</p>
      ) : (
        <table className="w-full table-fixed border-collapse text-xs">
          <caption className="sr-only">
            Observed season climate and projected change under SSP245 and SSP585, per climate variable
          </caption>
          <thead>
            <tr className="align-bottom">
              <th scope="col" className="w-[34%] pb-1 text-left font-semibold text-ink-700">
                Variable
              </th>
              <th scope="col" className="pb-1 pl-1 text-right font-semibold text-ink-700">
                Baseline {ev(r.evidence_observed, "observed")}
              </th>
              {PATHWAYS.map((p) => (
                <th key={p.id} scope="col" className="pb-1 pl-1 text-right font-semibold text-ink-700">
                  {p.label} change {ev(r.evidence_change, "change")}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {CLIMATE_VARS.map((v) => {
              const unit = unitFromManifest(manifest, v.key);
              return (
                <tr key={v.key} className="border-t border-border-soft align-top" data-climate-row={v.key}>
                  <th scope="row" className="py-1 pr-1 text-left font-semibold text-ink-900">
                    {v.label}
                    <span className="block font-normal text-ink-500">{unit ?? "unit not stated"}</span>
                  </th>
                  <td className="py-1 pl-1 text-right tabular-nums text-ink-900" data-cell="observed">
                    {fmtClimate(num(r[v.key]), v.digits, false)}
                  </td>
                  {PATHWAYS.map((p) => (
                    <td key={p.id} className="py-1 pl-1 text-right tabular-nums text-ink-900" data-cell={p.id}>
                      {fmtClimate(num(r[`delta_${v.key}_${p.id}`]), v.digits, true)}
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
      <p className={small}>
        Baseline is the season mean for {manifest?.period?.split(";")[0] ?? "the baseline years"}. Change is the later period
        minus the baseline, averaged over the climate models: a scenario, not a forecast.
      </p>
      <SourceLine items={[{ exportId: SLUG.countyClimateProfile, manifest }]} />
    </section>
  );
}

interface Measure {
  id: string;
  label: string;
  unit: string;
  text: string;
}

function measuresFor(fips: string, ctx: CountyExtrasProps): Measure[] {
  const { tables, scenarios, activeScenario } = ctx;
  const sc = scenarios.find((s) => s.id === activeScenario) ?? scenarios[0];
  const props = sc?.byFips?.get(fips);
  const projected = sc?.id !== "observed";
  const numText = (k: string) => {
    const v = props ? props[k] : undefined;
    return typeof v === "number" ? fmt(v) : NOT_EVALUATED;
  };
  const out: Measure[] = [
    { id: "gap_weighted", label: `Gap score, ${sc?.label ?? ""}`, unit: metricUnit("gap_weighted", projected), text: numText("gap_weighted") },
    {
      id: "coverage_distance",
      label: `Coverage distance, ${sc?.label ?? ""}`,
      unit: metricUnit("coverage_distance", projected),
      text: numText("coverage_distance"),
    },
  ];
  const pRow = tables.productionByFips.get(fips);
  const pv = pRow ? num(pRow.raw[PRODUCTION_KEY]) : null;
  out.push({
    id: PRODUCTION_KEY,
    label: "Maize production",
    unit: productionUnit(tables.production.status === "ready" ? tables.production.manifest : null),
    text: pv === null ? NOT_EVALUATED : fmtBushels(pv),
  });
  const cRow = tables.profileByFips.get(fips);
  const cm = tables.profile.status === "ready" ? tables.profile.manifest : null;
  for (const v of CLIMATE_VARS) {
    out.push({
      id: v.key,
      label: `${v.label}, baseline`,
      unit: unitFromManifest(cm, v.key) ?? "unit not stated",
      text: fmtClimate(cRow ? num(cRow.raw[v.key]) : null, v.digits, false),
    });
  }
  for (const p of PATHWAYS) {
    for (const v of CLIMATE_VARS) {
      out.push({
        id: `delta_${v.key}_${p.id}`,
        label: `${v.label}, ${p.label} change`,
        unit: unitFromManifest(cm, v.key) ?? "unit not stated",
        text: fmtClimate(cRow ? num(cRow.raw[`delta_${v.key}_${p.id}`]) : null, v.digits, true),
      });
    }
  }
  return out;
}

/** Search for the second county among the analysis counties. */
function ComparePicker({ list, exclude, onPick }: { list: CountyRow[]; exclude: string; onPick: (fips: string) => void }) {
  const [q, setQ] = useState("");
  const id = useId();
  const results = useMemo(() => {
    const s = normalizeLoose(q);
    if (s.length < 2) return [];
    return list
      .filter((c) => c.fips !== exclude && (`${c.name}, ${c.state}`.toLowerCase().includes(s) || `${normalizeLoose(c.name)}, ${c.state}`.toLowerCase().includes(s) || c.fips.startsWith(s)))
      .slice(0, 6);
  }, [q, list, exclude]);
  return (
    <div className="grid gap-1.5">
      <label htmlFor={`${id}-in`} className="text-sm font-semibold text-ink-900">
        Search for the second county
      </label>
      <input
        id={`${id}-in`}
        type="search"
        autoComplete="off"
        spellCheck={false}
        autoFocus
        placeholder="For example Polk, IA"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Escape" && q !== "") {
            e.stopPropagation();
            setQ("");
          }
        }}
        className="min-h-9 w-full rounded-md border border-border bg-surface px-3 py-1.5 text-sm text-ink-900 placeholder:text-ink-500 max-sm:min-h-11"
      />
      <p className={small}>Or click a county on the map. Only analysis counties can be compared.</p>
      {results.length > 0 ? (
        <ul className="m-0 grid list-none gap-1 p-0" aria-label="Matching counties" data-compare-results>
          {results.map((c) => (
            <li key={c.fips}>
              <button type="button" onClick={() => onPick(c.fips)} className={`${btn} w-full justify-start`}>
                {c.name}, {c.state}
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

function CompareBlock(ctx: CountyExtrasProps) {
  const { info, tables, compare } = ctx;
  const second = compare.fips ? tables.profileByFips.get(compare.fips) ?? tables.productionByFips.get(compare.fips) : undefined;
  const a = useMemo(() => measuresFor(info.fips, ctx), [info.fips, ctx.tables, ctx.scenarios, ctx.activeScenario]); // eslint-disable-line react-hooks/exhaustive-deps
  const b = useMemo(
    () => (compare.fips ? measuresFor(compare.fips, ctx) : []),
    [compare.fips, ctx.tables, ctx.scenarios, ctx.activeScenario], // eslint-disable-line react-hooks/exhaustive-deps
  );
  if (!info.inAnalysis) return null;
  return (
    <section aria-label="Compare with another county" data-county-compare className="grid gap-2">
      <h4 className={h4}>Compare counties</h4>
      {!compare.fips ? (
        compare.armed ? (
          <div className="grid gap-2">
            <ComparePicker list={tables.countyList} exclude={info.fips} onPick={(f) => compare.setFips(f)} />
            <button type="button" aria-expanded={true} onClick={() => compare.setArmed(false)} className={btn}>
              Cancel
            </button>
          </div>
        ) : (
          <button type="button" aria-expanded={false} onClick={() => compare.setArmed(true)} className={btn} data-compare-start>
            Compare with another county
          </button>
        )
      ) : (
        <div className="grid gap-2">
          {second ? (
            <table className="w-full table-fixed border-collapse text-xs" data-compare-table>
              <caption className="sr-only">
                {info.name}, {info.state} and {second.name}, {second.state} side by side
              </caption>
              <thead>
                <tr className="align-bottom">
                  <th scope="col" className="w-[40%] pb-1 text-left font-semibold text-ink-700">
                    Measure
                  </th>
                  <th scope="col" className="pb-1 pl-1 text-right font-semibold text-forest">
                    {info.name}, {info.state}
                  </th>
                  <th scope="col" className="pb-1 pl-1 text-right font-semibold text-forest">
                    {second.name}, {second.state}
                  </th>
                </tr>
              </thead>
              <tbody>
                {a.map((m, i) => (
                  <tr key={m.id} className="border-t border-border-soft align-top" data-compare-row={m.id}>
                    <th scope="row" className="py-1 pr-1 text-left font-semibold text-ink-900">
                      {m.label}
                      <span className="block font-normal text-ink-500">{m.unit}</span>
                    </th>
                    <td className="py-1 pl-1 text-right tabular-nums text-ink-900" data-cell="a">
                      {m.text}
                    </td>
                    <td className="py-1 pl-1 text-right tabular-nums text-ink-900" data-cell="b">
                      {b[i]?.text ?? NOT_EVALUATED}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="m-0 text-sm text-ink-700">{NOT_EVALUATED}: the second county is not in the analysis.</p>
          )}
          <button type="button" onClick={() => compare.setFips(null)} className={btn} data-compare-remove>
            Remove comparison
          </button>
        </div>
      )}
    </section>
  );
}

/** "Download report": the CSV and a print-styled page, both built here from the loaded exports. */
function ReportBlock({ info, tables, scenarios }: CountyExtrasProps) {
  const build = () => {
    const rs: ReportScenario[] = scenarios.map((s) => ({
      id: s.id,
      label: s.label,
      props: s.byFips?.get(info.fips) ?? null,
      manifest: s.manifest,
      exportId: s.exportId,
    }));
    return buildCountyReport({
      fips: info.fips,
      name: info.name,
      state: info.state,
      inAnalysis: info.inAnalysis,
      scenarios: rs,
      profile: tables.profileByFips.get(info.fips),
      profileManifest: tables.profile.status === "ready" ? tables.profile.manifest : null,
      profileExportId: SLUG.countyClimateProfile,
      production: tables.productionByFips.get(info.fips),
      productionManifest: tables.production.status === "ready" ? tables.production.manifest : null,
      productionExportId: SLUG.countyProduction,
    });
  };
  return (
    <section aria-label="Download report" data-county-report className="grid gap-2">
      <h4 className={h4}>Download report</h4>
      <div className="flex flex-wrap gap-2">
        <button type="button" className={btn} data-report="csv" onClick={() => { const r = build(); downloadText(r.csvFileName, r.csv); }}>
          Download CSV
        </button>
        <button type="button" className={btn} data-report="html" onClick={() => { const r = build(); printHtml(r.html, r.title); }}>
          Print or save as PDF
        </button>
      </div>
      <p className={small}>
        {info.inAnalysis
          ? "Built in your browser from the data on this page. Nothing is sent anywhere."
          : "This county is not in the analysis, so the report says so and lists no values."}
      </p>
    </section>
  );
}

/** "See in the trial planner": carries the scenario and county. Historical has no planner pathway, so it opens with SSP2-4.5. */
function PlannerLink({ fips, scenario }: { fips: string; scenario: string }) {
  const historical = scenario !== "ssp245" && scenario !== "ssp585";
  const href = formatViewState("planner", { scenario: historical ? "ssp245" : scenario, county: fips });
  return (
    <section aria-label="Trial planner" data-planner-link className="grid gap-1">
      <a className={btn} href={href} data-testid="see-in-planner">
        See in the trial planner
      </a>
      {historical ? <p className={small}>The planner has no Historical pathway, so it opens with Intermediate emissions (SSP2-4.5).</p> : null}
    </section>
  );
}

/** Everything the county panel adds below the standard profile. */
export function CountyExtras(ctx: CountyExtrasProps) {
  const { info, tables } = ctx;
  const prodManifest = tables.production.status === "ready" ? tables.production.manifest : null;
  const profManifest = tables.profile.status === "ready" ? tables.profile.manifest : null;
  const loading = tables.profile.status === "loading" || tables.production.status === "loading";
  return (
    <div className="mt-3 grid gap-4 border-t border-border-soft pt-3" data-county-extras>
      {info.inAnalysis ? (
        <>
          {loading ? (
            <Skeleton label="county data" height="4rem" lines={2} />
          ) : (
            <>
              <ProductionBlock row={tables.productionByFips.get(info.fips)} manifest={prodManifest} />
              <ClimateBlock row={tables.profileByFips.get(info.fips)} manifest={profManifest} />
            </>
          )}
          <CompareBlock {...ctx} />
          <PlannerLink fips={info.fips} scenario={ctx.activeScenario} />
        </>
      ) : null}
      <ReportBlock {...ctx} />
    </div>
  );
}
