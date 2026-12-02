"""Load the STARTER data: 10 categories x 5 brands x 5 products = 250 products (IDs like FRU-001) + 10 customers.

    python manage.py seed_starter_data

Safe to run again (existing products are updated, not duplicated). Everything is flagged DEMO:
prices, GST rates and pack sizes are placeholders to verify, there are no barcodes, and the customer
phone numbers (9000000101...) are fake - replace them with real data in the Admin screens."""
from decimal import Decimal
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.catalog.importer import import_products
from apps.catalog.models import Category, Product
from apps.customers.models import Customer

CSV_PATH = Path(__file__).resolve().parents[2] / "data" / "starter_catalogue.csv"

# (category, shortcut): the keyboard shortcuts you asked for
SHORTCUTS = [
    ("Fruits", "Ctrl+F"), ("Vegetables", "Ctrl+V"), ("Rice", "Ctrl+R"), ("Grains and Pulses", "Ctrl+G"),
    ("Cooking Essentials", "Ctrl+C"), ("Cooking Oils", "Ctrl+O"), ("Snacks", "Ctrl+S"), ("Biscuits", "Ctrl+B"),
    ("Dairy Products", "Ctrl+D"), ("Personal Care", "Ctrl+P"),
]

CUSTOMERS = [
    ("Arun Kumar", "9000000101", True, "5000"), ("Priya Lakshmi", "9000000102", True, "3000"), ("Karthik Raja", "9000000103", True, "2000"),
    ("Meena Devi", "9000000104", False, "0"), ("Suresh Babu", "9000000105", False, "0"), ("Lakshmi Narayanan", "9000000106", False, "0"),
    ("Divya Bharathi", "9000000107", False, "0"), ("Murugan S", "9000000108", False, "0"), ("Anitha Rani", "9000000109", False, "0"),
    ("Vignesh Kumar", "9000000110", False, "0"),
]


class Command(BaseCommand):
    help = "Create 10 categories x 10 products, category shortcut keys and 10 demo customers."

    def handle(self, *args, **options):
        if not CSV_PATH.exists():
            raise CommandError(f"Missing {CSV_PATH}")
        result = import_products(CSV_PATH.read_bytes(), user=None, dry_run=False)
        if result["errors"]:
            for err in result["errors"][:20]:
                self.stderr.write(f"row {err['row']}: {err['message']}")
            raise CommandError("Product import failed; nothing was saved.")
        # products of this starter set must be visible even if they were archived earlier
        import csv, io
        skus = [r["sku"] for r in csv.DictReader(io.StringIO(CSV_PATH.read_text(encoding="utf-8")))]
        Product.objects.filter(code__in=skus).update(is_archived=False, is_active=True, archived_at=None)
        for position, (name, key) in enumerate(SHORTCUTS, start=1):
            cat = Category.objects.filter(name__iexact=name).first()
            if cat is None:
                continue
            cat.display_order = position
            if not cat.shortcut_key and not Category.objects.filter(shortcut_key=key).exclude(pk=cat.pk).exists():
                cat.shortcut_key = key
            cat.save()
        made = 0
        for name, phone, credit, limit in CUSTOMERS:
            _, created = Customer.objects.get_or_create(
                phone=phone, defaults={"name": name, "credit_eligible": credit, "credit_limit": Decimal(limit),
                                       "address": "Demo customer"})
            made += int(created)
        self.stdout.write(self.style.SUCCESS(
            f"Products: {result['created']} created, {result['updated']} updated. Customers: {made} created. "
            "Category shortcut keys assigned. All DEMO data - replace with real data."))
