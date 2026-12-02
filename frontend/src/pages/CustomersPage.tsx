import { FormEvent, useState } from "react";
import { api, errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import DataTable from "../components/DataTable";
import Modal from "../components/Modal";
import Pager from "../components/Pager";
import { NameInput, PhoneInput } from "../components/FormInputs";
import { useList } from "../hooks/useList";
import { dateTime, inr } from "../lib/format";
import type { Customer, InvoiceListRow, Paginated } from "../types";

interface CreditPay { id: number; amount: string; method: string; balance_after: string; received_by_name: string | null; created_at: string; note: string }

export default function CustomersPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const [search, setSearch] = useState("");
  const [owing, setOwing] = useState(false);
  const [edit, setEdit] = useState<Customer | "new" | null>(null);
  const [detail, setDetail] = useState<Customer | null>(null);
  const list = useList<Customer>("/customers/", { search: search || undefined, with_balance: owing ? "1" : undefined });
  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div className="flex items-center justify-between"><h1 className="text-2xl font-bold">Customers</h1><button className="btn btn-primary" onClick={() => setEdit("new")}>Add customer</button></div>
      {list.error && <div className="rounded bg-red-50 px-3 py-2 text-sm text-nisha-red">{list.error}</div>}
      <div className="card flex flex-wrap items-center gap-3"><input className="input max-w-sm" placeholder="Search ID, name or phone" value={search} onChange={(e) => setSearch(e.target.value)} />
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={owing} onChange={(e) => setOwing(e.target.checked)} /> Only customers who owe money</label></div>
      <DataTable rowKey={(c) => c.id} rows={list.rows} onRowClick={setDetail} columns={[
        { header: "ID", cell: (c) => <b>{c.code}</b> }, { header: "Name", cell: (c) => <span className={c.is_active ? "" : "text-slate-400"}>{c.name}</span> },
        { header: "Phone", cell: (c) => c.phone ?? "-" }, { header: "Credit", cell: (c) => (c.credit_eligible ? `limit ₹${inr(c.credit_limit)}` : "no") },
        { header: "Owes (₹)", cell: (c) => (Number(c.outstanding_balance) > 0 ? <b className="text-nisha-red">{inr(c.outstanding_balance)}</b> : "-"), align: "right" },
      ]} />
      <Pager page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} />
      {edit && <CustomerForm customer={edit === "new" ? null : edit} isAdmin={isAdmin} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); list.reload(); }} />}
      {detail && <CustomerDetail customer={detail} isAdmin={isAdmin} canPay={isAdmin || !!user?.can_record_credit_payments} onEdit={() => { setEdit(detail); setDetail(null); }} onClose={() => { setDetail(null); list.reload(); }} />}
    </div>
  );
}

function CustomerForm({ customer, isAdmin, onClose, onSaved }: { customer: Customer | null; isAdmin: boolean; onClose: () => void; onSaved: () => void }) {
  const [error, setError] = useState("");
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const body: Record<string, unknown> = { name: f.get("name"), phone: f.get("phone") || null, email: f.get("email"), address: f.get("address") };
    if (isAdmin) { body.credit_eligible = !!f.get("credit_eligible"); body.credit_limit = f.get("credit_limit") || "0"; body.is_active = !!f.get("is_active"); }
    try {
      if (customer) await api.patch(`/customers/${customer.id}/`, body); else await api.post("/customers/", body);
      onSaved();
    } catch (err) { setError(errorMessage(err)); }
  }
  return (
    <Modal title={customer ? `Edit ${customer.name}` : "Add customer"} onClose={onClose}>
      <form onSubmit={submit} className="space-y-3">
        {error && <div role="alert" className="rounded bg-red-50 px-3 py-2 text-sm text-nisha-red">{error}</div>}
        <NameInput name="name" className="input" placeholder="Name *" defaultValue={customer?.name} required autoFocus />
        <PhoneInput name="phone" className="input" defaultValue={customer?.phone ?? ""} />
        <input name="email" className="input" type="email" placeholder="Email (optional)" defaultValue={customer?.email} />
        <input name="address" className="input" placeholder="Address (optional)" defaultValue={customer?.address} />
        {isAdmin && <div className="grid grid-cols-2 items-center gap-3 rounded border p-3 text-sm">
          <label className="flex items-center gap-2"><input type="checkbox" name="credit_eligible" defaultChecked={customer?.credit_eligible} /> Credit allowed</label>
          <input name="credit_limit" className="input" type="number" min="0" step="0.01" placeholder="Credit limit ₹" defaultValue={customer?.credit_limit ?? "0"} />
          <label className="flex items-center gap-2"><input type="checkbox" name="is_active" defaultChecked={customer ? customer.is_active : true} /> Active</label></div>}
        <div className="flex justify-end gap-2"><button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button><button className="btn btn-primary">Save</button></div>
      </form>
    </Modal>
  );
}

