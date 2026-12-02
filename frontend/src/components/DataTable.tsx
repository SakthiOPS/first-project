import type { ReactNode } from "react";

export interface Column<T> { header: string; cell: (row: T) => ReactNode; align?: "left" | "right" | "center"; }

const alignClass = (a?: "left" | "right" | "center") => (a === "right" ? "text-right" : a === "center" ? "text-center" : "");

export default function DataTable<T>({ columns, rows, empty = "Nothing to show.", onRowClick, rowKey }: {
  columns: Column<T>[]; rows: T[]; empty?: string; onRowClick?: (row: T) => void; rowKey: (row: T) => string | number;
}) {
  return (
    <div className="overflow-auto rounded-xl border border-black/5 bg-white shadow-card">
      <table className="w-full text-left text-sm font-semibold">
        <thead className="sticky top-0 z-10 bg-nisha-ink text-xs uppercase tracking-wide text-white">
          <tr>
            {columns.map((c) => (
              <th key={c.header} className={`whitespace-nowrap border-b-[3px] border-nisha-orange px-3 py-2.5 font-extrabold ${alignClass(c.align)}`}>{c.header}</th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {rows.map((r, i) => (
            <tr
              key={rowKey(r)}
              onClick={onRowClick ? () => onRowClick(r) : undefined}
              style={{ animationDelay: `${Math.min(i, 12) * 30}ms` }}
              className={`animate-row-in transition-colors hover:bg-nisha-green-soft ${onRowClick ? "cursor-pointer hover:shadow-[inset_3px_0_0_#FF7A00]" : ""}`}
            >
              {columns.map((c) => <td key={c.header} className={`px-3 py-2 ${alignClass(c.align)}`}>{c.cell(r)}</td>)}
            </tr>
          ))}
          {rows.length === 0 && (
            <tr>
              <td colSpan={columns.length} className="px-3 py-10 text-center text-slate-500">
                <div className="animate-pop mx-auto mb-2 flex h-12 w-12 items-center justify-center rounded-full bg-nisha-green-soft text-2xl" aria-hidden>📭</div>
                {empty}
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}