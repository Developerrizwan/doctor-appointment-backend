"""
The Hospital model — a tenant ("company profile"), Microsoft-365 style.

Tenant identity is a stable internal key (`id` / `public_id` UUID), never the URL
text. `slug` is the URL address today; `custom_domain` is an optional address that
can be added later (both resolve to the same tenant via the pluggable resolver
introduced in T3). See the multi-tenant design for the full picture.
"""

import uuid

from django.conf import settings
from django.db import models
from django.utils.text import slugify

# Slugs that would collide with real API/route prefixes or be confusing.
RESERVED_SLUGS = {
    "api", "platform", "admin", "auth", "static", "media", "docs", "schema",
    "login", "register", "www", "app", "public", "signup", "pricing",
    "about", "contact",
}


class Hospital(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        SUSPENDED = "suspended", "Suspended"

    class Plan(models.TextChoices):
        FREE = "free", "Free"
        PRO = "pro", "Pro"
        ENTERPRISE = "enterprise", "Enterprise"

    # --- identity ---------------------------------------------------------
    # `id` (implicit BigAutoField) is the stable internal FK target.
    # `public_id` is the opaque external handle (like a Microsoft tenant GUID).
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=120, unique=True)
    custom_domain = models.CharField(
        max_length=255, unique=True, null=True, blank=True
    )

    # --- profile ----------------------------------------------------------
    logo = models.ImageField(upload_to="hospitals/", null=True, blank=True)
    description = models.TextField(blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=30, blank=True)
    address_line1 = models.CharField(max_length=255, blank=True)
    address_line2 = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=120, blank=True)
    country = models.CharField(max_length=120, blank=True)
    timezone = models.CharField(max_length=64, default="UTC")

    # --- lifecycle / billing ---------------------------------------------
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.PENDING
    )
    is_active = models.BooleanField(default=False)  # resolver gate
    plan = models.CharField(
        max_length=12, choices=Plan.choices, default=Plan.FREE
    )  # subscription placeholder for future billing
    subscription_status = models.CharField(max_length=20, blank=True)

    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_hospitals",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.slug})"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)
