from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class StoreSettings(TimeStampedModel):
    """Single-row table holding store-wide configuration (always pk=1)."""

    class ReceiptFormat(models.TextChoices):
        A4 = "a4", "A4 invoice"
        THERMAL_80 = "80mm", "80mm thermal receipt"
        THERMAL_58 = "58mm", "58mm thermal receipt"

    store_name = models.CharField(max_length=120, default="NISHA SUPERMARKET")
    tagline = models.CharField(max_length=120, blank=True, default="Shop More, Save More")
    address = models.CharField(max_length=255, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    gstin = models.CharField("GSTIN", max_length=20, blank=True)
    currency_symbol = models.CharField(max_length=4, default="₹")
    invoice_prefix = models.CharField(max_length=10, default="NSM")
    walk_in_customer_name = models.CharField(max_length=80, default="Walk-in Customer")
    default_gst_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("5.00"),
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))],
    )
    allow_negative_stock = models.BooleanField(
        default=False, help_text="If False, billing is blocked when stock is insufficient."
    )
    scan_debounce_ms = models.PositiveIntegerField(
        default=800, help_text="Ignore the same barcode scanned again within this many ms."
    )
    default_receipt_format = models.CharField(
        max_length=10, choices=ReceiptFormat.choices, default=ReceiptFormat.THERMAL_80
    )
    thermal_printer_name = models.CharField(
        max_length=120, blank=True, help_text="Windows printer name for server-side ESC/POS printing."
    )
    printer_host = models.CharField(
        max_length=120, blank=True, help_text="Network thermal printer IP (raw port 9100) - optional."
    )
    printer_port = models.PositiveIntegerField(default=9100)
    prices_include_tax = models.BooleanField(
        default=False,
        help_text="False: GST is added on top of the selling price (as on the sample invoice). "
        "True: selling prices already contain GST.",
    )
    round_off_to_rupee = models.BooleanField(
        default=False, help_text="Round the grand total to the nearest rupee and record the round-off."
    )
    return_window_days = models.PositiveIntegerField(default=7, help_text="Days after purchase a return is allowed.")
    thank_you_text = models.CharField(max_length=160, blank=True, default="Thank You for Shopping With Us! Visit Again!")
    invoice_banner = models.ImageField(
        upload_to="branding/", blank=True, null=True,
        help_text="Optional footer banner for the A4 invoice (use artwork you have the rights to).",
    )

    class Meta:
        verbose_name = "Store settings"
        verbose_name_plural = "Store settings"

    def __str__(self) -> str:
        return self.store_name

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):  # the singleton row must never be deleted
        return 0, {}

    @classmethod
    def get_solo(cls) -> "StoreSettings":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class AuditLog(models.Model):
    """Append-only record of security- and business-relevant actions."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_logs",
    )
    username_snapshot = models.CharField(max_length=150, blank=True)
    action = models.CharField(max_length=80, db_index=True)
    entity_type = models.CharField(max_length=60, blank=True)
    entity_id = models.CharField(max_length=64, blank=True)
    details = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["entity_type", "entity_id"])]

    def __str__(self) -> str:
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.username_snapshot} {self.action}"
