import { FormEvent, useEffect, useState } from "react";
import { Pencil, Archive, ArchiveRestore } from "lucide-react";
import { api, errorMessage } from "../../api/client";
import DataTable from "../../components/DataTable";
import Modal from "../../components/Modal";
import { useList } from "../../hooks/useList";
import { today } from "../../lib/format";
import type { Category, Paginated, ProductFull } from "../../types";

interface Offer { id: number; name: string; kind: string; scope: string; product: number | null; product_name: string | null; category: number | null; category_name: string | null; value: string; buy_quantity: string; get_quantity: string; min_quantity: string; min_purchase: string; max_discount: string | null; start_date: string; end_date: string; requires_authorization: boolean; is_active: boolean }

const describe = (o: Offer) => o.kind === "percent" ? `${Number(o.value)}% off` : o.kind === "fixed" ? `₹${Number(o.value)} off per unit` : `Buy ${Number(o.buy_quantity)} get ${Number(o.get_quantity)} free`;

const editBtn = "rounded-lg bg-slate-100 p-1.5 text-nisha-blue transition hover:-translate-y-0.5 hover:bg-nisha-blue hover:text-white";
const archiveBtn = "rounded-lg bg-slate-100 p-1.5 text-nisha-red transition hover:-translate-y-0.5 hover:bg-nisha-red hover:text-white";
const restoreBtn = "rounded-lg bg-slate-100 p-1.5 text-nisha-green transition hover:-translate-y-0.5 hover:bg-nisha-green hover:text-white";

export default function OffersPage() {
  const list = useList<Offer>("/sales/offers/");
  const [edit, setEdit] = useState<Offer | "new" | null>(null);
  async function toggle(o: Offer) {
    if (o.is_active) await api.delete(`/sales/offers/${o.id}/`); else await api.post(`/sales/offers/${o.id}/restore/`);
    list.reload();
  }
  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div className="flex items-center justify-between"><h1 className="text-2xl font-bold">Offers &amp; discounts</h1><button className="btn btn-primary" onClick={() => setEdit("new")}>Add offer</button></div>
      <p className="text-sm font-semibold text-slate-600">Each bill line gets at most one offer (the best one). Offers never stack with each other or with manual discounts.</p>
      <DataTable rowKey={(o) => o.id} rows={list.rows} columns={[
        { header: "Offer", cell: (o) => <span className={o.is_active ? "font-bold" : "text-slate-400"}>{o.name}</span> },
        { header: "Rule", cell: (o) => <span className="font-semibold">{describe(o)}</span> },
        { header: "Applies to", cell: (o) => <span className="font-semibold">{o.scope === "product" ? o.product_name : o.scope === "category" ? `Category: ${o.category_name}` : "All eligible products"}</span> },
        { header: "Dates", cell: (o) => <span className="font-semibold">{`${o.start_date} → ${o.end_date}`}</span> },
        { header: "Needs authorisation", cell: (o) => <span className="font-semibold">{o.requires_authorization ? "Yes" : "No"}</span> },
        { header: "", cell: (o) => (
          <div className="flex items-center justify-end gap-1.5">
            <button title="Edit" aria-label="Edit" className={editBtn} onClick={() => setEdit(o)}><Pencil size={16} /></button>
            <button title={o.is_active ? "Archive" : "Restore"} aria-label={o.is_active ? "Archive" : "Restore"} className={o.is_active ? archiveBtn : restoreBtn} onClick={() => void toggle(o)}>
              {o.is_active ? <Archive size={16} /> : <ArchiveRestore size={16} />}
            </button>
          </div>
        ) },
      ]} />
      {edit && <OfferForm offer={edit === "new" ? null : edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); list.reload(); }} />}
    </div>
  );
}

