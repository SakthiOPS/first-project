from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from apps.core.validators import validate_image_upload, validate_person_name, validate_phone10

from .models import Role, User


class UserSerializer(serializers.ModelSerializer):
    """Read-only description of the signed-in user (never includes password data)."""

    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id", "username", "first_name", "last_name", "full_name", "role", "phone",
            "avatar", "must_change_password", "can_apply_discount", "max_discount_percent",
            "can_process_returns", "can_record_credit_payments", "last_login",
        ]
        read_only_fields = fields


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)

    def validate(self, attrs):
        user = self.context["request"].user
        if not user.check_password(attrs["old_password"]):
            raise serializers.ValidationError({"old_password": "Current password is incorrect."})
        if attrs["old_password"] == attrs["new_password"]:
            raise serializers.ValidationError({"new_password": "Choose a different password."})
        validate_password(attrs["new_password"], user=user)
        return attrs


class ResetPasswordSerializer(serializers.Serializer):
    new_password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)

    def validate_new_password(self, value):
        validate_password(value, user=self.context.get("target_user"))
        return value


class EmployeeSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True, required=False, trim_whitespace=False, max_length=128,
        style={"input_type": "password"},
    )
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id", "username", "first_name", "last_name", "full_name", "email", "phone", "role",
            "is_active", "must_change_password", "can_apply_discount", "max_discount_percent",
            "can_process_returns", "can_record_credit_payments", "last_login", "date_joined", "password",
        ]
        read_only_fields = ["last_login", "date_joined", "must_change_password"]

    def validate_first_name(self, value):
        return validate_person_name(value, required=False)

    def validate_last_name(self, value):
        return validate_person_name(value, required=False)

    def validate_phone(self, value):
        return validate_phone10(value) or ""

    def validate(self, attrs):
        request = self.context["request"]
        if self.instance is None:
            if not attrs.get("password"):
                raise serializers.ValidationError({"password": "Initial password is required."})
            validate_password(attrs["password"], user=User(username=attrs.get("username", "")))
        else:
            if "password" in attrs:
                raise serializers.ValidationError(
                    {"password": "Use the reset-password action to change a password."}
                )
            if self.instance.pk == request.user.pk:
                if attrs.get("is_active") is False:
                    raise serializers.ValidationError({"is_active": "You cannot deactivate yourself."})
                if "role" in attrs and attrs["role"] != self.instance.role:
                    raise serializers.ValidationError({"role": "You cannot change your own role."})
        role = attrs.get("role", getattr(self.instance, "role", Role.CASHIER))
        if role not in Role.values:
            raise serializers.ValidationError({"role": "Invalid role."})
        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        user = User(**validated_data)
        user.set_password(password)
        user.must_change_password = True
        user.save()
        return user


class AvatarSerializer(serializers.Serializer):
    avatar = serializers.ImageField()

    def validate_avatar(self, image):
        return validate_image_upload(image)
