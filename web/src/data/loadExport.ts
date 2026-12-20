// The ONLY place the app touches exported data (Req 17.1). Static files only.
// Layout written by scripts/build_showcase_data.py (Decision_Log D-022), under public/data/:
//   <slug>                    the data file, same relative path as under outputs/
//                             (slug example form: "<folder>/<name>.csv" or ".json" or ".geojson")
//   <stem>.manifest.json      its Manifest, where <stem> is the slug without extension
//   showcase_index.json       copied and excluded entries
export type EvidenceType =
  | "OBSERVED"
  | "PROJECTED"
  | "PREDICTED"
  | "SIMULATED"
  | "ILLUSTRATIVE";

export type ExportStatus = "computed" | "not evaluated" | "blocked";

export interface Manifest {
  run_id: string;
  generated_at: string;
  source: string | null;
  data_version: string | null;
  evidence_type: EvidenceType;
  units: string | null;
  scenario: string | null;
  period: string | null;
  split: string | null;
  sample_size: number | null;
  assumptions: string | null;
  limitations: string | null;
  status: ExportStatus;
}

export type LoadResult<T = unknown> =
  | { ok: true; manifest: Manifest; data: T }
  | { ok: false; reason: string; manifest: Manifest | null };

const EVIDENCE_TYPES: readonly string[] = [
  "OBSERVED",
  "PROJECTED",
  "PREDICTED",
  "SIMULATED",
  "ILLUSTRATIVE",
];
const STATUSES: readonly string[] = ["computed", "not evaluated", "blocked"];

function isManifest(v: unknown): v is Manifest {
  if (typeof v !== "object" || v === null) return false;
  const m = v as Record<string, unknown>;
  return (
    typeof m.run_id === "string" &&
    typeof m.evidence_type === "string" &&
    EVIDENCE_TYPES.includes(m.evidence_type) &&
    typeof m.status === "string" &&
    STATUSES.includes(m.status)
  );
}

async function fetchJson(url: string): Promise<unknown> {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`);
  return res.json();
}

function cleanSlug(slug: string): string {
  return slug.replace(/^\/+/, "");
}

function dataUrl(path: string): string {
  return `${import.meta.env.BASE_URL}data/${path}`;
}

function manifestPath(slug: string): string {
  return cleanSlug(slug).replace(/\.[^./]+$/, "") + ".manifest.json";
}

/** Payload: parsed JSON for .json/.geojson, raw text for .csv, the URL for images. */
async function fetchPayload(slug: string): Promise<unknown> {
  const url = dataUrl(cleanSlug(slug));
  if (/\.(json|geojson)$/i.test(slug)) return fetchJson(url);
  if (/\.(png|svg)$/i.test(slug)) return url;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`);
  return res.text();
}

/**
 * Load one export by its path relative to outputs/ (for example from showcase_index.json).
 * Never throws: a missing or unparseable manifest, or a status other than "computed",
 * yields { ok: false } so the caller renders <NotEvaluatedYet> for that slice only
 * (Req 17.4, 15.6).
 */
export async function loadExport<T = unknown>(slug: string): Promise<LoadResult<T>> {
  let manifest: Manifest;
  try {
    const raw = await fetchJson(dataUrl(manifestPath(slug)));
    if (!isManifest(raw)) {
      return { ok: false, reason: "invalid manifest", manifest: null };
    }
    manifest = raw;
  } catch (e) {
    return { ok: false, reason: `manifest unavailable: ${String(e)}`, manifest: null };
  }
  if (manifest.status !== "computed") {
    return { ok: false, reason: manifest.status, manifest };
  }
  try {
    const data = (await fetchPayload(slug)) as T;
    return { ok: true, manifest, data };
  } catch (e) {
    return { ok: false, reason: `data unavailable: ${String(e)}`, manifest };
  }
}