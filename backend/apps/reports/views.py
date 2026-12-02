"""Reports and the Admin dashboard. Every number comes from the database.

METRIC DEFINITIONS
------------------
Gross sales      = sum of invoice grand totals (what customers were billed, incl. GST, after discounts).
Discounts        = sum of invoice discount totals.
Tax (GST)        = sum of invoice GST amounts.
Refunds          = value of goods returned/exchanged (sales returns' refund_total).
Net sales        = Gross sales - Refunds.
Product cost     = purchase price (snapshot at sale) x quantity sold, minus cost of restocked returns.
Estimated profit = (taxable sales - taxable value of returns) - product cost. It is an ESTIMATE: it uses the
                   purchase price recorded on the product when the sale was made and ignores overheads.
Inventory value  = current stock x purchase price of active products.
All dates are the store's local business date."""
import csv
from collections import OrderedDict, defaultdict
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Count, DecimalField, ExpressionWrapper, F, Q, Sum
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role, User
from apps.accounts.permissions import IsAdminOrInspector, IsAdminRole
from apps.catalog.importer import safe_cell
from apps.catalog.models import Category, Product, StockMovement
from apps.catalog.serializers import StockMovementSerializer
from apps.core.models import AuditLog
from apps.customers.models import Customer
from apps.sales.models import Invoice, InvoiceItem, ReturnItem, SalesReturn

ZERO = Decimal("0.00")
MONEY = DecimalField(max_digits=16, decimal_places=2)


def parse_range(request, default_days=30):
    today = timezone.localdate()
    def read(name, fallback):
        raw = request.query_params.get(name)
        try:
            return date.fromisoformat(raw) if raw else fallback
        except ValueError:
            return fallback
    end = read("to", today)
    start = read("from", end - timedelta(days=default_days - 1))
    if start > end:
        start, end = end, start
    return start, min(end, today + timedelta(days=1))


def csv_or_json(request, rows, columns, filename):
    """Return JSON {results: rows}, or a CSV download when ?export=csv."""
    if request.query_params.get("export") == "csv":
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{filename}.csv"'
        response.write("\ufeff")
        writer = csv.writer(response)
        writer.writerow(columns)
        for row in rows:
            writer.writerow([safe_cell(row.get(c, "")) if isinstance(row.get(c, ""), str) else row.get(c, "") for c in columns])
        return response
    return Response({"results": rows, "columns": columns})


def bucket_start(d: date, group: str) -> date:
    if group == "week":
        return d - timedelta(days=d.weekday())
    if group == "month":
        return d.replace(day=1)
    return d


def sales_series(start, end, group="day"):
    """Gross sales / discounts / tax / refunds grouped by day, week (Mon) or month."""
    out = OrderedDict()
    def row(key):
        return out.setdefault(key, {"period": key.isoformat(), "invoices": 0, "gross_sales": ZERO, "discounts": ZERO,
                                    "tax": ZERO, "refunds": ZERO, "net_sales": ZERO})
    invoices = (Invoice.objects.filter(business_date__gte=start, business_date__lte=end)
                .values("business_date").annotate(n=Count("id"), gross=Sum("grand_total"), disc=Sum("discount_total"), tax=Sum("tax_total")))
    for r in invoices:
        b = row(bucket_start(r["business_date"], group))
        b["invoices"] += r["n"]; b["gross_sales"] += r["gross"] or ZERO; b["discounts"] += r["disc"] or ZERO; b["tax"] += r["tax"] or ZERO
    refunds = (SalesReturn.objects.filter(business_date__gte=start, business_date__lte=end)
               .values("business_date").annotate(total=Sum("refund_total")))
    for r in refunds:
        row(bucket_start(r["business_date"], group))["refunds"] += r["total"] or ZERO
    for b in out.values():
        b["net_sales"] = b["gross_sales"] - b["refunds"]
    return sorted(out.values(), key=lambda x: x["period"])


