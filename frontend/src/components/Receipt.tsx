import type { Invoice, StoreSettings } from "../types";
import { inr, num } from "../lib/format";

/** Thermal receipt (58mm / 80mm) rendered from live data. Print with the browser print dialog. */
export default function Receipt({ invoice, store, width, printable = true }: {
  invoice: Invoice; store: StoreSettings; width: 58 | 80; printable?: boolean;
}) {
  const when = new Date(invoice.created_at);
  const gst = new Map<string, number>();
  invoice.items.forEach((i) => gst.set(i.tax_rate, (gst.get(i.tax_rate) ?? 0) + Number(i.tax_amount)));
  return (
    <div className={`receipt receipt-${width} mx-auto shadow ${printable ? "print-area" : ""}`}>
      <div style={{ textAlign: "center" }}>
        <img src="/brand/nisha-logo.png" alt="" style={{ height: width === 80 ? 54 : 40, margin: "0 auto", filter: "grayscale(1) contrast(1.4)" }} />
        <div style={{ fontWeight: 700, fontSize: width === 80 ? 14 : 12 }}>{store.store_name}</div>
        <div>{store.address}</div>
        {store.phone && <div>Ph: {store.phone}</div>}
        {store.gstin && <div>GSTIN: {store.gstin}</div>}
      </div>
      <div className="rule" />
      <div>Bill: {invoice.invoice_number}</div>
      <div>Date: {when.toLocaleDateString("en-GB")} {when.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}</div>
      <div>Customer: {invoice.customer_name}{invoice.customer_code ? ` (${invoice.customer_code})` : ""}</div>
      <div className="rule" />
      <div className="row" style={{ fontWeight: 700 }}><span>Item</span><span>Amount</span></div>
      {invoice.items.map((i) => (
        <div key={i.id}>
          <div>{i.product_name}</div>
          <div className="row"><span>&nbsp;&nbsp;{num(i.quantity)} x {inr(i.unit_price)}</span><span>{inr(i.gross_amount)}</span></div>
          {Number(i.discount_amount) > 0 && <div className="row"><span>&nbsp;&nbsp;discount</span><span>-{inr(i.discount_amount)}</span></div>}
        </div>
      ))}
      <div className="rule" />
      <div>Items: {invoice.total_items}  Qty: {num(invoice.total_quantity)}</div>
      <div className="row"><span>Subtotal</span><span>{inr(invoice.subtotal)}</span></div>
      {Number(invoice.discount_total) > 0 && <div className="row"><span>Discount</span><span>-{inr(invoice.discount_total)}</span></div>}
      <div className="row"><span>Taxable</span><span>{inr(invoice.taxable_amount)}</span></div>
      {[...gst.entries()].filter(([, v]) => v !== 0).map(([rate, v]) => <div className="row" key={rate}><span>GST {num(rate)}%</span><span>{inr(v)}</span></div>)}
      {Number(invoice.round_off) !== 0 && <div className="row"><span>Round off</span><span>{inr(invoice.round_off)}</span></div>}
      <div className="row" style={{ fontWeight: 700, fontSize: width === 80 ? 13 : 11 }}><span>GRAND TOTAL</span><span>Rs.{inr(invoice.grand_total)}</span></div>
      <div className="rule" />
      <div className="row"><span>Paid by {invoice.payment_method.toUpperCase()}</span><span>{inr(invoice.amount_received)}</span></div>
      {Number(invoice.change_due) > 0 && <div className="row"><span>Change</span><span>{inr(invoice.change_due)}</span></div>}
      {Number(invoice.amount_due) > 0 && <div className="row" style={{ fontWeight: 700 }}><span>ON CREDIT</span><span>{inr(invoice.amount_due)}</span></div>}
      {Number(invoice.discount_total) > 0 && <div style={{ textAlign: "center", fontWeight: 700 }}>You saved Rs.{inr(invoice.discount_total)}</div>}
      <div style={{ textAlign: "center", fontWeight: 700, marginTop: 6 }}>{store.thank_you_text || "Thank you! Visit again!"}</div>
    </div>
  );
}
