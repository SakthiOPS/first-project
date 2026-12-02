import { useState } from "react";
import { api, errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import DataTable from "../components/DataTable";
import InvoiceDialog from "../components/InvoiceDialog";
import Pager from "../components/Pager";
import { useList } from "../hooks/useList";
import { dateTime, inr } from "../lib/format";
import type { Invoice, InvoiceListRow, StoreSettings } from "../types";

export default function InvoicesPage() {
  const { user } = useAuth();
  const [number, setNumber] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [onlyDue, setOnlyDue] = useState(false);
  const [open, setOpen] = useState<{ invoice: Invoice; store: StoreSettings } | null>(null);
  const [message, setMessage] = useState("");
  const list = useList<InvoiceListRow>("/sales/invoices/", { number: number || undefined, date_from: from || undefined, date_to: to || undefined, has_due: onlyDue ? "true" : undefined });

  async function view(row: InvoiceListRow) {
    try {
      const [inv, store] = await Promise.all([api.get<Invoice>(`/sales/invoices/${row.id}/`), api.get<StoreSettings>("/core/settings/")]);
      setOpen({ invoice: inv.data, store: store.data });
    } catch (err) { setMessage(errorMessage(err)); }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <h1 className="text-2xl font-bold">Invoices</h1>
      {user?.role === "cashier" && <p className="text-sm text-slate-600">You see your own bills. Type a full bill number to look up any bill (for returns or reprints).</p>}
      {(message || list.error) && <div className="rounded bg-red-50 px-3 py-2 text-sm text-nisha-red">{message || list.error}</div>}
      <div className="card grid gap-3 sm:grid-cols-4">
        <input className="input" placeholder="Bill number" value={number} onChange={(e) => setNumber(e.target.value)} />
        <input className="input" type="date" value={from} onChange={(e) => setFrom(e.target.value)} aria-label="From date" />
        <input className="input" type="date" value={to} onChange={(e) => setTo(e.target.value)} aria-label="To date" />
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={onlyDue} onChange={(e) => setOnlyDue(e.target.checked)} /> Only bills with credit due</label>
      </div>
      <DataTable rowKey={(r) => r.id} rows={list.rows} onRowClick={view} empty="No invoices found." columns={[
        { header: "Bill no", cell: (r) => <b>{r.invoice_number}</b> },
        { header: "Date", cell: (r) => dateTime(r.created_at) },
        { header: "Customer", cell: (r) => r.customer_name },
        { header: "Cashier", cell: (r) => r.cashier_name },
        { header: "Items", cell: (r) => r.total_items, align: "right" },
        { header: "Paid by", cell: (r) => r.payment_method },
        { header: "Credit due", cell: (r) => (Number(r.amount_due) > 0 ? <b className="text-nisha-red">{inr(r.amount_due)}</b> : "-"), align: "right" },
        { header: "Total (₹)", cell: (r) => <b>{inr(r.grand_total)}</b>, align: "right" },
      ]} />
      <Pager page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} />
      {open && <InvoiceDialog invoice={open.invoice} store={open.store} canAct={user?.role !== "inspector"} onClose={() => setOpen(null)} />}
    </div>
  );
}
