"""Database-bound billing: previews, invoice creation, returns/exchanges.

Everything that changes money or stock runs inside ONE database transaction. Totals are always
recomputed here from current database prices - totals sent by the browser are never trusted."""
import uuid
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from apps.accounts.models import Role
from apps.catalog.models import Product, StockMovement, apply_stock_movement
from apps.core.models import StoreSettings
from apps.customers.models import Customer

from .billing_core import (
    ZERO, BillingError, CoreLine, CoreOffer, Permissions, compute_bill, money, settle_payments,
)
from .models import DailySequence, Invoice, InvoiceItem, Offer, Payment, ReturnItem, SalesReturn


def perms_for(user) -> Permissions:
    return Permissions(
        can_discount=bool(user.can_apply_discount),
        max_discount_percent=Decimal(user.max_discount_percent),
        is_admin=user.role == Role.ADMIN,
    )


def active_core_offers(on_date=None):
    on_date = on_date or timezone.localdate()
    qs = Offer.objects.filter(is_active=True, start_date__lte=on_date, end_date__gte=on_date)
    return [
        CoreOffer(
            id=o.id, name=o.name, kind=o.kind, scope=o.scope, value=o.value, product_id=o.product_id,
            category_id=o.category_id, buy_quantity=o.buy_quantity, get_quantity=o.get_quantity,
            min_quantity=o.min_quantity, min_purchase=o.min_purchase, max_discount=o.max_discount,
            requires_authorization=o.requires_authorization,
        )
        for o in qs
    ]


def _merge_items(items):
    """Same product twice without manual discounts -> one line with summed quantity."""
    merged, order = {}, []
    for item in items:
        manual = item.get("discount_percent") is not None or item.get("discount_amount") is not None
        key = ("manual", len(order)) if manual else ("plain", item["product"])
        if key in merged:
            merged[key]["quantity"] += item["quantity"]
        else:
            merged[key] = dict(item)
            order.append(key)
    return [merged[k] for k in order]


def _build_lines(items, products):
    lines = []
    for index, item in enumerate(_merge_items(items)):
        product = products.get(item["product"])
        if product is None or not product.is_active or product.is_archived:
            raise BillingError("A product on this bill is unavailable. Remove it and try again.", "items")
        lines.append(CoreLine(
            key=index, product_id=product.id, category_id=product.category_id, name=product.name,
            unit_price=product.selling_price, tax_rate=product.tax_rate, quantity=Decimal(item["quantity"]),
            offer_eligible=product.offer_eligible, manual_percent=item.get("discount_percent"),
            manual_amount=item.get("discount_amount"),
        ))
    return lines


def _load_products(items, lock=False):
    ids = sorted({i["product"] for i in items})
    qs = Product.objects.select_related("category", "brand").filter(pk__in=ids).order_by("id")
    if lock:
        qs = qs.select_for_update()
    return {p.id: p for p in qs}


def preview_bill(user, items, bill_discount=ZERO):
    settings = StoreSettings.get_solo()
    products = _load_products(items)
    lines = _build_lines(items, products)
    bill = compute_bill(lines, active_core_offers(), prices_include_tax=settings.prices_include_tax,
                        round_to_rupee=settings.round_off_to_rupee, bill_discount=bill_discount, perms=perms_for(user))
    required = {}
    for line in bill["lines"]:
        required[line["product_id"]] = required.get(line["product_id"], ZERO) + line["quantity"]
    for line in bill["lines"]:
        product = products[line["product_id"]]
        line["product_code"] = product.code
        line["brand_name"] = product.brand.name if product.brand else ""
        line["stock_available"] = product.current_stock
        line["stock_ok"] = settings.allow_negative_stock or product.current_stock >= required[line["product_id"]]
    bill["stock_ok"] = all(l["stock_ok"] for l in bill["lines"])
    return bill


def next_number(kind: str, prefix: str, on_date) -> str:
    seq, _ = DailySequence.objects.select_for_update().get_or_create(kind=kind, date=on_date)
    seq.last_number += 1
    seq.save(update_fields=["last_number"])
    return f"{prefix}-{on_date:%Y%m%d}-{seq.last_number:04d}"


def _payment_label(applied, due):
    methods = sorted({m for m, _ in applied if m != "exchange"})
    if due > 0 and methods:
        return "mixed"
    if len(methods) == 1:
        return methods[0]
    if len(methods) > 1:
        return "mixed"
    if due > 0:
        return "credit"
    return "exchange" if applied else "cash"


