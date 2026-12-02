import { FormEvent, useState } from "react";
import { api, errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import DataTable from "../components/DataTable";
import Modal from "../components/Modal";
import Pager from "../components/Pager";
import { useList } from "../hooks/useList";
import { dateTime, inr, newUuid, num } from "../lib/format";
import type { Invoice, InvoiceListRow, Paginated, ProductFull } from "../types";

interface ReturnRow { id: number; return_number: string; kind: string; invoice_number: string; reason: string; refund_total: string; refund_cash: string; refund_credit_adjust: string; exchange_invoice_number: string | null; created_by_name: string; created_at: string; }

export default function ReturnsPage() {
  const { user } = useAuth();
  const [showNew, setShowNew] = useState(false);
  const [message, setMessage] = useState("");
  const list = useList<ReturnRow>("/sales/returns/");
  const allowed = user?.role === "admin" || (user?.role === "cashier" && user.can_process_returns);
  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div className="flex items-center justify-between"><h1 className="text-2xl font-bold">Returns &amp; exchanges</h1>
        {allowed && <button className="btn btn-primary" onClick={() => setShowNew(true)}>New return / exchange</button>}</div>
      {user?.role === "cashier" && !allowed && <p className="rounded bg-nisha-yellow/25 px-3 py-2 text-sm font-bold text-nisha-ink">You are not authorised to process returns. Ask an Admin to enable it for your account.</p>}
      {(message || list.error) && <div className="rounded bg-nisha-green-soft px-3 py-2 text-sm">{message || list.error}</div>}
      <DataTable rowKey={(r) => r.id} rows={list.rows} empty="No returns yet." columns={[
        { header: "No", cell: (r) => <b>{r.return_number}</b> }, { header: "Type", cell: (r) => r.kind },
        { header: "Date", cell: (r) => dateTime(r.created_at) }, { header: "Invoice", cell: (r) => r.invoice_number },
        { header: "Exchange bill", cell: (r) => r.exchange_invoice_number ?? "-" }, { header: "Reason", cell: (r) => r.reason },
        { header: "By", cell: (r) => r.created_by_name }, { header: "Value (₹)", cell: (r) => inr(r.refund_total), align: "right" },
        { header: "Cash out (₹)", cell: (r) => inr(r.refund_cash), align: "right" },
      ]} />
      <Pager page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} />
      {showNew && <NewReturn onClose={() => setShowNew(false)} onDone={(m) => { setShowNew(false); setMessage(m); list.reload(); }} />}
    </div>
  );
}

