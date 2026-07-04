"""Tests for the admin and doctor dashboards (tenant-aware, T3)."""

from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from appointments.models import Appointment
from doctors.models import Doctor, Speciality
from tenants.models import Hospital

User = get_user_model()

SLUG = "demo-hospital"


def turl(name, **kwargs):
    return reverse(name, kwargs={"hospital_slug": SLUG, **kwargs})


class DashboardTests(APITestCase):
    def setUp(self):
        self.hospital = Hospital.objects.get(slug=SLUG)
        self.spec = Speciality.objects.create(name="General physician")
        self.admin = User.objects.create_user(
            email="a@t.test", password="StrongPass123", name="Admin",
            role=User.Role.ADMIN, hospital=self.hospital,
        )
        self.patient = User.objects.create_user(
            email="p@t.test", password="StrongPass123", name="Pat",
            role=User.Role.PATIENT, hospital=self.hospital,
        )
        d_user = User.objects.create_user(
            email="d@t.test", password="StrongPass123", name="Dr. D",
            role=User.Role.DOCTOR, hospital=self.hospital,
        )
        self.doctor = Doctor.objects.create(
            user=d_user, hospital=self.hospital, speciality=self.spec,
            fees=50, available=True,
        )
        slot = date.today() + timedelta(days=2)
        Appointment.objects.create(
            patient=self.patient, doctor=self.doctor, hospital=self.hospital,
            slot_date=slot, slot_time="10:00 AM", amount=50, payment=True,
        )
        Appointment.objects.create(
            patient=self.patient, doctor=self.doctor, hospital=self.hospital,
            slot_date=slot, slot_time="11:00 AM", amount=50, payment=False,
        )

    def test_admin_dashboard(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.get(turl("dashboard-admin"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["totals"]["doctors"], 1)
        self.assertEqual(resp.data["totals"]["patients"], 1)
        self.assertEqual(resp.data["totals"]["appointments"], 2)
        self.assertEqual(str(resp.data["revenue"]), "50")
        self.assertEqual(len(resp.data["latest_appointments"]), 2)
        self.assertEqual(
            resp.data["charts"]["by_speciality"][0]["speciality"], "General physician"
        )
        self.assertEqual(resp.data["charts"]["by_speciality"][0]["count"], 2)

    def test_doctor_dashboard(self):
        self.client.force_authenticate(self.doctor.user)
        resp = self.client.get(turl("dashboard-doctor"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(str(resp.data["earnings"]), "50")
        self.assertEqual(resp.data["appointments"], 2)
        self.assertEqual(resp.data["patients"], 1)

    def test_role_gating(self):
        self.client.force_authenticate(self.patient)
        self.assertEqual(
            self.client.get(turl("dashboard-admin")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(turl("dashboard-doctor")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.client.force_authenticate(self.doctor.user)
        self.assertEqual(
            self.client.get(turl("dashboard-admin")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
