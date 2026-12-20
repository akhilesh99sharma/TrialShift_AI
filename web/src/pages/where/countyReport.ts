// County report (task 26.3, Req 28.7): built in the browser from the exports that are already loaded. No server, no new request.
// The CSV has one row per field; the HTML page is styled for print and uses only local content.
import type { Manifest } from "../../data/loadExport";
import type { ShapeProps } from "../../ui";
import { CLIMATE_VARS, PATHWAYS, PRODUCTION_KEY, productionUnit, unitFromManifest, type CountyRow } from "./countyData";

export const NOT_EVALUATED = "Not evaluated yet";
export const NOT_IN_ANALYSIS = "Not in analysis (outside top 95% of production)";
export const REPORT_DISCLAIMER =
  "Research project, not a commercial service. Results are model-based research outputs with stated limitations, not recommendations for any farm. No account, server or live model is used: the site reads precomputed files only.";

export interface ReportScenario {
  id: string;
  label: string;
  /** Properties of the county in this scenario's export, or null when the county has none. */
  props: ShapeProps | null;
  manifest: Manifest | null;
  /** Export path, for example `climate_gap/county_gap_ssp245.geojson`. */
  exportId: string;
}

export interface ReportInput {
  fips: string;
  name: string;
  state: string;
  inAnalysis: boolean;
  scenarios: ReportScenario[];
  profile: CountyRow | undefined;
  profileManifest: Manifest | null;
  profileExportId: string;
  production: CountyRow | undefined;
  productionManifest: Manifest | null;
  productionExportId: string;
}

export interface ReportRow {
  field: string;
  value: string;
  unit: string;
  evidence: string;
  runId: string;
  source: string;
  /** Long text (limitations, disclaimer) is a note in the HTML page and a normal row in the CSV. */
  note?: boolean;
}

export interface CountyReport {
  rows: ReportRow[];
  csv: string;
  html: string;
  csvFileName: string;
  title: string;
}

const COLUMNS = ["field", "value", "unit", "evidence_label", "run_id", "source_export"] as const;

