from django.contrib.auth.hashers import make_password
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.audit import log_action

from .models import Role, User
from .permissions import IsAdminRole
from .serializers import (
    ChangePasswordSerializer,
    AvatarSerializer,
    EmployeeSerializer,
    LoginSerializer,
    ResetPasswordSerializer,
    UserSerializer,
)
from .tokens import issue_tokens, revoke_all_tokens


class RoleLoginView(APIView):
    """One login endpoint per role page. A valid password for the *wrong* role is rejected."""

    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"
    required_role: str = ""
    allowed_roles: tuple = ()

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        username = serializer.validated_data["username"].strip()
        password = serializer.validated_data["password"]

        user = User.objects.filter(username=username).first() or User.objects.filter(
            username__iexact=username
        ).first()
        valid = bool(user and user.is_active and user.check_password(password))
        if user is None:
            make_password(password)  # keep timing similar for unknown usernames

        if not valid:
            log_action(request, "auth.login_failed", details={"username": username, "page": self.required_role})
            return Response({"detail": "Invalid username or password."}, status=status.HTTP_401_UNAUTHORIZED)

        allowed = self.allowed_roles or (self.required_role,)
        if user.role not in allowed:
            log_action(
                request, "auth.login_wrong_page", user=user,
                details={"page": self.required_role, "role": user.role},
            )
            return Response(
                {"detail": "This account is not authorised for this login page."},
                status=status.HTTP_403_FORBIDDEN,
            )

        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])
        log_action(request, "auth.login", user=user, details={"page": self.required_role})
        return Response({**issue_tokens(user), "user": UserSerializer(user).data})


class StaffLoginView(RoleLoginView):
    """Single sign-in page for Admin and Cashier accounts (Inspector role is retired)."""

    required_role = "staff"
    allowed_roles = (Role.ADMIN, Role.CASHIER)


class AdminLoginView(RoleLoginView):
    required_role = Role.ADMIN


class CashierLoginView(RoleLoginView):
    required_role = Role.CASHIER


class LogoutView(APIView):
    """Blacklists the supplied refresh token. Safe to call with an expired access token."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    def post(self, request):
        raw = request.data.get("refresh", "")
        try:
            token = RefreshToken(raw)
            user = User.objects.filter(pk=token.get("user_id")).first()
            token.blacklist()
            log_action(request, "auth.logout", user=user)
        except TokenError:
            pass  # already invalid: nothing to revoke
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    allow_password_change_pending = True

    def get(self, request):
        return Response(UserSerializer(request.user, context={"request": request}).data)


class ProfileView(APIView):
    """The signed-in user's own profile photo: POST multipart `avatar` (max 2 MB), DELETE to remove."""

    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        return Response(UserSerializer(request.user, context={"request": request}).data)

    def post(self, request):
        serializer = AvatarSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user
        if user.avatar:
            user.avatar.delete(save=False)
        user.avatar = serializer.validated_data["avatar"]
        user.save(update_fields=["avatar"])
        log_action(request, "profile.photo_changed", user=user)
        return Response(UserSerializer(user, context={"request": request}).data)

    def delete(self, request):
        user = request.user
        if user.avatar:
            user.avatar.delete(save=False)
            user.avatar = None
            user.save(update_fields=["avatar"])
        return Response(UserSerializer(user, context={"request": request}).data)


class ChangePasswordView(APIView):
    allow_password_change_pending = True

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        user.set_password(serializer.validated_data["new_password"])
        user.must_change_password = False
        user.save(update_fields=["password", "must_change_password"])
        revoke_all_tokens(user)
        log_action(request, "auth.password_changed", user=user)
        return Response({**issue_tokens(user), "user": UserSerializer(user).data})


class EmployeeViewSet(viewsets.ModelViewSet):
    """Admin-only employee management. Accounts are deactivated, never deleted."""

    queryset = User.objects.all()
    serializer_class = EmployeeSerializer
    permission_classes = [IsAdminRole]
    filterset_fields = ["role", "is_active"]
    search_fields = ["username", "first_name", "last_name", "phone"]
    ordering_fields = ["username", "date_joined", "last_login"]
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def perform_create(self, serializer):
        user = serializer.save()
        log_action(self.request, "employee.created", entity=user, details={"role": user.role})

    def perform_update(self, serializer):
        user = serializer.save()
        log_action(self.request, "employee.updated", entity=user, details={"fields": list(serializer.validated_data)})

    def _set_active(self, request, active: bool):
        user = self.get_object()
        if user.pk == request.user.pk and not active:
            return Response({"detail": "You cannot deactivate yourself."}, status=status.HTTP_400_BAD_REQUEST)
        user.is_active = active
        user.save(update_fields=["is_active"])
        if not active:
            revoke_all_tokens(user)
        log_action(request, "employee.activated" if active else "employee.deactivated", entity=user)
        return Response(self.get_serializer(user).data)

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        return self._set_active(request, False)

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        return self._set_active(request, True)

    @action(detail=True, methods=["post"], url_path="reset-password")
    def reset_password(self, request, pk=None):
        user = self.get_object()
        serializer = ResetPasswordSerializer(data=request.data, context={"target_user": user})
        serializer.is_valid(raise_exception=True)
        user.set_password(serializer.validated_data["new_password"])
        user.must_change_password = True
        user.save(update_fields=["password", "must_change_password"])
        revoke_all_tokens(user)
        log_action(request, "employee.password_reset", entity=user)
        return Response({"detail": "Password reset. The user must change it at next login."})
