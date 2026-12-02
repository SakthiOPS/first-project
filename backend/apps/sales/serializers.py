from decimal import Decimal

from rest_framework import serializers

from apps.catalog.models import Category, Product
from apps.customers.models import Customer

from .models import Invoice, InvoiceItem, Offer, Payment, ReturnItem, SalesReturn


class CartItemSerializer(serializers.Serializer):
    product = serializers.IntegerField(min_value=1)
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=Decimal("0.001"), max_value=Decimal("100000"))
    discount_percent = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, allow_null=True, min_value=0, max_value=100)
    discount_amount = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True, min_value=0)


class PreviewSerializer(serializers.Serializer):
    items = CartItemSerializer(many=True, allow_empty=False, max_length=300)
    bill_discount = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, default=Decimal("0"), min_value=0)


class PaymentInSerializer(serializers.Serializer):
    method = serializers.ChoiceField(choices=["cash", "upi", "card", "other"])
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    reference = serializers.CharField(max_length=60, required=False, allow_blank=True, default="")


class InvoiceCreateSerializer(PreviewSerializer):
    customer = serializers.IntegerField(required=False, allow_null=True)
    payments = PaymentInSerializer(many=True, required=False, default=list, max_length=6)
    client_uuid = serializers.UUIDField()
    notes = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = ["id", "method", "amount", "reference", "created_at"]


class InvoiceItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceItem
        fields = ["id", "product", "product_code", "product_name", "brand_name", "category_name", "barcode", "unit",
                  "quantity", "unit_price", "tax_rate", "gross_amount", "discount_amount", "discount_label",
                  "taxable_amount", "tax_amount", "line_total", "returned_quantity"]


class InvoiceListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Invoice
        fields = ["id", "invoice_number", "created_at", "business_date", "cashier", "cashier_name", "customer",
                  "customer_name", "customer_code", "grand_total", "discount_total", "amount_due", "payment_method",
                  "total_items"]


class InvoiceSerializer(InvoiceListSerializer):
    items = InvoiceItemSerializer(many=True, read_only=True)
    payments = PaymentSerializer(many=True, read_only=True)
    return_numbers = serializers.SerializerMethodField()

    class Meta(InvoiceListSerializer.Meta):
        fields = InvoiceListSerializer.Meta.fields + [
            "customer_phone", "subtotal", "taxable_amount", "tax_total", "round_off", "prices_include_tax",
            "total_quantity", "amount_received", "change_due", "amount_paid", "notes", "items", "payments",
            "return_numbers"]

    def get_return_numbers(self, obj):
        return [r.return_number for r in obj.returns.all()]


class OfferSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True, default=None)
    category_name = serializers.CharField(source="category.name", read_only=True, default=None)

    class Meta:
        model = Offer
        fields = ["id", "name", "kind", "scope", "product", "product_name", "category", "category_name", "value",
                  "buy_quantity", "get_quantity", "min_quantity", "min_purchase", "max_discount", "start_date",
                  "end_date", "requires_authorization", "is_active"]

    def validate(self, attrs):
        get = lambda k: attrs.get(k, getattr(self.instance, k, None))  # noqa: E731
        kind, scope = get("kind"), get("scope")
        if get("end_date") and get("start_date") and get("end_date") < get("start_date"):
            raise serializers.ValidationError({"end_date": "End date must not be before the start date."})
        if scope == "product" and not get("product"):
            raise serializers.ValidationError({"product": "Choose the product for this offer."})
        if scope == "category" and not get("category"):
            raise serializers.ValidationError({"category": "Choose the category for this offer."})
        if scope != "product":
            attrs["product"] = None
        if scope != "category":
            attrs["category"] = None
        value = get("value") or Decimal("0")
        if kind == "percent" and not (Decimal("0") < value <= Decimal("100")):
            raise serializers.ValidationError({"value": "Percentage must be between 0 and 100."})
        if kind == "fixed" and value <= 0:
            raise serializers.ValidationError({"value": "Enter the rupee amount off per unit."})
        if kind == "bxgy" and ((get("buy_quantity") or 0) <= 0 or (get("get_quantity") or 0) <= 0):
            raise serializers.ValidationError({"buy_quantity": "Buy and Get quantities must both be greater than zero."})
        return attrs


class ReturnLineInSerializer(serializers.Serializer):
    invoice_item = serializers.IntegerField(min_value=1)
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=Decimal("0.001"))
    restock = serializers.BooleanField(required=False, default=True)


class ReturnCreateSerializer(serializers.Serializer):
    invoice = serializers.IntegerField(min_value=1)
    lines = ReturnLineInSerializer(many=True, allow_empty=False)
    reason = serializers.CharField(max_length=255)
    client_uuid = serializers.UUIDField()
    refund_method = serializers.ChoiceField(choices=["cash", "adjust_credit"], required=False, default="cash")
    replacement_items = CartItemSerializer(many=True, required=False, default=list)
    payments = PaymentInSerializer(many=True, required=False, default=list)


class ReturnItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReturnItem
        fields = ["id", "invoice_item", "product", "product_name", "quantity", "refund_amount", "restocked"]


class SalesReturnSerializer(serializers.ModelSerializer):
    items = ReturnItemSerializer(many=True, read_only=True)
    invoice_number = serializers.CharField(source="invoice.invoice_number", read_only=True)
    exchange_invoice_number = serializers.CharField(source="exchange_invoice.invoice_number", read_only=True, default=None)

    class Meta:
        model = SalesReturn
        fields = ["id", "return_number", "kind", "invoice", "invoice_number", "reason", "refund_total", "refund_cash",
                  "refund_credit_adjust", "exchange_invoice", "exchange_invoice_number", "created_by_name",
                  "business_date", "created_at", "items"]