def create_invoice(*, user, items, customer_id=None, payments=(), bill_discount=ZERO, client_uuid,
                   notes="", exchange_credit=ZERO):
    """Returns (invoice, created). Safe to call twice with the same client_uuid."""
    existing = Invoice.objects.filter(client_uuid=client_uuid).first()
    if existing:
        return existing, False
    try:
        with transaction.atomic():
            return _create_invoice(user, items, customer_id, payments, bill_discount, client_uuid, notes, exchange_credit), True
    except IntegrityError:
        existing = Invoice.objects.filter(client_uuid=client_uuid).first()
        if existing:  # lost a race with a duplicate submission
            return existing, False
        raise


def _create_invoice(user, items, customer_id, payments, bill_discount, client_uuid, notes, exchange_credit):
    settings = StoreSettings.get_solo()
    today = timezone.localdate()
    products = _load_products(items, lock=True)
    lines = _build_lines(items, products)
    bill = compute_bill(lines, active_core_offers(today), prices_include_tax=settings.prices_include_tax,
                        round_to_rupee=settings.round_off_to_rupee, bill_discount=bill_discount, perms=perms_for(user))

    required = {}
    for line in bill["lines"]:
        required[line["product_id"]] = required.get(line["product_id"], ZERO) + line["quantity"]
    if not settings.allow_negative_stock:
        for product_id, qty in required.items():
            product = products[product_id]
            if product.current_stock < qty:
                raise BillingError(f"Not enough stock for {product.name}: {product.current_stock} available.", "items")

    customer = None
    if customer_id:
        customer = Customer.objects.select_for_update().filter(pk=customer_id, is_active=True).first()
        if customer is None:
            raise BillingError("Customer not found or inactive.", "customer")

    settlement = settle_payments(bill["grand_total"], [(p["method"], p["amount"]) for p in payments], exchange_credit)
    due = settlement["amount_due"]
    if due > 0:
        if customer is None:
            raise BillingError("Payment is less than the bill total. Select a customer to put the balance on credit.", "payments")
        if not customer.credit_eligible:
            raise BillingError("This customer is not eligible for credit.", "payments")
        if customer.outstanding_balance + due > customer.credit_limit:
            raise BillingError(
                f"Credit limit exceeded: limit {customer.credit_limit}, outstanding {customer.outstanding_balance}, "
                f"this bill would add {due}.", "payments")

    invoice = Invoice.objects.create(
        invoice_number=next_number("INV", settings.invoice_prefix, today), client_uuid=client_uuid,
        business_date=today, cashier=user, cashier_name=user.full_name,
        customer=customer, customer_name=customer.name if customer else settings.walk_in_customer_name,
        customer_code=customer.code if customer else "", customer_phone=(customer.phone or "") if customer else "",
        subtotal=bill["subtotal"], discount_total=bill["discount_total"], taxable_amount=bill["taxable_amount"],
        tax_total=bill["tax_total"], round_off=bill["round_off"], grand_total=bill["grand_total"],
        prices_include_tax=bill["prices_include_tax"], total_items=bill["total_items"],
        total_quantity=bill["total_quantity"], amount_received=settlement["received"],
        change_due=settlement["change_due"], amount_paid=settlement["amount_paid"], amount_due=due,
        payment_method=_payment_label(settlement["applied"], due), notes=notes[:255],
    )
    references = {}
    for p in payments:
        references.setdefault(p["method"], p.get("reference", ""))
    InvoiceItem.objects.bulk_create([
        InvoiceItem(
            invoice=invoice, product=products[l["product_id"]], product_code=products[l["product_id"]].code or "",
            product_name=l["name"], brand_name=products[l["product_id"]].brand.name if products[l["product_id"]].brand else "",
            category_name=products[l["product_id"]].category.name, barcode=products[l["product_id"]].barcode or "",
            unit=products[l["product_id"]].unit, quantity=l["quantity"], unit_price=l["unit_price"],
            cost_price=products[l["product_id"]].purchase_price, tax_rate=l["tax_rate"], gross_amount=l["gross_amount"],
            discount_amount=l["discount_amount"], discount_label=l["discount_label"], offer_id=l["offer_id"],
            taxable_amount=l["taxable_amount"], tax_amount=l["tax_amount"], line_total=l["line_total"],
        ) for l in bill["lines"]
    ])
    Payment.objects.bulk_create([
        Payment(invoice=invoice, method=m, amount=a, reference=references.get(m, "")) for m, a in settlement["applied"]
    ])
    for product_id in sorted(required):
        apply_stock_movement(
            product_id=product_id, quantity_change=-required[product_id], movement_type=StockMovement.Type.SALE,
            user=user, reference=invoice.invoice_number, allow_negative=settings.allow_negative_stock,
        )
    if due > 0:
        Customer.objects.filter(pk=customer.pk).update(outstanding_balance=F("outstanding_balance") + due)
    return invoice


