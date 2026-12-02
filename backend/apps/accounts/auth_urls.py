from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    AdminLoginView,
    CashierLoginView,
    ChangePasswordView,
    StaffLoginView,
    LogoutView,
    MeView,
    ProfileView,
)

urlpatterns = [
    path("login/admin/", AdminLoginView.as_view(), name="login-admin"),
    path("login/", StaffLoginView.as_view(), name="login-staff"),
    path("login/cashier/", CashierLoginView.as_view(), name="login-cashier"),
    path("refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("me/", MeView.as_view(), name="me"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path("change-password/", ChangePasswordView.as_view(), name="change-password"),
]
