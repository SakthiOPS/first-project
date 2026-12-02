"""CSV catalogue import / export.

Rules
-----
* UTF-8 CSV with a header row. Required columns: name, category, selling_price.
* Optional: sku, subcategory, brand, barcode, unit, pack_size, purchase_price, tax_rate,
  min_stock, opening_stock, expiry_date (YYYY-MM-DD), batch_number, offer_eligible, is_demo.
* Rows are matched to existing products by sku, else barcode, else (name + brand).
  Matched products are UPDATED (prices, tax, etc.); stock is never changed on update.
* New products with opening_stock > 0 get an 'opening' stock-ledger row.
* Missing categories, subcategories and brands are created.
* All-or-nothing: if any row has an error, nothing is saved and every error is reported.
* dry_run=True validates and reports counts without saving anything.
"""
import csv
import io
from datetime import date
from decimal import Decimal, InvalidOperation

from django.db import transaction

from .models import Brand, Category, Product, StockMovement, Subcategory, apply_stock_movement
from .serializers import BARCODE_RE

REQUIRED = ["name", "category", "selling_price"]
EXPORT_COLUMNS = [
    "sku", "name", "category", "subcategory", "brand", "barcode", "unit", "pack_size",
    "purchase_price", "selling_price", "tax_rate", "min_stock", "current_stock", "expiry_date",
    "batch_number", "offer_eligible", "is_active", "is_demo",
]
MAX_ROWS = 5000
UNITS = {u.value for u in Product.Unit}
TRUE = {"1", "true", "yes", "y"}
FALSE = {"0", "false", "no", "n"}


