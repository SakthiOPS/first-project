import { FormEvent, useCallback, useEffect, useState } from "react";
import { Pencil, Boxes, Archive, ArchiveRestore } from "lucide-react";
import { api, errorMessage } from "../../api/client";
import Modal from "../../components/Modal";
import Pager from "../../components/Pager";
import type { Brand, Category, Paginated, ProductFull } from "../../types";
import ProductForm from "./ProductForm";

const PAGE_SIZE = 25;
const statusStyle: Record<string, string> = { ok: "text-nisha-green", low: "text-nisha-yellow-dark", out: "text-nisha-red" };

interface ImportResult { dry_run: boolean; created: number; updated: number; errors: { row: number; message: string }[] }

export default function ProductsPage() {
  const [items, setItems] = useState<ProductFull[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [brand, setBrand] = useState("");
  const [stock, setStock] = useState("");
  const [archived, setArchived] = useState(false);
  const [categories, setCategories] = useState<Category[]>([]);
  const [brands, setBrands] = useState<Brand[]>([]);
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [editing, setEditing] = useState<ProductFull | null | "new">(null);
  const [stockFor, setStockFor] = useState<ProductFull | null>(null);
  const [showImport, setShowImport] = useState(false);
  const [showBulk, setShowBulk] = useState(false);
  const [message, setMessage] = useState("");

  const params = useCallback(() => ({
    search: search || undefined, category: category || undefined, brand: brand || undefined,
    stock_status: stock || undefined, is_archived: archived ? "true" : "false",
  }), [search, category, brand, stock, archived]);

  const load = useCallback(async () => {
    try {
      const res = await api.get<Paginated<ProductFull>>("/catalog/products/", { params: { ...params(), page, limit: PAGE_SIZE } });
      setItems(res.data.results);
      setCount(res.data.count);
    } catch (err) {
      setMessage(errorMessage(err));
    }
  }, [params, page]);

  useEffect(() => { setPage(1); setSelected(new Set()); }, [search, category, brand, stock, archived]);
  useEffect(() => { const t = setTimeout(load, 250); return () => clearTimeout(t); }, [load]);
  useEffect(() => {
    api.get<Paginated<Category>>("/catalog/categories/", { params: { limit: 200 } }).then((r) => setCategories(r.data.results)).catch(() => undefined);
    api.get<Paginated<Brand>>("/catalog/brands/", { params: { limit: 200 } }).then((r) => setBrands(r.data.results)).catch(() => undefined);
  }, []);

  async function toggleArchive(p: ProductFull) {
    const verb = p.is_archived ? "restore" : "archive";
    if (!p.is_archived && !window.confirm(`Archive "${p.name}"? It will be hidden from billing but kept in history.`)) return;
    try {
      if (p.is_archived) await api.post(`/catalog/products/${p.id}/restore/`);
      else await api.delete(`/catalog/products/${p.id}/`);
      setMessage(`Product ${verb}d.`);
      load();
    } catch (err) { setMessage(errorMessage(err)); }
  }

  async function exportCsv() {
    try {
      const res = await api.get("/catalog/products/export/", { params: params(), responseType: "blob" });
      const url = URL.createObjectURL(res.data as Blob);
      const a = document.createElement("a");
      a.href = url; a.download = "products.csv"; a.click();
      URL.revokeObjectURL(url);
    } catch (err) { setMessage(errorMessage(err)); }
  }

  async function archiveDemo() {
    if (!window.confirm("Archive ALL demo products? Real products are not affected.")) return;
    try {
      const res = await api.post<{ archived: number }>("/catalog/products/archive-demo/");
      setMessage(`${res.data.archived} demo products archived.`);
      load();
    } catch (err) { setMessage(errorMessage(err)); }
  }

  function toggle(id: number) {
    setSelected((prev) => { const next = new Set(prev); if (next.has(id)) next.delete(id); else next.add(id); return next; });
  }

  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <h1 className="mr-auto text-2xl font-bold">Products</h1>
        <button className="btn btn-primary" onClick={() => setEditing("new")}>Add product</button>
        <button className="btn btn-secondary" onClick={() => setShowImport(true)}>Import CSV</button>
        <button className="btn btn-secondary" onClick={exportCsv}>Export CSV</button>
        <button className="btn btn-secondary" disabled={selected.size === 0} onClick={() => setShowBulk(true)}>Bulk update ({selected.size})</button>
        <button className="btn btn-danger" onClick={archiveDemo}>Archive demo products</button>
      </div>
      {message && <div className="rounded-lg bg-nisha-green-soft px-3 py-2 text-sm">{message}</div>}

      <div className="card grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <input className="input lg:col-span-2" placeholder="Search name, ID, barcode, brand" value={search} onChange={(e) => setSearch(e.target.value)} />
        <select className="input" value={category} onChange={(e) => setCategory(e.target.value)}><option value="">All categories</option>{categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select>
        <select className="input" value={brand} onChange={(e) => setBrand(e.target.value)}><option value="">All brands</option>{brands.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}</select>
        <select className="input" value={stock} onChange={(e) => setStock(e.target.value)}><option value="">Any stock</option><option value="ok">In stock</option><option value="low">Low</option><option value="out">Out</option></select>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={archived} onChange={(e) => setArchived(e.target.checked)} /> Show archived only</label>
      </div>

      <div className="card overflow-auto p-0">
        <table className="w-full text-left text-sm font-semibold">
          <thead className="bg-nisha-green text-xs font-extrabold uppercase tracking-wide text-white"><tr>
            <th className="w-8 px-3 py-2"><input type="checkbox" aria-label="Select all" checked={items.length > 0 && items.every((i) => selected.has(i.id))}
              onChange={(e) => setSelected(e.target.checked ? new Set(items.map((i) => i.id)) : new Set())} /></th>
            <th className="px-3 py-2">ID</th><th className="px-3 py-2">Product</th><th className="px-3 py-2">Category</th>
            <th className="px-3 py-2 text-right">Cost</th><th className="px-3 py-2 text-right">Price</th><th className="px-3 py-2 text-right">GST</th>
            <th className="px-3 py-2 text-right">Stock</th><th className="px-3 py-2">Actions</th></tr></thead>
          <tbody className="divide-y [&>tr]:transition-colors [&>tr:hover]:bg-nisha-green-soft">
            {items.map((p) => (
              <tr key={p.id} className={p.is_active ? "" : "bg-slate-50 text-slate-500"}>
                <td className="px-3 py-2"><input type="checkbox" checked={selected.has(p.id)} onChange={() => toggle(p.id)} aria-label={`Select ${p.name}`} /></td>
                <td className="px-3 py-2">{p.sku}</td>
                <td className="px-3 py-2"><div className="flex items-center gap-2">
                  {p.image ? <img src={p.image} alt="" className="h-8 w-8 rounded object-cover" /> : <div className="h-8 w-8 rounded bg-slate-100" />}
                  <div><div className="font-bold">{p.name}{p.is_demo && <span className="ml-2 rounded bg-nisha-yellow/30 px-1.5 text-xs">demo</span>}</div>
                    <div className="text-xs text-slate-500">{p.brand_name ?? "-"} · {p.barcode ?? "no barcode"}</div></div></div></td>
                <td className="px-3 py-2">{p.category_name}</td>
                <td className="px-3 py-2 text-right">{p.purchase_price}</td>
                <td className="px-3 py-2 text-right">{p.selling_price}</td>
                <td className="px-3 py-2 text-right">{p.tax_rate}%</td>
                <td className={`px-3 py-2 text-right font-extrabold ${statusStyle[p.stock_status]}`}>{p.current_stock}</td>
                <td className="whitespace-nowrap px-3 py-2">
                  <div className="flex items-center gap-1.5">
                    <button title="Edit" aria-label="Edit" onClick={() => setEditing(p)}
                      className="rounded-lg bg-slate-100 p-1.5 text-nisha-blue transition hover:-translate-y-0.5 hover:bg-nisha-blue hover:text-white">
                      <Pencil size={16} />
                    </button>
                    <button title="Stock" aria-label="Stock" onClick={() => setStockFor(p)}
                      className="rounded-lg bg-slate-100 p-1.5 text-nisha-green transition hover:-translate-y-0.5 hover:bg-nisha-green hover:text-white">
                      <Boxes size={16} />
                    </button>
                    <button title={p.is_archived ? "Restore" : "Archive"} aria-label={p.is_archived ? "Restore" : "Archive"} onClick={() => toggleArchive(p)}
                      className="rounded-lg bg-slate-100 p-1.5 text-nisha-red transition hover:-translate-y-0.5 hover:bg-nisha-red hover:text-white">
                      {p.is_archived ? <ArchiveRestore size={16} /> : <Archive size={16} />}
                    </button>
                  </div>
                </td>
              </tr>
            ))}
            {items.length === 0 && <tr><td colSpan={9} className="px-3 py-8 text-center text-slate-500">No products match.</td></tr>}
          </tbody>
        </table>
      </div>
      <Pager page={page} count={count} pageSize={PAGE_SIZE} onPage={setPage} />

      {editing && <ProductForm product={editing === "new" ? null : editing} categories={categories} brands={brands}
        onClose={() => setEditing(null)} onSaved={() => { setEditing(null); setMessage("Product saved."); load(); }} />}
      {stockFor && <StockDialog product={stockFor} onClose={() => setStockFor(null)} onSaved={() => { setStockFor(null); setMessage("Stock updated."); load(); }} />}
      {showImport && <ImportDialog onClose={() => setShowImport(false)} onDone={() => { setShowImport(false); setMessage("Import finished."); load(); }} />}
      {showBulk && <BulkDialog ids={[...selected]} categories={categories} onClose={() => setShowBulk(false)}
        onDone={(n) => { setShowBulk(false); setSelected(new Set()); setMessage(`${n} products updated.`); load(); }} />}
    </div>
  );
}

function StockDialog({ product, onClose, onSaved }: { product: ProductFull; onClose: () => void; onSaved: () => void }) {
  const [type, setType] = useState("purchase");
  const [qty, setQty] = useState("");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  async function submit(e: FormEvent) {
    e.preventDefault();
    const n = Number(qty);
    const signed = type === "damage" || type === "expiry" ? -Math.abs(n) : type === "adjustment" ? n : Math.abs(n);
    try {
      await api.post(`/catalog/products/${product.id}/adjust-stock/`, { movement_type: type, quantity_change: signed, note });
      onSaved();
    } catch (err) { setError(errorMessage(err)); }
  }
  return (
    <Modal title={`Stock: ${product.name}`} onClose={onClose}>
      <form onSubmit={submit} className="space-y-3">
        <p className="text-sm text-slate-600">Current stock: <b>{product.current_stock}</b> {product.unit}</p>
        {error && <div role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-nisha-red">{error}</div>}
        <select className="input" value={type} onChange={(e) => setType(e.target.value)}>
          <option value="opening">Opening stock (add)</option><option value="purchase">Purchase / stock in (add)</option>
          <option value="adjustment">Adjustment (use + or -)</option><option value="damage">Damaged (remove)</option><option value="expiry">Expired (remove)</option>
        </select>
        <input className="input" type="number" step="0.001" placeholder="Quantity" value={qty} onChange={(e) => setQty(e.target.value)} required />
        <input className="input" placeholder="Note (optional)" value={note} onChange={(e) => setNote(e.target.value)} />
        <div className="flex justify-end gap-2"><button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button><button className="btn btn-primary">Save</button></div>
      </form>
    </Modal>
  );
}

function ImportDialog({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<ImportResult | null>(null);
  const [checked, setChecked] = useState(false);
  const [error, setError] = useState("");
  async function run(dry: boolean) {
    if (!file) return;
    setError("");
    const form = new FormData();
    form.append("file", file);
    try {
      const res = await api.post<ImportResult>(`/catalog/products/import/${dry ? "?dry_run=1" : ""}`, form);
      setResult(res.data);
      setChecked(dry);
      if (!dry) onDone();
    } catch (err) {
      const data = (err as { response?: { data?: ImportResult } }).response?.data;
      if (data && Array.isArray(data.errors)) { setResult(data); setChecked(false); } else setError(errorMessage(err));
    }
  }
  return (
    <Modal title="Import products from CSV" onClose={onClose} wide>
      <div className="space-y-3 text-sm">
        <p className="text-slate-600">Required columns: <code>name, category, selling_price</code>. Optional: sku, subcategory, brand, barcode, unit, pack_size, purchase_price, tax_rate, min_stock, opening_stock, expiry_date, batch_number, offer_eligible, is_demo. Existing products (matched by SKU, barcode or name+brand) are updated; their stock is never changed. If any row is invalid nothing is saved.</p>
        <input type="file" accept=".csv,text/csv" className="input" onChange={(e) => { setFile(e.target.files?.[0] ?? null); setResult(null); setChecked(false); }} />
        {error && <div role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-nisha-red">{error}</div>}
        {result && result.errors.length > 0 && (
          <div className="max-h-48 overflow-auto rounded-lg bg-red-50 p-3 text-nisha-red">
            <b>{result.errors.length} problem(s) - nothing was saved:</b>
            <ul className="mt-1 list-disc pl-5">{result.errors.slice(0, 100).map((er, i) => <li key={i}>Row {er.row}: {er.message}</li>)}</ul>
          </div>
        )}
        {result && result.errors.length === 0 && <div className="rounded-lg bg-nisha-green-soft p-3">File is valid: {result.created} new, {result.updated} to update.</div>}
        <div className="flex justify-end gap-2">
          <button className="btn btn-secondary" onClick={onClose}>Close</button>
          <button className="btn btn-secondary" disabled={!file} onClick={() => run(true)}>Check file</button>
          <button className="btn btn-primary" disabled={!file || !checked} onClick={() => run(false)}>Import</button>
        </div>
      </div>
    </Modal>
  );
}

function BulkDialog({ ids, categories, onClose, onDone }: { ids: number[]; categories: Category[]; onClose: () => void; onDone: (n: number) => void }) {
  const [tax, setTax] = useState("");
  const [cat, setCat] = useState("");
  const [offer, setOffer] = useState("");
  const [error, setError] = useState("");
  async function submit(e: FormEvent) {
    e.preventDefault();
    const body: Record<string, unknown> = { ids };
    if (tax !== "") body.tax_rate = tax;
    if (cat) body.category = Number(cat);
    if (offer) body.offer_eligible = offer === "yes";
    try {
      const res = await api.post<{ updated: number }>("/catalog/products/bulk-update/", body);
      onDone(res.data.updated);
    } catch (err) { setError(errorMessage(err)); }
  }
  return (
    <Modal title={`Bulk update ${ids.length} products`} onClose={onClose}>
      <form onSubmit={submit} className="space-y-3">
        <p className="text-sm text-slate-600">Only the fields you fill in are changed. Changing the category clears the subcategory.</p>
        {error && <div role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-nisha-red">{error}</div>}
        <input className="input" type="number" step="0.01" min="0" max="100" placeholder="New GST rate %" value={tax} onChange={(e) => setTax(e.target.value)} />
        <select className="input" value={cat} onChange={(e) => setCat(e.target.value)}><option value="">Keep category</option>{categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select>
        <select className="input" value={offer} onChange={(e) => setOffer(e.target.value)}><option value="">Keep offer eligibility</option><option value="yes">Eligible for offers</option><option value="no">Not eligible</option></select>
        <div className="flex justify-end gap-2"><button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button><button className="btn btn-primary">Apply</button></div>
      </form>
    </Modal>
  );
}