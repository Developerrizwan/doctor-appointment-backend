"""
Tenant isolation tests — the core safety property: Hospital A must NEVER be able
to read or write Hospital B's data, and vice versa.
"""

from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework.test import APISimpleTestCase

from appointments.models import Appointment
from doctors.models import Doctor, Speciality

from .context import reset_current_tenant, set_current_tenant
from .managers import TenantScopeError
from .models import Hospital

User = get_user_model()


def turl(slug, name, **kwargs):
    return reverse(name, kwargs={"hospital_slug": slug, **kwargs})


def mkuser(email, role, hospital):
    return User.objects.create_user(
        email=email, password="StrongPass123", name=email.split("@")[0],
        role=role, hospital=hospital,
    )


class TenantIsolationTests(APITestCase):
    def setUp(self):
        self.spec = Speciality.objects.create(name="General physician")

        # Hospital A (the demo tenant from the data migration) and Hospital B.
        self.a = Hospital.objects.get(slug="demo-hospital")
        self.b = Hospital.objects.create(
            name="Hospital B", slug="hospital-b",
            status=Hospital.Status.APPROVED, is_active=True,
        )

        self.a_admin = mkuser("aadmin@t.test", User.Role.ADMIN, self.a)
        self.a_patient = mkuser("apat@t.test", User.Role.PATIENT, self.a)
        a_doc = mkuser("adoc@t.test", User.Role.DOCTOR, self.a)
        self.a_doctor = Doctor.objects.create(
            user=a_doc, hospital=self.a, speciality=self.spec, fees=50, available=True
        )

        self.b_patient = mkuser("bpat@t.test", User.Role.PATIENT, self.b)
        b_doc = mkuser("bdoc@t.test", User.Role.DOCTOR, self.b)
        self.b_doctor = Doctor.objects.create(
            user=b_doc, hospital=self.b, speciality=self.spec, fees=70, available=True
        )

        self.slot_date = (date.today() + timedelta(days=3)).isoformat()

    # --- reads -----------------------------------------------------------

    def test_doctor_list_is_isolated_per_tenant(self):
        a = self.client.get(turl("demo-hospital", "doctor-list"))
        self.assertEqual(a.data["count"], 1)
        self.assertEqual(a.data["results"][0]["name"], "adoc")

        b = self.client.get(turl("hospital-b", "doctor-list"))
        self.assertEqual(b.data["count"], 1)
        self.assertEqual(b.data["results"][0]["name"], "bdoc")

    def test_cannot_retrieve_other_tenants_doctor(self):
        # B's doctor id requested under A's slug → not in A's scope → 404.
        resp = self.client.get(
            turl("demo-hospital", "doctor-detail", pk=self.b_doctor.id)
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    # --- writes ----------------------------------------------------------

    def test_patient_cannot_book_other_tenants_doctor(self):
        self.client.force_authenticate(self.a_patient)
        resp = self.client.post(
            turl("demo-hospital", "appointment-list"),
            {"doctor": self.b_doctor.id, "slot_date": self.slot_date,
             "slot_time": "10:30 AM"},
            format="json",
        )
        # B's doctor isn't in A's scoped choice set → rejected.
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("doctor", resp.data)
        self.assertEqual(Appointment.all_tenants.count(), 0)

    def test_admin_token_cannot_act_on_another_tenant(self):
        # A's admin, valid token, pointed at Hospital B's URL → denied.
        self.client.force_authenticate(self.a_admin)
        resp = self.client.post(
            turl("hospital-b", "doctor-list"),
            {"email": "x@t.test", "password": "StrongPass123", "name": "X",
             "speciality": self.spec.id, "fees": "10"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_appointment_lists_and_details_are_isolated(self):
        # A patient books in A; B patient books in B.
        self.client.force_authenticate(self.a_patient)
        a_appt = self.client.post(
            turl("demo-hospital", "appointment-list"),
            {"doctor": self.a_doctor.id, "slot_date": self.slot_date,
             "slot_time": "09:00 AM"},
            format="json",
        )
        self.assertEqual(a_appt.status_code, status.HTTP_201_CREATED)
        a_appt_id = a_appt.data["id"]

        # A patient can't even reach B's appointment endpoint (wrong tenant).
        cross = self.client.get(turl("hospital-b", "appointment-list"))
        self.assertEqual(cross.status_code, status.HTTP_403_FORBIDDEN)

        # B patient cannot retrieve A's appointment by id under B's slug.
        self.client.force_authenticate(self.b_patient)
        detail = self.client.get(
            turl("hospital-b", "appointment-detail", pk=a_appt_id)
        )
        self.assertEqual(detail.status_code, status.HTTP_404_NOT_FOUND)

    # --- resolver edge cases --------------------------------------------

    def test_unknown_slug_returns_404(self):
        resp = self.client.get(turl("no-such-hospital", "doctor-list"))
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_inactive_hospital_returns_404(self):
        self.b.is_active = False
        self.b.save(update_fields=["is_active"])
        resp = self.client.get(turl("hospital-b", "doctor-list"))
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)


class TenantManagerGuardTests(APISimpleTestCase):
    """The manager fails closed: a scoped query with no tenant in a request raises."""

    databases = {"default"}

    def test_scoped_query_without_tenant_raises_when_scope_required(self):
        tokens = set_current_tenant(None, scope_required=True)
        try:
            with self.assertRaises(TenantScopeError):
                Doctor.objects.count()
        finally:
            reset_current_tenant(tokens)

    def test_scoped_query_without_tenant_is_unscoped_outside_request(self):
        # No tenant and not scope-required (shell/migrations) → no error.
        Doctor.objects.count()  # should not raise


class PlatformOwnerTests(APITestCase):
    def setUp(self):
        self.demo = Hospital.objects.get(slug="demo-hospital")
        # Platform owner: tenant-less, cross-tenant.
        self.owner = User.objects.create_user(
            email="owner@forwation.test", password="StrongPass123",
            name="Owner", role=User.Role.PLATFORM_OWNER,
        )
        # A hospital admin (NOT a platform owner) for negative tests.
        self.hosp_admin = mkuser("hadmin@t.test", User.Role.ADMIN, self.demo)

    def test_platform_login(self):
        resp = self.client.post(
            reverse("platform-login"),
            {"email": "owner@forwation.test", "password": "StrongPass123"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("access", resp.data)
        self.assertEqual(resp.data["user"]["role"], "platform_owner")

    def test_hospital_admin_cannot_login_as_platform(self):
        resp = self.client.post(
            reverse("platform-login"),
            {"email": "hadmin@t.test", "password": "StrongPass123"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_only_platform_owner_can_manage_hospitals(self):
        # Hospital admin is denied the control plane.
        self.client.force_authenticate(self.hosp_admin)
        self.assertEqual(
            self.client.get(reverse("hospital-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        # Platform owner can list.
        self.client.force_authenticate(self.owner)
        self.assertEqual(
            self.client.get(reverse("hospital-list")).status_code,
            status.HTTP_200_OK,
        )

    def test_create_approve_and_onboard_admin_flow(self):
        self.client.force_authenticate(self.owner)

        # 1. Create a hospital — starts pending / inactive.
        created = self.client.post(
            reverse("hospital-list"),
            {"name": "City Hospital", "slug": "city-hospital",
             "contact_email": "info@city.test"},
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(created.data["status"], "pending")
        self.assertFalse(created.data["is_active"])
        hid = created.data["id"]

        # A pending hospital does not resolve yet (inactive → 404).
        self.assertEqual(
            self.client.get(turl("city-hospital", "doctor-list")).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # 2. Approve it.
        approved = self.client.post(reverse("hospital-approve", kwargs={"pk": hid}))
        self.assertEqual(approved.status_code, status.HTTP_200_OK)
        self.assertTrue(approved.data["is_active"])
        self.assertEqual(approved.data["status"], "approved")

        # 3. Onboard its first admin.
        onboarded = self.client.post(
            reverse("hospital-create-admin", kwargs={"pk": hid}),
            {"email": "cityadmin@city.test", "password": "StrongPass123",
             "name": "City Admin"},
            format="json",
        )
        self.assertEqual(onboarded.status_code, status.HTTP_201_CREATED)
        self.assertEqual(onboarded.data["hospital"], "city-hospital")

        # 4. That admin can now log in under the new hospital's slug.
        self.client.force_authenticate(user=None)
        login = self.client.post(
            reverse("login", kwargs={"hospital_slug": "city-hospital"}),
            {"email": "cityadmin@city.test", "password": "StrongPass123"},
            format="json",
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        self.assertEqual(login.data["user"]["role"], "admin")

    def test_reserved_and_duplicate_slug_rejected(self):
        self.client.force_authenticate(self.owner)
        reserved = self.client.post(
            reverse("hospital-list"),
            {"name": "X", "slug": "platform"}, format="json",
        )
        self.assertEqual(reserved.status_code, status.HTTP_400_BAD_REQUEST)

        dup = self.client.post(
            reverse("hospital-list"),
            {"name": "Dup", "slug": "demo-hospital"}, format="json",
        )
        self.assertEqual(dup.status_code, status.HTTP_400_BAD_REQUEST)


class PublicSignupTests(APITestCase):
    def setUp(self):
        self.demo = Hospital.objects.get(slug="demo-hospital")

    def test_slug_check(self):
        available = self.client.get(reverse("public-slug-check"), {"slug": "new-clinic"})
        self.assertTrue(available.data["available"])

        taken = self.client.get(reverse("public-slug-check"), {"slug": "demo-hospital"})
        self.assertFalse(taken.data["available"])

        reserved = self.client.get(reverse("public-slug-check"), {"slug": "admin"})
        self.assertFalse(reserved.data["available"])

        invalid = self.client.get(reverse("public-slug-check"), {"slug": "Bad Slug!"})
        self.assertFalse(invalid.data["available"])

    def test_signup_creates_pending_hospital_and_admin(self):
        resp = self.client.post(
            reverse("public-signup"),
            {
                "name": "Green Valley Hospital",
                "slug": "green-valley",
                "plan": "pro",
                "contact_email": "info@greenvalley.test",
                "admin_name": "Grace Admin",
                "admin_email": "grace@greenvalley.test",
                "admin_password": "StrongPass123",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["hospital"]["status"], "pending")

        hospital = Hospital.objects.get(slug="green-valley")
        self.assertFalse(hospital.is_active)
        self.assertEqual(hospital.plan, "pro")

        admin = User.objects.get(email="grace@greenvalley.test")
        self.assertEqual(admin.role, User.Role.ADMIN)
        self.assertEqual(admin.hospital_id, hospital.id)

        # Not live yet: admin cannot log in until approved (inactive → 404).
        login = self.client.post(
            reverse("login", kwargs={"hospital_slug": "green-valley"}),
            {"email": "grace@greenvalley.test", "password": "StrongPass123"},
            format="json",
        )
        self.assertEqual(login.status_code, status.HTTP_404_NOT_FOUND)

        # After approval it goes live and the admin can log in.
        hospital.status = Hospital.Status.APPROVED
        hospital.is_active = True
        hospital.save(update_fields=["status", "is_active"])
        ok = self.client.post(
            reverse("login", kwargs={"hospital_slug": "green-valley"}),
            {"email": "grace@greenvalley.test", "password": "StrongPass123"},
            format="json",
        )
        self.assertEqual(ok.status_code, status.HTTP_200_OK)

    def test_signup_rejects_taken_slug(self):
        resp = self.client.post(
            reverse("public-signup"),
            {
                "name": "Dup", "slug": "demo-hospital",
                "admin_name": "A", "admin_email": "a@dup.test",
                "admin_password": "StrongPass123",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("slug", resp.data)
