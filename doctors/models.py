"""Speciality and Doctor models."""

from django.conf import settings
from django.db import models
from django.utils.text import slugify

from tenants.managers import TenantManager


class Speciality(models.Model):
    """A medical speciality (e.g. 'General physician'). Matches the frontend menu."""

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    # Relative media path or URL to the speciality icon (frontend owns the SVGs).
    image = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["id"]
        verbose_name_plural = "specialities"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Doctor(models.Model):
    """A doctor profile, linked one-to-one to a User with role='doctor'."""

    # Tenant this doctor belongs to (T3: NOT NULL + auto-scoped).
    hospital = models.ForeignKey(
        "tenants.Hospital",
        on_delete=models.CASCADE,
        related_name="doctors",
    )
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="doctor_profile",
    )
    speciality = models.ForeignKey(
        Speciality, on_delete=models.PROTECT, related_name="doctors"
    )
    image = models.ImageField(upload_to="doctors/", null=True, blank=True)
    degree = models.CharField(max_length=120, blank=True)
    experience = models.CharField(max_length=50, blank=True)  # e.g. "4 Years"
    about = models.TextField(blank=True)
    fees = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    address_line1 = models.CharField(max_length=255, blank=True)
    address_line2 = models.CharField(max_length=255, blank=True)
    available = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = TenantManager()          # default: auto-scoped to current tenant
    all_tenants = models.Manager()     # explicit unscoped escape hatch

    class Meta:
        ordering = ["id"]
        default_manager_name = "objects"
        # Internal Django ops (relations, deletes, FK checks) use the unscoped
        # manager so they never trip the tenant scope guard.
        base_manager_name = "all_tenants"

    def __str__(self):
        return f"{self.user.name or self.user.email} — {self.speciality.name}"

    @property
    def name(self):
        return self.user.name
