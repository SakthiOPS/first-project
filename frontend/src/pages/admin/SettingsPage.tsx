import { FormEvent, useEffect, useState } from "react";
import { api, errorMessage } from "../../api/client";
import { PhoneInput } from "../../components/FormInputs";
import type { StoreSettings } from "../../types";

export default function SettingsPage() {
  const [s, setS] = useState<StoreSettings | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  useEffect(() => { api.get<StoreSettings>("/core/settings/").then((r) => setS(r.data)).catch((e) => setError(errorMessage(e))); }, []);
  if (!s) return <div className="text-slate-500">{error || "Loading..."}</div>;

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    for (const flag of ["allow_negative_stock", "prices_include_tax", "round_off_to_rupee"]) f.set(flag, f.get(flag) ? "true" : "false");
    const banner = f.get("invoice_banner");
    if (banner instanceof File && banner.size === 0) f.delete("invoice_banner");
    try { const res = await api.patch<StoreSettings>("/core/settings/", f); setS(res.data); setMessage("Settings saved."); setError(""); } catch (err) { setError(errorMessage(err)); setMessage(""); }
  }
  const text = (name: keyof StoreSettings, label: string, type = "text") => (
    <div><label className="label">{label}</label><input name={name} type={type} className="input" defaultValue={String(s[name] ?? "")} /></div>
  );
  const check = (name: keyof StoreSettings, label: string, hint?: string) => (
    <label className="flex items-start gap-2 text-sm"><input type="checkbox" name={name} defaultChecked={Boolean(s[name])} className="mt-1" /><span>{label}{hint && <span className="block text-xs text-slate-500">{hint}</span>}</span></label>
  );
  return (
    <form onSubmit={submit} className="mx-auto max-w-4xl space-y-5" key={JSON.stringify(s)}>
      <h1 className="text-2xl font-bold">Store settings</h1>
      {message && <div className="rounded bg-nisha-green-soft px-3 py-2 text-sm">{message}</div>}
      {error && <div role="alert" className="rounded bg-red-50 px-3 py-2 text-sm text-nisha-red">{error}</div>}
      <section className="card grid gap-3 sm:grid-cols-2"><h2 className="font-semibold sm:col-span-2">Store details (printed on invoices)</h2>
        {text("store_name", "Store name")}{text("tagline", "Tagline")}<div><label className="label">Phone (10 digits)</label><PhoneInput name="phone" className="input" defaultValue={s.phone} /></div>{text("email", "Email", "email")}{text("gstin", "GSTIN")}{text("address", "Address")}
        {text("invoice_prefix", "Invoice number prefix")}{text("walk_in_customer_name", "Walk-in customer label")}{text("thank_you_text", "Thank-you text")}
        <div><label className="label">Invoice footer banner (optional image)</label><input type="file" name="invoice_banner" accept="image/*" className="input" />{s.invoice_banner && <img src={s.invoice_banner} alt="" className="mt-2 h-12 rounded border" />}</div></section>
      <section className="card grid gap-3 sm:grid-cols-2"><h2 className="font-semibold sm:col-span-2">Billing rules</h2>
        {text("default_gst_rate", "Default GST % (for new products)", "number")}{text("return_window_days", "Return window (days)", "number")}{text("scan_debounce_ms", "Ignore repeat scan within (ms)", "number")}
        <div><label className="label">Default print format</label><select name="default_receipt_format" className="input" defaultValue={s.default_receipt_format}><option value="80mm">80mm thermal</option><option value="58mm">58mm thermal</option><option value="a4">A4 invoice</option></select></div>
        {check("prices_include_tax", "Selling prices already include GST", "Off = GST is added on top of the price (as on your sample invoice). Changing this affects NEW bills only.")}
        {check("round_off_to_rupee", "Round the grand total to the nearest rupee")}{check("allow_negative_stock", "Allow selling when stock is insufficient", "Normally off: billing is blocked if stock runs out.")}</section>
      <section className="card grid gap-3 sm:grid-cols-2"><h2 className="font-semibold sm:col-span-2">Thermal printer (ESC/POS, printed by the server PC)</h2>
        {text("thermal_printer_name", "Windows printer name")}{text("printer_host", "OR network printer IP")}{text("printer_port", "Network port", "number")}</section>
      <button className="btn btn-primary">Save settings</button>
    </form>
  );
}
