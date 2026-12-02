import { FormEvent, useCallback, useEffect, useState } from "react";
import { Pencil, Archive, ArchiveRestore } from "lucide-react";
import { api, errorMessage } from "../../api/client";
import Modal from "../../components/Modal";
import type { Brand, Category, Paginated, Subcategory } from "../../types";

const editBtn = "rounded-lg bg-slate-100 p-1.5 text-nisha-blue transition hover:-translate-y-0.5 hover:bg-nisha-blue hover:text-white";
const archiveBtn = "rounded-lg bg-slate-100 p-1.5 text-nisha-red transition hover:-translate-y-0.5 hover:bg-nisha-red hover:text-white";
const restoreBtn = "rounded-lg bg-slate-100 p-1.5 text-nisha-green transition hover:-translate-y-0.5 hover:bg-nisha-green hover:text-white";

export default function CatalogPage() {
  const [categories, setCategories] = useState<Category[]>([]);
  const [brands, setBrands] = useState<Brand[]>([]);
  const [subs, setSubs] = useState<Subcategory[]>([]);
  const [editCat, setEditCat] = useState<Category | "new" | null>(null);
  const [editBrand, setEditBrand] = useState<Brand | "new" | null>(null);
  const [message, setMessage] = useState("");

  const load = useCallback(async () => {
    try {
      const [c, b, s] = await Promise.all([
        api.get<Paginated<Category>>("/catalog/categories/", { params: { limit: 200 } }),
        api.get<Paginated<Brand>>("/catalog/brands/", { params: { limit: 200 } }),
        api.get<Paginated<Subcategory>>("/catalog/subcategories/", { params: { limit: 200 } }),
      ]);
      setCategories(c.data.results);
      setBrands(b.data.results);
      setSubs(s.data.results);
    } catch (err) {
      setMessage(errorMessage(err));
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  async function toggle(kind: "categories" | "brands" | "subcategories", item: { id: number; is_active: boolean; name: string }) {
    try {
      if (item.is_active) {
        if (!window.confirm(`Archive "${item.name}"? Existing invoices keep their history.`)) return;
        await api.delete(`/catalog/${kind}/${item.id}/`);
      } else {
        await api.post(`/catalog/${kind}/${item.id}/restore/`);
      }
      load();
    } catch (err) { setMessage(errorMessage(err)); }
  }

  async function addSub(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const data = new FormData(form);
    try {
      await api.post("/catalog/subcategories/", { category: Number(data.get("category")), name: data.get("name") });
      form.reset();
      load();
    } catch (err) { setMessage(errorMessage(err)); }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <h1 className="text-2xl font-bold">Categories and brands</h1>
      {message && <div className="rounded-lg bg-nisha-green-soft px-3 py-2 text-sm">{message}</div>}

      <section className="card space-y-3">
        <div className="flex items-center justify-between"><h2 className="font-bold">Categories ({categories.length})</h2>
          <button className="btn btn-primary" onClick={() => setEditCat("new")}>Add category</button></div>
        <div className="overflow-auto"><table className="w-full text-left text-sm font-semibold">
          <thead className="bg-nisha-green text-xs font-extrabold uppercase tracking-wide text-white"><tr><th className="px-3 py-2">Order</th><th className="px-3 py-2">Category</th><th className="px-3 py-2">Shortcut</th><th className="px-3 py-2 text-right">Products</th><th className="px-3 py-2">Status</th><th className="px-3 py-2">Actions</th></tr></thead>
          <tbody className="divide-y [&>tr]:transition-colors [&>tr:hover]:bg-nisha-green-soft">{categories.map((c) => (
            <tr key={c.id} className={c.is_active ? "" : "text-slate-400"}>
              <td className="px-3 py-2">{c.display_order}</td>
              <td className="px-3 py-2"><div className="flex items-center gap-2">{c.image ? <img src={c.image} alt="" className="h-7 w-7 rounded object-cover" /> : null}<span className="font-bold">{c.name}</span> <span className="text-slate-400">{c.code}</span></div></td>
              <td className="px-3 py-2">{c.shortcut_key ?? "-"}</td><td className="px-3 py-2 text-right">{c.product_count}</td>
              <td className="px-3 py-2">{c.is_active ? "Active" : "Archived"}</td>
              <td className="px-3 py-2">
                <div className="flex items-center gap-1.5">
                  <button title="Edit" aria-label="Edit" className={editBtn} onClick={() => setEditCat(c)}><Pencil size={16} /></button>
                  <button title={c.is_active ? "Archive" : "Restore"} aria-label={c.is_active ? "Archive" : "Restore"} className={c.is_active ? archiveBtn : restoreBtn} onClick={() => toggle("categories", c)}>
                    {c.is_active ? <Archive size={16} /> : <ArchiveRestore size={16} />}
                  </button>
                </div>
              </td>
            </tr>))}</tbody></table></div>
      </section>

      <div className="grid gap-5 lg:grid-cols-2">
        <section className="card space-y-3">
          <div className="flex items-center justify-between"><h2 className="font-bold">Brands ({brands.length})</h2>
            <button className="btn btn-primary" onClick={() => setEditBrand("new")}>Add brand</button></div>
          <ul className="max-h-80 divide-y overflow-auto text-sm font-semibold">{brands.map((b) => (
            <li key={b.id} className={`flex items-center justify-between py-1.5 transition-colors hover:bg-nisha-green-soft ${b.is_active ? "" : "text-slate-400"}`}>
              <span><span className="font-bold">{b.name}</span> <span className="text-slate-400">{b.code}</span></span>
              <div className="flex items-center gap-1.5">
                <button title="Rename" aria-label="Rename" className={editBtn} onClick={() => setEditBrand(b)}><Pencil size={16} /></button>
                <button title={b.is_active ? "Archive" : "Restore"} aria-label={b.is_active ? "Archive" : "Restore"} className={b.is_active ? archiveBtn : restoreBtn} onClick={() => toggle("brands", b)}>
                  {b.is_active ? <Archive size={16} /> : <ArchiveRestore size={16} />}
                </button>
              </div>
            </li>))}</ul>
        </section>

        <section className="card space-y-3">
          <h2 className="font-bold">Subcategories ({subs.length})</h2>
          <form onSubmit={addSub} className="flex gap-2">
            <select name="category" className="input" required><option value="">Category...</option>{categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select>
            <input name="name" className="input" placeholder="Subcategory name" required />
            <button className="btn btn-primary">Add</button>
          </form>
          <ul className="max-h-72 divide-y overflow-auto text-sm font-semibold">{subs.map((s) => (
            <li key={s.id} className={`flex items-center justify-between py-1.5 transition-colors hover:bg-nisha-green-soft ${s.is_active ? "" : "text-slate-400"}`}>
              <span>{s.category_name} / <span className="font-bold">{s.name}</span></span>
              <button title={s.is_active ? "Archive" : "Restore"} aria-label={s.is_active ? "Archive" : "Restore"} className={s.is_active ? archiveBtn : restoreBtn} onClick={() => toggle("subcategories", s)}>
                {s.is_active ? <Archive size={16} /> : <ArchiveRestore size={16} />}
              </button>
            </li>))}</ul>
        </section>
      </div>

      {editCat && <CategoryForm category={editCat === "new" ? null : editCat} onClose={() => setEditCat(null)} onSaved={() => { setEditCat(null); load(); }} />}
      {editBrand && <BrandForm brand={editBrand === "new" ? null : editBrand} onClose={() => setEditBrand(null)} onSaved={() => { setEditBrand(null); load(); }} />}
    </div>
  );
}

function CategoryForm({ category, onClose, onSaved }: { category: Category | null; onClose: () => void; onSaved: () => void }) {
  const [error, setError] = useState("");
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    form.set("is_active", form.get("is_active") ? "true" : "false");
    const file = form.get("image");
    if (file instanceof File && file.size === 0) form.delete("image");
    try {
      if (category) await api.patch(`/catalog/categories/${category.id}/`, form);
      else await api.post("/catalog/categories/", form);
      onSaved();
    } catch (err) { setError(errorMessage(err)); }
  }
  return (
    <Modal title={category ? `Edit ${category.name}` : "Add category"} onClose={onClose}>
      <form onSubmit={submit} className="space-y-3">
        {error && <div role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-nisha-red">{error}</div>}
        <div><label className="label">Name *</label><input name="name" className="input" defaultValue={category?.name} required autoFocus /></div>
        <div className="grid grid-cols-2 gap-3">
          <div><label className="label">Keyboard shortcut</label><input name="shortcut_key" className="input" placeholder="Ctrl+F or F2" defaultValue={category?.shortcut_key ?? ""} /></div>
          <div><label className="label">Display order</label><input name="display_order" type="number" min="0" className="input" defaultValue={category?.display_order ?? 0} /></div>
        </div>
        <div><label className="label">Description</label><input name="description" className="input" defaultValue={category?.description} /></div>
        <div><label className="label">Image (max 2 MB)</label><input name="image" type="file" accept="image/*" className="input" /></div>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" name="is_active" defaultChecked={category ? category.is_active : true} /> Active</label>
        <p className="text-xs text-slate-500">Browsers reserve some shortcuts (e.g. Ctrl+F, Ctrl+S). If one does not work at the counter, give the category a function key such as F2.</p>
        <div className="flex justify-end gap-2"><button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button><button className="btn btn-primary">Save</button></div>
      </form>
    </Modal>
  );
}

function BrandForm({ brand, onClose, onSaved }: { brand: Brand | null; onClose: () => void; onSaved: () => void }) {
  const [error, setError] = useState("");
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const name = new FormData(e.currentTarget).get("name");
    try {
      if (brand) await api.patch(`/catalog/brands/${brand.id}/`, { name });
      else await api.post("/catalog/brands/", { name });
      onSaved();
    } catch (err) { setError(errorMessage(err)); }
  }
  return (
    <Modal title={brand ? "Rename brand" : "Add brand"} onClose={onClose}>
      <form onSubmit={submit} className="space-y-3">
        {error && <div role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-nisha-red">{error}</div>}
        <input name="name" className="input" defaultValue={brand?.name} required autoFocus />
        <div className="flex justify-end gap-2"><button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button><button className="btn btn-primary">Save</button></div>
      </form>
    </Modal>
  );
}