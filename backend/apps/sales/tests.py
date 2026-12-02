import uuid
from datetime import timedelta
from decimal import Decimal as D

from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import Role, User
from apps.catalog.models import Brand, Category, Product, StockMovement
from apps.core.models import StoreSettings
from apps.customers.models import Customer
from apps.inspection.models import StockCheck
from apps.sales.models import Invoice, Offer, SalesReturn


def user(name, role, **kw):
    return User.objects.create_user(username=name, password="Str0ng-Pass#1", role=role, **kw)


class Base(APITestCase):
    def setUp(self):
        cache.clear()
        StoreSettings.get_solo()
        self.admin = user("boss", Role.ADMIN)
        self.cashier = user("till1", Role.CASHIER)
        self.cashier2 = user("till2", Role.CASHIER)
        self.inspector = user("insp", Role.INSPECTOR)
        self.cat = Category.objects.create(name="Rice")
        self.rice = Product.objects.create(name="Rice 1kg", category=self.cat, selling_price=D("60.00"), purchase_price=D("45.00"),
                                           tax_rate=D("5"), current_stock=D("20"), min_stock=D("5"))
        self.oil = Product.objects.create(name="Oil 1L", category=self.cat, selling_price=D("150.00"), purchase_price=D("120.00"),
                                          tax_rate=D("5"), current_stock=D("3"))

    def as_user(self, u):
        self.client.force_authenticate(u)

    def bill(self, items=None, payments=None, **extra):
        body = {"items": items or [{"product": self.rice.pk, "quantity": "2"}],
                "payments": payments if payments is not None else [{"method": "cash", "amount": "500"}],
                "client_uuid": str(uuid.uuid4()), **extra}
        return self.client.post("/api/sales/invoices/", body, format="json")


