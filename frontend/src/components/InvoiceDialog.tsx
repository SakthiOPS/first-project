import { useState } from "react";
import { api, errorMessage } from "../api/client";
import { printReceipt } from "../lib/shortcuts";
import type { Invoice, StoreSettings } from "../types";
import InvoiceA4 from "./InvoiceA4";
import Modal from "./Modal";
import Receipt from "./Receipt";

type Format = "a4" | "80mm" | "58mm";

/** Shows an invoice in the chosen layout and offers print, PDF, and ESC/POS actions. */
export default function InvoiceDialog({ invoice, store, canAct, onClose }: {
  invoice: Invoice; store: StoreSettings; canAct: boolean; onClose: () => void;
}) {
  const [format, setFormat] = useState<Format>(store.default_receipt_format);
  const [message, setMessage] = useState("");

  async function downloadPdf() {
    try {
      const res = await api.get(`/sales/invoices/${invoice.id}/pdf/`, { responseType: "blob" });
      const url = URL.createObjectURL(new Blob([res.data], { type: "application/pdf" }));
      window.open(url, "_blank");
      setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch (err) { setMessage(errorMessage(err)); }
  }
  async function serverPrint() {
    try {
      const res = await api.post<{ detail: string }>(`/sales/invoices/${invoice.id}/print-escpos/`, { width: format === "58mm" ? 58 : 80 });
      setMessage(res.data.detail);
    } catch (err) { setMessage(errorMessage(err)); }
  }
  return (
    <Modal title={`Invoice ${invoice.invoice_number}`} onClose={onClose} wide>
      <div className="no-print mb-3 flex flex-wrap items-center gap-2">
        {(["80mm", "58mm", "a4"] as Format[]).map((f) => (
          <button key={f} className={`btn ${format === f ? "btn-primary" : "btn-secondary"} px-3 py-1.5`} onClick={() => setFormat(f)}>
            {f === "a4" ? "A4 invoice" : `${f} receipt`}
          </button>
        ))}
        <span className="mx-1 text-slate-300">|</span>
        <button className="btn btn-primary" onClick={() => printReceipt(format)}>Print</button>
        <button className="btn btn-secondary" onClick={downloadPdf}>Download PDF</button>
        {canAct && <button className="btn btn-secondary" onClick={serverPrint}>Thermal (ESC/POS)</button>}
      </div>
      {message && <div className="no-print mb-3 rounded-lg bg-nisha-green-soft px-3 py-2 text-sm">{message}</div>}
      <div className="max-h-[70vh] overflow-auto bg-slate-100 p-3">
        {format === "a4" ? <InvoiceA4 invoice={invoice} store={store} /> : <Receipt invoice={invoice} store={store} width={format === "58mm" ? 58 : 80} />}
      </div>
    </Modal>
  );
}
