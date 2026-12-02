from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = ("username", "first_name", "last_name", "role", "is_active", "must_change_password")
    list_filter = ("role", "is_active")
    fieldsets = DjangoUserAdmin.fieldsets + (
        ("POS", {"fields": ("role", "phone", "must_change_password", "can_apply_discount",
                            "max_discount_percent", "can_process_returns", "can_record_credit_payments")}),
    )
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (("POS", {"fields": ("role",)}),)