class BillingApiTests(Base):
    def test_preview_uses_server_prices(self):
        self.as_user(self.cashier)
        res = self.client.post("/api/sales/preview/", {"items": [{"product": self.rice.pk, "quantity": "2"}]}, format="json")
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.data["grand_total"], D("126.00"))  # 120 + 5% GST

    def test_create_invoice_reduces_stock_and_writes_ledger(self):
        self.as_user(self.cashier)
        res = self.bill()
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual(res.data["grand_total"], "126.00")
        self.assertEqual(res.data["change_due"], "374.00")
        self.rice.refresh_from_db()
        self.assertEqual(self.rice.current_stock, D("18"))
        self.assertEqual(StockMovement.objects.filter(movement_type="sale", product=self.rice).count(), 1)
        self.assertRegex(res.data["invoice_number"], r"^NSM-\d{8}-0001$")

    def test_same_client_uuid_creates_one_invoice(self):
        self.as_user(self.cashier)
        body = {"items": [{"product": self.rice.pk, "quantity": "1"}], "payments": [{"method": "cash", "amount": "100"}], "client_uuid": str(uuid.uuid4())}
        first = self.client.post("/api/sales/invoices/", body, format="json")
        second = self.client.post("/api/sales/invoices/", body, format="json")
        self.assertEqual((first.status_code, second.status_code), (201, 200))
        self.assertEqual(Invoice.objects.count(), 1)
        self.rice.refresh_from_db()
        self.assertEqual(self.rice.current_stock, D("19"))

    def test_insufficient_stock_blocks_bill(self):
        self.as_user(self.cashier)
        res = self.bill(items=[{"product": self.oil.pk, "quantity": "4"}], payments=[{"method": "cash", "amount": "1000"}])
        self.assertEqual(res.status_code, 400)
        self.assertEqual(Invoice.objects.count(), 0)
        self.oil.refresh_from_db()
        self.assertEqual(self.oil.current_stock, D("3"))

    def test_price_change_does_not_alter_old_invoice(self):
        self.as_user(self.cashier)
        number = self.bill().data["invoice_number"]
        Product.objects.filter(pk=self.rice.pk).update(selling_price=D("99.00"), name="Renamed")
        res = self.client.get("/api/sales/invoices/", {"number": number})
        invoice_id = res.data["results"][0]["id"]
        item = self.client.get(f"/api/sales/invoices/{invoice_id}/").data["items"][0]
        self.assertEqual((item["unit_price"], item["product_name"]), ("60.00", "Rice 1kg"))

    def test_short_payment_needs_credit_customer_and_respects_limit(self):
        self.as_user(self.cashier)
        self.assertEqual(self.bill(payments=[{"method": "cash", "amount": "50"}]).status_code, 400)  # walk-in
        plain = Customer.objects.create(name="No Credit", phone="9000000001")
        self.assertEqual(self.bill(payments=[{"method": "cash", "amount": "50"}], customer=plain.pk).status_code, 400)
        vip = Customer.objects.create(name="Credit", phone="9000000002", credit_eligible=True, credit_limit=D("100"))
        ok = self.bill(payments=[{"method": "cash", "amount": "50"}], customer=vip.pk)
        self.assertEqual(ok.status_code, 201, ok.content)
        vip.refresh_from_db()
        self.assertEqual(vip.outstanding_balance, D("76.00"))
        over = self.bill(payments=[], customer=vip.pk)  # 126 more would exceed limit 100
        self.assertEqual(over.status_code, 400)

    def test_discount_permissions(self):
        self.as_user(self.cashier)
        res = self.bill(items=[{"product": self.rice.pk, "quantity": "1", "discount_percent": "5"}])
        self.assertEqual(res.status_code, 400)
        self.cashier.can_apply_discount, self.cashier.max_discount_percent = True, D("10")
        self.cashier.save()
        self.assertEqual(self.bill(items=[{"product": self.rice.pk, "quantity": "1", "discount_percent": "5"}]).status_code, 201)
        self.assertEqual(self.bill(items=[{"product": self.rice.pk, "quantity": "1", "discount_percent": "50"}]).status_code, 400)

    def test_offer_applies_automatically_and_is_recorded(self):
        today = timezone.localdate()
        Offer.objects.create(name="Rice 10%", kind="percent", scope="product", product=self.rice, value=D("10"),
                             start_date=today, end_date=today)
        Offer.objects.create(name="Old", kind="percent", scope="all", value=D("90"),
                             start_date=today - timedelta(days=9), end_date=today - timedelta(days=2))
        self.as_user(self.cashier)
        res = self.bill(items=[{"product": self.rice.pk, "quantity": "2"}])
        self.assertEqual(res.data["discount_total"], "12.00")
        self.assertEqual(res.data["items"][0]["discount_label"], "Rice 10%")

    def test_inactive_product_cannot_be_billed(self):
        Product.objects.filter(pk=self.rice.pk).update(is_active=False)
        self.as_user(self.cashier)
        self.assertEqual(self.bill().status_code, 400)

    def test_roles_and_visibility(self):
        self.as_user(self.inspector)
        self.assertEqual(self.bill().status_code, 403)
        self.as_user(self.cashier)
        self.bill()
        self.as_user(self.cashier2)
        self.assertEqual(self.client.get("/api/sales/invoices/").data["count"], 0)  # own bills only
        self.as_user(self.inspector)
        self.assertEqual(self.client.get("/api/sales/invoices/").data["count"], 1)

    def test_pdf_and_escpos_output(self):
        self.as_user(self.cashier)
        invoice_id = self.bill().data["id"]
        pdf = self.client.get(f"/api/sales/invoices/{invoice_id}/pdf/")
        self.assertEqual(pdf.status_code, 200)
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        raw = self.client.get(f"/api/sales/invoices/{invoice_id}/escpos/", {"width": "58"})
        self.assertTrue(raw.content.startswith(b"\x1b@"))


