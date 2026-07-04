"""
Bootstrap the first PLATFORM OWNER — the tenant-less, cross-tenant account that
creates and approves hospitals. (Distinct from a hospital admin.)

Usage:
    python manage.py create_platform_owner --email owner@forwation.test \
        --password "StrongPass123" --name "Platform Owner"
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

User = get_user_model()


class Command(BaseCommand):
    help = "Create a tenant-less platform owner account."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--password", required=True)
        parser.add_argument("--name", default="Platform Owner")

    def handle(self, *args, **options):
        email = options["email"]
        if User.objects.filter(email=email, hospital__isnull=True).exists():
            raise CommandError(
                f"A tenant-less user with email {email} already exists."
            )
        User.objects.create_user(
            email=email,
            password=options["password"],
            name=options["name"],
            role=User.Role.PLATFORM_OWNER,
            is_staff=True,       # can also use the Django admin site
            is_superuser=True,
        )
        self.stdout.write(
            self.style.SUCCESS(f"Platform owner created: {email}")
        )