def safe_cell(value) -> str:
    """Neutralise spreadsheet formula injection in exported text cells."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def _decimal(row, field, errors, *, default=None, minimum=None, maximum=None):
    raw = (row.get(field) or "").strip()
    if raw == "":
        return default
    try:
        value = Decimal(raw.replace(",", ""))
    except InvalidOperation:
        errors.append(f"{field}: '{raw}' is not a number")
        return default
    if minimum is not None and value < minimum:
        errors.append(f"{field}: must be at least {minimum}")
    if maximum is not None and value > maximum:
        errors.append(f"{field}: must be at most {maximum}")
    return value


def _bool(row, field, errors, default):
    raw = (row.get(field) or "").strip().lower()
    if raw == "":
        return default
    if raw in TRUE:
        return True
    if raw in FALSE:
        return False
    errors.append(f"{field}: use yes/no")
    return default


def validate_row(row):
    errors = []
    get = lambda k: (row.get(k) or "").strip()  # noqa: E731
    data = {
        "sku": get("sku").upper() or None,
        "name": get("name"),
        "category": get("category"),
        "subcategory": get("subcategory"),
        "brand": get("brand"),
        "barcode": get("barcode") or None,
        "unit": (get("unit") or "pcs").lower(),
        "pack_size": get("pack_size"),
        "batch_number": get("batch_number"),
    }
    if not data["name"]:
        errors.append("name is required")
    if not data["category"]:
        errors.append("category is required")
    if data["barcode"] and not BARCODE_RE.match(data["barcode"]):
        errors.append("barcode must be 4-64 letters, digits or hyphens")
    if data["unit"] not in UNITS:
        errors.append(f"unit must be one of {', '.join(sorted(UNITS))}")
    data["selling_price"] = _decimal(row, "selling_price", errors, minimum=Decimal("0.01"))
    if data["selling_price"] is None and not any("selling_price" in e for e in errors):
        errors.append("selling_price is required")
    data["purchase_price"] = _decimal(row, "purchase_price", errors, default=Decimal("0"), minimum=Decimal("0"))
    data["tax_rate"] = _decimal(row, "tax_rate", errors, default=Decimal("0"), minimum=Decimal("0"), maximum=Decimal("100"))
    data["min_stock"] = _decimal(row, "min_stock", errors, default=Decimal("0"), minimum=Decimal("0"))
    data["opening_stock"] = _decimal(row, "opening_stock", errors, default=Decimal("0"), minimum=Decimal("0"))
    data["offer_eligible"] = _bool(row, "offer_eligible", errors, True)
    data["is_demo"] = _bool(row, "is_demo", errors, False)
    raw_expiry = get("expiry_date")
    data["expiry_date"] = None
    if raw_expiry:
        try:
            data["expiry_date"] = date.fromisoformat(raw_expiry)
        except ValueError:
            errors.append("expiry_date must be YYYY-MM-DD")
    return data, errors


def _find_existing(data):
    if data["sku"]:
        found = Product.objects.filter(code__iexact=data["sku"]).first()
        if found:
            return found
    if data["barcode"]:
        found = Product.objects.filter(barcode=data["barcode"]).first()
        if found:
            return found
    qs = Product.objects.filter(name__iexact=data["name"])
    qs = qs.filter(brand__name__iexact=data["brand"]) if data["brand"] else qs.filter(brand__isnull=True)
    return qs.first()


class _Rollback(Exception):
    pass


def import_products(raw: bytes, user, dry_run: bool = True) -> dict:
    result = {"dry_run": dry_run, "created": 0, "updated": 0, "errors": []}
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        result["errors"].append({"row": 0, "message": "File must be UTF-8 encoded CSV."})
        return result
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        result["errors"].append({"row": 0, "message": "The file is empty."})
        return result
    reader.fieldnames = [h.strip().lower() for h in reader.fieldnames]
    missing = [c for c in REQUIRED if c not in reader.fieldnames]
    if missing:
        result["errors"].append({"row": 1, "message": f"Missing required column(s): {', '.join(missing)}"})
        return result

    rows = []
    seen_sku, seen_barcode = set(), set()
    for number, row in enumerate(reader, start=2):
        if not any((v or "").strip() for v in row.values() if not isinstance(v, list)):
            continue
        if len(rows) >= MAX_ROWS:
            result["errors"].append({"row": number, "message": f"Too many rows (limit {MAX_ROWS})."})
            break
        data, errors = validate_row(row)
        if data["sku"]:
            if data["sku"] in seen_sku:
                errors.append("duplicate sku inside the file")
            seen_sku.add(data["sku"])
        if data["barcode"]:
            if data["barcode"] in seen_barcode:
                errors.append("duplicate barcode inside the file")
            seen_barcode.add(data["barcode"])
        for message in errors:
            result["errors"].append({"row": number, "message": message})
        rows.append((number, data))
    if result["errors"]:
        return result

    try:
        with transaction.atomic():
            for number, data in rows:
                try:
                    created = _apply_row(data, user)
                except ValueError as exc:
                    result["errors"].append({"row": number, "message": str(exc)})
                    continue
                result["created" if created else "updated"] += 1
            if result["errors"] or dry_run:
                raise _Rollback
    except _Rollback:
        pass
    if result["errors"]:
        result["created"] = result["updated"] = 0
    return result


def _apply_row(data, user) -> bool:
    category = Category.objects.filter(name__iexact=data["category"]).first() or Category.objects.create(
        name=data["category"]
    )
    subcategory = None
    if data["subcategory"]:
        subcategory = Subcategory.objects.filter(category=category, name__iexact=data["subcategory"]).first() or (
            Subcategory.objects.create(category=category, name=data["subcategory"])
        )
    brand = None
    if data["brand"]:
        brand = Brand.objects.filter(name__iexact=data["brand"]).first() or Brand.objects.create(name=data["brand"])

    product = _find_existing(data)
    if data["barcode"]:
        clash = Product.objects.filter(barcode=data["barcode"])
        if product is not None:
            clash = clash.exclude(pk=product.pk)
        if clash.exists():
            raise ValueError(f"barcode {data['barcode']} already belongs to another product")
    if data["sku"]:
        clash = Product.objects.filter(code__iexact=data["sku"])
        if product is not None:
            clash = clash.exclude(pk=product.pk)
        if clash.exists():
            raise ValueError(f"sku {data['sku']} already belongs to another product")

    fields = dict(
        name=data["name"], category=category, subcategory=subcategory, brand=brand, barcode=data["barcode"],
        unit=data["unit"], pack_size=data["pack_size"], purchase_price=data["purchase_price"],
        selling_price=data["selling_price"], tax_rate=data["tax_rate"], min_stock=data["min_stock"],
        batch_number=data["batch_number"], expiry_date=data["expiry_date"], offer_eligible=data["offer_eligible"],
    )
    if product is None:
        product = Product.objects.create(code=data["sku"], is_demo=data["is_demo"], created_by=user, **fields)
        if data["opening_stock"] > 0:
            apply_stock_movement(
                product_id=product.pk, quantity_change=data["opening_stock"],
                movement_type=StockMovement.Type.OPENING, user=user, note="Catalogue import",
            )
        return True
    for key, value in fields.items():
        setattr(product, key, value)
    product.save()
    return False


def export_rows(queryset):
    yield EXPORT_COLUMNS
    for p in queryset.select_related("category", "subcategory", "brand"):
        yield [
            safe_cell(p.code), safe_cell(p.name), safe_cell(p.category.name),
            safe_cell(p.subcategory.name if p.subcategory else ""), safe_cell(p.brand.name if p.brand else ""),
            safe_cell(p.barcode or ""), p.unit, safe_cell(p.pack_size), p.purchase_price, p.selling_price,
            p.tax_rate, p.min_stock, p.current_stock, p.expiry_date or "", safe_cell(p.batch_number),
            "yes" if p.offer_eligible else "no", "yes" if p.is_active else "no", "yes" if p.is_demo else "no",
        ]
