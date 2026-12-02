from django.urls import path

from .views import AuditLogListView, HealthView, StoreSettingsView

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("core/settings/", StoreSettingsView.as_view(), name="store-settings"),
    path("core/audit-logs/", AuditLogListView.as_view(), name="audit-logs"),
]
