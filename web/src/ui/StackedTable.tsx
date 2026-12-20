import type { ReactNode } from "react";

export interface StackedColumn {
  /** Header content (may carry an InfoTip). */
  label: ReactNode;
  /** Plain label used in the phone card, next to the value. */
  text: string;
  align?: "left" | "right";
  /** Long text: the phone card gives it a full row instead of half of one. */
  wide?: boolean;
}

export interface StackedRow {
  key: string;
  className?: string;
  /** One cell per column, in column order. */
  cells: ReactNode[];
}

const TH = "px-3 py-2 text-xs font-bold uppercase tracking-wider text-ink-500";

/**
 * Usage: `<StackedTable caption="Leaderboard" columns={cols} rows={rows} titleCols={[0, 1]} rowHeaderCol={1} />`
 * A real table from 768 px up (caption, column headers, one row header per row, in a labelled region so a wide table scrolls
 * inside its own box) and, below 768 px, a list of stacked cards built from the same rows: a heading made of the
 * `titleCols` cells, then a definition list with every other column as label and value. Below 768 px the table is
 * display:none, so there is no sideways scroll and screen readers read one list item per row, never both versions.
 */
export function StackedTable({
  caption,
  columns,
  rows,
  titleCols = [0],
  rowHeaderCol = 0,
  scrollClass = "",
  compact = false,
}: {
  caption: string;
  columns: StackedColumn[];
  rows: StackedRow[];
  titleCols?: number[];
  rowHeaderCol?: number;
  /** Extra classes for the wide-screen scroll box, for example a maximum height. */
  scrollClass?: string;
  compact?: boolean;
}) {
  const pad = compact ? "px-3 py-1.5" : "px-3 py-2";
  const rest = columns.map((_, i) => i).filter((i) => !titleCols.includes(i));
  return (
    <>
      <div
        className={`hidden overflow-x-auto rounded-lg border border-border-soft md:block ${scrollClass}`}
        tabIndex={0}
        role="region"
        aria-label={`${caption}, scrollable table`}
      >
        <table className="w-full border-collapse text-sm">
          <caption className="px-3 py-2 text-left text-xs text-ink-500">{caption}</caption>
          <thead className="bg-ivory text-left">
            <tr>
              {columns.map((c, i) => (
                <th key={i} scope="col" className={`${TH} ${c.align === "right" ? "text-right" : ""} ${scrollClass ? "sticky top-0 bg-ivory" : ""}`}>
                  {c.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.key} className={`border-t border-border-soft ${r.className ?? ""}`}>
                {r.cells.map((cell, i) =>
                  i === rowHeaderCol ? (
                    <th key={i} scope="row" className={`bg-transparent ${pad} text-left font-semibold text-forest`}>
                      {cell}
                    </th>
                  ) : (
                    <td key={i} className={`${pad} tabular-nums ${columns[i]?.align === "right" ? "text-right" : ""}`}>
                      {cell}
                    </td>
                  ),
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="md:hidden">
        <p className="m-0 mb-2 text-xs text-ink-500">{caption}</p>
        <ul className="m-0 grid list-none gap-2 p-0" aria-label={caption} data-stacked-list>
          {rows.map((r) => (
            <li key={r.key} className={`min-w-0 rounded-lg border border-border-soft bg-surface p-3 ${r.className ?? ""}`} data-stacked-card>
              <p className="m-0 flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 text-sm font-bold text-forest">
                {titleCols.map((i) => (
                  <span key={i} className="min-w-0">{r.cells[i]}</span>
                ))}
              </p>
              <dl className="m-0 mt-2 grid grid-cols-2 gap-x-3 gap-y-1.5 text-sm">
                {rest.map((i) => (
                  <div key={i} className={`min-w-0 ${columns[i].wide ? "col-span-2" : ""}`}>
                    <dt className="text-xs text-ink-500">{columns[i].text}</dt>
                    <dd className="m-0 min-w-0 break-words font-semibold tabular-nums text-ink-900">{r.cells[i]}</dd>
                  </div>
                ))}
              </dl>
            </li>
          ))}
        </ul>
      </div>
    </>
  );
}
