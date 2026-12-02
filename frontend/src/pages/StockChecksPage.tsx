import { FormEvent, useState } from "react";
import { api, errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import DataTable from "../components/DataTable";
import Modal from "../components/Modal";
import { useList } from "../hooks/useList";
import { dateTime } from "../lib/format";
import type { Paginated, ProductFull } from "../types";

interface Check { id: number; title: string; status: string; created_by_name: string | null; created_at: string; line_count: number; discrepancy_count: number }
interface Line { id: number; product_code: string; product_name: string; system_quantity: string; counted_quantity: string; variance: string; variance_value: string }
interface Note { id: number; text: string; author_name: string; product_name: string | null; created_at: string }

export default function StockChecksPage() {
  const { user } = useAuth();
  const list = useList<Check>("/inspection/stock-checks/");
  const notes = useList<Note>("/inspection/notes/");
  const [open, setOpen] = useState<Check | null>(null);
  const [message, setMessage] = useState("");
  async function start() {
    const title = window.prompt("Name for this stock check (e.g. Aisle 3 - Snacks)");
    if (!title) return;
    try { await api.post("/inspection/stock-checks/", { title }); list.reload(); } catch (e) { setMessage(errorMessage(e)); }
  }
  async function addNote(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget; const text = String(new FormData(form).get("text") ?? "");
    try { await api.post("/inspection/notes/", { text }); form.reset(); notes.reload(); } catch (err) { setMessage(errorMessage(err)); }
  }
  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex items-center justify-between"><h1 className="text-2xl font-bold">Stock verification</h1><button className="btn btn-primary" onClick={() => void start()}>Start new stock check</button></div>
      {message && <div className="rounded bg-red-50 px-3 py-2 text-sm text-nisha-red">{message}</div>}
      <DataTable rowKey={(c) => c.id} rows={list.rows} onRowClick={setOpen} columns={[
        { header: "Check", cell: (c) => <b>{c.title}</b> }, { header: "Status", cell: (c) => c.status }, { header: "Started", cell: (c) => dateTime(c.created_at) },
        { header: "By", cell: (c) => c.created_by_name ?? "-" }, { header: "Products counted", cell: (c) => c.line_count, align: "right" },
        { header: "Differences", cell: (c) => (c.discrepancy_count > 0 ? <b className="text-nisha-red">{c.discrepancy_count}</b> : 0), align: "right" },
      ]} />
      <section className="card space-y-2"><h2 className="font-semibold">Inspection notes</h2>
        <form onSubmit={addNote} className="flex gap-2"><input name="text" className="input" placeholder="Write a note (damaged goods, expiry issue, shelf problem...)" required maxLength={2000} /><button className="btn btn-primary">Add</button></form>
        {notes.rows.map((n) => <div key={n.id} className="border-b py-1 text-sm"><b>{n.author_name}</b> · <span className="text-slate-500">{dateTime(n.created_at)}</span><div>{n.text}</div></div>)}</section>
      {open && <CheckDialog check={open} isAdmin={user?.role === "admin"} onClose={() => { setOpen(null); list.reload(); }} />}
    </div>
  );
}

function CheckDialog({ check, isAdmin, onClose }: { check: Check; isAdmin: boolean; onClose: () => void }) {
  const [current, setCurrent] = useState(check);
  const [lines, setLines] = useState<Line[] | null>(null);
  const [search, setSearch] = useState("");
  const [results, setResults] = useState<ProductFull[]>([]);
  const [picked, setPicked] = useState<ProductFull | null>(null);
  const [counted, setCounted] = useState("");
  const [message, setMessage] = useState("");
  async function load() { setLines((await api.get<Line[]>(`/inspection/stock-checks/${check.id}/lines/`)).data); }
  if (lines === null) void load().catch((e) => setMessage(errorMessage(e)));
  async function find(value: string) {
    setSearch(value);
    if (value.length < 2) { setResults([]); return; }
    setResults((await api.get<Paginated<ProductFull>>("/catalog/products/", { params: { search: value, limit: 6 } })).data.results);
  }
  async function count(e: FormEvent) {
    e.preventDefault();
    if (!picked) return;
    try { await api.post(`/inspection/stock-checks/${check.id}/lines/`, { product: picked.id, counted_quantity: counted }); setPicked(null); setCounted(""); setSearch(""); await load(); setMessage(""); } catch (err) { setMessage(errorMessage(err)); }
  }
  async function step(action: "submit" | "apply") {
    try { const res = await api.post<Check>(`/inspection/stock-checks/${check.id}/${action}/`); setCurrent(res.data); setMessage(action === "apply" ? "Differences posted to stock." : "Submitted for Admin approval."); } catch (err) { setMessage(errorMessage(err)); }
  }
  return (
    <Modal title={`${current.title} (${current.status})`} onClose={onClose} wide>
      <div className="space-y-3 text-sm">
        {message && <div className="rounded bg-nisha-green-soft px-3 py-2">{message}</div>}
        {current.status === "open" && <form onSubmit={count} className="space-y-2 rounded border p-3">
          <input className="input" placeholder="Search product name / barcode / ID" value={search} onChange={(e) => void find(e.target.value)} />
          <div className="flex flex-wrap gap-1">{results.map((p) => <button type="button" key={p.id} className="rounded bg-slate-100 px-2 py-1 text-xs hover:bg-nisha-green-soft" onClick={() => { setPicked(p); setResults([]); }}>{p.name}</button>)}</div>
          {picked && <div className="flex items-center gap-2"><b>{picked.name}</b><input className="input w-32" type="number" step="0.001" min="0" placeholder="Counted qty" value={counted} onChange={(e) => setCounted(e.target.value)} required autoFocus /><button className="btn btn-primary">Record count</button></div>}
        </form>}
        <DataTable rowKey={(l) => l.id} rows={lines ?? []} empty="No products counted yet." columns={[
          { header: "ID", cell: (l) => l.product_code }, { header: "Product", cell: (l) => l.product_name }, { header: "System", cell: (l) => Number(l.system_quantity), align: "right" },
          { header: "Counted", cell: (l) => Number(l.counted_quantity), align: "right" },
          { header: "Difference", cell: (l) => <b className={Number(l.variance) === 0 ? "" : "text-nisha-red"}>{Number(l.variance) > 0 ? "+" : ""}{Number(l.variance)}</b>, align: "right" },
          { header: "Value at selling price (₹)", cell: (l) => l.variance_value, align: "right" },
        ]} />
        <div className="flex justify-end gap-2">
          {current.status === "open" && <button className="btn btn-primary" onClick={() => void step("submit")}>Submit for approval</button>}
          {current.status === "submitted" && isAdmin && <button className="btn btn-danger" onClick={() => window.confirm("Post all differences to stock? This cannot be undone.") && void step("apply")}>Approve &amp; apply to stock</button>}
          {current.status === "submitted" && !isAdmin && <span className="text-slate-500">Waiting for Admin approval.</span>}
        </div>
      </div>
    </Modal>
  );
}
