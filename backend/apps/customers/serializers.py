from decimal import Decimal

from rest_framework import serializers

from apps.accounts.models import Role
from apps.core.validators import validate_person_name, validate_phone10

from .models import CreditPayment, Customer


class CustomerSerializer(serializers.ModelSerializer):
    available_credit = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = Customer
        fields = ["id", "code", "name", "phone", "email", "address", "credit_eligible", "credit_limit",
                  "outstanding_balance", "available_credit", "is_active", "created_at"]
        read_only_fields = ["code", "outstanding_balance", "created_at"]
        extra_kwargs = {"phone": {"required": False, "allow_null": True, "allow_blank": True}}

    def validate_name(self, value):
        return validate_person_name(value)

    def validate_phone(self, value):
        value = validate_phone10(value)
        if value is None:
            return None
        qs = Customer.objects.filter(phone=value)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A customer with this phone number already exists.")
        return value

    def validate(self, attrs):
        request = self.context["request"]
        if request.user.role != Role.ADMIN:
            # Credit terms and status are Admin-only; silently ignore attempts by other roles.
            for field in ("credit_eligible", "credit_limit", "is_active"):
                attrs.pop(field, None)
        return attrs


class CreditPaymentSerializer(serializers.ModelSerializer):
    received_by_name = serializers.CharField(source="received_by.username", read_only=True, default=None)

    class Meta:
        model = CreditPayment
        fields = ["id", "customer", "amount", "method", "note", "balance_after", "received_by_name", "created_at"]
        read_only_fields = ["customer", "balance_after", "received_by_name", "created_at"]

    def validate_amount(self, value):
        if value <= Decimal("0"):
            raise serializers.ValidationError("Amount must be greater than zero.")
        return value
