"""Load the DEMONSTRATION catalogue (20 categories, ~330 products, no barcodes).

    python manage.py seed_demo_catalogue            # validate + import
    python manage.py seed_demo_catalogue --dry-run  # validate only

Demo products are flagged is_demo=True. Archive them later in one click
(Admin > Products > "Archive demo products") or via POST /api/catalog/products/archive-demo/.
"""
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.catalog.importer import import_products
from apps.catalog.models import Category

CSV_PATH = Path(__file__).resolve().parents[2] / "data" / "demo_catalogue.csv"

# Shortcuts you specified. "Household Products" is the "Household Cleaning" category.
SHORTCUTS = [
    ("Fruits", "Ctrl+F"), ("Vegetables", "Ctrl+V"), ("Rice", "Ctrl+R"), ("Grains and Pulses", "Ctrl+G"),
    ("Cooking Essentials", "Ctrl+C"), ("Cooking Oils", "Ctrl+O"), ("Snacks", "Ctrl+S"), ("Biscuits", "Ctrl+B"),
    ("Dairy Products", "Ctrl+D"), ("Personal Care", "Ctrl+P"), ("Household Cleaning", "Ctrl+H"),
]
ORDER = [
    "Fruits", "Vegetables", "Rice", "Grains and Pulses", "Cooking Oils", "Cooking Essentials", "Snacks", "Biscuits",
    "Dairy Products", "Bakery Products", "Beverages", "Chocolates and Confectionery", "Personal Care",
    "Household Cleaning", "Baby Care", "Frozen Foods", "Stationery", "Pooja Essentials", "Pet Care", "Home Essentials",
]


class Command(BaseCommand):
    help = "Import the demonstration catalogue and assign the default category shortcuts."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        if not CSV_PATH.exists():
            raise CommandError(f"Missing {CSV_PATH}")
        result = import_products(CSV_PATH.read_bytes(), user=None, dry_run=options["dry_run"])
        if result["errors"]:
            for err in result["errors"][:20]:
                self.stderr.write(f"row {err['row']}: {err['message']}")
            raise CommandError("Import failed; nothing was saved.")
        if options["dry_run"]:
            self.stdout.write(f"Dry run OK: would create {result['created']}, update {result['updated']}.")
            return
        for position, name in enumerate(ORDER, start=1):
            Category.objects.filter(name__iexact=name).update(display_order=position)
        for name, key in SHORTCUTS:
            cat = Category.objects.filter(name__iexact=name).first()
            if cat and not cat.shortcut_key and not Category.objects.filter(shortcut_key=key).exists():
                cat.shortcut_key = key
                cat.save(update_fields=["shortcut_key"])
        self.stdout.write(self.style.SUCCESS(
            f"Demo catalogue loaded: {result['created']} created, {result['updated']} updated. "
            "All are flagged DEMO - replace with real data."))
