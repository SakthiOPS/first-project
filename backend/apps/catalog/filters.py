from datetime import timedelta

import django_filters
from django.db.models import F
from django.utils import timezone

from .models import Product


class ProductFilter(django_filters.FilterSet):
    stock_status = django_filters.ChoiceFilter(
        choices=[("ok", "In stock"), ("low", "Low stock"), ("out", "Out of stock")],
        method="filter_stock_status",
    )
    expiring_within_days = django_filters.NumberFilter(method="filter_expiring")

    class Meta:
        model = Product
        fields = ["category", "subcategory", "brand", "supplier", "is_active", "is_archived", "offer_eligible", "is_demo"]

    def filter_stock_status(self, queryset, name, value):
        if value == "out":
            return queryset.filter(current_stock__lte=0)
        if value == "low":
            return queryset.filter(current_stock__gt=0, current_stock__lte=F("min_stock"))
        if value == "ok":
            return queryset.filter(current_stock__gt=F("min_stock"))
        return queryset

    def filter_expiring(self, queryset, name, value):
        limit = timezone.localdate() + timedelta(days=int(value))
        return queryset.filter(expiry_date__isnull=False, expiry_date__lte=limit)
