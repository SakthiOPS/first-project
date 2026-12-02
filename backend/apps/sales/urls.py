from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import InvoiceViewSet, OfferViewSet, PreviewView, ReturnViewSet

router = DefaultRouter()
router.register("invoices", InvoiceViewSet, basename="invoice")
router.register("offers", OfferViewSet, basename="offer")
router.register("returns", ReturnViewSet, basename="return")

urlpatterns = [
    path("preview/", PreviewView.as_view(), name="bill-preview"),
    path("", include(router.urls)),
]
