"""A4 invoice PDF drawn with ReportLab (vector shapes + text; no reference image is used).

`build_invoice_pdf(doc, logo_path)` takes the plain dict from documents.invoice_document()."""
import io
import os
from decimal import Decimal

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

GREEN = HexColor("#0B5D35")
RED = HexColor("#C62828")
YELLOW = HexColor("#FFC107")
CREAM = HexColor("#FFF4E0")
PINK = HexColor("#FCE4E4")
BLUE = HexColor("#1565C0")
GRID = HexColor("#D9D9D9")
INK = HexColor("#1B1B1B")
MUTED = HexColor("#555555")

W, H = A4
M = 28
FONT_CANDIDATES = [
    (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
    (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\segoeuib.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/Library/Fonts/Arial.ttf", "/Library/Fonts/Arial Bold.ttf"),
]
_fonts = None


def _setup_fonts():
    """Prefer a TrueType font that has the rupee sign; otherwise fall back to Helvetica and 'Rs.'."""
    global _fonts
    if _fonts:
        return _fonts
    for regular, bold in FONT_CANDIDATES:
        if os.path.exists(regular) and os.path.exists(bold):
            try:
                face = TTFont("NishaSans", regular)
                if 0x20B9 in face.face.charToGlyph:
                    pdfmetrics.registerFont(face)
                    pdfmetrics.registerFont(TTFont("NishaSans-Bold", bold))
                    _fonts = ("NishaSans", "NishaSans-Bold", "\u20b9")
                    return _fonts
            except Exception:  # pragma: no cover - unreadable font file
                continue
    _fonts = ("Helvetica", "Helvetica-Bold", "Rs.")
    return _fonts


def inr(value, symbol="") -> str:
    """12345.5 -> '12,345.50' (Indian lakh grouping)."""
    value = Decimal(value).quantize(Decimal("0.01"))
    sign = "-" if value < 0 else ""
    whole, frac = f"{abs(value):.2f}".split(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        whole = ",".join(parts) + "," + tail
    return f"{sign}{symbol}{whole}.{frac}"


def qty_text(value) -> str:
    text = f"{Decimal(value):f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def build_invoice_pdf(doc: dict, logo_path: str = "") -> bytes:
    regular, bold, rupee = _setup_fonts()
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    c.setTitle(f"Invoice {doc['number']}")
    c.setAuthor(doc["store"]["name"])

    def text(x, y, value, size=10, font=None, color=INK, align="left"):
        c.setFillColor(color)
        c.setFont(font or regular, size)
        {"left": c.drawString, "right": c.drawRightString, "center": c.drawCentredString}[align](x, y, str(value))

    def fit(value, width, size, font=None):
        font = font or regular
        value = str(value)
        while value and pdfmetrics.stringWidth(value, font, size) > width:
            value = value[:-1]
        return value

    def header(first: bool):
        top = H
        if first:
            # decorative swooshes (pure vector)
            c.setFillColor(YELLOW)
            p = c.beginPath(); p.moveTo(300, top - 126); p.lineTo(W, top - 66); p.lineTo(W, top - 96); p.close(); c.drawPath(p, stroke=0, fill=1)
            c.setFillColor(RED)
            p = c.beginPath(); p.moveTo(330, top - 126); p.lineTo(W, top - 84); p.lineTo(W, top - 126); p.close(); c.drawPath(p, stroke=0, fill=1)
            if logo_path and os.path.exists(logo_path):
                c.drawImage(logo_path, M - 6, top - 128, width=122, height=122, preserveAspectRatio=True, mask="auto")
            s = doc["store"]
            text(W - M, top - 36, s["phone"] or "", 17, bold, GREEN, "right")
            y = top - 54
            for part in _wrap(s["address"] or "", 172, regular, 9):
                text(W - M, y, part, 9, regular, MUTED, "right"); y -= 12
            if s.get("gstin"):
                text(W - M, y, f"GSTIN: {s['gstin']}", 9, regular, MUTED, "right")
            text(150, top - 62, s["name"], 19, bold, GREEN)
            text(152, top - 80, (s.get("tagline") or "").upper(), 9, bold, RED)
            text(W - M - 8, top - 112, "SHOP MORE", 12, bold, white, "right")
            text(W - M - 8, top - 124, "SAVE MORE", 12, bold, YELLOW, "right")
            return top - 148
        c.setFillColor(GREEN)
        c.rect(0, top - 34, W, 34, stroke=0, fill=1)
        text(M, top - 22, f"{doc['store']['name']}  -  Invoice {doc['number']} (continued)", 11, bold, white)
        return top - 50

    def table_header(y):
        c.setFillColor(RED)
        c.rect(M, y - 22, W - 2 * M, 22, stroke=0, fill=1)
        for x, label, align in COLS:
            text(x, y - 15, label, 10, bold, white, align)
        return y - 22

    COLS = [(M + 21, "S.No", "center"), (M + 78, "Product ID", "center"), (M + 118, "Product Name", "left"),
            (M + 345, f"Rate ({rupee})", "right"), (M + 400, "Qty", "right"), (W - M - 6, f"Total ({rupee})", "right")]

    # ---- first page: invoice header block
    y = header(True)
    c.setFillColor(RED)
    c.roundRect(M, y - 34, 150, 34, 5, stroke=0, fill=1)
    text(M + 75, y - 25, "INVOICE", 20, bold, white, "center")
    c.setFillColor(PINK)
    c.roundRect(W - M - 200, y - 38, 200, 38, 5, stroke=0, fill=1)
    text(W - M - 190, y - 15, "Bill No", 9.5, regular, MUTED)
    text(W - M - 140, y - 15, f": {doc['number']}", 9.5, bold)
    text(W - M - 190, y - 29, "Date", 9.5, regular, MUTED)
    text(W - M - 140, y - 29, f": {doc['date']}  {doc['time']}", 9.5, bold)
    y -= 48
    c.setFillColor(CREAM)
    c.roundRect(M, y - 48, W - 2 * M, 48, 5, stroke=0, fill=1)
    text(M + 12, y - 19, "Customer Name", 10.5, regular, MUTED)
    text(M + 110, y - 19, f":  {doc['customer_name']}", 11, bold)
    text(M + 12, y - 38, "Customer ID", 10.5, regular, MUTED)
    cid = doc["customer_code"] or "-"
    if doc["customer_phone"]:
        cid += f"    Phone: {doc['customer_phone']}"
    text(M + 110, y - 38, f":  {cid}", 11, bold)
    y -= 62

    # ---- item table (flows over pages)
    FOOTER_H, TOTALS_H, ROW_H = 96, 236, 21
    y = table_header(y)
    for number, item in enumerate(doc["items"], start=1):
        if y - ROW_H < FOOTER_H + 24:
            c.showPage()
            y = table_header(header(False))
        c.setStrokeColor(GRID)
        c.setLineWidth(0.6)
        c.rect(M, y - ROW_H, W - 2 * M, ROW_H, stroke=1, fill=0)
        text(COLS[0][0], y - 14.5, number, 10, regular, INK, "center")
        text(COLS[1][0], y - 14.5, fit(item["code"], 60, 10), 10, regular, INK, "center")
        text(COLS[2][0], y - 14.5, fit(item["name"], 215, 10), 10, regular, INK)
        text(COLS[3][0], y - 14.5, inr(item["rate"]), 10, regular, INK, "right")
        text(COLS[4][0], y - 14.5, qty_text(item["qty"]), 10, regular, INK, "right")
        text(COLS[5][0], y - 14.5, inr(item["gross"]), 10, regular, INK, "right")
        y -= ROW_H
    y -= 14

    if y - TOTALS_H < FOOTER_H + 10:
        c.showPage()
        y = header(False)

    # ---- totals: left cards
    left_w = 236
    c.setFillColor(HexColor("#FDECEC")); c.roundRect(M, y - 66, left_w / 2, 66, 6, stroke=0, fill=1)
    c.setFillColor(HexColor("#E8F1FB")); c.roundRect(M + left_w / 2, y - 66, left_w / 2, 66, 6, stroke=0, fill=1)
    text(M + 14, y - 28, "Total Items", 11, bold, RED)
    text(M + 14, y - 54, doc["total_items"], 24, bold, RED)
    text(M + left_w / 2 + 14, y - 28, "Total Quantity", 11, bold, BLUE)
    text(M + left_w / 2 + 14, y - 54, qty_text(doc["total_quantity"]), 24, bold, BLUE)
    saved = Decimal(doc["discount"])
    c.setStrokeColor(GREEN); c.setLineWidth(1.4); c.setFillColor(HexColor("#F3FAF5"))
    c.roundRect(M, y - 156, left_w, 76, 6, stroke=1, fill=1)
    text(M + 16, y - 108, "You Saved", 15, bold, GREEN)
    text(M + 16, y - 140, f"{rupee} {inr(saved)}", 25, bold, GREEN)
    text(M + left_w - 14, y - 140, "Today!", 12, bold, GREEN, "right")

    # ---- totals: right table
    rx, rw = M + left_w + 20, W - 2 * M - left_w - 20
    rows = [("Subtotal", inr(doc["subtotal"], rupee + " "))]
    rows.append(("Discount (" + rupee + ")", "- " + inr(doc["discount"], rupee + " ")))
    rows.append(("Taxable Amount", inr(doc["taxable"], rupee + " ")) if not doc["prices_include_tax"] else ("Taxable Amount (excl. GST)", inr(doc["taxable"], rupee + " ")))
    for tax in doc["tax_summary"]:
        rate = qty_text(tax["rate"])
        if Decimal(tax["tax"]) != 0 or len(doc["tax_summary"]) == 1:
            rows.append((f"GST ({rate}%)", inr(tax["tax"], rupee + " ")))
    if Decimal(doc["round_off"]) != 0:
        rows.append(("Round off", inr(doc["round_off"], rupee + " ")))
    row_h = 27
    c.setStrokeColor(GRID); c.setLineWidth(0.6); c.setFillColor(HexColor("#FAFAFA"))
    ty = y
    for label, value in rows:
        c.setFillColor(HexColor("#FAFAFA"))
        c.rect(rx, ty - row_h, rw, row_h, stroke=1, fill=1)
        text(rx + 10, ty - 18, label, 11, regular, INK)
        text(rx + rw - 10, ty - 18, value, 11.5, bold, INK, "right")
        ty -= row_h
    c.setFillColor(YELLOW)
    c.roundRect(rx, ty - 34, rw, 34, 5, stroke=0, fill=1)
    text(rx + 10, ty - 23, "Grand Total", 15, bold, INK)
    text(rx + rw - 10, ty - 24, inr(doc["grand_total"], rupee + " "), 17, bold, RED, "right")
    y = min(y - 156, ty - 34) - 18

    # ---- payment method row
    c.setFillColor(RED)
    c.roundRect(M, y - 22, 116, 22, 6, stroke=0, fill=1)
    text(M + 58, y - 15, "Payment Method", 10, bold, white, "center")
    methods = set(doc["methods"]) or ({doc["payment_method"]} if doc["payment_method"] else set())
    bx = M + 132
    for key, label in (("cash", "Cash"), ("upi", "UPI"), ("card", "Card"), ("other", "Other")):
        c.setStrokeColor(BLUE); c.setLineWidth(1.2); c.setFillColor(white)
        c.roundRect(bx, y - 18, 12, 12, 2, stroke=1, fill=1)
        if key in methods:
            c.setStrokeColor(BLUE); c.setLineWidth(1.8)
            c.line(bx + 2.5, y - 12, bx + 5.2, y - 15.5); c.line(bx + 5.2, y - 15.5, bx + 10, y - 8)
        text(bx + 18, y - 15, label, 10.5, regular)
        bx += 62
    if Decimal(doc["due"]) > 0:
        text(M + 132, y - 38, f"On credit: {rupee} {inr(doc['due'])}", 10.5, bold, RED)
    text(W - M - 170, y - 15, "Received By", 10, regular, MUTED)
    c.setStrokeColor(INK); c.setLineWidth(0.6); c.line(W - M - 100, y - 17, W - M, y - 17)
    if doc.get("cashier"):
        text(W - M - 98, y - 13, doc["cashier"], 9, regular, MUTED)

    # ---- footer banner (configurable image, otherwise a drawn thank-you banner)
    banner = doc["store"].get("banner_path")
    c.saveState()
    if banner and os.path.exists(banner):
        c.drawImage(banner, 0, 0, width=W, height=FOOTER_H, preserveAspectRatio=False, mask="auto")
    else:
        c.setFillColor(GREEN); c.rect(0, 0, W, FOOTER_H, stroke=0, fill=1)
        c.setFillColor(YELLOW)
        p = c.beginPath(); p.moveTo(0, FOOTER_H); p.lineTo(W, FOOTER_H); p.lineTo(W, FOOTER_H - 10); p.lineTo(0, FOOTER_H - 4); p.close(); c.drawPath(p, stroke=0, fill=1)
        c.setFillColor(RED)
        p = c.beginPath(); p.moveTo(0, 0); p.lineTo(W, 0); p.lineTo(W, 22); p.lineTo(0, 8); p.close(); c.drawPath(p, stroke=0, fill=1)
        line = doc["store"].get("thank_you") or "Thank You for Shopping With Us! Visit Again!"
        pieces = [p.strip() + ("!" if not p.strip().endswith("!") and i < len(line.split("! ")) - 1 else "") for i, p in enumerate(line.split("! "))]
        for i, part in enumerate(pieces[:2]):
            text(W / 2, FOOTER_H - 42 - i * 26, part, 19, bold, YELLOW, "center")
    c.restoreState()
    c.showPage()
    c.save()
    return buffer.getvalue()


def _wrap(value: str, width: float, font: str, size: float) -> list:
    words, lines, current = (value or "").split(), [], ""
    for word in words:
        trial = (current + " " + word).strip()
        if pdfmetrics.stringWidth(trial, font, size) <= width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [""]
