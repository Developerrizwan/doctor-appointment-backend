"""
Seed the database with the specialities and demo doctors from the frontend's
`assets.js`, plus one admin and one demo patient, so the frontend works
immediately against real data.

Idempotent: run it multiple times without creating duplicates. If the frontend
asset images are found, they are copied into MEDIA_ROOT so doctor/speciality
images actually resolve.

Usage:
    python manage.py seed_demo
"""

import shutil
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from doctors.models import Doctor, Speciality

User = get_user_model()

# The frontend asset directory (sibling of the backend folder).
FRONTEND_ASSETS = Path(settings.BASE_DIR).parent / "frontend" / "src" / "assets"

ABOUT = (
    "Dr. has a strong commitment to delivering comprehensive medical care, "
    "focusing on preventive medicine, early diagnosis, and effective treatment "
    "strategies."
)

# name -> frontend SVG filename
SPECIALITIES = [
    ("General physician", "General_physician.svg"),
    ("Gynecologist", "Gynecologist.svg"),
    ("Dermatologist", "Dermatologist.svg"),
    ("Pediatricians", "Pediatricians.svg"),
    ("Neurologist", "Neurologist.svg"),
    ("Gastroenterologist", "Gastroenterologist.svg"),
]

# Mirrors the `doctors` array in frontend/src/assets/assets.js
DOCTORS = [
    ("Dr. Richard James", "doc1.png", "General physician", "MBBS", "4 Years", 50,
     "17th Cross, Richmond", "Circle, Ring Road, London"),
    ("Dr. Emily Larson", "doc2.png", "Gynecologist", "MBBS", "3 Years", 60,
     "27th Cross, Richmond", "Circle, Ring Road, London"),
    ("Dr. Sarah Patel", "doc3.png", "Dermatologist", "MBBS", "1 Years", 30,
     "37th Cross, Richmond", "Circle, Ring Road, London"),
    ("Dr. Christopher Lee", "doc4.png", "Pediatricians", "MBBS", "2 Years", 40,
     "47th Cross, Richmond", "Circle, Ring Road, London"),
    ("Dr. Jennifer Garcia", "doc5.png", "Neurologist", "MBBS", "4 Years", 50,
     "57th Cross, Richmond", "Circle, Ring Road, London"),
    ("Dr. Andrew Williams", "doc6.png", "Neurologist", "MBBS", "4 Years", 50,
     "57th Cross, Richmond", "Circle, Ring Road, London"),
    ("Dr. Christopher Davis", "doc7.png", "General physician", "MBBS", "4 Years", 50,
     "17th Cross, Richmond", "Circle, Ring Road, London"),
    ("Dr. Timothy White", "doc8.png", "Gynecologist", "MBBS", "3 Years", 60,
     "27th Cross, Richmond", "Circle, Ring Road, London"),
    ("Dr. Ava Mitchell", "doc9.png", "Dermatologist", "MBBS", "1 Years", 30,
     "37th Cross, Richmond", "Circle, Ring Road, London"),
    ("Dr. Jeffrey King", "doc10.png", "Pediatricians", "MBBS", "2 Years", 40,
     "47th Cross, Richmond", "Circle, Ring Road, London"),
    ("Dr. Zoe Kelly", "doc11.png", "Neurologist", "MBBS", "4 Years", 50,
     "57th Cross, Richmond", "Circle, Ring Road, London"),
    ("Dr. Patrick Harris", "doc12.png", "Neurologist", "MBBS", "4 Years", 50,
     "57th Cross, Richmond", "Circle, Ring Road, London"),
    ("Dr. Chloe Evans", "doc13.png", "General physician", "MBBS", "4 Years", 50,
     "17th Cross, Richmond", "Circle, Ring Road, London"),
    ("Dr. Ryan Martinez", "doc14.png", "Gynecologist", "MBBS", "3 Years", 60,
     "27th Cross, Richmond", "Circle, Ring Road, London"),
    ("Dr. Amelia Hill", "doc15.png", "Dermatologist", "MBBS", "1 Years", 30,
     "37th Cross, Richmond", "Circle, Ring Road, London"),
]

