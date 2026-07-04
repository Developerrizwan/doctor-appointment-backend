"""
Custom user model.

A single User table backs all three roles (admin / doctor / patient). A
`Doctor` profile (in the `doctors` app) links one-to-one to a User whose role
is `doctor`. Patient profile fields live directly on the User to match the
flat shape the frontend expects.
"""

from django.contrib.auth.models import AbstractUser
from django.db import models

from .managers import UserManager


class User(AbstractUser):
    class Role(models.TextChoices):
        # The platform owner is tenant-less (hospital is null) and is the only
        # cross-tenant role. "admin" keeps its value but now means Hospital Admin
        # (scoped to one hospital) — kept as "admin" to avoid churn in existing
        # code/tests/frontend that check role == "admin".
        PLATFORM_OWNER = "platform_owner", "Platform Owner"
        ADMIN = "admin", "Hospital Admin"
        DOCTOR = "doctor", "Doctor"
        PATIENT = "patient", "Patient"

    class Gender(models.TextChoices):
        MALE = "Male", "Male"
        FEMALE = "Female", "Female"
        OTHER = "Other", "Other"
        NOT_SELECTED = "Not Selected", "Not Selected"

    # Email replaces username as the login identifier. It is unique PER HOSPITAL
    # (not globally) — the same person can hold an account at two hospitals.
    # Uniqueness is enforced by the constraints in Meta below.
    username = None
    email = models.EmailField("email address")

    name = models.CharField(max_length=150, blank=True)
    role = models.CharField(
        max_length=20, choices=Role.choices, default=Role.PATIENT
    )

    # Profile fields (used mainly by patients; harmless for other roles).
    phone = models.CharField(max_length=30, blank=True)
    gender = models.CharField(
        max_length=12, choices=Gender.choices, default=Gender.NOT_SELECTED, blank=True
    )
    dob = models.DateField(null=True, blank=True)
    address_line1 = models.CharField(max_length=255, blank=True)
    address_line2 = models.CharField(max_length=255, blank=True)
    image = models.ImageField(upload_to="profiles/", null=True, blank=True)

    # Tenant this user belongs to. Null ONLY for the platform owner (cross-tenant).
    # Nullable in T2; enforcement of tenant scoping arrives in T3.
    hospital = models.ForeignKey(
        "tenants.Hospital",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="users",
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []  # email + password are prompted automatically

    objects = UserManager()

    class Meta:
        ordering = ["id"]
        constraints = [
            # One account per email within a hospital.
            models.UniqueConstraint(
                fields=["hospital", "email"], name="uniq_hospital_email"
            ),
            # Platform owners are tenant-less (hospital IS NULL); keep their
            # emails unique among themselves via a partial unique constraint.
            models.UniqueConstraint(
                fields=["email"],
                condition=models.Q(hospital__isnull=True),
                name="uniq_platform_owner_email",
            ),
        ]

    def __str__(self):
        return f"{self.name or self.email} ({self.role})"

    def save(self, *args, **kwargs):
        # Keep is_staff in sync with the admin role for the Django admin site.
        if self.role == self.Role.ADMIN:
            self.is_staff = True
        super().save(*args, **kwargs)
