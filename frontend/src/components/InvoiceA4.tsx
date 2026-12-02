import type { Invoice, StoreSettings } from "../types";
import { inr, num } from "../lib/format";

/** A4 invoice built entirely from HTML/CSS and live data (the reference picture is NOT used as an image). */
export default function InvoiceA4({ invoice, store, printable = true }: { invoice: Invoice; store: StoreSettings; printable?: boolean }) {
  const methods = new Set(invoice.payments.map((p) => p.method));
  const when = new Date(invoice.created_at);
  const date = when.toLocaleDateString("en-GB").replace(/\//g, "-");
  const time = when.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
  const gst = new Map<string, number>();
  invoice.items.forEach((i) => gst.set(i.tax_rate, (gst.get(i.tax_rate) ?? 0) + Number(i.tax_amount)));

  return (
    <div className={`invoice-a4 mx-auto flex flex-col shadow ${printable ? "print-area" : ""}`} style={{ fontSize: 13 }}>
      {/* header */}
      <div className="relative h-[132px] overflow-hidden bg-white">
        <img src="/brand/nisha-logo.png" alt="NISHA SUPERMARKET" className="absolute left-3 top-1 h-[124px] w-[124px] object-contain" />
        <div className="absolute left-[150px] top-8">
          <div className="text-[26px] font-extrabold leading-none text-nisha-green">{store.store_name}</div>
          <div className="mt-2 text-[11px] font-bold tracking-wide text-nisha-red">{(store.tagline || "").toUpperCase()}</div>
        </div>
        <div className="absolute right-5 top-3 text-right">
          <div className="text-[20px] font-extrabold text-nisha-green">{store.phone}</div>
          <div className="ml-auto mt-1 w-[210px] text-[11px] leading-tight text-slate-600">{store.address}</div>
          {store.gstin && <div className="text-[11px] text-slate-600">GSTIN: {store.gstin}</div>}
        </div>
        <div className="absolute bottom-0 right-0 h-[52px] w-[330px] bg-nisha-yellow" style={{ clipPath: "polygon(0 100%, 100% 0, 100% 100%)" }} />
        <div className="absolute bottom-0 right-0 h-[42px] w-[300px] bg-nisha-red" style={{ clipPath: "polygon(0 100%, 100% 0, 100% 100%)" }} />
        <div className="absolute bottom-2 right-3 text-right text-[13px] font-extrabold leading-tight">
          <div className="text-white">SHOP MORE</div><div className="text-nisha-yellow">SAVE MORE</div>
        </div>
      </div>

      <div className="space-y-3 px-7 pt-3">
        <div className="flex items-start justify-between">
          <div className="rounded-md bg-nisha-red px-12 py-1.5 text-[26px] font-extrabold tracking-wide text-white">INVOICE</div>
          <div className="rounded-md bg-red-50 px-4 py-2 text-[12px]">
            <div className="flex gap-6"><span className="w-14 text-slate-500">Bill No</span><b>: {invoice.invoice_number}</b></div>
            <div className="flex gap-6"><span className="w-14 text-slate-500">Date</span><b>: {date} {time}</b></div>
          </div>
        </div>
        <div className="rounded-md bg-green-50 px-4 py-3 text-[13px]">
          <div className="flex"><span className="w-32 text-slate-600">Customer Name</span><b>: {invoice.customer_name}</b></div>
          <div className="mt-1 flex"><span className="w-32 text-slate-600">Customer ID</span><b>: {invoice.customer_code || "-"}{invoice.customer_phone ? `   Phone: ${invoice.customer_phone}` : ""}</b></div>
        </div>

        <table className="w-full border-collapse text-[13px]">
          <thead>
            <tr className="bg-nisha-red text-white">
              <th className="w-12 py-1.5">S.No</th><th className="w-24">Product ID</th><th className="text-left">Product Name</th>
              <th className="w-24 text-right">Rate (₹)</th><th className="w-14 text-right">Qty</th><th className="w-28 pr-2 text-right">Total (₹)</th>
            </tr>
          </thead>
          <tbody>
            {invoice.items.map((i, n) => (
              <tr key={i.id} className="border-b border-slate-300">
                <td className="py-1.5 text-center">{n + 1}</td><td className="text-center">{i.product_code}</td>
                <td>{i.product_name}</td><td className="text-right">{inr(i.unit_price)}</td>
                <td className="text-right">{num(i.quantity)}</td><td className="pr-2 text-right">{inr(i.gross_amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>

        <div className="grid grid-cols-[250px_1fr] gap-5 pt-1">
          <div className="space-y-3">
            <div className="grid grid-cols-2 overflow-hidden rounded-lg">
              <div className="bg-red-50 p-3"><div className="font-bold text-nisha-red">Total Items</div><div className="text-[28px] font-extrabold text-nisha-red">{invoice.total_items}</div></div>
              <div className="bg-blue-50 p-3"><div className="font-bold text-nisha-blue">Total Quantity</div><div className="text-[28px] font-extrabold text-nisha-blue">{num(invoice.total_quantity)}</div></div>
            </div>
            <div className="rounded-lg border-2 border-nisha-green bg-green-50 p-3">
              <div className="text-[16px] font-bold text-nisha-green">You Saved</div>
              <div className="flex items-end justify-between"><span className="text-[28px] font-extrabold text-nisha-green">₹ {inr(invoice.discount_total)}</span><b className="text-nisha-green">Today!</b></div>
            </div>
          </div>
          <div className="overflow-hidden rounded-md border border-slate-300 text-[13px]">
            <Line label="Subtotal" value={`₹ ${inr(invoice.subtotal)}`} />
            <Line label="Discount (₹)" value={`- ₹ ${inr(invoice.discount_total)}`} />
            <Line label={invoice.prices_include_tax ? "Taxable Amount (excl. GST)" : "Taxable Amount"} value={`₹ ${inr(invoice.taxable_amount)}`} />
            {[...gst.entries()].filter(([, v]) => v !== 0 || gst.size === 1).map(([rate, v]) => <Line key={rate} label={`GST (${num(rate)}%)`} value={`₹ ${inr(v)}`} />)}
            {Number(invoice.round_off) !== 0 && <Line label="Round off" value={`₹ ${inr(invoice.round_off)}`} />}
            <div className="flex items-center justify-between bg-nisha-yellow px-3 py-2.5 text-[17px] font-extrabold">
              <span>Grand Total</span><span className="text-nisha-red">₹ {inr(invoice.grand_total)}</span>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-4 pt-1 text-[13px]">
          <span className="rounded-md bg-nisha-red px-3 py-1 text-[12px] font-bold text-white">Payment Method</span>
          {["cash", "upi", "card", "other"].map((m) => (
            <label key={m} className="flex items-center gap-1.5">
              <span className="flex h-4 w-4 items-center justify-center rounded-sm border-2 border-nisha-blue text-[12px] leading-none text-nisha-blue">{methods.has(m) ? "✓" : ""}</span>
              {m === "upi" ? "UPI" : m[0].toUpperCase() + m.slice(1)}
            </label>
          ))}
          {Number(invoice.amount_due) > 0 && <b className="text-nisha-red">On credit: ₹ {inr(invoice.amount_due)}</b>}
          <span className="ml-auto text-slate-500">Received By</span>
          <span className="w-28 border-b border-black text-[11px] text-slate-500">{invoice.cashier_name}</span>
        </div>
      </div>

      <div className="mt-auto pt-5">
        {store.invoice_banner ? (
          <img src={store.invoice_banner} alt="" className="h-[96px] w-full object-fill" />
        ) : (
          <div className="relative flex h-[96px] flex-col items-center justify-center overflow-hidden bg-nisha-green text-center text-[22px] font-extrabold text-nisha-yellow">
            <div className="absolute inset-x-0 top-0 h-2 bg-nisha-yellow" /><div className="absolute inset-x-0 bottom-0 h-3 bg-nisha-red" />
            {(store.thank_you_text || "Thank You for Shopping With Us! Visit Again!").split("! ").map((part, i, arr) => (
              <div key={i}>{part}{i < arr.length - 1 ? "!" : ""}</div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function Line({ label, value }: { label: string; value: string }) {
  return <div className="flex justify-between border-b border-slate-200 bg-slate-50 px-3 py-2"><span>{label}</span><b>{value}</b></div>;
}