DOCTOR_PASSWORD = "Doctor@123"
ADMIN_EMAIL = "admin@prescripto.test"
ADMIN_PASSWORD = "Admin@123"
PATIENT_EMAIL = "patient@prescripto.test"
PATIENT_PASSWORD = "Patient@123"


def _email_for(name: str) -> str:
    # "Dr. Richard James" -> "richard.james@prescripto.test"
    parts = name.replace("Dr.", "").strip().lower().split()
    return ".".join(parts) + "@prescripto.test"


def _copy_asset(filename: str, subdir: str) -> str:
    """Copy a frontend asset into MEDIA_ROOT/<subdir>/. Returns the media-relative path."""
    dest_dir = Path(settings.MEDIA_ROOT) / subdir
    dest_dir.mkdir(parents=True, exist_ok=True)
    rel_path = f"{subdir}/{filename}"
    src = FRONTEND_ASSETS / filename
    if src.exists():
        shutil.copyfile(src, dest_dir / filename)
    return rel_path


class Command(BaseCommand):
    help = "Seed specialities, demo doctors, an admin, and a demo patient."

    @transaction.atomic
    def handle(self, *args, **options):
        assets_found = FRONTEND_ASSETS.exists()
        if not assets_found:
            self.stdout.write(
                self.style.WARNING(
                    f"Frontend assets not found at {FRONTEND_ASSETS}. "
                    "Image files won't be copied, but image paths will still be set."
                )
            )

        # --- Specialities ---
        spec_by_name = {}
        for name, svg in SPECIALITIES:
            image_path = _copy_asset(svg, "specialities") if assets_found else f"specialities/{svg}"
            spec, _ = Speciality.objects.get_or_create(
                name=name, defaults={"image": image_path}
            )
            if spec.image != image_path:
                spec.image = image_path
                spec.save(update_fields=["image"])
            spec_by_name[name] = spec
        self.stdout.write(self.style.SUCCESS(f"Specialities ready: {len(spec_by_name)}"))

        # --- Doctors ---
        created = 0
        for (name, img, spec_name, degree, exp, fees, l1, l2) in DOCTORS:
            email = _email_for(name)
            user, user_created = User.objects.get_or_create(
                email=email,
                defaults={"name": name, "role": User.Role.DOCTOR},
            )
            if user_created:
                user.set_password(DOCTOR_PASSWORD)
                user.save()

            image_path = _copy_asset(img, "doctors") if assets_found else f"doctors/{img}"
            Doctor.objects.update_or_create(
                user=user,
                defaults={
                    "speciality": spec_by_name[spec_name],
                    "image": image_path,
                    "degree": degree,
                    "experience": exp,
                    "about": ABOUT,
                    "fees": fees,
                    "address_line1": l1,
                    "address_line2": l2,
                    "available": True,
                },
            )
            if user_created:
                created += 1
        self.stdout.write(
            self.style.SUCCESS(f"Doctors ready: {len(DOCTORS)} ({created} new accounts)")
        )

        # --- Admin ---
        admin, admin_created = User.objects.get_or_create(
            email=ADMIN_EMAIL,
            defaults={"name": "Site Admin", "role": User.Role.ADMIN,
                      "is_staff": True, "is_superuser": True},
        )
        if admin_created:
            admin.set_password(ADMIN_PASSWORD)
            admin.save()

        # --- Demo patient ---
        patient, patient_created = User.objects.get_or_create(
            email=PATIENT_EMAIL,
            defaults={"name": "Demo Patient", "role": User.Role.PATIENT},
        )
        if patient_created:
            patient.set_password(PATIENT_PASSWORD)
            patient.save()

        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("=== Demo credentials ==="))
        self.stdout.write(f"  Admin:   {ADMIN_EMAIL} / {ADMIN_PASSWORD}")
        self.stdout.write(f"  Patient: {PATIENT_EMAIL} / {PATIENT_PASSWORD}")
        self.stdout.write(f"  Doctors: <first.last>@prescripto.test / {DOCTOR_PASSWORD}")
        self.stdout.write(f"           e.g. {_email_for('Dr. Richard James')}")
        self.stdout.write(self.style.SUCCESS("Seeding complete."))
