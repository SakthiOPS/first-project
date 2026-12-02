import { FormEvent, useEffect, useState } from "react";
import { api, errorMessage } from "../../api/client";
import Modal from "../../components/Modal";
import type { Brand, Category, Paginated, ProductFull, Subcategory, Supplier } from "../../types";

const UNITS = ["pcs", "kg", "g", "l", "ml", "pack", "dozen"];

export default function ProductForm({ product, categories, brands, onClose, onSaved }: {
  product: ProductFull | null; categories: Category[]; brands: Brand[]; onClose: () => void; onSaved: () => void;
}) {
  const [subs, setSubs] = useState<Subcategory[]>([]);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [categoryId, setCategoryId] = useState<string>(product ? String(product.category) : "");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get<Paginated<Supplier>>("/catalog/suppliers/", { params: { limit: 200 } }).then((r) => setSuppliers(r.data.results)).catch(() => undefined);
  }, []);
  useEffect(() => {
    if (!categoryId) { setSubs([]); return; }
    api.get<Paginated<Subcategory>>("/catalog/subcategories/", { params: { category: categoryId, limit: 200 } })
      .then((r) => setSubs(r.data.results)).catch(() => setSubs([]));
  }, [categoryId]);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError("");
    const form = new FormData(e.currentTarget);
    for (const flag of ["offer_eligible", "is_active", "is_demo"]) form.set(flag, form.get(flag) ? "true" : "false");
    const file = form.get("image");
    if (file instanceof File && file.size === 0) form.delete("image");
    setBusy(true);
    try {
      if (product) await api.patch(`/catalog/products/${product.id}/`, form);
      else await api.post("/catalog/products/", form);
      onSaved();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  const f = (name: keyof ProductFull, fallback = "") => String(product?.[name] ?? fallback);

  return (
    <Modal title={product ? `Edit ${product.name}` : "Add product"} onClose={onClose} wide>
      <form onSubmit={onSubmit} className="grid gap-3 sm:grid-cols-2">
        {error && <div role="alert" className="sm:col-span-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-nisha-red">{error}</div>}
        <div className="sm:col-span-2"><label className="label">Product name *</label><input name="name" className="input" defaultValue={f("name")} required autoFocus /></div>
        <div><label className="label">Product ID / SKU</label><input name="sku" className="input" defaultValue={f("sku")} placeholder="Auto if blank" /></div>
        <div><label className="label">Barcode</label><input name="barcode" className="input" defaultValue={f("barcode")} placeholder="Scan or type" /></div>
        <div><label className="label">Category *</label>
          <select name="category" className="input" value={categoryId} onChange={(e) => setCategoryId(e.target.value)} required>
            <option value="">Select...</option>{categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select></div>
        <div><label className="label">Subcategory</label>
          <select name="subcategory" className="input" defaultValue={f("subcategory")} key={categoryId}>
            <option value="">None</option>{subs.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select></div>
        <div><label className="label">Brand</label>
          <select name="brand" className="input" defaultValue={f("brand")}><option value="">None</option>
            {brands.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}</select></div>
        <div><label className="label">Supplier</label>
          <select name="supplier" className="input" defaultValue={f("supplier")}><option value="">None</option>
            {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></div>
        <div><label className="label">Unit</label>
          <select name="unit" className="input" defaultValue={f("unit", "pcs")}>{UNITS.map((u) => <option key={u}>{u}</option>)}</select></div>
        <div><label className="label">Pack size</label><input name="pack_size" className="input" defaultValue={f("pack_size")} placeholder="1 kg, 500 ml" /></div>
        <div><label className="label">Purchase price</label><input name="purchase_price" className="input" type="number" step="0.01" min="0" defaultValue={f("purchase_price", "0")} /></div>
        <div><label className="label">Selling price *</label><input name="selling_price" className="input" type="number" step="0.01" min="0.01" defaultValue={f("selling_price")} required /></div>
        <div><label className="label">GST rate %</label><input name="tax_rate" className="input" type="number" step="0.01" min="0" max="100" defaultValue={f("tax_rate", "0")} /></div>
        <div><label className="label">Minimum stock</label><input name="min_stock" className="input" type="number" step="0.001" min="0" defaultValue={f("min_stock", "0")} /></div>
        <div><label className="label">Batch number</label><input name="batch_number" className="input" defaultValue={f("batch_number")} /></div>
        <div><label className="label">Expiry date</label><input name="expiry_date" className="input" type="date" defaultValue={f("expiry_date")} /></div>
        <div className="sm:col-span-2"><label className="label">Image (max 2 MB)</label>
          {product?.image && <img src={product.image} alt="" className="mb-2 h-16 w-16 rounded border object-cover" />}
          <input name="image" type="file" accept="image/*" className="input" /></div>
        <div className="flex flex-wrap gap-5 sm:col-span-2 text-sm">
          <label className="flex items-center gap-2"><input type="checkbox" name="offer_eligible" defaultChecked={product ? product.offer_eligible : true} /> Eligible for offers</label>
          <label className="flex items-center gap-2"><input type="checkbox" name="is_active" defaultChecked={product ? product.is_active : true} /> Active</label>
          <label className="flex items-center gap-2"><input type="checkbox" name="is_demo" defaultChecked={product ? product.is_demo : false} /> Demo record</label>
        </div>
        {!product && <p className="sm:col-span-2 text-xs text-slate-500">Opening stock is added afterwards with the Stock button so it is recorded in the stock ledger.</p>}
        <div className="flex justify-end gap-2 sm:col-span-2">
          <button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" disabled={busy}>{busy ? "Saving..." : "Save product"}</button>
        </div>
      </form>
    </Modal>
  );
}
