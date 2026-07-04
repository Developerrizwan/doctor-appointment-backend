"""Appointment model."""

from django.conf import settings
from django.db import models

from doctors.models import Doctor
from tenants.managers import TenantManager

from .utils import normalize_slot_time


class Appointment(models.Model):
    # Tenant this appointment belongs to (T3: NOT NULL + auto-scoped).
    hospital = models.ForeignKey(
        "tenants.Hospital",
        on_delete=models.CASCADE,
        related_name="appointments",
    )
    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="appointments",
    )
    doctor = models.ForeignKey(
        Doctor, on_delete=models.CASCADE, related_name="appointments"
    )
    slot_date = models.DateField()
    slot_time = models.CharField(max_length=20)  # canonical "HH:MM AM/PM"
    amount = models.DecimalField(max_digits=8, decimal_places=2, default=0)

    cancelled = models.BooleanField(default=False)
    payment = models.BooleanField(default=False)  # mock "paid" flag
    is_completed = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    objects = TenantManager()          # default: auto-scoped to current tenant
    all_tenants = models.Manager()     # explicit unscoped escape hatch

    class Meta:
        ordering = ["-created_at"]
        default_manager_name = "objects"
        base_manager_name = "all_tenants"
        constraints = [
            # A doctor's slot can only be held by one *active* appointment.
            # Filtered to cancelled=False so a slot frees up after cancellation.
            models.UniqueConstraint(
                fields=["doctor", "slot_date", "slot_time"],
                condition=models.Q(cancelled=False),
                name="unique_active_slot_per_doctor",
            )
        ]

    def __str__(self):
        return f"{self.patient} → {self.doctor} on {self.slot_date} {self.slot_time}"

    def save(self, *args, **kwargs):
        # Defense in depth: canonicalize slot_time so the uniqueness constraint
        # cannot be bypassed by formatting differences.
        if self.slot_time:
            self.slot_time = normalize_slot_time(self.slot_time)
        super().save(*args, **kwargs)
