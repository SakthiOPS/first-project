"""Pure arithmetic tests - no database needed (also runnable with `python -m unittest`)."""
import random
import unittest
from decimal import Decimal as D

from apps.sales.billing_core import (
    BillingError, CoreLine, CoreOffer, Permissions, allocate, compute_bill, settle_payments,
)

ADMIN = Permissions(is_admin=True)
CASHIER = Permissions()
DISCOUNTER = Permissions(can_discount=True, max_discount_percent=D("10"))


def line(key, price, qty, tax=5, product=1, category=1, eligible=True, **extra):
    return CoreLine(key=key, product_id=product, category_id=category, name=f"P{product}", unit_price=D(price),
                    tax_rate=D(tax), quantity=D(qty), offer_eligible=eligible, **extra)


class ReferenceInvoiceTests(unittest.TestCase):
    def test_sample_invoice_totals_match_the_reference_design(self):
        spec = [(68, 2), (142, 1), (20, 2), (120, 1), (45, 2), (25, 3)]
        lines = [line(i, p, q, product=i) for i, (p, q) in enumerate(spec)]
        bill = compute_bill(lines, [], bill_discount=D("50"), perms=DISCOUNTER)
        self.assertEqual(bill["subtotal"], D("603.00"))
        self.assertEqual(bill["discount_total"], D("50.00"))
        self.assertEqual(bill["taxable_amount"], D("553.00"))
        self.assertEqual(bill["tax_total"], D("27.65"))
        self.assertEqual(bill["grand_total"], D("580.65"))
        self.assertEqual(bill["total_items"], 6)
        self.assertEqual(bill["total_quantity"], D("11"))
        self.assertEqual(bill["savings"], D("50.00"))

    def test_lines_always_add_up_to_totals(self):
        rng = random.Random(7)
        for _ in range(200):
            lines = [line(i, f"{rng.randint(1, 999)}.{rng.randint(0, 99):02d}", rng.randint(1, 9), tax=rng.choice([0, 5, 12, 18]), product=i)
                     for i in range(rng.randint(1, 8))]
            bill = compute_bill(lines, [], perms=ADMIN, bill_discount=D(rng.randint(0, 5)))
            self.assertEqual(sum(l["line_total"] for l in bill["lines"]), bill["grand_total"])
            self.assertEqual(sum(l["discount_amount"] for l in bill["lines"]), bill["discount_total"])
            self.assertEqual(bill["taxable_amount"] + bill["tax_total"], bill["grand_total"] - bill["round_off"])


class TaxModeTests(unittest.TestCase):
    def test_exclusive_adds_gst_on_top(self):
        bill = compute_bill([line(0, "100", 1, tax=18)], [])
        self.assertEqual((bill["taxable_amount"], bill["tax_total"], bill["grand_total"]), (D("100.00"), D("18.00"), D("118.00")))

    def test_inclusive_extracts_gst(self):
        bill = compute_bill([line(0, "118", 1, tax=18)], [], prices_include_tax=True)
        self.assertEqual((bill["taxable_amount"], bill["tax_total"], bill["grand_total"]), (D("100.00"), D("18.00"), D("118.00")))

    def test_round_off_to_rupee(self):
        bill = compute_bill([line(0, "10.30", 1, tax=0)], [], round_to_rupee=True)
        self.assertEqual((bill["grand_total"], bill["round_off"]), (D("10.00"), D("-0.30")))
        bill = compute_bill([line(0, "10.50", 1, tax=0)], [], round_to_rupee=True)
        self.assertEqual((bill["grand_total"], bill["round_off"]), (D("11.00"), D("0.50")))

    def test_half_up_rounding_of_tax(self):
        bill = compute_bill([line(0, "0.10", 1, tax=5)], [])  # 0.005 -> 0.01
        self.assertEqual(bill["tax_total"], D("0.01"))


