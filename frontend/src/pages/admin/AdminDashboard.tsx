import { useEffect, useState } from "react";
import { api, errorMessage } from "../../api/client";
import BarChart from "../../components/BarChart";
import { dateTime, inr } from "../../lib/format";

interface Dash {
  as_of: string;
  today: { sales: string; invoice_count: number; refunds: string; net_sales: string; discounts: string };
  totals: Record<string, string | number>;
  month: { from: string; discounts: string; revenue_ex_tax: string; product_cost: string; estimated_profit: string };
  charts: Record<"daily" | "weekly" | "monthly", { period: string; sales: string }[]>;
  top_products: { name: string; quantity: string; revenue: string }[];
  category_sales: { category: string; revenue: string }[];
  recent_invoices: { id: number; number: string; customer: string; total: string; cashier: string; created_at: string }[];
  recent_stock_movements: { product: string; type: string; change: string; balance_after: string; created_at: string }[];
  recent_activity: { user: string; action: string; entity: string; created_at: string }[];
}

const shortDate = (s: string, mode: "day" | "week" | "month") => {
  const d = new Date(s + "T00:00:00");
  return mode === "month" ? d.toLocaleDateString("en-IN", { month: "short" }) : d.toLocaleDateString("en-IN", { day: "numeric", month: "short" });
};

/* Tile colour themes: sales = green/dark green, counts = light blue, money = light green, alerts = yellow */
const themes = {
  dark: { box: "tile-dark border-l-nisha-orange", value: "text-nisha-orange", label: "text-white/70" },
  orange: { box: "tile-orange border-l-nisha-orange", value: "text-nisha-ink", label: "text-slate-600" },
  blue: { box: "tile-blue border-l-nisha-blue", value: "text-nisha-blue", label: "text-slate-600" },
  green: { box: "tile-green border-l-[#146c37]", value: "text-[#146c37]", label: "text-slate-600" },
  yellow: { box: "tile-yellow border-l-nisha-yellow", value: "text-nisha-ink", label: "text-slate-700" },
};
type Theme = keyof typeof themes;

/* Small coloured dot in front of each card heading */
const Dot = ({ c }: { c: string }) => <span className={`inline-block h-2.5 w-2.5 rounded-full ${c}`} />;
const row = "-mx-2 flex justify-between rounded-lg border-b border-slate-100 px-2 py-1.5 text-sm transition-colors hover:bg-nisha-green-soft";