function csvCell(s: string): string {
  return /[",\r\n]/.test(s) ? `"${s.split('"').join('""')}"` : s;
}

export function rowsToCsv(rows: ReportRow[]): string {
  const lines = [COLUMNS.join(",")];
  for (const r of rows) lines.push([r.field, r.value, r.unit, r.evidence, r.runId, r.source].map(csvCell).join(","));
  return `${lines.join("\n")}\n`;
}

function escapeHtml(s: string): string {
  return s.split("&").join("&amp;").split("<").join("&lt;").split(">").join("&gt;").split('"').join("&quot;");
}

const present = (v: unknown): string | null => (typeof v === "number" && Number.isFinite(v) ? String(v) : null);

export function metricUnit(id: string, projected: boolean): string {
  if (id === "gap_weighted") return "score (unitless)";
  if (id === "coverage_distance") return "standardized covariate units";
  return projected ? "share of climate models above the threshold (0 to 1)" : "1 = above the threshold, 0 = not";
}

export function buildCountyReport(input: ReportInput): CountyReport {
  const rows: ReportRow[] = [];
  const add = (field: string, value: string, unit = "", evidence = "", runId = "", source = "", note = false) =>
    rows.push({ field, value, unit, evidence, runId, source, note });
  const title = `County report ${input.fips}`;
  add("County", input.name);
  add("State", input.state);
  add("FIPS", input.fips);
  add("In analysis", input.inAnalysis ? "Yes" : "No");

  if (!input.inAnalysis) {
    add("Status", NOT_IN_ANALYSIS);
    add("Values", "No value is published for this county, and none is implied.");
  } else {
    for (const s of input.scenarios) {
      const projected = s.id !== "observed";
      const ev = s.manifest?.evidence_type ?? "";
      const run = s.manifest?.run_id ?? "";
      const measure = (label: string, key: string, unit: string) =>
        add(`${label}, ${s.label}`, s.props ? (present(s.props[key]) ?? NOT_EVALUATED) : NOT_EVALUATED, unit, ev, run, s.exportId);
      measure("Gap score (production-weighted)", "gap_weighted", metricUnit("gap_weighted", projected));
      measure("Coverage distance", "coverage_distance", metricUnit("coverage_distance", projected));
      measure("Above threshold", "above_threshold", metricUnit("above_threshold", projected));
      measure("Candidate rank", "candidate_rank", "rank (dimensionless)");
    }
    const pm = input.productionManifest;
    const pRun = pm?.run_id ?? "";
    const pEv = pm?.evidence_type ?? "";
    const prow = input.production?.raw;
    const cell = (v: string | undefined) => (v === undefined || v === "" ? NOT_EVALUATED : v);
    add("Maize production, mean annual", cell(prow?.[PRODUCTION_KEY]), productionUnit(pm), pEv, pRun, input.productionExportId);
    add("Years with a published value", cell(prow?.n_years_published), "years", pEv, pRun, input.productionExportId);
    add(
      "Production weight (normalized)",
      cell(prow?.production_weight_normalized),
      "dimensionless (share of the total production of the analysis counties)",
      pEv,
      pRun,
      input.productionExportId,
    );

    const cm = input.profileManifest;
    const cRun = cm?.run_id ?? "";
    const crow = input.profile?.raw;
    if (cm?.period) add("Climate profile periods (baseline; projected)", cm.period, "", cm.evidence_type, cRun, input.profileExportId);
    for (const v of CLIMATE_VARS) {
      const unit = unitFromManifest(cm, v.key) ?? "";
      add(`${v.label}, observed baseline`, cell(crow?.[v.key]), unit, crow?.evidence_observed || "", cRun, input.profileExportId);
    }
    for (const v of CLIMATE_VARS) {
      const unit = unitFromManifest(cm, v.key) ?? "";
      for (const p of PATHWAYS) {
        add(`${v.label}, change under ${p.label}`, cell(crow?.[`delta_${v.key}_${p.id}`]), unit, crow?.evidence_change || "", cRun, input.profileExportId);
      }
    }
  }

  const first = input.scenarios.find((s) => s.manifest?.limitations)?.manifest ?? null;
  const notes: [string, string | null | undefined][] = [
    ["Limitations (county climate gap)", first?.limitations],
    ["Limitations (climate profile)", input.inAnalysis ? input.profileManifest?.limitations : null],
    ["Limitations (production)", input.inAnalysis ? input.productionManifest?.limitations : null],
  ];
  for (const [field, text] of notes) if (text) add(field, text, "", "", "", "", true);
  add("Disclaimer", REPORT_DISCLAIMER, "", "", "", "", true);

  const csv = rowsToCsv(rows);
  return { rows, csv, html: reportHtml(input, title, rows), csvFileName: `trialshift_county_report_${input.fips}.csv`, title };
}

function reportHtml(input: ReportInput, title: string, rows: ReportRow[]): string {
  const e = escapeHtml;
  const data = rows.filter((r) => !r.note);
  const notes = rows.filter((r) => r.note);
  const head = data.slice(0, 4);
  const body = data.slice(4);
  const table = body.length
    ? `<table><thead><tr><th scope="col">Field</th><th scope="col">Value</th><th scope="col">Unit</th><th scope="col">Evidence</th><th scope="col">Source export (run)</th></tr></thead><tbody>${body
        .map(
          (r) =>
            `<tr><th scope="row">${e(r.field)}</th><td class="num">${e(r.value)}</td><td>${e(r.unit)}</td><td>${e(r.evidence)}</td><td>${e(r.source)}${r.runId ? ` (run ${e(r.runId)})` : ""}</td></tr>`,
        )
        .join("")}</tbody></table>`
    : "";
  const status = input.inAnalysis ? "" : `<p class="status">${e(NOT_IN_ANALYSIS)}. No value is published for this county, and none is implied.</p>`;
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>${e(title)}</title>
<style>
@page { margin: 16mm; }
body { font: 12px/1.45 Georgia, "Times New Roman", serif; color: #000; background: #fff; margin: 0; padding: 16px; }
h1 { font-size: 20px; margin: 0 0 4px; }
h2 { font-size: 14px; margin: 18px 0 6px; }
p { margin: 4px 0; }
dl { display: grid; grid-template-columns: max-content 1fr; gap: 2px 12px; margin: 8px 0; }
dt { font-weight: bold; }
dd { margin: 0; }
table { border-collapse: collapse; width: 100%; font-size: 11px; }
th, td { border: 1px solid #555; padding: 3px 5px; text-align: left; vertical-align: top; }
thead th { background: #eee; }
td.num { text-align: right; white-space: nowrap; }
.status { border: 2px solid #000; padding: 6px 8px; font-weight: bold; }
.note { margin: 6px 0; }
tr { break-inside: avoid; }
</style>
</head>
<body>
<h1>${e(title)}: ${e(input.name)}, ${e(input.state)}</h1>
<p>TrialShift AI, Climate Gap Map. Generated in the browser from the exports already loaded on the page.</p>
<dl>${head.map((r) => `<dt>${e(r.field)}</dt><dd>${e(r.value)}</dd>`).join("")}</dl>
${status}
${table}
<h2>Limitations and disclaimer</h2>
${notes.map((r) => `<p class="note"><strong>${e(r.field)}.</strong> ${e(r.value)}</p>`).join("\n")}
</body>
</html>
`;
}

/** Save text as a file through a temporary link. Local only: the data never leaves the browser. */
export function downloadText(fileName: string, text: string, type = "text/csv;charset=utf-8"): void {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = fileName;
  a.rel = "noopener";
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 2000);
}

export const REPORT_FRAME_ID = "county-report-frame";

/** Print a report page from a hidden iframe (srcdoc, so no request). The frame stays in the page until the next report. */
export function printHtml(html: string, title: string): void {
  let f = document.getElementById(REPORT_FRAME_ID) as HTMLIFrameElement | null;
  if (!f) {
    f = document.createElement("iframe");
    f.id = REPORT_FRAME_ID;
    f.setAttribute("aria-hidden", "true");
    f.tabIndex = -1;
    f.style.cssText = "position:fixed;left:-10000px;top:0;width:800px;height:600px;border:0;";
    document.body.appendChild(f);
  }
  f.title = title;
  const frame = f;
  frame.onload = () => {
    try {
      frame.contentWindow?.focus();
      frame.contentWindow?.print();
    } catch {
      /* printing is blocked: the page stays available through the CSV */
    }
  };
  frame.srcdoc = html;
}
