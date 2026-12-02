"""Turns an Invoice (and StoreSettings) into a plain dict used by the PDF and ESC/POS builders."""
from decimal import Decimal


def invoice_document(invoice, settings) -> dict:
    items = list(invoice.items.all())
    summary = {}
    for item in items:
        bucket = summary.setdefault(str(item.tax_rate), {"rate": item.tax_rate, "taxable": Decimal("0"), "tax": Decimal("0")})
        bucket["taxable"] += item.taxable_amount
        bucket["tax"] += item.tax_amount
    from django.utils import timezone

    local = timezone.localtime(invoice.created_at)
    return {
        "store": {
            "name": settings.store_name, "tagline": settings.tagline, "address": settings.address, "phone": settings.phone,
            "gstin": settings.gstin, "thank_you": settings.thank_you_text,
            "banner_path": settings.invoice_banner.path if settings.invoice_banner else "",
        },
        "number": invoice.invoice_number,
        "date": local.strftime("%d-%m-%Y"),
        "time": local.strftime("%I:%M %p"),
        "customer_name": invoice.customer_name, "customer_code": invoice.customer_code, "customer_phone": invoice.customer_phone,
        "cashier": invoice.cashier_name,
        "items": [{
            "code": i.product_code, "name": i.product_name, "rate": i.unit_price, "qty": i.quantity, "unit": i.unit,
            "gross": i.gross_amount, "discount": i.discount_amount, "tax_rate": i.tax_rate, "total": i.line_total, "taxable": i.taxable_amount,
        } for i in items],
        "total_items": invoice.total_items, "total_quantity": invoice.total_quantity,
        "subtotal": invoice.subtotal, "discount": invoice.discount_total, "taxable": invoice.taxable_amount,
        "tax": invoice.tax_total, "round_off": invoice.round_off, "grand_total": invoice.grand_total,
        "tax_summary": sorted(summary.values(), key=lambda v: v["rate"]),
        "prices_include_tax": invoice.prices_include_tax,
        "payment_method": invoice.payment_method, "methods": sorted({p.method for p in invoice.payments.all()}),
        "received": invoice.amount_received, "change": invoice.change_due, "paid": invoice.amount_paid, "due": invoice.amount_due,
    }
