from django.contrib import admin

from .models import Brand, Category, Product, StockMovement, Subcategory, Supplier

admin.site.register(Category)
admin.site.register(Subcategory)
admin.site.register(Brand)
admin.site.register(Supplier)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "category", "brand", "selling_price", "current_stock", "is_active")
    list_filter = ("category", "is_active", "is_archived", "is_demo")
    search_fields = ("name", "code", "barcode")
    readonly_fields = ("current_stock",)


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ("created_at", "product", "movement_type", "quantity_change", "balance_after")
    readonly_fields = [f.name for f in StockMovement._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
