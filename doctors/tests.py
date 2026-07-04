"""Tests for the doctors app: listing, filtering, availability, admin CRUD.

Tenant-aware (T3): tenant routes are reached via the demo hospital slug; the
demo hospital is created by the tenants data migration.
"""

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from tenants.models import Hospital

from .models import Doctor, Speciality

User = get_user_model()

SLUG = "demo-hospital"


def turl(name, **kwargs):
    """Reverse a tenant-scoped route under the demo hospital."""
    return reverse(name, kwargs={"hospital_slug": SLUG, **kwargs})


class DoctorTests(APITestCase):
    def setUp(self):
        self.hospital = Hospital.objects.get(slug=SLUG)
        self.gp = Speciality.objects.create(name="General physician")
        self.derm = Speciality.objects.create(name="Dermatologist")

        self.admin = User.objects.create_user(
            email="admin@t.test", password="StrongPass123",
            name="Admin", role=User.Role.ADMIN, hospital=self.hospital,
        )
        d_user = User.objects.create_user(
            email="doc@t.test", password="StrongPass123",
            name="Dr. Test", role=User.Role.DOCTOR, hospital=self.hospital,
        )
        self.doctor = Doctor.objects.create(
            user=d_user, hospital=self.hospital, speciality=self.gp,
            degree="MBBS", experience="4 Years", fees=50, available=True,
        )

    def test_list_is_public(self):
        resp = self.client.get(turl("doctor-list"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["count"], 1)
        self.assertEqual(resp.data["results"][0]["name"], "Dr. Test")
        self.assertEqual(resp.data["results"][0]["speciality"], "General physician")

    def test_filter_by_speciality_slug(self):
        resp = self.client.get(turl("doctor-list"), {"speciality": "dermatologist"})
        self.assertEqual(resp.data["count"], 0)
        resp = self.client.get(turl("doctor-list"), {"speciality": "general-physician"})
        self.assertEqual(resp.data["count"], 1)

    def test_specialities_list_public(self):
        # Specialities are a GLOBAL catalog (not tenant-scoped).
        resp = self.client.get(reverse("speciality-list"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data), 2)

    def test_non_admin_cannot_create_doctor(self):
        resp = self.client.post(turl("doctor-list"), {}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_admin_creates_doctor_with_account(self):
        self.client.force_authenticate(self.admin)
        payload = {
            "email": "newdoc@t.test",
            "password": "StrongPass123",
            "name": "Dr. New",
            "speciality": self.derm.id,
            "degree": "MBBS",
            "experience": "2 Years",
            "fees": "40.00",
        }
        resp = self.client.post(turl("doctor-list"), payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["name"], "Dr. New")
        new_user = User.objects.get(email="newdoc@t.test", role=User.Role.DOCTOR)
        self.assertEqual(new_user.hospital_id, self.hospital.id)
        self.assertEqual(new_user.doctor_profile.hospital_id, self.hospital.id)

    def test_doctor_toggles_own_availability(self):
        self.client.force_authenticate(self.doctor.user)
        resp = self.client.patch(
            turl("doctor-my-availability"), {"available": False}, format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.doctor.refresh_from_db()
        self.assertFalse(self.doctor.available)

    def test_patient_cannot_toggle_availability(self):
        patient = User.objects.create_user(
            email="pat@t.test", password="StrongPass123",
            name="Pat", role=User.Role.PATIENT, hospital=self.hospital,
        )
        self.client.force_authenticate(patient)
        resp = self.client.patch(
            turl("doctor-my-availability"), {"available": False}, format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
