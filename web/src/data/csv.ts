// Minimal CSV parser for the showcase exports (comma separated, optional double quotes).
export interface Table {
  columns: string[];
  rows: Record<string, string>[];
}

export function parseCsv(text: string): Table {
  const records: string[][] = [];
  let field = "";
  let record: string[] = [];
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (quoted) {
      if (ch === '"') {
        if (text[i + 1] === '"') {
          field += '"';
          i++;
        } else {
          quoted = false;
        }
      } else {
        field += ch;
      }
    } else if (ch === '"') {
      quoted = true;
    } else if (ch === ",") {
      record.push(field);
      field = "";
    } else if (ch === "\n" || ch === "\r") {
      if (ch === "\r" && text[i + 1] === "\n") i++;
      record.push(field);
      field = "";
      if (record.length > 1 || record[0] !== "") records.push(record);
      record = [];
    } else {
      field += ch;
    }
  }
  if (field !== "" || record.length > 0) {
    record.push(field);
    if (record.length > 1 || record[0] !== "") records.push(record);
  }
  const columns = records.length > 0 ? records[0] : [];
  const rows = records.slice(1).map((r) => {
    const o: Record<string, string> = {};
    columns.forEach((c, idx) => {
      o[c] = r[idx] ?? "";
    });
    return o;
  });
  return { columns, rows };
}

/** Number from a CSV cell; empty and "nan" give null. */
export function num(v: string | undefined): number | null {
  if (v === undefined || v === "" || v.toLowerCase() === "nan") return null;
  const x = Number(v);
  return Number.isFinite(x) ? x : null;
}

/** Distinct non-empty values of a column, in first-seen order. */
export function distinct(rows: Record<string, string>[], col: string): string[] {
  const seen: string[] = [];
  for (const r of rows) {
    const v = r[col];
    if (v !== undefined && v !== "" && !seen.includes(v)) seen.push(v);
  }
  return seen;
}

/** Display format for exported numbers (format only, no values). */
export function fmt(v: number | null | undefined): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return "n/a";
  const a = Math.abs(v);
  if (a !== 0 && (a < 0.001 || a >= 100000)) return v.toExponential(2);
  return Number(v.toPrecision(3)).toString();
}