class ReturnTests(Base):
    def setUp(self):
        super().setUp()
        self.cashier.can_process_returns = True
        self.cashier.save()
        self.as_user(self.cashier)
        self.invoice = self.bill(items=[{"product": self.rice.pk, "quantity": "4"}]).data

    def ret(self, qty, **extra):
        body = {"invoice": self.invoice["id"], "lines": [{"invoice_item": self.invoice["items"][0]["id"], "quantity": qty}],
                "reason": "Damaged", "client_uuid": str(uuid.uuid4()), **extra}
        return self.client.post("/api/sales/returns/", body, format="json")

    def test_return_restocks_and_refunds_proportionally(self):
        res = self.ret("1")
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual(res.data["refund_total"], "63.00")  # 252 / 4
        self.rice.refresh_from_db()
        self.assertEqual(self.rice.current_stock, D("17"))

    def test_cannot_return_more_than_bought_and_final_return_refunds_remainder(self):
        self.assertEqual(self.ret("5").status_code, 400)
        self.ret("3")
        last = self.ret("1")
        self.assertEqual(last.data["refund_total"], "63.00")
        total = sum(D(r.refund_total) for r in SalesReturn.objects.all())
        self.assertEqual(total, D("252.00"))  # never refunds more than was paid
        self.assertEqual(self.ret("1").status_code, 400)

    def test_return_needs_permission(self):
        self.cashier.can_process_returns = False
        self.cashier.save()
        self.assertEqual(self.ret("1").status_code, 403)

    def test_return_window(self):
        Invoice.objects.filter(pk=self.invoice["id"]).update(business_date=timezone.localdate() - timedelta(days=30))
        self.assertEqual(self.ret("1").status_code, 400)
        self.as_user(self.admin)
        self.assertEqual(self.ret("1").status_code, 201)

    def test_exchange_creates_new_invoice_using_credit(self):
        res = self.ret("1", replacement_items=[{"product": self.oil.pk, "quantity": "1"}],
                       payments=[{"method": "cash", "amount": "100"}])
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual(res.data["kind"], "exchange")
        self.assertIsNotNone(res.data["exchange_invoice"])
        new = Invoice.objects.get(pk=res.data["exchange_invoice"])
        self.assertEqual(new.grand_total, D("157.50"))
        self.assertEqual(new.amount_due, D("0"))

    def test_same_uuid_is_idempotent(self):
        body = {"invoice": self.invoice["id"], "lines": [{"invoice_item": self.invoice["items"][0]["id"], "quantity": "1"}],
                "reason": "x", "client_uuid": str(uuid.uuid4())}
        self.client.post("/api/sales/returns/", body, format="json")
        again = self.client.post("/api/sales/returns/", body, format="json")
        self.assertEqual(again.status_code, 200)
        self.assertEqual(SalesReturn.objects.count(), 1)


