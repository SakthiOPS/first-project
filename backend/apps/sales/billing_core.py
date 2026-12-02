"""Pure billing arithmetic (no Django, no database) so it can be unit-tested in isolation.

ROUNDING POLICY (applies everywhere)
------------------------------------
* All money is Decimal, rounded to 2 places with ROUND_HALF_UP.
* Line discount and line tax are each rounded to paise per line; invoice totals are the SUM of the
  already-rounded line values (so the printed lines always add up to the printed totals).
* Optional: grand total rounded to the nearest rupee (`round_to_rupee`); the difference is `round_off`.

TAX MODES
---------
* prices_include_tax = False (default, matches the sample invoice):
    taxable = price*qty - discount;  tax = taxable * rate;  line_total = taxable + tax
* prices_include_tax = True:
    net = price*qty - discount;  taxable = net / (1 + rate);  tax = net - taxable;  line_total = net

DISCOUNT RULES
--------------
* Each line gets at most ONE discount: the best applicable offer, or a manual discount
  (a manual line discount REPLACES any offer on that line).
* A bill-level discount cannot be combined with offers or manual line discounts.
* Manual/bill discounts require permission and respect the user's maximum discount percent.
"""
from dataclasses import dataclass, field
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal
from typing import Optional

CENT = Decimal("0.01")
ZERO = Decimal("0")
HUNDRED = Decimal("100")
MAX_QTY = Decimal("100000")


def money(value) -> Decimal:
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def qty3(value) -> Decimal:
    return Decimal(value).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


class BillingError(Exception):
    def __init__(self, message: str, field_name: str = ""):
        super().__init__(message)
        self.message = message
        self.field = field_name


@dataclass
class CoreOffer:
    id: int
    name: str
    kind: str  # "percent" | "fixed" (per unit) | "bxgy"
    scope: str  # "all" | "product" | "category"
    value: Decimal = ZERO  # percent, or amount off per unit
    product_id: Optional[int] = None
    category_id: Optional[int] = None
    buy_quantity: Decimal = ZERO
    get_quantity: Decimal = ZERO
    min_quantity: Decimal = ZERO
    min_purchase: Decimal = ZERO
    max_discount: Optional[Decimal] = None
    requires_authorization: bool = False


@dataclass
class CoreLine:
    key: int  # position / identifier chosen by the caller
    product_id: int
    category_id: int
    name: str
    unit_price: Decimal
    tax_rate: Decimal
    quantity: Decimal
    offer_eligible: bool = True
    manual_percent: Optional[Decimal] = None
    manual_amount: Optional[Decimal] = None


@dataclass
class Permissions:
    can_discount: bool = False
    max_discount_percent: Decimal = ZERO
    is_admin: bool = False  # admin: unlimited (up to 100%) and may use authorization-only offers

    @property
    def can_authorize_offers(self) -> bool:
        return self.is_admin or self.can_discount


def offer_discount(offer: CoreOffer, line: CoreLine, gross: Decimal, subtotal: Decimal) -> Decimal:
    """Discount `offer` would give on this line (0 if it does not apply)."""
    if not line.offer_eligible:
        return ZERO
    if offer.scope == "product" and offer.product_id != line.product_id:
        return ZERO
    if offer.scope == "category" and offer.category_id != line.category_id:
        return ZERO
    if subtotal < offer.min_purchase:
        return ZERO
    if line.quantity < offer.min_quantity:
        return ZERO
    if offer.kind == "percent":
        discount = gross * offer.value / HUNDRED
    elif offer.kind == "fixed":
        discount = offer.value * line.quantity
    elif offer.kind == "bxgy":
        group = offer.buy_quantity + offer.get_quantity
        if group <= 0 or offer.get_quantity <= 0:
            return ZERO
        free_units = (line.quantity / group).to_integral_value(rounding=ROUND_FLOOR) * offer.get_quantity
        discount = free_units * line.unit_price
    else:
        return ZERO
    if offer.max_discount is not None:
        discount = min(discount, offer.max_discount)
    return min(money(discount), gross)


