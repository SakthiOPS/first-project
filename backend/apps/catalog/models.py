from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.db.models import F, Q

from apps.core.models import TimeStampedModel


class CodedModel(models.Model):
    """Adds a human-friendly code (e.g. CAT-001) generated after the first save."""

    code_prefix = ""
    code_width = 3
    code_offset = 0
    code = models.CharField(max_length=24, unique=True, null=True, blank=True, editable=False)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.code and self.code_prefix:
            self.code = f"{self.code_prefix}{self.pk + self.code_offset:0{self.code_width}d}"
            type(self).objects.filter(pk=self.pk).update(code=self.code)


class Category(CodedModel, TimeStampedModel):
    code_prefix = "CAT-"

    name = models.CharField(max_length=100, unique=True)
    description = models.CharField(max_length=255, blank=True)
    image = models.ImageField(upload_to="categories/", blank=True, null=True)
    # e.g. "Ctrl+F" or "F2". NULL when unassigned (MySQL cannot enforce conditional uniqueness).
    shortcut_key = models.CharField(max_length=20, unique=True, null=True, blank=True)
    display_order = models.PositiveIntegerField(default=0, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name_plural = "categories"

    def __str__(self) -> str:
        return self.name


class Subcategory(TimeStampedModel):
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="subcategories")
    name = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["category__display_order", "name"]
        verbose_name_plural = "subcategories"
        constraints = [
            models.UniqueConstraint(fields=["category", "name"], name="uniq_subcategory_per_category")
        ]

    def __str__(self) -> str:
        return f"{self.category.name} / {self.name}"


class Brand(CodedModel, TimeStampedModel):
    code_prefix = "BRD-"

    name = models.CharField(max_length=100, unique=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Supplier(TimeStampedModel):
    name = models.CharField(max_length=150, unique=True)
    phone = models.CharField(max_length=30, blank=True)
    address = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Product(CodedModel, TimeStampedModel):
    """`code` is the visible Product ID / SKU (auto 'P00001' when not supplied)."""

    code_prefix = "P"
    code_width = 5

    class Unit(models.TextChoices):
        PIECE = "pcs", "Piece"
        KILOGRAM = "kg", "Kilogram"
        GRAM = "g", "Gram"
        LITRE = "l", "Litre"
        MILLILITRE = "ml", "Millilitre"
        PACK = "pack", "Pack"
        DOZEN = "dozen", "Dozen"

    name = models.CharField(max_length=200)
    brand = models.ForeignKey(Brand, null=True, blank=True, on_delete=models.PROTECT, related_name="products")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    subcategory = models.ForeignKey(
        Subcategory, null=True, blank=True, on_delete=models.PROTECT, related_name="products"
    )
    image = models.ImageField(upload_to="products/", blank=True, null=True)
    barcode = models.CharField(max_length=64, unique=True, null=True, blank=True)
    unit = models.CharField(max_length=10, choices=Unit.choices, default=Unit.PIECE)
    pack_size = models.CharField(max_length=40, blank=True, help_text="e.g. 1 kg, 500 ml")
    purchase_price = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(Decimal("0"))]
    )
    selling_price = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    tax_rate = models.DecimalField(
        "GST rate %", max_digits=5, decimal_places=2, default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))],
    )
    offer_eligible = models.BooleanField(default=True)
    # Changed ONLY through StockMovement transactions (never by plain product edits).
    current_stock = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal("0"))
    min_stock = models.DecimalField(
        max_digits=12, decimal_places=3, default=Decimal("0"), validators=[MinValueValidator(Decimal("0"))]
    )
    supplier = models.ForeignKey(Supplier, null=True, blank=True, on_delete=models.SET_NULL, related_name="products")
    batch_number = models.CharField(max_length=60, blank=True)
    expiry_date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_archived = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)
    is_demo = models.BooleanField(default=False, help_text="Demonstration record - replace with real data.")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["name"]),
            models.Index(fields=["category", "is_active"]),
            models.Index(fields=["is_active", "is_archived"]),
            models.Index(fields=["expiry_date"]),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(selling_price__gt=0), name="product_selling_price_positive"),
            models.CheckConstraint(condition=Q(purchase_price__gte=0), name="product_purchase_price_nonneg"),
            models.CheckConstraint(condition=Q(min_stock__gte=0), name="product_min_stock_nonneg"),
        ]

    def __str__(self) -> str:
        return f"{self.code or '?'} {self.name}"

    @property
    def stock_status(self) -> str:
        if self.current_stock <= 0:
            return "out"
        if self.current_stock <= self.min_stock:
            return "low"
        return "ok"


class StockMovement(models.Model):
    """Immutable ledger of every stock change. Sales/returns will write here from Stage 3/5."""

    class Type(models.TextChoices):
        OPENING = "opening", "Opening stock"
        PURCHASE = "purchase", "Purchase / stock in"
        ADJUSTMENT = "adjustment", "Manual adjustment"
        DAMAGE = "damage", "Damaged"
        EXPIRY = "expiry", "Expired write-off"
        SALE = "sale", "Sale"
        RETURN = "return", "Customer return"
        EXCHANGE = "exchange", "Exchange"
        VERIFICATION = "verification", "Physical verification correction"

    MANUAL_TYPES = (Type.OPENING, Type.PURCHASE, Type.ADJUSTMENT, Type.DAMAGE, Type.EXPIRY)

    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="movements")
    movement_type = models.CharField(max_length=20, choices=Type.choices)
    quantity_change = models.DecimalField(max_digits=12, decimal_places=3)
    balance_after = models.DecimalField(max_digits=12, decimal_places=3)
    note = models.CharField(max_length=255, blank=True)
    reference = models.CharField(max_length=60, blank=True, help_text="e.g. invoice number")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["product", "created_at"])]

    def __str__(self) -> str:
        return f"{self.product_id} {self.movement_type} {self.quantity_change}"


def apply_stock_movement(*, product_id, quantity_change, movement_type, user=None, note="",
                         reference="", allow_negative=False) -> StockMovement:
    """Atomically change a product's stock and record the ledger row.

    Raises ValueError when the change would make stock negative (unless allowed)."""
    quantity_change = Decimal(quantity_change)
    if quantity_change == 0:
        raise ValueError("Quantity change cannot be zero.")
    with transaction.atomic():
        product = Product.objects.select_for_update().get(pk=product_id)
        new_balance = product.current_stock + quantity_change
        if new_balance < 0 and not allow_negative:
            raise ValueError(f"Insufficient stock: only {product.current_stock} available.")
        Product.objects.filter(pk=product.pk).update(current_stock=F("current_stock") + quantity_change)
        return StockMovement.objects.create(
            product=product, movement_type=movement_type, quantity_change=quantity_change,
            balance_after=new_balance, note=note, reference=reference, created_by=user,
        )
