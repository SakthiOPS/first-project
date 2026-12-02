from decimal import Decimal

from rest_framework import serializers

from .models import InspectionNote, StockCheck, StockCheckLine


class StockCheckLineSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_code = serializers.CharField(source="product.code", read_only=True)
    variance = serializers.DecimalField(max_digits=12, decimal_places=3, read_only=True)
    variance_value = serializers.SerializerMethodField()

    class Meta:
        model = StockCheckLine
        fields = ["id", "product", "product_code", "product_name", "system_quantity", "counted_quantity",
                  "variance", "variance_value", "note"]
        read_only_fields = fields

    def get_variance_value(self, obj):
        """Variance at selling price (cost price is deliberately not exposed to the Inspector)."""
        return str((obj.variance * obj.product.selling_price).quantize(Decimal("0.01")))


class CountSerializer(serializers.Serializer):
    product = serializers.IntegerField(min_value=1)
    counted_quantity = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=Decimal("0"))
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class StockCheckSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source="created_by.username", read_only=True, default=None)
    line_count = serializers.SerializerMethodField()
    discrepancy_count = serializers.SerializerMethodField()

    class Meta:
        model = StockCheck
        fields = ["id", "title", "status", "note", "created_by_name", "created_at", "submitted_at", "applied_at",
                  "line_count", "discrepancy_count"]
        read_only_fields = ["status", "created_by_name", "created_at", "submitted_at", "applied_at"]

    def _lines(self, obj):
        return list(obj.lines.all())

    def get_line_count(self, obj):
        return len(self._lines(obj))

    def get_discrepancy_count(self, obj):
        return sum(1 for l in self._lines(obj) if l.variance != 0)


class InspectionNoteSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True, default=None)

    class Meta:
        model = InspectionNote
        fields = ["id", "product", "product_name", "text", "author_name", "created_at"]
        read_only_fields = ["author_name", "created_at"]
