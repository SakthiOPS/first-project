from django.contrib import admin

from .models import Invoice, InvoiceItem, Offer, Payment, SalesReturn

admin.site.register(Offer)


class ItemInline(admin.TabularInline):
    model = InvoiceItem
    extra = 0
    can_delete = False
    readonly_fields = [f.name for f in InvoiceItem._meta.fields]


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ("invoice_number", "created_at", "customer_name", "grand_total", "payment_method")
    search_fields = ("invoice_number", "customer_name")
    inlines = [ItemInline]
    readonly_fields = [f.name for f in Invoice._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(Payment)
admin.site.register(SalesReturn)
