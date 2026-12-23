import { useMemo, useState } from "react";
import { StackedTable } from "../StackedTable";
import { categoryBackground, type MapCategories, type Shapes } from "../MapPanel";

type SortKey = "value-desc" | "value-asc" | "name";
const STEP = 100;

/**
 * Usage: `<MapTable shapes={shapes} valueKey="gap_score" fipsKey="fips" nameKey="name" valueLabel="Gap score" unit="score" formatValue={fmt} scenarioLabel="Pathway A" />`
 * The accessible alternative to a county map: one row per county, built from the same features the map paints, so the table and
 * the map can never disagree. Searchable by county, state or FIPS and sortable by value or name. Opens behind a "View as table" button.
 */
export function MapTable({
  shapes,
  valueKey,
  fipsKey,
  nameKey,
  valueLabel,
  unit,
  formatValue,
  scenarioLabel,
  categories,
}: {
  categories?: MapCategories;
  shapes: Shapes;
  valueKey: string;
  fipsKey: string;
  nameKey: string;
  valueLabel: string;
  unit: string;
  formatValue: (n: number) => string;
  scenarioLabel?: string;
}) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const [sort, setSort] = useState<SortKey>("value-desc");
  const [shown, setShown] = useState(STEP);
  const all = useMemo(
    () =>
      shapes.features.map((f) => {
        const p = f.properties ?? {};
        const raw = p[valueKey];
        const cat = categories ? categories.items.findIndex((c) => c.id === p[categories.key]) : -1;
        const v =
          categories ? (cat >= 0 ? categories.items.length - cat : null) : typeof raw === "number" && Number.isFinite(raw)
            ? raw
            : typeof raw === "string" && raw.trim() !== "" && Number.isFinite(Number(raw))
              ? Number(raw)
              : null;
        const st = typeof p.state === "string" ? p.state : typeof p.state_abbr === "string" ? p.state_abbr : "";
        return { fips: String(p[fipsKey] ?? ""), name: String(p[nameKey] ?? "County"), state: st, value: v };
      }),
    [shapes, valueKey, fipsKey, nameKey, categories],
  );
  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    const list = needle ? all.filter((r) => `${r.name} ${r.state} ${r.fips}`.toLowerCase().includes(needle)) : [...all];
    const byName = (a: (typeof all)[number], b: (typeof all)[number]) => a.name.localeCompare(b.name) || a.state.localeCompare(b.state);
    list.sort((a, b) => {
      if (sort === "name") return byName(a, b);
      if (a.value === null && b.value === null) return byName(a, b);
      if (a.value === null) return 1;
      if (b.value === null) return -1;
      return (sort === "value-desc" ? b.value - a.value : a.value - b.value) || byName(a, b);
    });
    return list;
  }, [all, q, sort]);
  const field = "min-h-9 rounded-md border border-border bg-surface px-2 text-sm text-ink-900";
  const suffix = scenarioLabel ? `, ${scenarioLabel}` : "";
  return (
    <details
      className="mt-3 rounded-lg border border-border-soft bg-ivory/60 px-3 py-2"
      data-map-table
      onToggle={(e) => setOpen((e.currentTarget as HTMLDetailsElement).open)}
    >
      <summary className="cursor-pointer text-sm font-semibold text-teal-text">View as table</summary>
      {open ? (
        <div className="mt-2 grid gap-3">
          <div className="flex flex-wrap items-end gap-3">
            <label className="grid gap-1 text-xs font-semibold text-ink-700">
              Search counties
              <input
                type="search"
                value={q}
                onChange={(e) => {
                  setQ(e.target.value);
                  setShown(STEP);
                }}
                placeholder="County, state or FIPS"
                className={field}
              />
            </label>
            <label className="grid gap-1 text-xs font-semibold text-ink-700">
              Sort by
              <select value={sort} onChange={(e) => setSort(e.target.value as SortKey)} className={field}>
                <option value="value-desc">{categories ? `Class, ${categories.items[0]?.label ?? "first"} first` : `${valueLabel}, highest first`}</option>
                <option value="value-asc">{categories ? `Class, ${categories.items[categories.items.length - 1]?.label ?? "last"} first` : `${valueLabel}, lowest first`}</option>
                <option value="name">County name</option>
              </select>
            </label>
          </div>
          <p className="m-0 text-xs text-ink-500" role="status">
            {rows.length.toLocaleString("en-US")} of {all.length.toLocaleString("en-US")} counties. {categories ? "Classes are the ones plotted on the map." : "Values are the ones plotted on the map."}
          </p>
          {rows.length === 0 ? (
            <p className="m-0 text-sm text-ink-700">No county matches this search.</p>
          ) : (
            <StackedTable
              caption={categories ? `${valueLabel} by county${suffix}` : `${valueLabel} by county${suffix} (${unit})`}
              compact
              titleCols={[0, 1]}
              columns={[
                { label: "County", text: "County" },
                { label: "State", text: "State" },
                { label: "FIPS", text: "FIPS" },
                categories
                  ? { label: "Class", text: "Class" }
                  : { label: `${valueLabel} (${unit})`, text: `${valueLabel} (${unit})`, align: "right" },
              ]}
              rows={rows.slice(0, shown).map((r, i) => ({
                key: `${r.fips}-${i}`,
                cells: [r.name, r.state || "n/a", r.fips, categories ? classCell(categories, r.value) : r.value === null ? "No published value" : formatValue(r.value)],
              }))}
              scrollClass="max-h-96"
            />
          )}
          {rows.length > shown ? (
            <button
              type="button"
              onClick={() => setShown((n) => n + STEP * 2)}
              className="justify-self-start rounded-md border border-border bg-surface px-3 py-1.5 text-sm font-semibold text-forest hover:bg-forest-100"
            >
              Show more counties
            </button>
          ) : null}
        </div>
      ) : null}
    </details>
  );
}

/** Class cell: the same swatch as the legend plus the class name, so the table never relies on colour alone. */
function classCell(categories: MapCategories, v: number | null) {
  const c = v === null ? null : categories.items[categories.items.length - v];
  if (!c) return "No model data";
  return (
    <span className="inline-flex items-center gap-2">
      <span aria-hidden="true" className="inline-block size-3.5 shrink-0 rounded-sm border border-ink-700" style={{ background: categoryBackground(c) }} />
      {c.label}
    </span>
  );
}