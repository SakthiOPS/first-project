"""Role-based permission classes. Every protected API view must use one of these;
frontend route guards are a convenience only."""
from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import Role


class RolePermission(BasePermission):
    roles: tuple = ()

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.role in self.roles)


class IsAdminRole(RolePermission):
    roles = (Role.ADMIN,)


class IsInspectorRole(RolePermission):
    roles = (Role.INSPECTOR,)


class IsCashierRole(RolePermission):
    roles = (Role.CASHIER,)


class IsAdminOrInspector(RolePermission):
    roles = (Role.ADMIN, Role.INSPECTOR)


class IsAnyStaffRole(RolePermission):
    roles = (Role.ADMIN, Role.INSPECTOR, Role.CASHIER)


class ReadAnyStaffWriteAdmin(RolePermission):
    """Any signed-in role may read; only Admin may create/update/delete."""

    roles = (Role.ADMIN, Role.INSPECTOR, Role.CASHIER)

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.method in SAFE_METHODS:
            return True
        return request.user.role == Role.ADMIN


class PasswordChangeCleared(BasePermission):
    """Blocks accounts that still must change their initial password, except on views that
    set `allow_password_change_pending = True` (me, change-password, logout)."""

    message = "You must change your password before continuing."

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return True  # IsAuthenticated handles anonymous users
        if getattr(view, "allow_password_change_pending", False):
            return True
        return not user.must_change_password
