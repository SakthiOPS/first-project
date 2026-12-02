"""Create the initial Admin / Inspector / Cashier accounts (DEVELOPMENT).

Credentials come from environment variables (backend/.env), or are typed in interactively:

    python manage.py create_initial_accounts
    python manage.py create_initial_accounts --interactive
    python manage.py create_initial_accounts --reset-passwords      # re-apply env passwords

Safety rules:
* Refuses to run when DJANGO_DEBUG is False unless --allow-production is given.
* Passwords are hashed with Django's hasher; plaintext is never stored or printed.
* Every created account has must_change_password=True.
* Existing accounts are left untouched unless --reset-passwords is given.
* Initial passwords intentionally skip the password-strength validators (they are
  known development values); the forced change at first login does enforce them.
"""
import os
from getpass import getpass

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import Role, User
from apps.core.models import StoreSettings

ACCOUNTS = [
    (Role.ADMIN, "INITIAL_ADMIN"),
    (Role.INSPECTOR, "INITIAL_INSPECTOR"),
    (Role.CASHIER, "INITIAL_CASHIER"),
]

# Taken from the sample invoice you supplied - verify and edit in Admin > Store settings.
STORE_DEFAULTS = {
    "store_name": "NISHA SUPERMARKET",
    "tagline": "Shop More, Save More",
    "phone": "9865167038",
    "address": "No. 123, Main Road, Near Bus Stand, Kallakurichi, Tamil Nadu - 606 202",
    "invoice_prefix": "NSM",
}


class Command(BaseCommand):
    help = "Create initial Admin, Inspector and Cashier accounts (development)."

    def add_arguments(self, parser):
        parser.add_argument("--interactive", action="store_true", help="Prompt for usernames/passwords.")
        parser.add_argument("--reset-passwords", action="store_true", help="Overwrite passwords of existing accounts.")
        parser.add_argument("--allow-production", action="store_true", help="Allow running with DJANGO_DEBUG=False.")

    def handle(self, *args, **options):
        if not settings.DEBUG and not options["allow_production"]:
            raise CommandError(
                "Refusing to run with DJANGO_DEBUG=False. This command is for development. "
                "Use --interactive --allow-production to create real accounts with your own passwords."
            )

        for role, prefix in ACCOUNTS:
            if options["interactive"]:
                username = input(f"{role.label} username: ").strip()
                password = getpass(f"{role.label} password: ")
                if password != getpass("Repeat password: "):
                    raise CommandError("Passwords do not match.")
            else:
                username = os.environ.get(f"{prefix}_USERNAME", "").strip()
                password = os.environ.get(f"{prefix}_PASSWORD", "")
                if not username or not password:
                    raise CommandError(
                        f"{prefix}_USERNAME / {prefix}_PASSWORD are not set in backend/.env. "
                        "Set them or use --interactive."
                    )
            self._upsert(role, username, password, options["reset_passwords"])

        _, created = StoreSettings.objects.get_or_create(pk=1, defaults=STORE_DEFAULTS)
        if created:
            self.stdout.write("Store settings created from sample invoice details (please verify).")
        self.stdout.write(self.style.WARNING(
            "Initial accounts require a password change at first login. Do not use these "
            "credentials in production."
        ))

    def _upsert(self, role, username, password, reset):
        user = User.objects.filter(username__iexact=username).first()
        if user is None:
            user = User(username=username, role=role, is_staff=(role == Role.ADMIN))
            user.set_password(password)
            user.must_change_password = True
            user.save()
            self.stdout.write(self.style.SUCCESS(f"Created {role.label}: {username}"))
        elif reset:
            user.set_password(password)
            user.must_change_password = True
            user.is_active = True
            user.save()
            self.stdout.write(self.style.SUCCESS(f"Reset password for {role.label}: {username}"))
        else:
            self.stdout.write(f"{role.label} '{username}' already exists - left unchanged.")
