import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, errorMessage } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import InvoiceDialog from "../../components/InvoiceDialog";
import { NameInput, PhoneInput } from "../../components/FormInputs";
import Modal from "../../components/Modal";
import { inr, newUuid, num } from "../../lib/format";
import { posAlternatives, useShortcuts, type Shortcut } from "../../lib/shortcuts";
import { CustomerDetail } from "../CustomersPage";
import type { Bill, Category, Customer, Invoice, Paginated, ProductFull, StoreSettings } from "../../types";

interface CartLine { product: ProductFull; quantity: string; discount_percent: string; }
interface PayRow { method: "cash" | "upi" | "card" | "other"; amount: string; }
const METHODS: { key: PayRow["method"]; label: string }[] = [
  { key: "cash", label: "Cash" }, { key: "upi", label: "UPI" }, { key: "card", label: "Card" }, { key: "other", label: "Other" },
];

/* header button style (design only) */
const headerBtn = "whitespace-nowrap rounded-lg bg-nisha-green-soft px-2.5 py-1.5 font-bold text-nisha-green-dark transition duration-200 hover:-translate-y-0.5 hover:bg-nisha-yellow hover:text-nisha-ink sm:px-3";

export default function PosPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [store, setStore] = useState<StoreSettings | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [categoryId, setCategoryId] = useState<number | null>(null);
  const [search, setSearch] = useState("");
  const [products, setProducts] = useState<ProductFull[]>([]);
  const [cart, setCart] = useState<CartLine[]>([]);
  const [selected, setSelected] = useState(0);
  const [bill, setBill] = useState<Bill | null>(null);
  const [billError, setBillError] = useState("");
  const [billDiscount, setBillDiscount] = useState("");
  const [customer, setCustomer] = useState<Customer | null>(null);
  const [customerQuery, setCustomerQuery] = useState("");
  const [suggestions, setSuggestions] = useState<Customer[]>([]);
  const [searchingCustomer, setSearchingCustomer] = useState(false);
  const [showCustomerDetail, setShowCustomerDetail] = useState(false);
  const [useCredit, setUseCredit] = useState(false);
  const [pays, setPays] = useState<PayRow[]>([{ method: "cash", amount: "" }]);
  const [draftId, setDraftId] = useState(newUuid());
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [invoice, setInvoice] = useState<Invoice | null>(null);
  const [tab, setTab] = useState<"products" | "bill" | "pay">("products"); // phones/tablets show one panel at a time
  const [showHelp, setShowHelp] = useState(false);
  const [showNewCustomer, setShowNewCustomer] = useState(false);
  const searchRef = useRef<HTMLInputElement>(null);
  const customerRef = useRef<HTMLInputElement>(null);
  const receivedRef = useRef<HTMLInputElement>(null);
  const lastScan = useRef({ code: "", at: 0 });
  const previewSeq = useRef(0);

  const canDiscount = !!user && (user.role === "admin" || user.can_apply_discount);

  useEffect(() => {
    api.get<StoreSettings>("/core/settings/").then((r) => setStore(r.data)).catch(() => undefined);
    api.get<Paginated<Category>>("/catalog/categories/", { params: { limit: 200 } }).then((r) => setCategories(r.data.results)).catch(() => undefined);
    searchRef.current?.focus();
  }, []);

  // ---- product list (category / search)
  useEffect(() => {
    const ctrl = new AbortController();
    const t = setTimeout(() => {
      api.get<Paginated<ProductFull>>("/catalog/products/", { params: { limit: 200, category: categoryId ?? undefined, search: search || undefined, ordering: "name" }, signal: ctrl.signal })
        .then((r) => setProducts(r.data.results)).catch((e: { code?: string }) => { if (e.code !== "ERR_CANCELED") setProducts([]); });
    }, 200);
    return () => { clearTimeout(t); ctrl.abort(); };
  }, [categoryId, search]);

  // ---- server-side bill preview (all money maths happens on the server)
  useEffect(() => {
    if (cart.length === 0) { setBill(null); setBillError(""); return; }
    const seq = ++previewSeq.current;
    const t = setTimeout(async () => {
      try {
        const res = await api.post<Bill>("/sales/preview/", {
          items: cart.map((l) => ({ product: l.product.id, quantity: l.quantity || "0.001", ...(l.discount_percent ? { discount_percent: l.discount_percent } : {}) })),
          bill_discount: billDiscount || "0",
        });
        if (seq === previewSeq.current) { setBill(res.data); setBillError(""); }
      } catch (err) {
        if (seq === previewSeq.current) { setBill(null); setBillError(errorMessage(err)); }
      }
    }, 150);
    return () => clearTimeout(t);
  }, [cart, billDiscount]);

  const addProduct = useCallback((p: ProductFull, qty = 1) => {
    setCart((prev) => {
      const i = prev.findIndex((l) => l.product.id === p.id && !l.discount_percent);
      if (i >= 0) return prev.map((l, n) => (n === i ? { ...l, quantity: String(Number(l.quantity) + qty) } : l));
      return [...prev, { product: p, quantity: String(qty), discount_percent: "" }];
    });
    setSelected(cart.length);
    setNotice("");
  }, [cart.length]);

  async function onSearchEnter(e: FormEvent) {
    e.preventDefault();
    const code = search.trim();
    if (!code) return;
    const debounceMs = store?.scan_debounce_ms ?? 800;
    if (lastScan.current.code === code && Date.now() - lastScan.current.at < debounceMs) { setSearch(""); return; } // accidental double scan
    try {
      const res = await api.get<ProductFull>("/catalog/products/lookup/", { params: { code } });
      lastScan.current = { code, at: Date.now() };
      addProduct(res.data);
      setSearch("");
    } catch {
      if (products.length === 1) { addProduct(products[0]); setSearch(""); }
      else setNotice(products.length === 0 ? `No product found for "${code}".` : "Several products match - click the one you want.");
    }
  }

  function setQty(index: number, value: string) {
    setCart((prev) => prev.map((l, n) => (n === index ? { ...l, quantity: value } : l)));
  }
  function removeLine(index: number) {
    setCart((prev) => prev.filter((_, n) => n !== index));
    setSelected((s) => Math.max(0, Math.min(s, cart.length - 2)));
  }
  function clearBill() {
    if (cart.length && !window.confirm("Clear the whole bill?")) return;
    setCart([]); setBillDiscount(""); setCustomer(null); setUseCredit(false); setPays([{ method: "cash", amount: "" }]); setDraftId(newUuid());
    searchRef.current?.focus();
  }

  function pickCustomer(c: Customer) {
    setCustomer(c); setCustomerQuery(""); setSuggestions([]); setNotice("");
  }

  // Live customer search: type a name, phone number or customer ID - no "Find" button needed.
  // A full phone number or an exact customer ID selects the customer automatically.
  useEffect(() => {
    const q = customerQuery.trim();
    if (customer || q.length < 2) { setSuggestions([]); setSearchingCustomer(false); return; }
    const ctrl = new AbortController();
    setSearchingCustomer(true);
    const t = setTimeout(async () => {
      try {
        const looksLikePhone = /^[\d\s+()-]+$/.test(q);
        const digits = q.replace(/\D/g, "");
        const res = await api.get<Paginated<Customer>>("/customers/", { params: { search: looksLikePhone ? digits : q, limit: 6 }, signal: ctrl.signal });
        const rows = res.data.results;
        setSuggestions(rows); setSearchingCustomer(false);
        const exact = rows.find((c) => c.code.toLowerCase() === q.toLowerCase()
          || (looksLikePhone && digits.length >= 10 && (c.phone ?? "").replace(/\D/g, "").endsWith(digits.slice(-10))));
        if (exact) pickCustomer(exact);
      } catch (err) {
        if ((err as { code?: string }).code !== "ERR_CANCELED") setSearchingCustomer(false);
      }
    }, 200);
    return () => { clearTimeout(t); ctrl.abort(); };
  }, [customerQuery, customer]);

  function onCustomerEnter(e: FormEvent) {
    e.preventDefault();
    if (suggestions[0]) pickCustomer(suggestions[0]);
  }

  async function refreshCustomer() {
    if (!customer) return;
    try { const res = await api.get<Customer>(`/customers/${customer.id}/`); setCustomer(res.data); } catch { /* keep what we have */ }
  }

  // ---- totals shown to the cashier: bill comes from the server; change/due are display-only helpers
  const total = bill ? Number(bill.grand_total) : 0;
  const tendered = pays.reduce((s, p) => s + (Number(p.amount) || 0), 0);
  const exact = pays.length === 1 && pays[0].amount === "";
  const change = useCredit || exact ? 0 : Math.max(0, tendered - total);
  const due = useCredit ? total : exact ? 0 : Math.max(0, total - tendered);

  async function generate() {
    if (busy || !bill || cart.length === 0) return;
    if (!bill.stock_ok) { setNotice("Some items are out of stock. Reduce the quantity or remove them."); return; }
    const payments = useCredit ? [] : exact
      ? [{ method: pays[0].method, amount: bill.grand_total }]
      : pays.filter((p) => Number(p.amount) > 0).map((p) => ({ method: p.method, amount: p.amount }));
    if (!useCredit && payments.length === 0 && total > 0) { setNotice("Enter the amount received."); receivedRef.current?.focus(); return; }
    setBusy(true);
    try {
      const res = await api.post<Invoice>("/sales/invoices/", {
        client_uuid: draftId, customer: customer?.id ?? null, bill_discount: billDiscount || "0", payments,
        items: cart.map((l) => ({ product: l.product.id, quantity: l.quantity, ...(l.discount_percent ? { discount_percent: l.discount_percent } : {}) })),
      });
      setInvoice(res.data);
      setCart([]); setBillDiscount(""); setCustomer(null); setUseCredit(false); setPays([{ method: "cash", amount: "" }]); setDraftId(newUuid()); setNotice("");
    } catch (err) {
      setNotice(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  // ---- keyboard shortcuts (centralised)
  // Core POS keys come first so they always win; category keys are added after
  // and any category key that clashes with a core key is skipped (its alternative still works).
  const shortcuts: Shortcut[] = (() => {
    const list: Shortcut[] = [
      { combo: "F1", description: "Show shortcuts help", handler: () => setShowHelp(true) },
      { combo: "F2", description: "Focus product search / barcode", handler: () => searchRef.current?.focus() },
      { combo: "F3", description: "Focus customer lookup", handler: () => customerRef.current?.focus() },
      { combo: "F4", description: "Focus amount received", handler: () => receivedRef.current?.focus() },
      { combo: "F6", description: "Edit quantity of selected line", handler: () => document.getElementById(`qty-${selected}`)?.focus() },
      { combo: "F7", description: "Remove selected line", handler: () => cart[selected] && removeLine(selected) },
      { combo: "F8", description: "Clear the bill (asks to confirm)", handler: clearBill },
      { combo: "F9", description: "Generate bill", handler: generate },
      { combo: "Ctrl+Enter", description: "Generate bill", handler: generate },
      { combo: "Escape", description: "Close dialog", handler: () => { setShowHelp(false); setShowNewCustomer(false); } },
    ];
    const taken = new Set(list.map((s) => s.combo));
    categories.forEach((c, index) => {
      const select = () => { setCategoryId(c.id); setSearch(""); setTab("products"); searchRef.current?.focus(); };
      if (c.shortcut_key && !taken.has(c.shortcut_key)) {
        list.push({ combo: c.shortcut_key, description: `Open ${c.name}`, handler: select });
        taken.add(c.shortcut_key);
      }
      const alt = posAlternatives(index);
      if (alt && !taken.has(alt)) {
        list.push({ combo: alt, description: `Open ${c.name} (alternative)`, handler: select });
        taken.add(alt);
      }
    });
    return list;
  })();
  useShortcuts(shortcuts, !invoice);

  function fullscreen() {
    if (document.fullscreenElement) void document.exitFullscreen();
    else void document.documentElement.requestFullscreen?.();
  }

  const statusColor: Record<string, string> = { ok: "text-[#146c37]", low: "text-nisha-yellow-dark", out: "text-nisha-red" };

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-2 border-b-2 border-nisha-yellow bg-white px-2 py-1.5 text-xs sm:gap-3 sm:px-3 sm:text-sm">
        <span className="font-display text-sm font-extrabold text-nisha-green-dark sm:text-base">🧾 Billing counter</span>
        <div className="ml-auto flex items-center gap-1.5 overflow-x-auto sm:gap-2">
          <button className={`hidden md:block ${headerBtn}`} onClick={() => setShowHelp(true)}>Shortcuts (F1)</button>
          <button className={`hidden md:block ${headerBtn}`} onClick={fullscreen}>Full screen</button>
        </div>
      </div>

      <div className="grid min-h-0 flex-1 grid-cols-1 gap-2 p-2 lg:grid-cols-[340px_1fr_340px] xl:grid-cols-[400px_1fr_380px]">
        {/* LEFT: categories + products */}
        <section style={{ animationDelay: "0ms" }} className={`${tab === "products" ? "flex" : "hidden"} animate-fade-up min-h-0 flex-col rounded-2xl bg-white shadow-card lg:flex`}>
          <form onSubmit={onSearchEnter} className="border-b p-2">
            <input ref={searchRef} data-pos-search="true" className="input" placeholder="Scan barcode / search (F2)" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search products or scan barcode" />
          </form>
          <div className="flex max-h-[38%] flex-wrap gap-1 overflow-auto border-b p-2">
            <button className={`rounded px-2 py-1 text-xs font-semibold transition duration-200 ${categoryId === null ? "bg-nisha-orange text-nisha-ink shadow-glow" : "bg-slate-100 hover:bg-nisha-green-soft"}`} onClick={() => setCategoryId(null)}>All</button>
            {categories.map((c, i) => (
              <button key={c.id} onClick={() => { setCategoryId(c.id); setSearch(""); }} title={posAlternatives(i) ?? ""}
                className={`rounded px-2 py-1 text-left text-xs font-semibold transition duration-200 ${categoryId === c.id ? "bg-nisha-orange text-nisha-ink shadow-glow" : "bg-slate-100 hover:-translate-y-0.5 hover:bg-nisha-green-soft"}`}>
                {c.name} <span className="opacity-70">({c.product_count})</span>
                {(c.shortcut_key || posAlternatives(i)) && <span className="ml-1 rounded bg-nisha-yellow/70 px-1 text-[10px] text-black">{c.shortcut_key || posAlternatives(i)}</span>}
              </button>
            ))}
          </div>
          <div className="flex items-center justify-between border-b bg-nisha-green-soft px-3 py-1 text-xs font-semibold">
            <span>{categoryId === null ? "All products" : categories.find((c) => c.id === categoryId)?.name}</span>
            <span>{products.length} items</span>
          </div>
          <div className="flex min-h-0 flex-1 flex-col gap-1 overflow-auto p-2">
            {products.map((p) => (
              <button key={p.id} onClick={() => addProduct(p)} className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-left transition duration-150 hover:-translate-y-px hover:border-nisha-orange hover:bg-nisha-green-soft hover:shadow-md active:scale-[0.98]">
                <div className="min-w-0 truncate text-sm font-semibold">{p.name}</div>
                <div className="shrink-0 text-right text-xs">
                  <b className="text-sm">₹{inr(p.selling_price)}</b>
                  <div className={statusColor[p.stock_status]}>{p.stock_status === "out" ? "Out" : num(p.current_stock)}</div>
                </div>
              </button>
            ))}
            {products.length === 0 && <div className="p-4 text-center text-sm text-slate-500">No products found.</div>}
          </div>
        </section>

        {/* CENTER: current invoice */}
        <section style={{ animationDelay: "80ms" }} className={`${tab === "bill" ? "flex" : "hidden"} animate-fade-up min-h-0 flex-col rounded-2xl bg-white shadow-card lg:flex`}>
          <div className="flex-1 overflow-auto">
            <table className="w-full min-w-[640px] text-sm">
              <thead className="sticky top-0 bg-nisha-ink text-left text-white [&>tr>th]:border-b-[3px] [&>tr>th]:border-nisha-orange">
                <tr><th className="px-2 py-2">#</th><th>ID</th><th>Product</th><th className="text-right">Price</th><th className="w-28 text-center">Qty</th>
                  <th className="text-right">Disc.</th><th className="text-right">GST</th><th className="pr-2 text-right">Total</th><th /></tr>
              </thead>
              <tbody>
                {cart.map((l, i) => {
                  const bl = bill?.lines[i];
                  return (
                    <tr key={l.product.id + "-" + i} onClick={() => setSelected(i)} className={`animate-row-in border-b transition-colors ${selected === i ? "bg-nisha-green-soft shadow-[inset_3px_0_0_#FF7A00]" : ""} ${bl && !bl.stock_ok ? "bg-red-50" : ""}`}>
                      <td className="px-2 py-1.5">{i + 1}</td>
                      <td className="text-xs text-slate-500">{l.product.sku}</td>
                      <td><div className="font-medium">{l.product.name}</div><div className="text-xs text-slate-500">{l.product.brand_name ?? ""} {bl && !bl.stock_ok ? <b className="text-nisha-red">· only {num(bl.stock_available)} in stock</b> : null}</div></td>
                      <td className="text-right">{inr(l.product.selling_price)}</td>
                      <td className="text-center">
                        <div className="inline-flex items-center gap-1">
                          <button className="btn btn-secondary px-2 py-0.5" onClick={() => setQty(i, String(Math.max(0.001, Number(l.quantity) - 1)))} aria-label="Decrease">−</button>
                          <input id={`qty-${i}`} className="w-14 rounded border px-1 py-0.5 text-center transition focus:border-nisha-green focus:outline-none focus:ring-2 focus:ring-nisha-green/30" inputMode="decimal" value={l.quantity}
                            onChange={(e) => /^\d*\.?\d{0,3}$/.test(e.target.value) && setQty(i, e.target.value)}
                            onKeyDown={(e) => e.key === "Enter" && searchRef.current?.focus()} aria-label={`Quantity of ${l.product.name}`} />
                          <button className="btn btn-secondary px-2 py-0.5" onClick={() => setQty(i, String(Number(l.quantity) + 1))} aria-label="Increase">+</button>
                        </div>
                      </td>
                      <td className="text-right text-nisha-red">{bl && Number(bl.discount_amount) > 0 ? <span title={bl.discount_label}>-{inr(bl.discount_amount)}</span> : ""}</td>
                      <td className="text-right text-xs">{bl ? `${num(bl.tax_rate)}%` : ""}</td>
                      <td className="pr-2 text-right font-semibold">{bl ? inr(bl.line_total) : "..."}</td>
                      <td><button className="px-2 text-nisha-red transition hover:scale-125" onClick={(e) => { e.stopPropagation(); removeLine(i); }} aria-label={`Remove ${l.product.name}`}>✕</button></td>
                    </tr>
                  );
                })}
                {cart.length === 0 && (
                  <tr><td colSpan={9} className="p-12 text-center text-slate-400">
                    <div className="mb-2 animate-float text-4xl" aria-hidden>🛒</div>
                    Scan a barcode or pick a product to start the bill.
                  </td></tr>
                )}
              </tbody>
            </table>
          </div>
          {bill && bill.offers_applied.length > 0 && <div className="border-t bg-nisha-mint px-3 py-1 text-xs text-[#146c37]">Offers applied: <b>{bill.offers_applied.join(", ")}</b></div>}
          {bill && bill.offers_needing_authorization.length > 0 && <div className="border-t bg-nisha-yellow/25 px-3 py-1 text-xs font-bold text-nisha-ink">Offer needs authorisation: {bill.offers_needing_authorization.join(", ")}</div>}
          {billError && <div className="border-t bg-red-50 px-3 py-1 text-sm text-nisha-red" role="alert">{billError}</div>}
        </section>

        {/* RIGHT: customer, totals, payment */}
        <section style={{ animationDelay: "160ms" }} className={`${tab === "pay" ? "flex" : "hidden"} animate-fade-up min-h-0 flex-col gap-2 overflow-auto lg:flex`}>
          <div className="rounded-2xl bg-white p-3 shadow-card">
            <div className="mb-1 text-xs font-extrabold tracking-wide text-slate-600">CUSTOMER (F3)</div>
            {customer ? (
              <div className="animate-pop text-sm">
                <div className="flex items-center justify-between"><b className="text-base">{customer.name}</b><button className="text-xs font-bold text-nisha-red" onClick={() => { setCustomer(null); setUseCredit(false); }}>Remove</button></div>
                <div className="text-slate-600">{customer.code} · {customer.phone ?? "no phone"}</div>
                <div className="mt-1 flex flex-wrap gap-x-4 text-xs">
                  <span>Owes: <b className={Number(customer.outstanding_balance) > 0 ? "text-nisha-red" : ""}>₹{inr(customer.outstanding_balance)}</b></span>
                  {customer.credit_eligible && <span>Credit available: <b>₹{inr(customer.available_credit)}</b></span>}
                </div>
                <button type="button" className="btn btn-secondary mt-2 w-full" onClick={() => setShowCustomerDetail(true)}>📋 Purchase history & details</button>
              </div>
            ) : (
              <form onSubmit={onCustomerEnter} className="space-y-1.5">
                <div className="flex gap-1">
                  <input ref={customerRef} className="input" placeholder="Type name / phone / ID - blank = walk-in" value={customerQuery} onChange={(e) => setCustomerQuery(e.target.value)} autoComplete="off" aria-label="Find customer by name, phone or ID" />
                  <button type="button" className="btn btn-secondary px-2" onClick={() => setShowNewCustomer(true)}>+ New</button>
                </div>
                {searchingCustomer && <div className="px-1 text-xs font-semibold text-slate-500">Searching...</div>}
                {suggestions.length > 0 && (
                  <ul className="max-h-56 divide-y overflow-auto rounded-xl border border-nisha-green/30 bg-white shadow-card" role="listbox">
                    {suggestions.map((c) => (
                      <li key={c.id}>
                        <button type="button" role="option" aria-selected="false" className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-sm transition hover:bg-nisha-green-soft" onClick={() => pickCustomer(c)}>
                          <span className="min-w-0"><b className="block truncate">{c.name}</b><span className="text-xs text-slate-600">{c.code} · {c.phone ?? "no phone"}</span></span>
                          {Number(c.outstanding_balance) > 0 && <span className="shrink-0 rounded-full bg-nisha-yellow px-2 py-0.5 text-xs font-bold text-nisha-ink">owes ₹{inr(c.outstanding_balance)}</span>}
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
                {!searchingCustomer && suggestions.length === 0 && customerQuery.trim().length >= 3 && (
                  <div className="rounded-xl bg-nisha-yellow/25 px-3 py-2 text-xs font-bold text-nisha-ink">No saved customer found. Tap <b>+ New</b> to register, or continue as walk-in.</div>
                )}
              </form>
            )}
          </div>

          <div className="rounded-2xl bg-white p-3 text-sm shadow-card">
            <Row label="Subtotal" value={bill ? `₹ ${inr(bill.subtotal)}` : "-"} />
            <div className="flex items-center justify-between py-0.5"><span>Discount (₹)</span>
              {canDiscount
                ? <input className="w-24 rounded border px-1 py-0.5 text-right transition focus:border-nisha-green focus:outline-none focus:ring-2 focus:ring-nisha-green/30" inputMode="decimal" placeholder="0.00" value={billDiscount} onChange={(e) => /^\d*\.?\d{0,2}$/.test(e.target.value) && setBillDiscount(e.target.value)} aria-label="Bill discount" />
                : <span>- ₹ {inr(bill?.discount_total ?? 0)}</span>}
            </div>
            {canDiscount && bill && <Row label="Total discount" value={`- ₹ ${inr(bill.discount_total)}`} />}
            <Row label="Taxable amount" value={bill ? `₹ ${inr(bill.taxable_amount)}` : "-"} />
            <Row label="GST" value={bill ? `₹ ${inr(bill.tax_total)}` : "-"} />
            {bill && Number(bill.round_off) !== 0 && <Row label="Round off" value={`₹ ${inr(bill.round_off)}`} />}
            <div className="mt-1 flex items-center justify-between rounded-xl bg-nisha-ink px-3 py-2.5 text-lg font-extrabold text-white shadow-lg ring-2 ring-nisha-orange/50">
              <span>Grand Total</span>
              <span key={bill?.grand_total ?? "0"} className="animate-pop text-nisha-orange">₹ {inr(bill?.grand_total ?? 0)}</span>
            </div>
            {bill && Number(bill.savings) > 0 && <div className="animate-pop mt-1.5 rounded-lg bg-nisha-mint py-1 text-center text-xs font-semibold text-[#146c37]">You save ₹ {inr(bill.savings)}</div>}
            <div className="mt-1 text-center text-xs text-slate-500">{bill ? `${bill.total_items} items · qty ${num(bill.total_quantity)}` : ""}</div>
          </div>

          <div className="rounded-2xl bg-white p-3 text-sm shadow-card">
            <div className="mb-1 text-xs font-semibold text-slate-500">PAYMENT (F4)</div>
            {pays.map((p, i) => (
              <div key={i} className="mb-1 flex gap-1">
                <select className="input w-24 px-1" value={p.method} disabled={useCredit} onChange={(e) => setPays((prev) => prev.map((r, n) => (n === i ? { ...r, method: e.target.value as PayRow["method"] } : r)))}>
                  {METHODS.map((m) => <option key={m.key} value={m.key}>{m.label}</option>)}
                </select>
                <input ref={i === 0 ? receivedRef : undefined} className="input" inputMode="decimal" disabled={useCredit} placeholder={i === 0 ? "Amount received (blank = exact)" : "Amount"}
                  value={p.amount} onChange={(e) => /^\d*\.?\d{0,2}$/.test(e.target.value) && setPays((prev) => prev.map((r, n) => (n === i ? { ...r, amount: e.target.value } : r)))}
                  onKeyDown={(e) => e.key === "Enter" && void generate()} />
                {i > 0 && <button className="px-1 text-nisha-red" onClick={() => setPays((prev) => prev.filter((_, n) => n !== i))} aria-label="Remove payment">✕</button>}
              </div>
            ))}
            <div className="flex gap-1">
              <button className="btn btn-secondary flex-1 py-1" disabled={useCredit || pays.length >= 3} onClick={() => setPays((prev) => [...prev, { method: "upi", amount: "" }])}>+ Split</button>
              <button className="btn btn-secondary flex-1 py-1" disabled={useCredit} onClick={() => setPays([{ method: pays[0].method, amount: bill ? bill.grand_total : "" }])}>Exact</button>
              <label className={`flex flex-1 items-center justify-center gap-1 rounded border text-xs ${customer?.credit_eligible ? "" : "opacity-40"}`}>
                <input type="checkbox" className="accent-nisha-orange" disabled={!customer?.credit_eligible} checked={useCredit} onChange={(e) => setUseCredit(e.target.checked)} /> On credit
              </label>
            </div>
            <Row label="Change due" value={`₹ ${inr(change)}`} />
            <Row label="Amount due (credit)" value={`₹ ${inr(due)}`} danger={due > 0} />
            <div className="text-[10px] text-slate-400">Change/due shown here are a convenience; the server recalculates and validates everything.</div>
          </div>

          {notice && <div role="alert" className="animate-pop rounded-lg bg-red-50 px-3 py-2 text-sm text-nisha-red">{notice}</div>}
          <button className={`btn btn-primary py-3 text-base ${bill && bill.stock_ok && !busy ? "glow-ring" : ""}`} disabled={busy || !bill || !bill.stock_ok} onClick={() => void generate()}>{busy ? "Saving..." : "Generate Bill (F9)"}</button>
          <button className="btn btn-secondary" onClick={clearBill} disabled={cart.length === 0}>Clear bill (F8)</button>
        </section>
      </div>

      <nav className="grid grid-cols-3 border-t bg-white shadow-[0_-6px_18px_-8px_rgba(0,0,0,.25)] lg:hidden" aria-label="POS panels">
        {([["products", "🛒 Products"], ["bill", `🧾 Bill${cart.length ? ` (${cart.length})` : ""}`], ["pay", `💳 Pay ₹${inr(bill?.grand_total ?? 0)}`]] as const).map(([key, label]) => (
          <button key={key} onClick={() => setTab(key)} className={`py-3 text-sm font-bold transition duration-200 ${tab === key ? "bg-nisha-ink text-nisha-orange" : "text-slate-700 active:bg-slate-100"}`}>{label}</button>
        ))}
      </nav>

      {invoice && store && <InvoiceDialog invoice={invoice} store={store} canAct onClose={() => { setInvoice(null); searchRef.current?.focus(); }} />}
      {showHelp && <HelpDialog shortcuts={shortcuts} onClose={() => setShowHelp(false)} />}
      {showNewCustomer && <NewCustomerDialog initial={customerQuery.trim()} onClose={() => setShowNewCustomer(false)} onCreated={(c) => { pickCustomer(c); setShowNewCustomer(false); }} />}
      {showCustomerDetail && customer && <CustomerDetail customer={customer} isAdmin={user?.role === "admin"} canPay={user?.role === "admin" || !!user?.can_record_credit_payments}
        onEdit={user?.role === "admin" ? () => navigate("/admin/customers") : undefined} onClose={() => { setShowCustomerDetail(false); void refreshCustomer(); }} />}
    </div>
  );
}

function Row({ label, value, danger }: { label: string; value: string; danger?: boolean }) {
  return <div className={`flex justify-between py-0.5 ${danger ? "font-bold text-nisha-red" : ""}`}><span>{label}</span><span>{value}</span></div>;
}

function HelpDialog({ shortcuts, onClose }: { shortcuts: Shortcut[]; onClose: () => void }) {
  return (
    <Modal title="Keyboard shortcuts" onClose={onClose} wide>
      <div className="grid max-h-[60vh] grid-cols-2 gap-x-6 overflow-auto text-sm">
        {shortcuts.map((s, i) => <div key={i} className="flex justify-between border-b py-1"><span>{s.description}</span><kbd className="rounded bg-nisha-ink px-1.5 font-mono text-xs text-white">{s.combo}</kbd></div>)}
      </div>
      <p className="mt-3 text-xs text-slate-500">Browsers reserve some combinations (Ctrl+F, Ctrl+S, Ctrl+P, Ctrl+H, Ctrl+D, Ctrl+R, Ctrl+O) and may open their own feature instead. Every category also has an Alt+number alternative, and can always be clicked. While typing in a text box, Ctrl+C / Ctrl+V keep their copy/paste meaning.</p>
    </Modal>
  );
}

function NewCustomerDialog({ initial, onClose, onCreated }: { initial: string; onClose: () => void; onCreated: (c: Customer) => void }) {
  const isPhone = /^[\d\s+()-]{6,}$/.test(initial);
  const [error, setError] = useState("");
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    try {
      const res = await api.post<Customer>("/customers/", { name: f.get("name"), phone: f.get("phone") || null });
      onCreated(res.data);
    } catch (err) { setError(errorMessage(err)); }
  }
  return (
    <Modal title="New customer" onClose={onClose}>
      <form onSubmit={submit} className="space-y-3">
        {error && <div role="alert" className="rounded bg-red-50 px-3 py-2 text-sm text-nisha-red">{error}</div>}
        <NameInput name="name" className="input" placeholder="Name *" defaultValue={!isPhone && !/^cus-/i.test(initial) ? initial : ""} required autoFocus />
        <PhoneInput name="phone" className="input" defaultValue={isPhone ? initial.replace(/\D/g, "").slice(-10) : ""} />
        <div className="flex justify-end gap-2"><button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button><button className="btn btn-primary">Save</button></div>
      </form>
    </Modal>
  );
}