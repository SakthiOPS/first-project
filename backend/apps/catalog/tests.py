from decimal import Decimal

from django.core.cache import cache
from rest_framework.test import APITestCase

from apps.accounts.models import Role, User
from apps.catalog.models import Brand, Category, Product, StockMovement, Subcategory


def make_user(username, role):
    return User.objects.create_user(username=username, password="Str0ng-Pass#1", role=role)


class CatalogBase(APITestCase):
    def setUp(self):
        cache.clear()
        self.admin = make_user("boss", Role.ADMIN)
        self.cashier = make_user("till1", Role.CASHIER)
        self.inspector = make_user("insp", Role.INSPECTOR)
        self.rice = Category.objects.create(name="Rice", shortcut_key="Ctrl+R", display_order=3)
        self.brand = Brand.objects.create(name="Demo Brand")
        self.product = Product.objects.create(
            name="Demo Rice 1kg", category=self.rice, brand=self.brand, selling_price=Decimal("60.00"),
            purchase_price=Decimal("50.00"), barcode="8901234567890", tax_rate=Decimal("5"),
            current_stock=Decimal("10"), min_stock=Decimal("3"), is_demo=True)

    def as_user(self, user):
        self.client.force_authenticate(user)


class CategoryBrandTests(CatalogBase):
    def test_codes_are_generated(self):
        self.assertEqual(self.rice.code, f"CAT-{self.rice.pk:03d}")
        self.assertEqual(self.brand.code, f"BRD-{self.brand.pk:03d}")
        self.assertEqual(self.product.code, f"P{self.product.pk:05d}")

    def test_admin_can_create_category_and_shortcut_is_normalised(self):
        self.as_user(self.admin)
        res = self.client.post("/api/catalog/categories/", {"name": "Fruits", "shortcut_key": "ctrl+f"}, format="json")
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual(res.data["shortcut_key"], "Ctrl+F")

    def test_duplicate_shortcut_and_name_rejected(self):
        self.as_user(self.admin)
        dup_key = self.client.post("/api/catalog/categories/", {"name": "Other", "shortcut_key": "Ctrl+R"}, format="json")
        self.assertEqual(dup_key.status_code, 400)
        dup_name = self.client.post("/api/catalog/categories/", {"name": "rice"}, format="json")
        self.assertEqual(dup_name.status_code, 400)

    def test_invalid_shortcut_rejected(self):
        self.as_user(self.admin)
        res = self.client.post("/api/catalog/categories/", {"name": "Odd", "shortcut_key": "Ctrl+Space"}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_cashier_and_inspector_cannot_write(self):
        for user in (self.cashier, self.inspector):
            self.as_user(user)
            self.assertEqual(self.client.post("/api/catalog/categories/", {"name": "Z"}, format="json").status_code, 403)
            self.assertEqual(self.client.post("/api/catalog/brands/", {"name": "Z"}, format="json").status_code, 403)

    def test_delete_archives_category_and_hides_it_from_cashier(self):
        self.as_user(self.admin)
        res = self.client.delete(f"/api/catalog/categories/{self.rice.pk}/")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(Category.objects.filter(pk=self.rice.pk).exists())
        self.rice.refresh_from_db()
        self.assertFalse(self.rice.is_active)
        self.as_user(self.cashier)
        ids = [c["id"] for c in self.client.get("/api/catalog/categories/").data["results"]]
        self.assertNotIn(self.rice.pk, ids)

    def test_subcategory_unique_per_category(self):
        Subcategory.objects.create(category=self.rice, name="Basmati")
        self.as_user(self.admin)
        res = self.client.post("/api/catalog/subcategories/", {"category": self.rice.pk, "name": "basmati"}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_category_product_count(self):
        self.as_user(self.cashier)
        data = {c["id"]: c for c in self.client.get("/api/catalog/categories/").data["results"]}
        self.assertEqual(data[self.rice.pk]["product_count"], 1)


class ProductTests(CatalogBase):
    payload = {"name": "New Item", "selling_price": "25.50", "unit": "pcs", "tax_rate": "5.00"}

    def test_admin_creates_product_with_auto_sku_and_blank_barcode(self):
        self.as_user(self.admin)
        res = self.client.post("/api/catalog/products/", {**self.payload, "category": self.rice.pk, "barcode": ""}, format="json")
        self.assertEqual(res.status_code, 201, res.content)
        self.assertTrue(res.data["sku"].startswith("P"))
        self.assertIsNone(res.data["barcode"])
        # a second product with a blank barcode must also be accepted (NULL, not '')
        res2 = self.client.post("/api/catalog/products/", {**self.payload, "name": "Second", "category": self.rice.pk, "barcode": ""}, format="json")
        self.assertEqual(res2.status_code, 201, res2.content)

    def test_current_stock_cannot_be_set_by_product_edit(self):
        self.as_user(self.admin)
        res = self.client.patch(f"/api/catalog/products/{self.product.pk}/", {"current_stock": "999"}, format="json")
        self.assertEqual(res.status_code, 200)
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, Decimal("10"))

    def test_validation_rules(self):
        self.as_user(self.admin)
        base = {**self.payload, "category": self.rice.pk}
        self.assertEqual(self.client.post("/api/catalog/products/", {**base, "selling_price": "0"}, format="json").status_code, 400)
        self.assertEqual(self.client.post("/api/catalog/products/", {**base, "selling_price": "-5"}, format="json").status_code, 400)
        self.assertEqual(self.client.post("/api/catalog/products/", {**base, "tax_rate": "150"}, format="json").status_code, 400)
        self.assertEqual(self.client.post("/api/catalog/products/", {**base, "barcode": "8901234567890"}, format="json").status_code, 400)
        self.assertEqual(self.client.post("/api/catalog/products/", {**base, "barcode": "bad code!"}, format="json").status_code, 400)

    def test_subcategory_must_match_category(self):
        other = Category.objects.create(name="Snacks")
        sub = Subcategory.objects.create(category=other, name="Chips")
        self.as_user(self.admin)
        res = self.client.post("/api/catalog/products/", {**self.payload, "category": self.rice.pk, "subcategory": sub.pk}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_cashier_sees_no_cost_price_and_cannot_write(self):
        self.as_user(self.cashier)
        res = self.client.get(f"/api/catalog/products/{self.product.pk}/")
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("purchase_price", res.data)
        self.assertNotIn("supplier", res.data)
        self.assertEqual(self.client.patch(f"/api/catalog/products/{self.product.pk}/", {"selling_price": "1"}, format="json").status_code, 403)
        self.assertEqual(self.client.delete(f"/api/catalog/products/{self.product.pk}/").status_code, 403)

    def test_admin_sees_cost_price(self):
        self.as_user(self.admin)
        res = self.client.get(f"/api/catalog/products/{self.product.pk}/")
        self.assertEqual(res.data["purchase_price"], "50.00")

    def test_delete_archives_and_hides_from_cashier(self):
        self.as_user(self.admin)
        self.assertEqual(self.client.delete(f"/api/catalog/products/{self.product.pk}/").status_code, 200)
        self.product.refresh_from_db()
        self.assertTrue(self.product.is_archived)
        self.assertFalse(self.product.is_active)
        self.as_user(self.cashier)
        self.assertEqual(self.client.get(f"/api/catalog/products/{self.product.pk}/").status_code, 404)
        self.as_user(self.admin)
        self.assertEqual(self.client.post(f"/api/catalog/products/{self.product.pk}/restore/").status_code, 200)
        self.product.refresh_from_db()
        self.assertTrue(self.product.is_active)

    def test_barcode_and_sku_lookup(self):
        self.as_user(self.cashier)
        by_barcode = self.client.get("/api/catalog/products/lookup/", {"code": "8901234567890"})
        self.assertEqual(by_barcode.status_code, 200)
        self.assertEqual(by_barcode.data["id"], self.product.pk)
        by_sku = self.client.get("/api/catalog/products/lookup/", {"code": self.product.code.lower()})
        self.assertEqual(by_sku.status_code, 200)
        self.assertEqual(self.client.get("/api/catalog/products/lookup/", {"code": "000000"}).status_code, 404)
        self.assertEqual(self.client.get("/api/catalog/products/lookup/").status_code, 400)

    def test_search_and_filters(self):
        self.as_user(self.cashier)
        self.assertEqual(self.client.get("/api/catalog/products/", {"search": "demo rice"}).data["count"], 1)
        self.assertEqual(self.client.get("/api/catalog/products/", {"search": "zzz"}).data["count"], 0)
        self.assertEqual(self.client.get("/api/catalog/products/", {"category": self.rice.pk}).data["count"], 1)
        self.assertEqual(self.client.get("/api/catalog/products/", {"stock_status": "ok"}).data["count"], 1)
        self.product.current_stock = Decimal("2")
        self.product.save()
        self.assertEqual(self.client.get("/api/catalog/products/", {"stock_status": "low"}).data["count"], 1)
        self.product.current_stock = Decimal("0")
        self.product.save()
        self.assertEqual(self.client.get("/api/catalog/products/", {"stock_status": "out"}).data["count"], 1)


class StockTests(CatalogBase):
    url = property(lambda self: f"/api/catalog/products/{self.product.pk}/adjust-stock/")

    def test_admin_adjusts_stock_and_ledger_is_written(self):
        self.as_user(self.admin)
        res = self.client.post(self.url, {"movement_type": "purchase", "quantity_change": "5", "note": "GRN 1"}, format="json")
        self.assertEqual(res.status_code, 201, res.content)
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, Decimal("15"))
        movement = StockMovement.objects.get()
        self.assertEqual(movement.balance_after, Decimal("15"))
        self.assertEqual(movement.created_by, self.admin)

    def test_cannot_go_negative(self):
        self.as_user(self.admin)
        res = self.client.post(self.url, {"movement_type": "damage", "quantity_change": "-11"}, format="json")
        self.assertEqual(res.status_code, 400)
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, Decimal("10"))
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_sign_rules_and_zero(self):
        self.as_user(self.admin)
        self.assertEqual(self.client.post(self.url, {"movement_type": "purchase", "quantity_change": "-1"}, format="json").status_code, 400)
        self.assertEqual(self.client.post(self.url, {"movement_type": "damage", "quantity_change": "1"}, format="json").status_code, 400)
        self.assertEqual(self.client.post(self.url, {"movement_type": "adjustment", "quantity_change": "0"}, format="json").status_code, 400)
        self.assertEqual(self.client.post(self.url, {"movement_type": "sale", "quantity_change": "-1"}, format="json").status_code, 400)

    def test_non_admin_cannot_adjust_stock(self):
        for user in (self.cashier, self.inspector):
            self.as_user(user)
            res = self.client.post(self.url, {"movement_type": "purchase", "quantity_change": "1"}, format="json")
            self.assertEqual(res.status_code, 403)

    def test_inspector_can_read_movements_cashier_cannot(self):
        self.as_user(self.inspector)
        self.assertEqual(self.client.get(f"/api/catalog/products/{self.product.pk}/movements/").status_code, 200)
        self.as_user(self.cashier)
        self.assertEqual(self.client.get(f"/api/catalog/products/{self.product.pk}/movements/").status_code, 403)