class OfferTests(unittest.TestCase):
    def test_percent_offer_on_product(self):
        offer = CoreOffer(1, "10% off", "percent", "product", value=D("10"), product_id=1)
        bill = compute_bill([line(0, "100", 2, product=1), line(1, "50", 1, product=2)], [offer])
        self.assertEqual(bill["lines"][0]["discount_amount"], D("20.00"))
        self.assertEqual(bill["lines"][1]["discount_amount"], D("0.00"))
        self.assertEqual(bill["offers_applied"], ["10% off"])

    def test_fixed_amount_is_per_unit_and_capped_at_line_amount(self):
        offer = CoreOffer(1, "Rs5 off", "fixed", "all", value=D("5"))
        bill = compute_bill([line(0, "3", 2)], [offer])
        self.assertEqual(bill["lines"][0]["discount_amount"], D("6.00"))  # 10 > 6 -> capped at the line

    def test_buy_x_get_y(self):
        offer = CoreOffer(1, "B2G1", "bxgy", "product", product_id=1, buy_quantity=D(2), get_quantity=D(1))
        self.assertEqual(compute_bill([line(0, "30", 7)], [offer])["lines"][0]["discount_amount"], D("60.00"))  # 2 free of 7
        self.assertEqual(compute_bill([line(0, "30", 2)], [offer])["lines"][0]["discount_amount"], D("0.00"))

    def test_max_discount_min_quantity_min_purchase(self):
        capped = CoreOffer(1, "cap", "percent", "all", value=D("50"), max_discount=D("10"))
        self.assertEqual(compute_bill([line(0, "100", 1)], [capped])["discount_total"], D("10.00"))
        minq = CoreOffer(2, "minq", "percent", "all", value=D("10"), min_quantity=D(3))
        self.assertEqual(compute_bill([line(0, "100", 2)], [minq])["discount_total"], D("0.00"))
        self.assertEqual(compute_bill([line(0, "100", 3)], [minq])["discount_total"], D("30.00"))
        minp = CoreOffer(3, "minp", "percent", "all", value=D("10"), min_purchase=D("500"))
        self.assertEqual(compute_bill([line(0, "100", 4)], [minp])["discount_total"], D("0.00"))
        self.assertEqual(compute_bill([line(0, "100", 5)], [minp])["discount_total"], D("50.00"))

    def test_category_scope_and_ineligible_product(self):
        offer = CoreOffer(1, "cat", "percent", "category", value=D("10"), category_id=9)
        bill = compute_bill([line(0, "100", 1, category=9), line(1, "100", 1, category=2, product=2), line(2, "100", 1, category=9, product=3, eligible=False)], [offer])
        self.assertEqual([l["discount_amount"] for l in bill["lines"]], [D("10.00"), D("0.00"), D("0.00")])

    def test_offers_never_stack_best_one_wins(self):
        a = CoreOffer(1, "A 10%", "percent", "all", value=D("10"))
        b = CoreOffer(2, "B 20%", "percent", "all", value=D("20"))
        bill = compute_bill([line(0, "100", 1)], [a, b])
        self.assertEqual(bill["lines"][0]["discount_amount"], D("20.00"))
        self.assertEqual(bill["lines"][0]["discount_label"], "B 20%")

    def test_authorisation_only_offer(self):
        offer = CoreOffer(1, "VIP", "percent", "all", value=D("10"), requires_authorization=True)
        plain = compute_bill([line(0, "100", 1)], [offer], perms=CASHIER)
        self.assertEqual(plain["discount_total"], D("0.00"))
        self.assertEqual(plain["offers_needing_authorization"], ["VIP"])
        self.assertEqual(compute_bill([line(0, "100", 1)], [offer], perms=DISCOUNTER)["discount_total"], D("10.00"))