def profit_between(start, end):
    items = InvoiceItem.objects.filter(invoice__business_date__gte=start, invoice__business_date__lte=end)
    sold = items.aggregate(
        taxable=Sum("taxable_amount"),
        cost=Sum(ExpressionWrapper(F("cost_price") * F("quantity"), output_field=MONEY)))
    rets = ReturnItem.objects.filter(sales_return__business_date__gte=start, sales_return__business_date__lte=end).aggregate(
        taxable=Sum("taxable_amount"), cost=Sum("cost_amount"))
    revenue = (sold["taxable"] or ZERO) - (rets["taxable"] or ZERO)
    cost = (sold["cost"] or ZERO) - (rets["cost"] or ZERO)
    return {"revenue_ex_tax": revenue, "product_cost": cost, "estimated_profit": revenue - cost}


class SalesReportView(APIView):
    permission_classes = [IsAdminOrInspector]

    def get(self, request):
        group = request.query_params.get("group", "day")
        group = group if group in ("day", "week", "month") else "day"
        start, end = parse_range(request, 30 if group == "day" else 90)
        rows = sales_series(start, end, group)
        cols = ["period", "invoices", "gross_sales", "discounts", "tax", "refunds", "net_sales"]
        return csv_or_json(request, rows, cols, f"sales-{group}")


class ProductSalesView(APIView):
    permission_classes = [IsAdminOrInspector]

    def get(self, request):
        start, end = parse_range(request)
        limit = min(int(request.query_params.get("limit", 50) or 50), 500)
        qs = (InvoiceItem.objects.filter(invoice__business_date__gte=start, invoice__business_date__lte=end)
              .values("product_id", "product_code", "product_name")
              .annotate(quantity=Sum(F("quantity") - F("returned_quantity")), revenue=Sum("line_total"), discount=Sum("discount_amount"))
              .order_by("-revenue")[:limit])
        rows = [{"product_code": r["product_code"], "product_name": r["product_name"], "quantity": r["quantity"],
                 "revenue": r["revenue"], "discount": r["discount"]} for r in qs]
        return csv_or_json(request, rows, ["product_code", "product_name", "quantity", "revenue", "discount"], "product-sales")


class CategorySalesView(APIView):
    permission_classes = [IsAdminOrInspector]

    def get(self, request):
        start, end = parse_range(request)
        qs = (InvoiceItem.objects.filter(invoice__business_date__gte=start, invoice__business_date__lte=end)
              .values("category_name").annotate(quantity=Sum(F("quantity") - F("returned_quantity")), revenue=Sum("line_total"))
              .order_by("-revenue"))
        rows = [{"category": r["category_name"], "quantity": r["quantity"], "revenue": r["revenue"]} for r in qs]
        return csv_or_json(request, rows, ["category", "quantity", "revenue"], "category-sales")


class LowStockView(APIView):
    permission_classes = [IsAdminOrInspector]

    def get(self, request):
        qs = (Product.objects.filter(is_active=True, is_archived=False, current_stock__lte=F("min_stock"))
              .select_related("category", "brand").order_by("current_stock"))
        rows = [{"product_code": p.code, "product_name": p.name, "category": p.category.name, "current_stock": p.current_stock,
                 "min_stock": p.min_stock, "status": p.stock_status} for p in qs[:1000]]
        return csv_or_json(request, rows, ["product_code", "product_name", "category", "current_stock", "min_stock", "status"], "low-stock")


class ExpiryView(APIView):
    permission_classes = [IsAdminOrInspector]

    def get(self, request):
        days = int(request.query_params.get("days", 30) or 30)
        limit = timezone.localdate() + timedelta(days=days)
        qs = (Product.objects.filter(is_active=True, is_archived=False, expiry_date__isnull=False, expiry_date__lte=limit)
              .select_related("category").order_by("expiry_date"))
        today = timezone.localdate()
        rows = [{"product_code": p.code, "product_name": p.name, "category": p.category.name, "batch": p.batch_number,
                 "expiry_date": p.expiry_date.isoformat(), "days_left": (p.expiry_date - today).days,
                 "current_stock": p.current_stock} for p in qs[:1000]]
        return csv_or_json(request, rows, ["product_code", "product_name", "category", "batch", "expiry_date", "days_left", "current_stock"], "expiry")