class CustomerTests(Base):
    def test_cashier_creates_but_cannot_set_credit_terms(self):
        self.as_user(self.cashier)
        res = self.client.post("/api/customers/", {"name": "Arun", "phone": "9865167038", "credit_eligible": True, "credit_limit": "5000"}, format="json")
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual((res.data["credit_eligible"], res.data["credit_limit"], res.data["phone"]), (False, "0.00", "9865167038"))
        self.assertTrue(res.data["code"].startswith("CUS-"))
        self.assertEqual(self.client.post("/api/customers/", {"name": "Dup", "phone": "9865167038"}, format="json").status_code, 400)

    def test_phone_must_be_exactly_ten_digits_and_names_have_no_digits(self):
        self.as_user(self.cashier)
        for bad in ("98651 67038", "+919865167038", "98651670", "98651670381", "98651abc03", "986-516-7038"):
            res = self.client.post("/api/customers/", {"name": "Ravi", "phone": bad}, format="json")
            self.assertEqual(res.status_code, 400, bad)
        for bad_name in ("Ravi2", "R@vi", "1234"):
            self.assertEqual(self.client.post("/api/customers/", {"name": bad_name, "phone": "9000011111"}, format="json").status_code, 400, bad_name)
        ok = self.client.post("/api/customers/", {"name": "Mary Anne O'Neil-Rao", "phone": "9000011111"}, format="json")
        self.assertEqual(ok.status_code, 201, ok.content)
        self.assertEqual(self.client.post("/api/customers/", {"name": "No Phone"}, format="json").status_code, 201)  # phone is optional

    def test_employee_and_settings_phone_rules(self):
        self.as_user(self.admin)
        bad = self.client.post("/api/accounts/employees/", {"username": "emp1", "password": "Init!Pass#2024", "role": "cashier", "phone": "12345"}, format="json")
        self.assertEqual(bad.status_code, 400)
        bad = self.client.post("/api/accounts/employees/", {"username": "emp1", "password": "Init!Pass#2024", "role": "cashier", "first_name": "Sam7"}, format="json")
        self.assertEqual(bad.status_code, 400)
        ok = self.client.post("/api/accounts/employees/", {"username": "emp1", "password": "Init!Pass#2024", "role": "cashier", "phone": "9000022222", "first_name": "Sam"}, format="json")
        self.assertEqual(ok.status_code, 201, ok.content)
        self.assertEqual(self.client.patch("/api/core/settings/", {"phone": "98651"}, format="json").status_code, 400)
        self.assertEqual(self.client.patch("/api/core/settings/", {"phone": "9865167038"}, format="json").status_code, 200)

    def test_profile_photo_upload_limit_and_remove(self):
        import io
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image
        buf = io.BytesIO(); Image.new("RGB", (40, 40), "green").save(buf, "PNG")
        self.as_user(self.cashier)
        ok = self.client.post("/api/auth/profile/", {"avatar": SimpleUploadedFile("me.png", buf.getvalue(), content_type="image/png")}, format="multipart")
        self.assertEqual(ok.status_code, 200, ok.content)
        self.assertTrue(ok.data["avatar"])
        big = SimpleUploadedFile("big.png", buf.getvalue() + b"0" * (2 * 1024 * 1024 + 10), content_type="image/png")
        self.assertEqual(self.client.post("/api/auth/profile/", {"avatar": big}, format="multipart").status_code, 400)
        notimg = SimpleUploadedFile("x.txt", b"hello", content_type="text/plain")
        self.assertEqual(self.client.post("/api/auth/profile/", {"avatar": notimg}, format="multipart").status_code, 400)
        self.assertEqual(self.client.delete("/api/auth/profile/").data["avatar"], None)
        self.assertEqual(self.client.patch(f"/api/customers/{res.data['id']}/", {"name": "X"}, format="json").status_code, 403)

    def test_inspector_has_no_customer_access_and_lookup_works(self):
        c = Customer.objects.create(name="Lookup", phone="9000000009")
        self.as_user(self.inspector)
        self.assertEqual(self.client.get("/api/customers/").status_code, 403)
        self.as_user(self.cashier)
        self.assertEqual(self.client.get("/api/customers/lookup/", {"q": c.code}).data["id"], c.pk)
        self.assertEqual(self.client.get("/api/customers/lookup/", {"q": "9000000009"}).data["id"], c.pk)

    def test_credit_payment_rules(self):
        c = Customer.objects.create(name="Owes", phone="9000000010", credit_eligible=True, credit_limit=D("500"), outstanding_balance=D("200"))
        self.as_user(self.cashier)
        self.assertEqual(self.client.post(f"/api/customers/{c.pk}/payments/", {"amount": "50", "method": "cash"}, format="json").status_code, 403)
        self.cashier.can_record_credit_payments = True
        self.cashier.save()
        ok = self.client.post(f"/api/customers/{c.pk}/payments/", {"amount": "50", "method": "cash"}, format="json")
        self.assertEqual((ok.status_code, ok.data["balance_after"]), (201, "150.00"))
        self.assertEqual(self.client.post(f"/api/customers/{c.pk}/payments/", {"amount": "999", "method": "cash"}, format="json").status_code, 400)