export function CustomerDetail({ customer, isAdmin, canPay, onEdit, onClose }: { customer: Customer; isAdmin: boolean; canPay: boolean; onEdit?: () => void; onClose: () => void }) {
  const [invoices, setInvoices] = useState<InvoiceListRow[] | null>(null);
  const [payments, setPayments] = useState<CreditPay[] | null>(null);
  const [current, setCurrent] = useState(customer);
  const [amount, setAmount] = useState("");
  const [method, setMethod] = useState("cash");
  const [message, setMessage] = useState("");
  const [billCount, setBillCount] = useState(0);
  async function load() {
    const [i, p] = await Promise.all([api.get<Paginated<InvoiceListRow>>(`/customers/${customer.id}/history/`), api.get<Paginated<CreditPay>>(`/customers/${customer.id}/payments/`)]);
    setInvoices(i.data.results); setPayments(p.data.results); setBillCount(i.data.count);
  }
  if (invoices === null) void load().catch((e) => setMessage(errorMessage(e)));
  async function pay(e: FormEvent) {
    e.preventDefault();
    try {
      const res = await api.post<CreditPay>(`/customers/${customer.id}/payments/`, { amount, method });
      setCurrent({ ...current, outstanding_balance: res.data.balance_after }); setAmount(""); setMessage("Payment recorded."); await load();
    } catch (err) { setMessage(errorMessage(err)); }
  }
  return (
    <Modal title={`${current.code} · ${current.name}`} onClose={onClose} wide>
      <div className="space-y-3 text-sm">
        {message && <div className="rounded bg-nisha-green-soft px-3 py-2">{message}</div>}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-5"><div className="card py-2"><div className="text-xs text-slate-500">Owes</div><b className="text-lg text-nisha-red">₹{inr(current.outstanding_balance)}</b></div>
          <div className="card py-2"><div className="text-xs text-slate-500">Credit limit</div><b className="text-lg">{current.credit_eligible ? `₹${inr(current.credit_limit)}` : "None"}</b></div>
          <div className="card py-2"><div className="text-xs text-slate-500">Phone</div><b>{current.phone ?? "-"}</b></div>
          <div className="card py-2"><div className="text-xs text-slate-500">Total bills</div><b className="text-lg">{invoices === null ? "-" : billCount}</b></div>
          <div className="card py-2"><div className="text-xs text-slate-500">Total purchased{invoices && billCount > invoices.length ? ` (latest ${invoices.length})` : ""}</div><b className="text-lg">{invoices === null ? "-" : `₹${inr(invoices.reduce((t, r) => t + Number(r.grand_total), 0))}`}</b></div></div>
        {isAdmin && onEdit && <button className="btn btn-secondary" onClick={onEdit}>Edit customer / credit terms</button>}
        {canPay && Number(current.outstanding_balance) > 0 && <form onSubmit={pay} className="flex gap-2"><input className="input w-40" type="number" min="0.01" step="0.01" placeholder="Amount received" value={amount} onChange={(e) => setAmount(e.target.value)} required />
          <select className="input w-28" value={method} onChange={(e) => setMethod(e.target.value)}><option value="cash">Cash</option><option value="upi">UPI</option><option value="card">Card</option><option value="other">Other</option></select><button className="btn btn-primary">Record payment</button></form>}
        <div className="grid gap-3 md:grid-cols-2">
          <div><h3 className="mb-1 font-semibold">Purchases</h3><DataTable rowKey={(r) => r.id} rows={invoices ?? []} columns={[{ header: "Bill", cell: (r) => r.invoice_number }, { header: "Date", cell: (r) => dateTime(r.created_at) }, { header: "Total", cell: (r) => inr(r.grand_total), align: "right" }]} /></div>
          <div><h3 className="mb-1 font-semibold">Credit payments</h3><DataTable rowKey={(r) => r.id} rows={payments ?? []} columns={[{ header: "Date", cell: (r) => dateTime(r.created_at) }, { header: "Paid", cell: (r) => inr(r.amount), align: "right" }, { header: "Balance", cell: (r) => inr(r.balance_after), align: "right" }]} /></div>
        </div>
      </div>
    </Modal>
  );
}