def allocate(total: Decimal, weights: list[Decimal]) -> list[Decimal]:
    """Split `total` (in paise precision) across weights; shares always sum exactly to total."""
    weight_sum = sum(weights)
    if weight_sum <= 0:
        return [ZERO for _ in weights]
    cents = int((total / CENT).to_integral_value())
    raw = [Decimal(cents) * w / weight_sum for w in weights]
    floors = [int(r.to_integral_value(rounding=ROUND_FLOOR)) for r in raw]
    remainder = cents - sum(floors)
    order = sorted(range(len(weights)), key=lambda i: (raw[i] - floors[i], weights[i]), reverse=True)
    for i in order[:remainder]:
        floors[i] += 1
    return [Decimal(f) * CENT for f in floors]


def compute_bill(lines, offers, *, prices_include_tax=False, round_to_rupee=False,
                 bill_discount=ZERO, perms: Optional[Permissions] = None) -> dict:
    perms = perms or Permissions()
    if not lines:
        raise BillingError("Add at least one item to the bill.")
    bill_discount = money(bill_discount or ZERO)
    if bill_discount < 0:
        raise BillingError("Discount cannot be negative.", "bill_discount")

    gross_values = []
    for line in lines:
        if line.quantity <= 0 or line.quantity > MAX_QTY:
            raise BillingError(f"{line.name}: quantity must be greater than zero.", "quantity")
        if line.unit_price <= 0:
            raise BillingError(f"{line.name}: invalid price.", "unit_price")
        if not (ZERO <= line.tax_rate <= HUNDRED):
            raise BillingError(f"{line.name}: invalid tax rate.", "tax_rate")
        gross_values.append(money(line.unit_price * line.quantity))
    subtotal = sum(gross_values, ZERO)

    skipped_auth = []
    discounts = []  # (amount, label, offer_id) per line
    any_manual = False
    for line, gross in zip(lines, gross_values):
        manual = None
        if line.manual_percent is not None or line.manual_amount is not None:
            if not perms.can_discount and not perms.is_admin:
                raise BillingError("You are not authorised to give discounts.", "discount")
            if line.manual_percent is not None and line.manual_amount is not None:
                raise BillingError("Give either a percent or an amount discount, not both.", "discount")
            if line.manual_percent is not None:
                if not (ZERO < line.manual_percent <= HUNDRED):
                    raise BillingError("Discount percent must be between 0 and 100.", "discount")
                manual = money(gross * line.manual_percent / HUNDRED)
            else:
                manual = money(line.manual_amount)
                if manual <= 0:
                    raise BillingError("Discount amount must be greater than zero.", "discount")
            if manual > gross:
                raise BillingError(f"{line.name}: discount is larger than the line amount.", "discount")
            percent = (manual / gross * HUNDRED) if gross else ZERO
            limit = HUNDRED if perms.is_admin else perms.max_discount_percent
            if percent > limit:
                raise BillingError(f"{line.name}: discount exceeds your limit of {limit}%.", "discount")
            any_manual = True
            discounts.append((manual, "Manual discount", None))
            continue

        best = (ZERO, "", None)
        for offer in offers:
            value = offer_discount(offer, line, gross, subtotal)
            if value <= 0:
                continue
            if offer.requires_authorization and not perms.can_authorize_offers:
                skipped_auth.append(offer.name)
                continue
            if value > best[0] or (value == best[0] and best[2] is not None and offer.id < best[2]):
                best = (value, offer.name, offer.id)
        discounts.append(best)

    offers_used = any(d[2] is not None for d in discounts)
    if bill_discount > 0:
        if not perms.can_discount and not perms.is_admin:
            raise BillingError("You are not authorised to give discounts.", "bill_discount")
        if any_manual or offers_used:
            raise BillingError("A bill discount cannot be combined with offers or line discounts.", "bill_discount")
        if bill_discount > subtotal:
            raise BillingError("Discount is larger than the bill.", "bill_discount")
        limit = HUNDRED if perms.is_admin else perms.max_discount_percent
        if subtotal and bill_discount / subtotal * HUNDRED > limit:
            raise BillingError(f"Discount exceeds your limit of {limit}%.", "bill_discount")
        shares = allocate(bill_discount, gross_values)
        discounts = [(share, "Bill discount", None) for share in shares]

    out_lines = []
    tax_summary: dict[str, dict] = {}
    for line, gross, (discount, label, offer_id) in zip(lines, gross_values, discounts):
        discount = min(discount, gross)
        net = gross - discount
        if prices_include_tax:
            taxable = money(net / (Decimal(1) + line.tax_rate / HUNDRED))
            tax = net - taxable
            total = net
        else:
            taxable = net
            tax = money(taxable * line.tax_rate / HUNDRED)
            total = taxable + tax
        out_lines.append({
            "key": line.key, "product_id": line.product_id, "name": line.name, "quantity": qty3(line.quantity),
            "unit_price": money(line.unit_price), "tax_rate": line.tax_rate, "gross_amount": gross,
            "discount_amount": discount, "discount_label": label if discount > 0 else "", "offer_id": offer_id if discount > 0 else None,
            "taxable_amount": taxable, "tax_amount": tax, "line_total": total,
        })
        bucket = tax_summary.setdefault(str(line.tax_rate.normalize()), {"rate": line.tax_rate, "taxable": ZERO, "tax": ZERO})
        bucket["taxable"] += taxable
        bucket["tax"] += tax

    discount_total = sum((l["discount_amount"] for l in out_lines), ZERO)
    taxable_total = sum((l["taxable_amount"] for l in out_lines), ZERO)
    tax_total = sum((l["tax_amount"] for l in out_lines), ZERO)
    before_round = sum((l["line_total"] for l in out_lines), ZERO)
    grand = before_round
    if round_to_rupee:
        grand = Decimal(before_round.quantize(Decimal("1"), rounding=ROUND_HALF_UP)).quantize(CENT)
    applied_offers = sorted({l["discount_label"] for l in out_lines if l["offer_id"] is not None})
    return {
        "lines": out_lines,
        "subtotal": subtotal,
        "discount_total": discount_total,
        "taxable_amount": taxable_total,
        "tax_total": tax_total,
        "round_off": grand - before_round,
        "grand_total": grand,
        "total_items": len(out_lines),
        "total_quantity": qty3(sum((l["quantity"] for l in out_lines), ZERO)),
        "savings": discount_total,
        "prices_include_tax": prices_include_tax,
        "tax_summary": [
            {"rate": v["rate"], "taxable": v["taxable"], "tax": v["tax"]}
            for v in sorted(tax_summary.values(), key=lambda v: v["rate"])
        ],
        "offers_applied": applied_offers,
        "offers_needing_authorization": sorted(set(skipped_auth)),
    }