class OfferAndReportTests(Base):
    def test_only_admin_manages_offers_cashier_sees_active_only(self):
        today = timezone.localdate()
        body = {"name": "Rice 5%", "kind": "percent", "scope": "product", "product": self.rice.pk, "value": "5",
                "start_date": str(today), "end_date": str(today)}
        self.as_user(self.cashier)
        self.assertEqual(self.client.post("/api/sales/offers/", body, format="json").status_code, 403)
        self.as_user(self.admin)
        self.assertEqual(self.client.post("/api/sales/offers/", body, format="json").status_code, 201)
        bad = {**body, "kind": "percent", "value": "150"}
        self.assertEqual(self.client.post("/api/sales/offers/", bad, format="json").status_code, 400)
        Offer.objects.create(name="Expired", kind="percent", scope="all", value=D("5"), start_date=today - timedelta(days=5), end_date=today - timedelta(days=1))
        self.as_user(self.cashier)
        names = [o["name"] for o in self.client.get("/api/sales/offers/").data["results"]]
        self.assertEqual(names, ["Rice 5%"])

    def test_dashboard_is_admin_only_and_numbers_are_real(self):
        self.as_user(self.cashier)
        self.bill(items=[{"product": self.rice.pk, "quantity": "2"}])
        self.assertEqual(self.client.get("/api/reports/dashboard/").status_code, 403)
        self.as_user(self.inspector)
        self.assertEqual(self.client.get("/api/reports/dashboard/").status_code, 403)
        self.as_user(self.admin)
        data = self.client.get("/api/reports/dashboard/").data
        self.assertEqual((data["today"]["sales"], data["today"]["invoice_count"]), (D("126.00"), 1))
        self.assertEqual(data["month"]["estimated_profit"], D("30.00"))  # (120 taxable) - (45*2 cost)
        self.assertEqual(len(data["charts"]["daily"]), 14)
        self.assertEqual(data["totals"]["low_stock"], 0)

    def test_reports_visible_to_inspector_with_csv_export(self):
        self.as_user(self.cashier)
        self.bill()
        self.as_user(self.inspector)
        for path in ("sales/", "product-sales/", "category-sales/", "low-stock/", "expiry/", "employee-activity/", "discounts/"):
            self.assertEqual(self.client.get("/api/reports/" + path).status_code, 200, path)
        self.assertEqual(self.client.get("/api/reports/inventory-valuation/").status_code, 403)
        csv_res = self.client.get("/api/reports/sales/", {"export": "csv"})
        self.assertIn("gross_sales", csv_res.content.decode("utf-8-sig"))
        self.as_user(self.cashier)
        self.assertEqual(self.client.get("/api/reports/sales/").status_code, 403)

    def test_returns_reduce_net_sales_and_profit(self):
        self.cashier.can_process_returns = True
        self.cashier.save()
        self.as_user(self.cashier)
        inv = self.bill(items=[{"product": self.rice.pk, "quantity": "2"}]).data
        self.client.post("/api/sales/returns/", {"invoice": inv["id"], "lines": [{"invoice_item": inv["items"][0]["id"], "quantity": "2"}],
                                                 "reason": "x", "client_uuid": str(uuid.uuid4())}, format="json")
        self.as_user(self.admin)
        data = self.client.get("/api/reports/dashboard/").data
        self.assertEqual(data["today"]["net_sales"], D("0.00"))
        self.assertEqual(data["month"]["estimated_profit"], D("0.00"))


class StockCheckTests(Base):
    def test_inspector_counts_admin_applies(self):
        self.as_user(self.inspector)
        check = self.client.post("/api/inspection/stock-checks/", {"title": "Aisle 1"}, format="json").data
        line = self.client.post(f"/api/inspection/stock-checks/{check['id']}/lines/", {"product": self.rice.pk, "counted_quantity": "17"}, format="json")
        self.assertEqual((line.status_code, line.data["variance"]), (201, "-3.000"))
        self.assertEqual(self.client.post(f"/api/inspection/stock-checks/{check['id']}/apply/").status_code, 403)
        self.client.post(f"/api/inspection/stock-checks/{check['id']}/submit/")
        self.as_user(self.admin)
        self.assertEqual(self.client.post(f"/api/inspection/stock-checks/{check['id']}/apply/").status_code, 200)
        self.rice.refresh_from_db()
        self.assertEqual(self.rice.current_stock, D("17"))
        self.assertEqual(StockCheck.objects.get().status, "applied")

    def test_cashier_cannot_use_inspection(self):
        self.as_user(self.cashier)
        self.assertEqual(self.client.get("/api/inspection/stock-checks/").status_code, 403)
