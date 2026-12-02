from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import InspectionNoteViewSet, StockCheckViewSet

router = DefaultRouter()
router.register("stock-checks", StockCheckViewSet, basename="stock-check")
router.register("notes", InspectionNoteViewSet, basename="inspection-note")

urlpatterns = [path("", include(router.urls))]