def settle_payments(total: Decimal, payments: list[tuple[str, Decimal]], exchange_credit: Decimal = ZERO) -> dict:
    """Work out change and credit due.

    payments: [(method, amount_handed_over)] with method in cash/upi/card/other.
    Only CASH may exceed the amount due (the excess is returned as change)."""
    total = money(total)
    exchange_used = min(money(exchange_credit), total)
    remaining = total - exchange_used
    cash = non_cash = ZERO
    received = ZERO
    for method, amount in payments:
        amount = money(amount)
        if amount <= 0:
            raise BillingError("Payment amounts must be greater than zero.", "payments")
        received += amount
        if method == "cash":
            cash += amount
        else:
            non_cash += amount
    if non_cash > remaining:
        raise BillingError("Card/UPI/other payments cannot exceed the amount due.", "payments")
    cash_applied = min(cash, remaining - non_cash)
    change = cash - cash_applied
    applied = []
    for method, amount in payments:
        if method == "cash":
            continue
        applied.append((method, money(amount)))
    if cash_applied > 0:
        applied.append(("cash", cash_applied))
    if exchange_used > 0:
        applied.append(("exchange", exchange_used))
    paid = cash_applied + non_cash + exchange_used
    return {
        "applied": applied, "received": received, "change_due": change,
        "amount_paid": paid, "amount_due": total - paid, "exchange_used": exchange_used,
    }
