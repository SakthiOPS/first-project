from django.db.models import Q
from rest_framework import generics
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.accounts.permissions import IsAdminOrInspector, ReadAnyStaffWriteAdmin

from .audit import log_action
from .models import AuditLog, StoreSettings
from .serializers import AuditLogSerializer, StoreSettingsSerializer


class HealthView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def get(self, request):
        return Response({"status": "ok"})


class StoreSettingsView(generics.RetrieveUpdateAPIView):
    """Any signed-in role may read; only Admin may change."""

    serializer_class = StoreSettingsSerializer
    permission_classes = [ReadAnyStaffWriteAdmin]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    http_method_names = ["get", "put", "patch", "head", "options"]

    def get_object(self):
        return StoreSettings.get_solo()

    def perform_update(self, serializer):
        instance = serializer.save()
        log_action(self.request, "settings.updated", entity=instance)


class AuditLogListView(generics.ListAPIView):
    serializer_class = AuditLogSerializer
    permission_classes = [IsAdminOrInspector]
    filterset_fields = ["action", "entity_type", "user"]
    search_fields = ["username_snapshot", "action", "entity_type", "entity_id"]
    ordering_fields = ["created_at"]

    def get_queryset(self):
        qs = AuditLog.objects.select_related("user")
        if self.request.user.role == Role.INSPECTOR:
            # Inspectors see stock, inspection, return/exchange and invoice history only - not logins or admin changes.
            qs = qs.filter(Q(action__startswith="stock.") | Q(action__startswith="inspection.") |
                           Q(action__startswith="return.") | Q(action__startswith="exchange.") |
                           Q(action__startswith="invoice."))
        return qs
