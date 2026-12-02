from io import StringIO

from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import Role, User
from apps.core.models import AuditLog, StoreSettings


def make_user(username, role, password="Str0ng-Pass#1", **extra):
    return User.objects.create_user(username=username, password=password, role=role, **extra)


class LoginTests(APITestCase):
    def setUp(self):
        cache.clear()  # reset login throttle counters
        self.admin = make_user("boss", Role.ADMIN)
        self.cashier = make_user("till1", Role.CASHIER)
        self.inspector = make_user("insp", Role.INSPECTOR)

    def login(self, role, username, password="Str0ng-Pass#1"):
        return self.client.post(f"/api/auth/login/{role}/", {"username": username, "password": password}, format="json")

    def test_each_role_logs_in_on_its_own_page(self):
        for role, username in [("admin", "boss"), ("cashier", "till1"), ("inspector", "insp")]:
            res = self.login(role, username)
            self.assertEqual(res.status_code, 200, res.content)
            self.assertEqual(res.data["user"]["role"], role)
            self.assertIn("access", res.data)
            self.assertNotIn("password", res.data["user"])

    def test_wrong_role_page_is_forbidden(self):
        self.assertEqual(self.login("admin", "till1").status_code, 403)
        self.assertEqual(self.login("cashier", "boss").status_code, 403)
        self.assertEqual(self.login("inspector", "boss").status_code, 403)

    def test_bad_password_and_unknown_user_are_401(self):
        self.assertEqual(self.login("admin", "boss", "wrong").status_code, 401)
        self.assertEqual(self.login("admin", "nobody").status_code, 401)

    def test_inactive_user_cannot_login(self):
        self.admin.is_active = False
        self.admin.save()
        self.assertEqual(self.login("admin", "boss").status_code, 401)

    def test_failed_login_is_audited(self):
        self.login("admin", "boss", "wrong")
        self.assertTrue(AuditLog.objects.filter(action="auth.login_failed").exists())

    def test_logout_blacklists_refresh_token(self):
        res = self.login("cashier", "till1")
        out = self.client.post("/api/auth/logout/", {"refresh": res.data["refresh"]}, format="json")
        self.assertEqual(out.status_code, 204)
        again = self.client.post("/api/auth/refresh/", {"refresh": res.data["refresh"]}, format="json")
        self.assertEqual(again.status_code, 401)

    def test_login_is_throttled(self):
        statuses = [self.login("admin", "boss", "wrong").status_code for _ in range(12)]
        self.assertIn(429, statuses)


class PermissionTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.admin = make_user("boss", Role.ADMIN)
        self.cashier = make_user("till1", Role.CASHIER)
        self.inspector = make_user("insp", Role.INSPECTOR)

    def test_only_admin_can_manage_employees(self):
        self.client.force_authenticate(self.cashier)
        self.assertEqual(self.client.get("/api/accounts/employees/").status_code, 403)
        self.client.force_authenticate(self.inspector)
        self.assertEqual(self.client.get("/api/accounts/employees/").status_code, 403)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get("/api/accounts/employees/").status_code, 200)

    def test_only_admin_can_read_audit_log_and_change_settings(self):
        self.client.force_authenticate(self.cashier)
        self.assertEqual(self.client.get("/api/core/audit-logs/").status_code, 403)
        self.client.force_authenticate(self.inspector)
        self.assertEqual(self.client.get("/api/core/audit-logs/").status_code, 200)
        self.assertEqual(self.client.get("/api/core/settings/").status_code, 200)
        self.assertEqual(self.client.patch("/api/core/settings/", {"store_name": "X"}, format="json").status_code, 403)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get("/api/core/audit-logs/").status_code, 200)
        self.assertEqual(self.client.patch("/api/core/settings/", {"store_name": "X"}, format="json").status_code, 200)

    def test_anonymous_is_rejected(self):
        self.assertEqual(self.client.get("/api/catalog/products/").status_code, 401)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)

    def test_must_change_password_blocks_api_until_changed(self):
        self.cashier.must_change_password = True
        self.cashier.save()
        self.client.force_authenticate(self.cashier)
        self.assertEqual(self.client.get("/api/catalog/products/").status_code, 403)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)
        res = self.client.post(
            "/api/auth/change-password/",
            {"old_password": "Str0ng-Pass#1", "new_password": "N3w-Secret#Pass"}, format="json")
        self.assertEqual(res.status_code, 200, res.content)
        self.cashier.refresh_from_db()
        self.assertFalse(self.cashier.must_change_password)
        self.assertTrue(self.cashier.check_password("N3w-Secret#Pass"))
        self.assertEqual(self.client.get("/api/catalog/products/").status_code, 200)

    def test_change_password_rejects_weak_or_wrong_old(self):
        self.client.force_authenticate(self.cashier)
        weak = self.client.post("/api/auth/change-password/",
                                {"old_password": "Str0ng-Pass#1", "new_password": "12345678"}, format="json")
        self.assertEqual(weak.status_code, 400)
        wrong = self.client.post("/api/auth/change-password/",
                                 {"old_password": "nope", "new_password": "N3w-Secret#Pass"}, format="json")
        self.assertEqual(wrong.status_code, 400)

    def test_admin_creates_employee_with_hashed_password_and_forced_change(self):
        self.client.force_authenticate(self.admin)
        res = self.client.post("/api/accounts/employees/", {
            "username": "till2", "role": "cashier", "password": "Init!Pass#2024"}, format="json")
        self.assertEqual(res.status_code, 201, res.content)
        self.assertNotIn("password", res.data)
        user = User.objects.get(username="till2")
        self.assertNotEqual(user.password, "Init!Pass#2024")
        self.assertTrue(user.password.startswith("pbkdf2_"))
        self.assertTrue(user.must_change_password)

    def test_admin_cannot_deactivate_or_demote_self(self):
        self.client.force_authenticate(self.admin)
        res = self.client.post(f"/api/accounts/employees/{self.admin.pk}/deactivate/")
        self.assertEqual(res.status_code, 400)
        res = self.client.patch(f"/api/accounts/employees/{self.admin.pk}/", {"role": "cashier"}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_employee_endpoints_have_no_delete(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.delete(f"/api/accounts/employees/{self.cashier.pk}/").status_code, 405)


class InitialAccountsCommandTests(TestCase):
    ENV = {
        "INITIAL_ADMIN_USERNAME": "Nithish", "INITIAL_ADMIN_PASSWORD": "NithishSakthi123",
        "INITIAL_INSPECTOR_USERNAME": "SakthivelInspector", "INITIAL_INSPECTOR_PASSWORD": "Nithisha@123",
        "INITIAL_CASHIER_USERNAME": "Sakthivel", "INITIAL_CASHIER_PASSWORD": "Sakthi@123",
    }

    def run_command(self, *args, **options):
        out = StringIO()
        call_command("create_initial_accounts", *args, stdout=out, **options)
        return out.getvalue()

    def test_creates_three_accounts_hashed_and_flagged(self):
        with override_settings(DEBUG=True), self.settings_env():
            self.run_command()
        for username, role in [("Nithish", "admin"), ("SakthivelInspector", "inspector"), ("Sakthivel", "cashier")]:
            user = User.objects.get(username=username)
            self.assertEqual(user.role, role)
            self.assertTrue(user.must_change_password)
            self.assertTrue(user.password.startswith("pbkdf2_"))
        self.assertTrue(User.objects.get(username="Nithish").check_password("NithishSakthi123"))
        self.assertTrue(StoreSettings.objects.filter(pk=1).exists())

    def test_is_idempotent(self):
        with override_settings(DEBUG=True), self.settings_env():
            self.run_command()
            self.run_command()
        self.assertEqual(User.objects.count(), 3)

    def test_refuses_without_debug(self):
        with override_settings(DEBUG=False), self.settings_env():
            with self.assertRaises(CommandError):
                self.run_command()

    def test_fails_when_env_missing(self):
        with override_settings(DEBUG=True):
            from unittest import mock
            with mock.patch.dict("os.environ", {}, clear=True):
                with self.assertRaises(CommandError):
                    self.run_command()

    def settings_env(self):
        from unittest import mock
        return mock.patch.dict("os.environ", self.ENV)
