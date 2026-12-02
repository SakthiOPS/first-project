import { useEffect, useState } from "react";
import { api, errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import DataTable from "../components/DataTable";
import { today } from "../lib/format";
import type { Row } from "../types";

interface Report { key: string; label: string; path: string; params?: Record<string, string>; admin?: boolean; dated?: boolean }
const REPORTS: Report[] = [
  { key: "day", label: "Daily sales", path: "sales", params: { group: "day" }, dated: true },
  { key: "week", label: "Weekly sales", path: "sales", params: { group: "week" }, dated: true },
  { key: "month", label: "Monthly sales", path: "sales", params: { group: "month" }, dated: true },
  { key: "cat", label: "Category-wise sales", path: "category-sales", dated: true },
  { key: "prod", label: "Product-wise sales", path: "product-sales", dated: true },
  { key: "disc", label: "Discounts given", path: "discounts", dated: true },
  { key: "emp", label: "Employee activity", path: "employee-activity", dated: true },
  { key: "low", label: "Low stock", path: "low-stock" },
  { key: "exp", label: "Expiry (30 days)", path: "expiry" },
  { key: "val", label: "Inventory value", path: "inventory-valuation", admin: true },
  { key: "credit", label: "Customer credit", path: "customer-credit", admin: true },
];

export default function ReportsPage() {
  const { user } = useAuth();
  const available = REPORTS.filter((r) => !r.admin || user?.role === "admin");
  const [current, setCurrent] = useState(available[0]);
  const [from, setFrom] = useState("");
  const [to, setTo] = useState(today());
  const [rows, setRows] = useState<Row[]>([]);
  const [columns, setColumns] = useState<string[]>([]);
  const [error, setError] = useState("");

  const params = { ...(current.params ?? {}), ...(current.dated ? { from: from || undefined, to: to || undefined } : {}) };
  useEffect(() => {
    api.get<{ results: Row[]; columns: string[] }>(`/reports/${current.path}/`, { params })
      .then((r) => { setRows(r.data.results); setColumns(r.data.columns); setError(""); })
      .catch((e) => setError(errorMessage(e)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [current, from, to]);

  async function exportCsv() {
    try {
      const res = await api.get(`/reports/${current.path}/`, { params: { ...params, export: "csv" }, responseType: "blob" });
      const url = URL.createObjectURL(res.data as Blob);
      const a = document.createElement("a"); a.href = url; a.download = `${current.key}-report.csv`; a.click(); URL.revokeObjectURL(url);
    } catch (e) { setError(errorMessage(e)); }
  }
  const pretty = (c: string) => c.replace(/_/g, " ").replace(/^./, (s) => s.toUpperCase());
  const money = (c: string) => /sales|revenue|amount|tax|discount|refund|value|outstanding|limit|total/.test(c) && !/count/.test(c);

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <h1 className="text-2xl font-bold">Reports</h1>
      <div className="flex flex-wrap gap-1">{available.map((r) => <button key={r.key} className={`rounded px-3 py-1.5 text-sm font-medium ${current.key === r.key ? "bg-nisha-green text-white" : "bg-white hover:bg-nisha-green-soft border"}`} onClick={() => setCurrent(r)}>{r.label}</button>)}</div>
      <div className="card flex flex-wrap items-center gap-3">
        {current.dated && <><label className="text-sm">From <input type="date" className="input ml-1 inline w-40" value={from} onChange={(e) => setFrom(e.target.value)} /></label><label className="text-sm">To <input type="date" className="input ml-1 inline w-40" value={to} onChange={(e) => setTo(e.target.value)} /></label></>}
        <button className="btn btn-secondary ml-auto" onClick={() => void exportCsv()}>Export CSV</button>
      </div>
      {error && <div className="rounded bg-red-50 px-3 py-2 text-sm text-nisha-red">{error}</div>}
      <DataTable rowKey={(r) => JSON.stringify(r)} rows={rows} empty="No data for this period."
        columns={columns.map((c) => ({ header: pretty(c), align: typeof rows[0]?.[c] === "number" || money(c) ? ("right" as const) : ("left" as const), cell: (r: Row) => (money(c) && r[c] !== null && r[c] !== "" && !isNaN(Number(r[c])) ? Number(r[c]).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : String(r[c] ?? "")) }))} />
    </div>
  );
}
