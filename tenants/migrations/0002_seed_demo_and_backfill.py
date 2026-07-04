"""
Create the default "Demo Hospital" tenant and move all existing seeded
doctors, appointments, and users into it — with zero data loss.

Runs after the hospital FK columns are added on each model. Idempotent and
reversible (reverse just detaches, it never deletes patient/doctor data).
"""

from django.db import migrations

DEMO_SLUG = "demo-hospital"


def forwards(apps, schema_editor):
    Hospital = apps.get_model("tenants", "Hospital")
    User = apps.get_model("accounts", "User")
    Doctor = apps.get_model("doctors", "Doctor")
    Appointment = apps.get_model("appointments", "Appointment")

    hospital, _ = Hospital.objects.get_or_create(
        slug=DEMO_SLUG,
        defaults={
            "name": "Demo Hospital",
            "status": "approved",
            "is_active": True,
            "plan": "free",
            "contact_email": "admin@prescripto.test",
            "description": "Default hospital holding all pre-tenancy data.",
        },
    )

    # Backfill every existing tenant-scoped row into the demo tenant.
    # Users: everyone except a (future) platform owner — none exist yet.
    User.objects.filter(hospital__isnull=True).exclude(
        role="platform_owner"
    ).update(hospital=hospital)
    Doctor.objects.filter(hospital__isnull=True).update(hospital=hospital)
    Appointment.objects.filter(hospital__isnull=True).update(hospital=hospital)


def backwards(apps, schema_editor):
    # Non-destructive: detach rows from the demo tenant, then remove it.
    Hospital = apps.get_model("tenants", "Hospital")
    User = apps.get_model("accounts", "User")
    Doctor = apps.get_model("doctors", "Doctor")
    Appointment = apps.get_model("appointments", "Appointment")

    Doctor.objects.filter(hospital__slug=DEMO_SLUG).update(hospital=None)
    Appointment.objects.filter(hospital__slug=DEMO_SLUG).update(hospital=None)
    User.objects.filter(hospital__slug=DEMO_SLUG).update(hospital=None)
    Hospital.objects.filter(slug=DEMO_SLUG).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("tenants", "0001_initial"),
        ("accounts", "0002_user_hospital_alter_user_role"),
        ("doctors", "0002_doctor_hospital"),
        ("appointments", "0002_appointment_hospital"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