class ImportExportBulkTests(CatalogBase):
    HEADER = "sku,name,category,subcategory,brand,barcode,unit,pack_size,purchase_price,selling_price,tax_rate,min_stock,opening_stock\n"

    def upload(self, text, dry_run=False):
        from django.core.files.uploadedfile import SimpleUploadedFile
        self.as_user(self.admin)
        url = "/api/catalog/products/import/" + ("?dry_run=1" if dry_run else "")
        return self.client.post(url, {"file": SimpleUploadedFile("p.csv", text.encode("utf-8"), content_type="text/csv")}, format="multipart")

    def test_import_creates_products_categories_brands_and_opening_stock(self):
        res = self.upload(self.HEADER + ",Test Oil 1L,Cooking Oils,,TestBrand,,pack,1 L,100,120,5,5,20\n")
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.data["created"], 1)
        product = Product.objects.get(name="Test Oil 1L")
        self.assertEqual(product.current_stock, Decimal("20"))
        self.assertEqual(product.category.name, "Cooking Oils")
        self.assertEqual(product.brand.name, "TestBrand")
        self.assertEqual(StockMovement.objects.filter(product=product, movement_type="opening").count(), 1)

    def test_dry_run_saves_nothing(self):
        res = self.upload(self.HEADER + ",Dry Item,Rice,,,,pcs,,1,2,5,0,5\n", dry_run=True)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["created"], 1)
        self.assertFalse(Product.objects.filter(name="Dry Item").exists())
        self.assertFalse(Category.objects.filter(name="Rice").count() > 1)

    def test_errors_block_the_whole_file(self):
        res = self.upload(self.HEADER + ",Good Item,Rice,,,,pcs,,1,2,5,0,0\n,Bad Item,Rice,,,,pcs,,1,abc,5,0,0\n")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data["errors"][0]["row"], 3)
        self.assertFalse(Product.objects.filter(name="Good Item").exists())

    def test_update_by_sku_changes_price_but_not_stock(self):
        res = self.upload(self.HEADER + f"{self.product.code},Demo Rice 1kg,Rice,,Demo Brand,8901234567890,pcs,,50,75,5,3,999\n")
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.data["updated"], 1)
        self.product.refresh_from_db()
        self.assertEqual(self.product.selling_price, Decimal("75.00"))
        self.assertEqual(self.product.current_stock, Decimal("10"))

    def test_duplicate_barcode_in_file_and_missing_columns(self):
        dup = self.upload(self.HEADER + ",A,Rice,,,12345678,pcs,,1,2,5,0,0\n,B,Rice,,,12345678,pcs,,1,2,5,0,0\n")
        self.assertEqual(dup.status_code, 400)
        missing = self.upload("name,category\nX,Rice\n")
        self.assertEqual(missing.status_code, 400)

    def test_barcode_owned_by_other_product_is_rejected(self):
        res = self.upload(self.HEADER + ",Other Item,Rice,,,8901234567890,pcs,,1,2,5,0,0\n")
        self.assertEqual(res.status_code, 400)

    def test_import_and_export_are_admin_only(self):
        self.as_user(self.cashier)
        self.assertEqual(self.client.get("/api/catalog/products/export/").status_code, 403)
        self.assertEqual(self.client.post("/api/catalog/products/import/", {}, format="multipart").status_code, 403)

    def test_export_contains_products_and_neutralises_formulas(self):
        self.product.name = "=cmd|calc"
        self.product.save()
        self.as_user(self.admin)
        res = self.client.get("/api/catalog/products/export/")
        self.assertEqual(res.status_code, 200)
        body = res.content.decode("utf-8-sig")
        self.assertIn("'=cmd|calc", body)
        self.assertIn("sku,name,category", body)

    def test_bulk_update_and_validation(self):
        self.as_user(self.admin)
        res = self.client.post("/api/catalog/products/bulk-update/", {"ids": [self.product.pk], "tax_rate": "12"}, format="json")
        self.assertEqual(res.status_code, 200, res.content)
        self.product.refresh_from_db()
        self.assertEqual(self.product.tax_rate, Decimal("12.00"))
        self.assertEqual(self.client.post("/api/catalog/products/bulk-update/", {"ids": [self.product.pk]}, format="json").status_code, 400)
        self.assertEqual(self.client.post("/api/catalog/products/bulk-update/", {"ids": [self.product.pk], "tax_rate": "500"}, format="json").status_code, 400)
        self.as_user(self.cashier)
        self.assertEqual(self.client.post("/api/catalog/products/bulk-update/", {"ids": [self.product.pk], "tax_rate": "5"}, format="json").status_code, 403)

    def test_archive_demo(self):
        self.as_user(self.admin)
        res = self.client.post("/api/catalog/products/archive-demo/")
        self.assertEqual(res.data["archived"], 1)
        self.product.refresh_from_db()
        self.assertTrue(self.product.is_archived)


