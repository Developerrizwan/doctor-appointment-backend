"""Tests for booking, double-booking prevention, scoping, and state actions.

Tenant-aware (T3): routes reached via the demo hospital slug.
"""

from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from doctors.models import Doctor, Speciality
from tenants.models import Hospital

from .utils import normalize_slot_time

User = get_user_model()

SLUG = "demo-hospital"


def turl(name, **kwargs):
    return reverse(name, kwargs={"hospital_slug": SLUG, **kwargs})


class SlotNormalizationTests(APITestCase):
    def test_various_forms_canonicalize_equal(self):
        self.assertEqual(normalize_slot_time("10:30 AM"), "10:30 AM")
        self.assertEqual(normalize_slot_time("10:30am"), "10:30 AM")
        self.assertEqual(normalize_slot_time("10:30 a.m."), "10:30 AM")
        self.assertEqual(normalize_slot_time("14:30"), "02:30 PM")


class AppointmentTests(APITestCase):
    def setUp(self):
        self.hospital = Hospital.objects.get(slug=SLUG)
        self.spec = Speciality.objects.create(name="General physician")
        self.patient = User.objects.create_user(
            email="p@t.test", password="StrongPass123", name="Pat",
            role=User.Role.PATIENT, hospital=self.hospital,
        )
        self.other_patient = User.objects.create_user(
            email="p2@t.test", password="StrongPass123", name="Pat2",
            role=User.Role.PATIENT, hospital=self.hospital,
        )
        d_user = User.objects.create_user(
            email="doc@t.test", password="StrongPass123", name="Dr. D",
            role=User.Role.DOCTOR, hospital=self.hospital,
        )
        self.doctor = Doctor.objects.create(
            user=d_user, hospital=self.hospital, speciality=self.spec,
            fees=50, available=True,
        )
        self.slot_date = (date.today() + timedelta(days=3)).isoformat()

    def _book(self, slot_time="10:30 AM", slot_date=None):
        return self.client.post(
            turl("appointment-list"),
            {"doctor": self.doctor.id, "slot_date": slot_date or self.slot_date,
             "slot_time": slot_time},
            format="json",
        )

    def test_patient_books_and_amount_snapshotted(self):
        self.client.force_authenticate(self.patient)
        resp = self._book()
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["amount"], "50.00")
        self.assertEqual(resp.data["doctor"]["name"], "Dr. D")
        self.assertEqual(resp.data["patient"]["name"], "Pat")

    def test_double_booking_blocked_across_formats(self):
        self.client.force_authenticate(self.patient)
        self.assertEqual(self._book("10:30 AM").status_code, status.HTTP_201_CREATED)
        clash = self._book("10:30am")
        self.assertEqual(clash.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("slot_time", clash.data)

    def test_slot_frees_after_cancel(self):
        self.client.force_authenticate(self.patient)
        first = self._book("11:00 AM")
        appt_id = first.data["id"]
        self.client.post(turl("appointment-cancel", pk=appt_id))
        again = self._book("11:00 AM")
        self.assertEqual(again.status_code, status.HTTP_201_CREATED)

    def test_doctor_cannot_book(self):
        self.client.force_authenticate(self.doctor.user)
        self.assertEqual(self._book().status_code, status.HTTP_403_FORBIDDEN)

    def test_list_is_role_scoped(self):
        self.client.force_authenticate(self.patient)
        self._book("09:00 AM")
        mine = self.client.get(turl("appointment-list"))
        self.assertEqual(mine.data["count"], 1)
        self.client.force_authenticate(self.other_patient)
        theirs = self.client.get(turl("appointment-list"))
        self.assertEqual(theirs.data["count"], 0)
        self.client.force_authenticate(self.doctor.user)
        doc_view = self.client.get(turl("appointment-list"))
        self.assertEqual(doc_view.data["count"], 1)

    def test_pay_and_complete_flow(self):
        self.client.force_authenticate(self.patient)
        appt_id = self._book("01:00 PM").data["id"]

        pay = self.client.post(turl("appointment-pay", pk=appt_id))
        self.assertEqual(pay.status_code, status.HTTP_200_OK)
        self.assertTrue(pay.data["payment"])

        self.assertEqual(
            self.client.post(turl("appointment-complete", pk=appt_id)).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.client.force_authenticate(self.doctor.user)
        done = self.client.post(turl("appointment-complete", pk=appt_id))
        self.assertEqual(done.status_code, status.HTTP_200_OK)
        self.assertTrue(done.data["is_completed"])

    def test_other_patient_cannot_cancel(self):
        self.client.force_authenticate(self.patient)
        appt_id = self._book("03:00 PM").data["id"]
        self.client.force_authenticate(self.other_patient)
        resp = self.client.post(turl("appointment-cancel", pk=appt_id))
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)
