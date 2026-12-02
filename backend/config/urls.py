from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("api/", include("apps.core.urls")),
    path("api/auth/", include("apps.accounts.auth_urls")),
    path("api/accounts/", include("apps.accounts.urls")),
    path("api/catalog/", include("apps.catalog.urls")),
    path("api/", include("apps.customers.urls")),
    path("api/sales/", include("apps.sales.urls")),
    path("api/inspection/", include("apps.inspection.urls")),
    path("api/reports/", include("apps.reports.urls")),
]

if settings.DEBUG:
    # Development only. In production serve MEDIA_ROOT with the web server (see docs).
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