class DemoCatalogueTests(CatalogBase):
    def test_shipped_demo_catalogue_is_valid_and_meets_targets(self):
        from pathlib import Path
        from apps.catalog.importer import import_products
        path = Path(__file__).resolve().parent / "data" / "demo_catalogue.csv"
        dry = import_products(path.read_bytes(), None, dry_run=True)
        self.assertEqual(dry["errors"], [])
        real = import_products(path.read_bytes(), None, dry_run=False)
        self.assertEqual(real["errors"], [])
        counts = {c.name: c.products.count() for c in Category.objects.all()}
        self.assertGreaterEqual(counts["Snacks"], 30)
        self.assertGreaterEqual(counts["Biscuits"], 15)
        self.assertGreaterEqual(counts["Dairy Products"], 50)
        self.assertGreaterEqual(counts["Bakery Products"], 20)
        self.assertGreaterEqual(counts["Household Cleaning"], 20)
        self.assertGreaterEqual(counts["Fruits"], 10)
        self.assertEqual(Product.objects.exclude(barcode=None).filter(is_demo=True).count(), 1)  # only the fixture product


class StarterDataTests(CatalogBase):
    def test_starter_catalogue_is_10_categories_x_5_brands_x_5_products(self):
        from django.core.management import call_command
        from io import StringIO
        call_command("seed_starter_data", stdout=StringIO())
        names = ["Fruits", "Vegetables", "Rice", "Grains and Pulses", "Cooking Essentials", "Cooking Oils", "Snacks", "Biscuits", "Dairy Products", "Personal Care"]
        for name in names:
            cat = Category.objects.get(name=name)
            starter = cat.products.filter(code__regex=r"^[A-Z]{3}-\d{3}$")
            self.assertEqual(starter.count(), 25, name)
            self.assertEqual(starter.values("brand").distinct().count(), 5, name)
            for brand_id in starter.values_list("brand", flat=True).distinct():
                self.assertEqual(starter.filter(brand=brand_id).count(), 5, name)
            self.assertTrue(cat.shortcut_key, name)
        self.assertEqual(Category.objects.get(name="Fruits").shortcut_key, "Ctrl+F")
        from apps.customers.models import Customer
        self.assertEqual(Customer.objects.filter(address="Demo customer").count(), 10)
        call_command("seed_starter_data", stdout=StringIO())  # idempotent
        self.assertEqual(Product.objects.filter(code__startswith="FRU-").count(), 25)
        self.assertEqual(Customer.objects.filter(address="Demo customer").count(), 10)