function NewReturn({ onClose, onDone }: { onClose: () => void; onDone: (m: string) => void }) {
  const [number, setNumber] = useState("");
  const [invoice, setInvoice] = useState<Invoice | null>(null);
  const [qty, setQty] = useState<Record<number, string>>({});
  const [restock, setRestock] = useState<Record<number, boolean>>({});
  const [reason, setReason] = useState("");
  const [method, setMethod] = useState<"cash" | "adjust_credit">("cash");
  const [replacement, setReplacement] = useState<{ product: ProductFull; quantity: string }[]>([]);
  const [search, setSearch] = useState("");
  const [results, setResults] = useState<ProductFull[]>([]);
  const [cashIn, setCashIn] = useState("");
  const [draft] = useState(newUuid());
  const [error, setError] = useState("");

  async function find(e: FormEvent) {
    e.preventDefault(); setError("");
    try {
      const list = await api.get<Paginated<InvoiceListRow>>("/sales/invoices/", { params: { number: number.trim() } });
      const hit = list.data.results.find((r) => r.invoice_number.toLowerCase() === number.trim().toLowerCase());
      if (!hit) { setError("Bill not found. Type the full bill number."); return; }
      const detail = await api.get<Invoice>(`/sales/invoices/${hit.id}/`);
      setInvoice(detail.data); setQty({}); setRestock({});
    } catch (err) { setError(errorMessage(err)); }
  }
  async function searchProducts(value: string) {
    setSearch(value);
    if (value.length < 2) { setResults([]); return; }
    const res = await api.get<Paginated<ProductFull>>("/catalog/products/", { params: { search: value, limit: 6 } });
    setResults(res.data.results);
  }
  async function submit() {
    if (!invoice) return;
    const lines = invoice.items.filter((i) => Number(qty[i.id]) > 0).map((i) => ({ invoice_item: i.id, quantity: qty[i.id], restock: restock[i.id] ?? true }));
    if (lines.length === 0) { setError("Enter a quantity to return for at least one item."); return; }
    try {
      const res = await api.post<{ return_number: string; refund_total: string; refund_cash: string }>("/sales/returns/", {
        invoice: invoice.id, lines, reason, client_uuid: draft, refund_method: method,
        replacement_items: replacement.map((r) => ({ product: r.product.id, quantity: r.quantity })),
        payments: Number(cashIn) > 0 ? [{ method: "cash", amount: cashIn }] : [],
      });
      onDone(`${res.data.return_number} saved. Goods value ₹${inr(res.data.refund_total)}; cash to hand back ₹${inr(res.data.refund_cash)}.`);
    } catch (err) { setError(errorMessage(err)); }
  }

  return (
    <Modal title="New return / exchange" onClose={onClose} wide>
      <div className="space-y-3 text-sm">
        {error && <div role="alert" className="rounded bg-red-50 px-3 py-2 text-nisha-red">{error}</div>}
        <form onSubmit={find} className="flex gap-2"><input className="input" placeholder="Bill number e.g. NSM-20260101-0001" value={number} onChange={(e) => setNumber(e.target.value)} autoFocus /><button className="btn btn-secondary">Find bill</button></form>
        {invoice && (<>
          <div className="text-slate-600">{invoice.invoice_number} · {invoice.customer_name} · ₹{inr(invoice.grand_total)}</div>
          <DataTable rowKey={(i) => i.id} rows={invoice.items} columns={[
            { header: "Item", cell: (i) => i.product_name }, { header: "Bought", cell: (i) => num(i.quantity), align: "right" },
            { header: "Already returned", cell: (i) => num(i.returned_quantity), align: "right" },
            { header: "Return qty", cell: (i) => <input className="w-20 rounded border px-1 py-0.5 text-right" inputMode="decimal" value={qty[i.id] ?? ""} onChange={(e) => /^\d*\.?\d{0,3}$/.test(e.target.value) && setQty({ ...qty, [i.id]: e.target.value })} aria-label={`Return quantity ${i.product_name}`} />, align: "right" },
            { header: "Back to stock", cell: (i) => <input type="checkbox" checked={restock[i.id] ?? true} onChange={(e) => setRestock({ ...restock, [i.id]: e.target.checked })} />, align: "center" },
          ]} />
          <input className="input" placeholder="Reason (required)" value={reason} onChange={(e) => setReason(e.target.value)} />
          <div className="rounded-lg border p-3">
            <div className="mb-2 font-semibold">Exchange for other products (optional)</div>
            <input className="input" placeholder="Search replacement product" value={search} onChange={(e) => void searchProducts(e.target.value)} />
            <div className="mt-1 flex flex-wrap gap-1">{results.map((p) => <button key={p.id} className="rounded bg-slate-100 px-2 py-1 text-xs hover:bg-nisha-green-soft" onClick={() => { setReplacement([...replacement, { product: p, quantity: "1" }]); setSearch(""); setResults([]); }}>{p.name} · ₹{inr(p.selling_price)}</button>)}</div>
            {replacement.map((r, i) => <div key={i} className="mt-1 flex items-center gap-2"><span className="flex-1">{r.product.name}</span>
              <input className="w-16 rounded border px-1 text-right" value={r.quantity} onChange={(e) => /^\d*\.?\d{0,3}$/.test(e.target.value) && setReplacement(replacement.map((x, n) => (n === i ? { ...x, quantity: e.target.value } : x)))} />
              <button className="text-nisha-red" onClick={() => setReplacement(replacement.filter((_, n) => n !== i))}>✕</button></div>)}
            {replacement.length > 0 && <div className="mt-2"><label className="label">Extra cash paid by customer (if replacement costs more)</label><input className="input w-40" inputMode="decimal" value={cashIn} onChange={(e) => setCashIn(e.target.value)} /></div>}
          </div>
          {replacement.length === 0 && <div className="flex gap-4"><label><input type="radio" checked={method === "cash"} onChange={() => setMethod("cash")} /> Refund in cash</label>
            <label className={invoice.customer ? "" : "opacity-40"}><input type="radio" disabled={!invoice.customer} checked={method === "adjust_credit"} onChange={() => setMethod("adjust_credit")} /> Reduce customer's credit balance</label></div>}
          <div className="flex justify-end gap-2"><button className="btn btn-secondary" onClick={onClose}>Cancel</button><button className="btn btn-primary" onClick={() => void submit()} disabled={!reason.trim()}>Confirm</button></div>
        </>)}
      </div>
    </Modal>
  );
}
