from rest_framework import serializers

from .validators import validate_phone10

from .models import AuditLog, StoreSettings


class StoreSettingsSerializer(serializers.ModelSerializer):
    def validate_phone(self, value):
        return validate_phone10(value) or ""

    class Meta:
        model = StoreSettings
        exclude = ["id"]
        read_only_fields = ["created_at", "updated_at"]


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = [
            "id", "created_at", "user", "username_snapshot", "action",
            "entity_type", "entity_id", "details", "ip_address",
        ]
        read_only_fields = fields
