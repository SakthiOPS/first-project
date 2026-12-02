import django_filters

from .models import Invoice, SalesReturn


class InvoiceFilter(django_filters.FilterSet):
    date_from = django_filters.DateFilter(field_name="business_date", lookup_expr="gte")
    date_to = django_filters.DateFilter(field_name="business_date", lookup_expr="lte")
    number = django_filters.CharFilter(field_name="invoice_number", lookup_expr="icontains")
    has_due = django_filters.BooleanFilter(method="filter_has_due")

    class Meta:
        model = Invoice
        fields = ["cashier", "customer", "payment_method"]

    def filter_has_due(self, queryset, name, value):
        return queryset.filter(amount_due__gt=0) if value else queryset.filter(amount_due=0)


class ReturnFilter(django_filters.FilterSet):
    date_from = django_filters.DateFilter(field_name="business_date", lookup_expr="gte")
    date_to = django_filters.DateFilter(field_name="business_date", lookup_expr="lte")

    class Meta:
        model = SalesReturn
        fields = ["kind", "invoice", "created_by"]