class EmployeeActivityView(APIView):
    permission_classes = [IsAdminOrInspector]

    def get(self, request):
        start, end = parse_range(request)
        sales = {r["cashier_name"]: r for r in Invoice.objects.filter(business_date__gte=start, business_date__lte=end)
                 .values("cashier_name").annotate(invoices=Count("id"), total=Sum("grand_total"), discounts=Sum("discount_total"))}
        returns = {r["created_by_name"]: r["n"] for r in SalesReturn.objects.filter(business_date__gte=start, business_date__lte=end)
                   .values("created_by_name").annotate(n=Count("id"))}
        rows = []
        for name in sorted(set(sales) | set(returns)):
            s = sales.get(name, {})
            rows.append({"employee": name, "invoices": s.get("invoices", 0), "sales_total": s.get("total") or ZERO,
                         "discounts_given": s.get("discounts") or ZERO, "returns_processed": returns.get(name, 0)})
        return csv_or_json(request, rows, ["employee", "invoices", "sales_total", "discounts_given", "returns_processed"], "employee-activity")


class DiscountReportView(APIView):
    permission_classes = [IsAdminOrInspector]

    def get(self, request):
        start, end = parse_range(request)
        qs = (InvoiceItem.objects.filter(invoice__business_date__gte=start, invoice__business_date__lte=end, discount_amount__gt=0)
              .values("discount_label").annotate(lines=Count("id"), amount=Sum("discount_amount")).order_by("-amount"))
        rows = [{"discount": r["discount_label"] or "Discount", "lines": r["lines"], "amount": r["amount"]} for r in qs]
        return csv_or_json(request, rows, ["discount", "lines", "amount"], "discounts")


class StockMovementReportView(APIView):
    permission_classes = [IsAdminOrInspector]

    def get(self, request):
        qs = StockMovement.objects.select_related("product", "created_by")
        if request.query_params.get("product"):
            qs = qs.filter(product_id=request.query_params["product"])
        if request.query_params.get("type"):
            qs = qs.filter(movement_type=request.query_params["type"])
        rows = [{**StockMovementSerializer(m).data, "product_name": m.product.name} for m in qs[:200]]
        return Response({"results": rows})


class InventoryValuationView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        qs = (Product.objects.filter(is_active=True, is_archived=False).values("category__name")
              .annotate(units=Sum("current_stock"),
                        cost_value=Sum(ExpressionWrapper(F("current_stock") * F("purchase_price"), output_field=MONEY)),
                        retail_value=Sum(ExpressionWrapper(F("current_stock") * F("selling_price"), output_field=MONEY)))
              .order_by("category__name"))
        rows = [{"category": r["category__name"], "units": r["units"], "cost_value": r["cost_value"] or ZERO,
                 "retail_value": r["retail_value"] or ZERO} for r in qs]
        return csv_or_json(request, rows, ["category", "units", "cost_value", "retail_value"], "inventory-valuation")


class CreditReportView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        qs = Customer.objects.filter(outstanding_balance__gt=0).order_by("-outstanding_balance")
        rows = [{"customer_code": c.code, "customer": c.name, "phone": c.phone or "", "outstanding": c.outstanding_balance,
                 "credit_limit": c.credit_limit} for c in qs[:1000]]
        return csv_or_json(request, rows, ["customer_code", "customer", "phone", "outstanding", "credit_limit"], "customer-credit")