def create_return(*, user, invoice, lines, reason, client_uuid, refund_method="cash",
                  replacement_items=None, payments=(), notes=""):
    existing = SalesReturn.objects.filter(client_uuid=client_uuid).first()
    if existing:
        return existing, False
    try:
        with transaction.atomic():
            return _create_return(user, invoice, lines, reason, client_uuid, refund_method,
                                  replacement_items or [], payments, notes), True
    except IntegrityError:
        existing = SalesReturn.objects.filter(client_uuid=client_uuid).first()
        if existing:
            return existing, False
        raise


def _create_return(user, invoice, lines, reason, client_uuid, refund_method, replacement_items, payments, notes):
    settings = StoreSettings.get_solo()
    today = timezone.localdate()
    if user.role != Role.ADMIN and (today - invoice.business_date).days > settings.return_window_days:
        raise BillingError(f"Returns are allowed within {settings.return_window_days} days of purchase. Ask an Admin.")
    if not lines:
        raise BillingError("Select at least one item to return.")
    if not reason.strip():
        raise BillingError("A reason is required.", "reason")

    wanted = {}
    for line in lines:
        wanted[line["invoice_item"]] = wanted.get(line["invoice_item"], ZERO) + Decimal(line["quantity"])
    restock = {line["invoice_item"]: bool(line.get("restock", True)) for line in lines}
    items = {i.id: i for i in InvoiceItem.objects.select_for_update().filter(invoice=invoice, pk__in=list(wanted)).order_by("id")}
    if len(items) != len(wanted):
        raise BillingError("One of the selected items does not belong to this invoice.", "lines")

    number = next_number("RET", "RET", today)
    sales_return = SalesReturn.objects.create(
        return_number=number, client_uuid=client_uuid, invoice=invoice, reason=reason.strip()[:255],
        refund_total=ZERO, business_date=today, created_by=user, created_by_name=user.full_name,
        kind=SalesReturn.Kind.EXCHANGE if replacement_items else SalesReturn.Kind.RETURN,
    )
    refund_total = ZERO
    for item_id in sorted(wanted):
        item, qty = items[item_id], wanted[item_id]
        remaining = item.quantity - item.returned_quantity
        if qty <= 0:
            raise BillingError("Return quantity must be greater than zero.", "lines")
        if qty > remaining:
            raise BillingError(f"{item.product_name}: only {remaining} can still be returned.", "lines")
        if qty == remaining:
            already = sum((r.refund_amount for r in item.return_items.all()), ZERO)
            refund = item.line_total - already
        else:
            refund = money(item.line_total * qty / item.quantity)
        taxable = money(item.taxable_amount * refund / item.line_total) if item.line_total else ZERO
        restocked = restock[item_id]
        ReturnItem.objects.create(
            sales_return=sales_return, invoice_item=item, product=item.product, product_name=item.product_name,
            quantity=qty, refund_amount=refund, taxable_amount=taxable,
            cost_amount=money(item.cost_price * qty) if restocked else ZERO, restocked=restocked)
        InvoiceItem.objects.filter(pk=item.pk).update(returned_quantity=F("returned_quantity") + qty)
        if restocked:
            apply_stock_movement(product_id=item.product_id, quantity_change=qty, movement_type=StockMovement.Type.RETURN,
                                 user=user, reference=number, note=reason[:200], allow_negative=True)
        refund_total += refund

    refund_cash = refund_credit = ZERO
    if replacement_items:
        new_invoice, _ = create_invoice(
            user=user, items=replacement_items, customer_id=invoice.customer_id, payments=payments,
            client_uuid=uuid.uuid5(client_uuid, "exchange-invoice"), notes=f"Exchange {number}", exchange_credit=refund_total)
        sales_return.exchange_invoice = new_invoice
        leftover = refund_total - min(refund_total, new_invoice.grand_total)
        refund_cash = leftover  # customer exchanged for something cheaper: pay the difference back
    elif refund_method == "adjust_credit":
        if invoice.customer_id is None:
            raise BillingError("Walk-in sales have no credit account to adjust.", "refund_method")
        customer = Customer.objects.select_for_update().get(pk=invoice.customer_id)
        refund_credit = min(refund_total, customer.outstanding_balance)
        refund_cash = refund_total - refund_credit
        Customer.objects.filter(pk=customer.pk).update(outstanding_balance=F("outstanding_balance") - refund_credit)
    else:
        refund_cash = refund_total

    sales_return.refund_total = refund_total
    sales_return.refund_cash = refund_cash
    sales_return.refund_credit_adjust = refund_credit
    sales_return.save()
    return sales_return
