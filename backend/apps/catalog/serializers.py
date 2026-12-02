import re

from rest_framework import serializers

from apps.core.validators import validate_image_upload, validate_phone10

from .models import Brand, Category, Product, StockMovement, Subcategory, Supplier

SHORTCUT_RE = re.compile(r"^(?:(?:Ctrl|Alt|Shift)\+)*(?:[A-Z0-9]|F(?:[1-9]|1[0-2]))$")
BARCODE_RE = re.compile(r"^[A-Za-z0-9\-]{4,64}$")


def validate_image_size(image):
    return validate_image_upload(image)


def normalise_shortcut(value):
    value = (value or "").strip()
    if not value:
        return None
    parts = [p.strip() for p in value.split("+")]
    cleaned = [p.capitalize() if p.lower() in ("ctrl", "alt", "shift") else p.upper() for p in parts]
    result = "+".join(cleaned)
    if not SHORTCUT_RE.match(result):
        raise serializers.ValidationError(
            "Use a form like 'Ctrl+F', 'Alt+1' or 'F2' (modifiers Ctrl/Alt/Shift + one letter/digit, or F1-F12)."
        )
    return result


class UniqueNameMixin:
    """Case-insensitive unique name check (portable across MySQL and SQLite)."""

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name is required.")
        qs = self.Meta.model.objects.filter(name__iexact=value)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("An entry with this name already exists.")
        return value


class CategorySerializer(UniqueNameMixin, serializers.ModelSerializer):
    product_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Category
        fields = ["id", "code", "name", "description", "image", "shortcut_key", "display_order",
                  "is_active", "product_count", "created_at", "updated_at"]
        read_only_fields = ["code", "created_at", "updated_at"]
        extra_kwargs = {"shortcut_key": {"required": False, "allow_null": True, "allow_blank": True}}

    def validate_image(self, image):
        return validate_image_size(image)

    def validate_shortcut_key(self, value):
        normalised = normalise_shortcut(value)
        if normalised:
            qs = Category.objects.filter(shortcut_key=normalised)
            if self.instance is not None:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError("This shortcut is already assigned to another category.")
        return normalised


class SubcategorySerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Subcategory
        fields = ["id", "category", "category_name", "name", "is_active"]

    def validate(self, attrs):
        category = attrs.get("category", getattr(self.instance, "category", None))
        name = attrs.get("name", getattr(self.instance, "name", "")).strip()
        qs = Subcategory.objects.filter(category=category, name__iexact=name)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError({"name": "This subcategory already exists in the category."})
        attrs["name"] = name
        return attrs


class BrandSerializer(UniqueNameMixin, serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = ["id", "code", "name", "is_active", "created_at", "updated_at"]
        read_only_fields = ["code", "created_at", "updated_at"]


class SupplierSerializer(UniqueNameMixin, serializers.ModelSerializer):
    def validate_phone(self, value):
        return validate_phone10(value) or ""

    class Meta:
        model = Supplier
        fields = ["id", "name", "phone", "address", "is_active"]


class ProductPublicSerializer(serializers.ModelSerializer):
    """Read-only view for Cashier/Inspector. Deliberately omits purchase price and supplier."""

    category_name = serializers.CharField(source="category.name", read_only=True)
    subcategory_name = serializers.CharField(source="subcategory.name", read_only=True, default=None)
    brand_name = serializers.CharField(source="brand.name", read_only=True, default=None)
    stock_status = serializers.CharField(read_only=True)
    sku = serializers.CharField(source="code", read_only=True)

    class Meta:
        model = Product
        fields = ["id", "sku", "name", "brand", "brand_name", "category", "category_name", "subcategory",
                  "subcategory_name", "image", "barcode", "unit", "pack_size", "selling_price", "tax_rate",
                  "offer_eligible", "current_stock", "min_stock", "stock_status", "batch_number",
                  "expiry_date", "is_active", "is_archived", "is_demo"]
        read_only_fields = fields


class ProductAdminSerializer(ProductPublicSerializer):
    sku = serializers.CharField(source="code", required=False, allow_blank=True, max_length=24)
    supplier_name = serializers.CharField(source="supplier.name", read_only=True, default=None)

    class Meta(ProductPublicSerializer.Meta):
        fields = ProductPublicSerializer.Meta.fields + [
            "purchase_price", "supplier", "supplier_name", "archived_at", "created_at", "updated_at"]
        read_only_fields = ["current_stock", "is_archived", "archived_at", "created_at", "updated_at",
                            "category_name", "subcategory_name", "brand_name", "stock_status"]

    def validate_sku(self, value):
        value = (value or "").strip().upper()
        if not value:
            return None
        qs = Product.objects.filter(code=value)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("This Product ID / SKU is already in use.")
        return value

    def validate_barcode(self, value):
        value = (value or "").strip()
        if not value:
            return None
        if not BARCODE_RE.match(value):
            raise serializers.ValidationError("Barcode must be 4-64 letters, digits or hyphens.")
        qs = Product.objects.filter(barcode=value)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("This barcode already belongs to another product.")
        return value

    def validate_image(self, image):
        return validate_image_size(image)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name is required.")
        return value

    def validate(self, attrs):
        category = attrs.get("category", getattr(self.instance, "category", None))
        subcategory = attrs.get("subcategory", getattr(self.instance, "subcategory", None))
        if subcategory is not None and category is not None and subcategory.category_id != category.pk:
            raise serializers.ValidationError({"subcategory": "Subcategory does not belong to the chosen category."})
        return attrs

    def create(self, validated_data):
        # DRF maps source="code" -> validated_data["code"]; None lets the model auto-generate it.
        request = self.context.get("request")
        if request is not None and request.user.is_authenticated:
            validated_data["created_by"] = request.user
        return super().create(validated_data)


class StockAdjustSerializer(serializers.Serializer):
    movement_type = serializers.ChoiceField(choices=[(t.value, t.label) for t in StockMovement.MANUAL_TYPES])
    quantity_change = serializers.DecimalField(max_digits=12, decimal_places=3)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True)

    def validate_quantity_change(self, value):
        if value == 0:
            raise serializers.ValidationError("Quantity change cannot be zero.")
        return value

    def validate(self, attrs):
        # Stock-in types must add, write-off types must subtract; plain adjustment may be either.
        kind, qty = attrs["movement_type"], attrs["quantity_change"]
        if kind in ("opening", "purchase") and qty < 0:
            raise serializers.ValidationError({"quantity_change": "This movement type must be positive."})
        if kind in ("damage", "expiry") and qty > 0:
            raise serializers.ValidationError({"quantity_change": "This movement type must be negative."})
        return attrs


class StockMovementSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source="created_by.username", read_only=True, default=None)

    class Meta:
        model = StockMovement
        fields = ["id", "product", "movement_type", "quantity_change", "balance_after", "note",
                  "reference", "created_by_name", "created_at"]
        read_only_fields = fields


class BulkUpdateSerializer(serializers.Serializer):
    """Only these fields may be changed in bulk."""

    ids = serializers.ListField(child=serializers.IntegerField(), min_length=1, max_length=500)
    category = serializers.PrimaryKeyRelatedField(queryset=Category.objects.all(), required=False)
    brand = serializers.PrimaryKeyRelatedField(queryset=Brand.objects.all(), required=False, allow_null=True)
    tax_rate = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100, required=False)
    min_stock = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=0, required=False)
    offer_eligible = serializers.BooleanField(required=False)
    is_active = serializers.BooleanField(required=False)

    def validate(self, attrs):
        if len(attrs) == 1:
            raise serializers.ValidationError("Choose at least one field to change.")
        return attrs