export default function AdminDashboard() {
  const [d, setD] = useState<Dash | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api.get<Dash>("/reports/dashboard/").then((r) => setD(r.data)).catch((e) => setError(errorMessage(e))); }, []);
  if (error) return <div className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-nisha-red">{error}</div>;
  if (!d) {
    return (
      <div className="mx-auto max-w-7xl space-y-6" aria-busy="true">
        <div className="skeleton h-24 w-full" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">{Array.from({ length: 10 }).map((_, i) => <div key={i} className="skeleton h-20" />)}</div>
        <div className="grid gap-5 lg:grid-cols-2">{Array.from({ length: 3 }).map((_, i) => <div key={i} className="skeleton h-56" />)}</div>
      </div>
    );
  }

  const t = d.totals;
  const tiles: [string, string, Theme][] = [
    ["Today's sales (billed)", `₹${inr(d.today.sales)}`, "dark"], ["Today's invoices", String(d.today.invoice_count), "orange"],
    ["Net sales today (after refunds)", `₹${inr(d.today.net_sales)}`, "orange"], ["Active products", String(t.products), "blue"],
    ["Active categories", String(t.active_categories), "blue"], ["Customers", String(t.customers), "blue"],
    ["Employees", String(t.employees), "blue"], ["Inventory value (at cost)", `₹${inr(t.inventory_value)}`, "green"],
    ["Low-stock products", String(t.low_stock), "yellow"], ["Expiring in 30 days", String(t.expiring_30_days), "yellow"],
    ["Pending customer credit", `₹${inr(t.pending_credit)}`, "yellow"], ["Returns (count / value)", `${t.returns_count} / ₹${inr(t.returns_value)}`, "orange"],
    ["Exchanges (count / value)", `${t.exchanges_count} / ₹${inr(t.exchanges_value)}`, "orange"], ["Discounts this month", `₹${inr(d.month.discounts)}`, "orange"],
    ["Est. gross profit this month", `₹${inr(d.month.estimated_profit)}`, "green"],
  ];
  const series = (k: "daily" | "weekly" | "monthly", mode: "day" | "week" | "month") => d.charts[k].map((p) => ({ label: shortDate(p.period, mode), value: Number(p.sales) }));

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      {/* Title banner */}
      <div className="animate-fade-up flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-nisha-ink px-6 py-5 text-white shadow-lg">
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight">
            Admin <span className="text-nisha-orange">Dashboard</span>
          </h1>
          <p className="mt-1 text-sm text-white/70">Sales, stock and activity at a glance</p>
        </div>
        <span className="badge badge-orange animate-pop">As of {dateTime(d.as_of)}</span>
      </div>

      {/* Tiles */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
        {tiles.map(([label, value, theme], i) => {
          const th = themes[theme];
          return (
            <div key={label} style={{ animationDelay: `${i * 45}ms` }} className={`card tile cursor-default border-l-4 py-4 hover:-translate-y-1 ${th.box}`}>
              <div className={`font-display text-xl font-extrabold ${th.value}`}>{value}</div>
              <div className={`text-xs ${th.label}`}>{label}</div>
            </div>
          );
        })}
      </div>
      <p className="text-xs text-slate-500">Billed sales include GST and are after discounts. Net sales = billed − refunds. Estimated profit = (sales excluding GST − returns) − purchase cost of goods sold; it ignores overheads. See docs/REPORTS.md.</p>

      {/* Charts: daily full width, weekly + monthly side by side */}
      <div className="grid gap-5 lg:grid-cols-2">
        <div className="card lg:col-span-2"><h2 className="mb-3 flex items-center gap-2 font-semibold"><Dot c="bg-nisha-orange" />Daily sales (14 days)</h2><BarChart label="Daily sales" color="#FFC93C" data={series("daily", "day")} /></div>
        <div className="card"><h2 className="mb-3 flex items-center gap-2 font-semibold"><Dot c="bg-nisha-blue" />Weekly sales (12 weeks)</h2><BarChart label="Weekly sales" color="#0B6FA8" data={series("weekly", "week")} /></div>
        <div className="card"><h2 className="mb-3 flex items-center gap-2 font-semibold"><Dot c="bg-nisha-green" />Monthly sales (12 months)</h2><BarChart label="Monthly sales" color="#168A45" data={series("monthly", "month")} /></div>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <div className="card">
          <h2 className="mb-2 flex items-center gap-2 font-semibold"><Dot c="bg-nisha-yellow" />Top-selling products (30 days)</h2>
          {d.top_products.map((p, n) => (
            <div key={p.name} className={row}>
              <span className="flex items-center gap-2"><span className="flex h-5 w-5 items-center justify-center rounded-full bg-nisha-ink text-[11px] font-bold text-white">{n + 1}</span>{p.name}</span>
              <span>{Number(p.quantity)} sold · ₹{inr(p.revenue)}</span>
            </div>
          ))}
          {d.top_products.length === 0 && <p className="text-sm text-slate-500">No sales yet.</p>}
        </div>
        <div className="card">
          <h2 className="mb-2 flex items-center gap-2 font-semibold"><Dot c="bg-nisha-mint ring-1 ring-[#146c37]/40" />Category-wise sales (30 days)</h2>
          {d.category_sales.map((c) => <div key={c.category} className={row}><span>{c.category}</span><span>₹{inr(c.revenue)}</span></div>)}
          {d.category_sales.length === 0 && <p className="text-sm text-slate-500">No sales yet.</p>}
        </div>
        <div className="card">
          <h2 className="mb-2 flex items-center gap-2 font-semibold"><Dot c="bg-nisha-orange" />Recent invoices</h2>
          {d.recent_invoices.map((i) => <div key={i.id} className={row}><span>{i.number} · {i.customer}</span><span>₹{inr(i.total)}</span></div>)}
        </div>
        <div className="card">
          <h2 className="mb-2 flex items-center gap-2 font-semibold"><Dot c="bg-nisha-sky ring-1 ring-nisha-blue/40" />Recent stock movements</h2>
          {d.recent_stock_movements.map((m, n) => <div key={n} className={row}><span>{m.product} · {m.type}</span><span>{Number(m.change) > 0 ? "+" : ""}{Number(m.change)} → {Number(m.balance_after)}</span></div>)}
        </div>
        <div className="card lg:col-span-2">
          <h2 className="mb-2 flex items-center gap-2 font-semibold"><Dot c="bg-nisha-green" />Recent employee activity</h2>
          {d.recent_activity.map((a, n) => <div key={n} className={row}><span><b>{a.user || "system"}</b> · {a.action} {a.entity}</span><span className="text-slate-500">{dateTime(a.created_at)}</span></div>)}
        </div>
      </div>
    </div>
  );
}