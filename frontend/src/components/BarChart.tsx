import { inr } from "../lib/format";

/** Minimal dependency-free bar chart. */
export default function BarChart({ data, color = "#0B5D35", label }: { data: { label: string; value: number }[]; color?: string; label: string }) {
  const max = Math.max(1, ...data.map((d) => d.value));
  return (
    <div role="img" aria-label={label}>
      <div className="flex h-40 items-end gap-1">
        {data.map((d) => (
          <div key={d.label} className="group relative flex h-full flex-1 flex-col justify-end">
            <div className="rounded-t" style={{ height: `${(d.value / max) * 100}%`, background: color, minHeight: d.value > 0 ? 2 : 0 }} />
            <div className="pointer-events-none absolute -top-5 left-1/2 hidden -translate-x-1/2 whitespace-nowrap rounded bg-black px-1.5 py-0.5 text-[10px] text-white group-hover:block">₹{inr(d.value)}</div>
          </div>
        ))}
      </div>
      <div className="mt-1 flex gap-1 text-[9px] text-slate-500">{data.map((d) => <div key={d.label} className="flex-1 truncate text-center">{d.label}</div>)}</div>
    </div>
  );
}