function OfferForm({ offer, onClose, onSaved }: { offer: Offer | null; onClose: () => void; onSaved: () => void }) {
  const [kind, setKind] = useState(offer?.kind ?? "percent");
  const [scope, setScope] = useState(offer?.scope ?? "product");
  const [categories, setCategories] = useState<Category[]>([]);
  const [products, setProducts] = useState<ProductFull[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    api.get<Paginated<Category>>("/catalog/categories/", { params: { limit: 200 } }).then((r) => setCategories(r.data.results));
    api.get<Paginated<ProductFull>>("/catalog/products/", { params: { limit: 200, is_archived: "false", ordering: "name" } }).then((r) => setProducts(r.data.results));
  }, []);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const body = { name: f.get("name"), kind, scope, product: scope === "product" ? Number(f.get("product")) || null : null, category: scope === "category" ? Number(f.get("category")) || null : null,
      value: f.get("value") || "0", buy_quantity: f.get("buy_quantity") || "0", get_quantity: f.get("get_quantity") || "0", min_quantity: f.get("min_quantity") || "0",
      min_purchase: f.get("min_purchase") || "0", max_discount: f.get("max_discount") || null, start_date: f.get("start_date"), end_date: f.get("end_date"),
      requires_authorization: !!f.get("requires_authorization"), is_active: true };
    try { if (offer) await api.patch(`/sales/offers/${offer.id}/`, body); else await api.post("/sales/offers/", body); onSaved(); } catch (err) { setError(errorMessage(err)); }
  }
  return (
    <Modal title={offer ? "Edit offer" : "Add offer"} onClose={onClose} wide>
      <form onSubmit={submit} className="grid gap-3 sm:grid-cols-2">
        {error && <div role="alert" className="sm:col-span-2 rounded bg-red-50 px-3 py-2 text-sm text-nisha-red">{error}</div>}
        <div className="sm:col-span-2"><label className="label">Offer name *</label><input name="name" className="input" defaultValue={offer?.name} required autoFocus /></div>
        <div><label className="label">Type</label><select className="input" value={kind} onChange={(e) => setKind(e.target.value)}><option value="percent">Percentage off</option><option value="fixed">Fixed ₹ off per unit</option><option value="bxgy">Buy X get Y free</option></select></div>
        <div><label className="label">Applies to</label><select className="input" value={scope} onChange={(e) => setScope(e.target.value)}><option value="product">One product</option><option value="category">One category</option><option value="all">All eligible products</option></select></div>
        {scope === "product" && <div className="sm:col-span-2"><label className="label">Product</label><select name="product" className="input" defaultValue={offer?.product ?? ""} required><option value="">Select...</option>{products.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></div>}
        {scope === "category" && <div className="sm:col-span-2"><label className="label">Category</label><select name="category" className="input" defaultValue={offer?.category ?? ""} required><option value="">Select...</option>{categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></div>}
        {kind !== "bxgy" && <div><label className="label">{kind === "percent" ? "Percent %" : "Rupees off per unit"}</label><input name="value" className="input" type="number" step="0.01" min="0" defaultValue={offer?.value} required /></div>}
        {kind === "bxgy" && <><div><label className="label">Buy quantity</label><input name="buy_quantity" className="input" type="number" step="1" min="1" defaultValue={offer?.buy_quantity} required /></div><div><label className="label">Get free</label><input name="get_quantity" className="input" type="number" step="1" min="1" defaultValue={offer?.get_quantity} required /></div></>}
        <div><label className="label">Minimum quantity</label><input name="min_quantity" className="input" type="number" step="0.001" min="0" defaultValue={offer?.min_quantity ?? "0"} /></div>
        <div><label className="label">Minimum bill amount ₹</label><input name="min_purchase" className="input" type="number" step="0.01" min="0" defaultValue={offer?.min_purchase ?? "0"} /></div>
        <div><label className="label">Maximum discount ₹ (optional)</label><input name="max_discount" className="input" type="number" step="0.01" min="0" defaultValue={offer?.max_discount ?? ""} /></div>
        <div className="flex items-end"><label className="flex items-center gap-2 text-sm"><input type="checkbox" name="requires_authorization" defaultChecked={offer?.requires_authorization} /> Only staff allowed to give discounts</label></div>
        <div><label className="label">Start date</label><input name="start_date" className="input" type="date" defaultValue={offer?.start_date ?? today()} required /></div>
        <div><label className="label">End date</label><input name="end_date" className="input" type="date" defaultValue={offer?.end_date ?? today()} required /></div>
        <div className="flex justify-end gap-2 sm:col-span-2"><button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button><button className="btn btn-primary">Save offer</button></div>
      </form>
    </Modal>
  );
}