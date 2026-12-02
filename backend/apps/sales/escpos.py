"""ESC/POS receipt bytes for 58mm (32 chars) and 80mm (48 chars) thermal printers, plus raw delivery.

The rupee sign is not in common printer code pages, so receipts use 'Rs.'."""
import socket
import sys
from decimal import Decimal

ESC, GS = b"\x1b", b"\x1d"
WIDTHS = {58: 32, 80: 48}


def _money(value) -> str:
    return f"{Decimal(value):,.2f}"


def _qty(value) -> str:
    text = f"{Decimal(value):f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def _two_col(left: str, right: str, width: int) -> str:
    space = max(1, width - len(left) - len(right))
    if len(left) + len(right) + 1 > width:
        left = left[: max(0, width - len(right) - 1)]
        space = 1
    return left + " " * space + right


def _wrap(text: str, width: int) -> list:
    lines, current = [], ""
    for word in (text or "").split():
        if len((current + " " + word).strip()) <= width:
            current = (current + " " + word).strip()
        else:
            if current:
                lines.append(current)
            current = word[:width]
    if current:
        lines.append(current)
    return lines


def build_receipt_text(doc: dict, width_mm: int = 80) -> list:
    """Receipt as a list of (alignment, bold, text) tuples."""
    w = WIDTHS.get(width_mm, 48)
    out = []
    s = doc["store"]
    out.append(("center", True, s["name"]))
    for part in _wrap(s["address"], w):
        out.append(("center", False, part))
    if s["phone"]:
        out.append(("center", False, f"Ph: {s['phone']}"))
    if s.get("gstin"):
        out.append(("center", False, f"GSTIN: {s['gstin']}"))
    out.append(("left", False, "-" * w))
    out.append(("left", False, _two_col(f"Bill: {doc['number']}", "", w)))
    out.append(("left", False, _two_col(f"Date: {doc['date']} {doc['time']}", "", w)))
    out.append(("left", False, f"Customer: {doc['customer_name']}" + (f" ({doc['customer_code']})" if doc["customer_code"] else "")))
    out.append(("left", False, "-" * w))
    out.append(("left", True, _two_col("Item", "Amount", w)))
    for item in doc["items"]:
        for part in _wrap(item["name"], w):
            out.append(("left", False, part))
        out.append(("left", False, _two_col(f"  {_qty(item['qty'])} x {_money(item['rate'])}", _money(item["gross"]), w)))
        if Decimal(item["discount"]) > 0:
            out.append(("left", False, _two_col("  discount", "-" + _money(item["discount"]), w)))
    out.append(("left", False, "-" * w))
    out.append(("left", False, _two_col(f"Items: {doc['total_items']}  Qty: {_qty(doc['total_quantity'])}", "", w)))
    out.append(("left", False, _two_col("Subtotal", _money(doc["subtotal"]), w)))
    if Decimal(doc["discount"]) > 0:
        out.append(("left", False, _two_col("Discount", "-" + _money(doc["discount"]), w)))
    out.append(("left", False, _two_col("Taxable", _money(doc["taxable"]), w)))
    for tax in doc["tax_summary"]:
        if Decimal(tax["tax"]) != 0:
            out.append(("left", False, _two_col(f"GST {_qty(tax['rate'])}%", _money(tax["tax"]), w)))
    if Decimal(doc["round_off"]) != 0:
        out.append(("left", False, _two_col("Round off", _money(doc["round_off"]), w)))
    out.append(("left", True, _two_col("GRAND TOTAL", "Rs." + _money(doc["grand_total"]), w)))
    out.append(("left", False, "-" * w))
    out.append(("left", False, _two_col("Paid by " + (doc["payment_method"] or "").upper(), _money(doc["received"]), w)))
    if Decimal(doc["change"]) > 0:
        out.append(("left", False, _two_col("Change", _money(doc["change"]), w)))
    if Decimal(doc["due"]) > 0:
        out.append(("left", True, _two_col("ON CREDIT", _money(doc["due"]), w)))
    if Decimal(doc["discount"]) > 0:
        out.append(("center", True, f"You saved Rs.{_money(doc['discount'])}"))
    out.append(("left", False, ""))
    for part in _wrap(s.get("thank_you") or "Thank you! Visit again!", w):
        out.append(("center", True, part))
    return out


def build_escpos(doc: dict, width_mm: int = 80, cut: bool = True) -> bytes:
    data = bytearray(ESC + b"@")  # initialise
    align_code = {"left": 0, "center": 1, "right": 2}
    for align, bold, text in build_receipt_text(doc, width_mm):
        data += ESC + b"a" + bytes([align_code[align]])
        data += ESC + b"E" + (b"\x01" if bold else b"\x00")
        data += text.encode("cp437", errors="replace") + b"\n"
    data += ESC + b"E\x00" + ESC + b"a\x00"
    data += ESC + b"d" + bytes([4])  # feed
    if cut:
        data += GS + b"V" + bytes([66, 0])  # partial cut
    return bytes(data)


class PrintError(Exception):
    pass


def send_raw(data: bytes, *, host: str = "", port: int = 9100, printer_name: str = "") -> str:
    """Deliver raw bytes to a thermal printer. Network (host:port) wins; otherwise a Windows printer name.

    Only works when the Django server can reach the printer (typically the till PC itself)."""
    if host:
        try:
            with socket.create_connection((host, int(port)), timeout=5) as sock:
                sock.sendall(data)
        except OSError as exc:
            raise PrintError(f"Could not reach printer at {host}:{port} ({exc}).") from exc
        return f"sent to {host}:{port}"
    if printer_name:
        if sys.platform != "win32":
            raise PrintError("Printing by printer name is only supported on Windows. Use the printer's network address.")
        try:
            import win32print  # type: ignore  (optional: pip install pywin32)
        except ImportError as exc:
            raise PrintError("pywin32 is not installed. Run: pip install pywin32") from exc
        try:
            handle = win32print.OpenPrinter(printer_name)
            try:
                win32print.StartDocPrinter(handle, 1, ("NISHA receipt", None, "RAW"))
                win32print.StartPagePrinter(handle)
                win32print.WritePrinter(handle, data)
                win32print.EndPagePrinter(handle)
                win32print.EndDocPrinter(handle)
            finally:
                win32print.ClosePrinter(handle)
        except Exception as exc:  # pywin32 raises pywintypes.error
            raise PrintError(f"Windows printer error: {exc}") from exc
        return f"sent to printer '{printer_name}'"
    raise PrintError("No printer configured. Set a Windows printer name or a network printer address in Store settings.")