class ManualDiscountTests(unittest.TestCase):
    def test_cashier_without_permission_is_refused(self):
        with self.assertRaises(BillingError):
            compute_bill([line(0, "100", 1, manual_percent=D("5"))], [], perms=CASHIER)
        with self.assertRaises(BillingError):
            compute_bill([line(0, "100", 1)], [], bill_discount=D("5"), perms=CASHIER)

    def test_limit_and_bounds(self):
        with self.assertRaises(BillingError):
            compute_bill([line(0, "100", 1, manual_percent=D("11"))], [], perms=DISCOUNTER)  # limit 10%
        with self.assertRaises(BillingError):
            compute_bill([line(0, "100", 1, manual_amount=D("101"))], [], perms=ADMIN)
        with self.assertRaises(BillingError):
            compute_bill([line(0, "100", 1, manual_percent=D("5"), manual_amount=D("5"))], [], perms=ADMIN)
        with self.assertRaises(BillingError):
            compute_bill([line(0, "100", 1, manual_percent=D("-5"))], [], perms=ADMIN)
        self.assertEqual(compute_bill([line(0, "100", 1, manual_percent=D("10"))], [], perms=DISCOUNTER)["discount_total"], D("10.00"))

    def test_manual_replaces_offer_and_bill_discount_cannot_combine(self):
        offer = CoreOffer(1, "30%", "percent", "all", value=D("30"))
        bill = compute_bill([line(0, "100", 1, manual_percent=D("5"))], [offer], perms=DISCOUNTER)
        self.assertEqual(bill["lines"][0]["discount_amount"], D("5.00"))
        with self.assertRaises(BillingError):
            compute_bill([line(0, "100", 1)], [offer], bill_discount=D("5"), perms=DISCOUNTER)

    def test_bad_inputs(self):
        for bad in (line(0, "100", 0), line(0, "100", -1), line(0, "0", 1), line(0, "100", 1, tax=101)):
            with self.assertRaises(BillingError):
                compute_bill([bad], [])
        with self.assertRaises(BillingError):
            compute_bill([], [])
        with self.assertRaises(BillingError):
            compute_bill([line(0, "100", 1)], [], bill_discount=D("-1"), perms=ADMIN)


class AllocateTests(unittest.TestCase):
    def test_shares_sum_exactly(self):
        rng = random.Random(3)
        for _ in range(300):
            weights = [D(rng.randint(1, 5000)) / D(100) for _ in range(rng.randint(1, 9))]
            total = D(rng.randint(0, 99999)) / D(100)
            shares = allocate(total, weights)
            self.assertEqual(sum(shares), total)
            self.assertTrue(all(s >= 0 for s in shares))


class SettlementTests(unittest.TestCase):
    def test_cash_change(self):
        r = settle_payments(D("580.65"), [("cash", D("600"))])
        self.assertEqual((r["change_due"], r["amount_paid"], r["amount_due"], r["received"]), (D("19.35"), D("580.65"), D("0.00"), D("600.00")))
        self.assertEqual(r["applied"], [("cash", D("580.65"))])

    def test_exact_upi_and_split(self):
        self.assertEqual(settle_payments(D("100"), [("upi", D("100"))])["amount_due"], D("0.00"))
        r = settle_payments(D("100"), [("upi", D("40")), ("cash", D("100"))])
        self.assertEqual((r["change_due"], r["amount_due"]), (D("40.00"), D("0.00")))

    def test_non_cash_overpayment_is_rejected(self):
        with self.assertRaises(BillingError):
            settle_payments(D("100"), [("card", D("150"))])

    def test_short_payment_becomes_credit_due(self):
        r = settle_payments(D("100"), [("cash", D("30"))])
        self.assertEqual((r["amount_paid"], r["amount_due"], r["change_due"]), (D("30.00"), D("70.00"), D("0.00")))
        self.assertEqual(settle_payments(D("100"), [])["amount_due"], D("100.00"))

    def test_exchange_credit(self):
        r = settle_payments(D("100"), [("cash", D("20"))], exchange_credit=D("80"))
        self.assertEqual((r["amount_due"], r["change_due"]), (D("0.00"), D("0.00")))
        self.assertIn(("exchange", D("80.00")), r["applied"])
        r = settle_payments(D("50"), [], exchange_credit=D("80"))
        self.assertEqual((r["amount_due"], r["exchange_used"]), (D("0.00"), D("50.00")))

    def test_zero_or_negative_payment_rejected(self):
        with self.assertRaises(BillingError):
            settle_payments(D("100"), [("cash", D("0"))])


if __name__ == "__main__":
    unittest.main()