class DashboardView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        today = timezone.localdate()
        month_start = today.replace(day=1)
        todays = Invoice.objects.filter(business_date=today).aggregate(n=Count("id"), gross=Sum("grand_total"), disc=Sum("discount_total"))
        refunds_today = SalesReturn.objects.filter(business_date=today).aggregate(t=Sum("refund_total"))["t"] or ZERO
        month_disc = Invoice.objects.filter(business_date__gte=month_start).aggregate(d=Sum("discount_total"))["d"] or ZERO
        inventory = Product.objects.filter(is_active=True, is_archived=False).aggregate(
            v=Sum(ExpressionWrapper(F("current_stock") * F("purchase_price"), output_field=MONEY)))["v"] or ZERO
        active_products = Product.objects.filter(is_active=True, is_archived=False)
        returns_all = SalesReturn.objects.aggregate(
            r_n=Count("id", filter=Q(kind="return")), x_n=Count("id", filter=Q(kind="exchange")),
            r_v=Sum("refund_total", filter=Q(kind="return")), x_v=Sum("refund_total", filter=Q(kind="exchange")))

        # charts (one query for the last ~370 days, bucketed in Python so no MySQL time-zone tables are needed)
        year_start = today - timedelta(days=370)
        series = {g: {} for g in ("day", "week", "month")}
        for r in Invoice.objects.filter(business_date__gte=year_start).values("business_date").annotate(t=Sum("grand_total")):
            for g in series:
                k = bucket_start(r["business_date"], g)
                series[g][k] = series[g].get(k, ZERO) + (r["t"] or ZERO)
        daily = [{"period": (today - timedelta(days=i)).isoformat(), "sales": series["day"].get(today - timedelta(days=i), ZERO)} for i in range(13, -1, -1)]
        this_week = bucket_start(today, "week")
        weekly = [{"period": (this_week - timedelta(weeks=i)).isoformat(), "sales": series["week"].get(this_week - timedelta(weeks=i), ZERO)} for i in range(11, -1, -1)]
        months, cursor = [], month_start
        for _ in range(12):
            months.append(cursor)
            cursor = (cursor - timedelta(days=1)).replace(day=1)
        monthly = [{"period": m.isoformat(), "sales": series["month"].get(m, ZERO)} for m in reversed(months)]

        since = today - timedelta(days=29)
        top = (InvoiceItem.objects.filter(invoice__business_date__gte=since).values("product_name")
               .annotate(quantity=Sum(F("quantity") - F("returned_quantity")), revenue=Sum("line_total")).order_by("-revenue")[:5])
        cats = (InvoiceItem.objects.filter(invoice__business_date__gte=since).values("category_name")
                .annotate(revenue=Sum("line_total")).order_by("-revenue")[:8])
        recent_invoices = Invoice.objects.order_by("-created_at")[:8]
        movements = StockMovement.objects.select_related("product").order_by("-created_at")[:8]
        activity = AuditLog.objects.exclude(action="auth.login_failed").order_by("-created_at")[:8]
        month_profit = profit_between(month_start, today)

        return Response({
            "as_of": timezone.localtime().isoformat(),
            "definitions": "See docs/REPORTS.md: gross sales include GST; net sales = gross - refunds; profit is an estimate.",
            "today": {
                "sales": todays["gross"] or ZERO, "invoice_count": todays["n"], "refunds": refunds_today,
                "net_sales": (todays["gross"] or ZERO) - refunds_today, "discounts": todays["disc"] or ZERO,
            },
            "totals": {
                "products": active_products.count(), "active_categories": Category.objects.filter(is_active=True).count(),
                "customers": Customer.objects.filter(is_active=True).count(), "employees": User.objects.filter(is_active=True).count(),
                "inventory_value": inventory,
                "low_stock": active_products.filter(current_stock__lte=F("min_stock")).count(),
                "expiring_30_days": active_products.filter(expiry_date__isnull=False, expiry_date__lte=today + timedelta(days=30)).count(),
                "pending_credit": Customer.objects.aggregate(t=Sum("outstanding_balance"))["t"] or ZERO,
                "returns_count": returns_all["r_n"], "returns_value": returns_all["r_v"] or ZERO,
                "exchanges_count": returns_all["x_n"], "exchanges_value": returns_all["x_v"] or ZERO,
            },
            "month": {"from": month_start.isoformat(), "discounts": month_disc, **month_profit},
            "charts": {"daily": daily, "weekly": weekly, "monthly": monthly},
            "top_products": [{"name": r["product_name"], "quantity": r["quantity"], "revenue": r["revenue"]} for r in top],
            "category_sales": [{"category": r["category_name"], "revenue": r["revenue"]} for r in cats],
            "recent_invoices": [{"id": i.id, "number": i.invoice_number, "customer": i.customer_name, "total": i.grand_total,
                                 "cashier": i.cashier_name, "created_at": i.created_at} for i in recent_invoices],
            "recent_stock_movements": [{"product": m.product.name, "type": m.movement_type, "change": m.quantity_change,
                                        "balance_after": m.balance_after, "created_at": m.created_at} for m in movements],
            "recent_activity": [{"user": a.username_snapshot, "action": a.action, "entity": f"{a.entity_type} {a.entity_id}".strip(),
                                 "created_at": a.created_at} for a in activity],
        })
