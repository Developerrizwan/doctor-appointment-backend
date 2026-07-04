"""Tests for authentication and profile (tenant-scoped auth, T4)."""

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from tenants.models import Hospital

User = get_user_model()

SLUG = "demo-hospital"


def turl(name, **kwargs):
    return reverse(name, kwargs={"hospital_slug": SLUG, **kwargs})


class AuthTests(APITestCase):
    def setUp(self):
        self.hospital = Hospital.objects.get(slug=SLUG)

    def test_register_returns_tokens_and_user(self):
        resp = self.client.post(
            turl("register"),
            {"name": "Alice", "email": "alice@example.com", "password": "StrongPass123"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertIn("access", resp.data)
        self.assertIn("refresh", resp.data)
        self.assertEqual(resp.data["user"]["email"], "alice@example.com")
        self.assertEqual(resp.data["user"]["role"], "patient")
        # The new patient is scoped to the hospital in the URL.
        user = User.objects.get(email="alice@example.com")
        self.assertEqual(user.hospital_id, self.hospital.id)

    def test_login_success_and_wrong_password(self):
        User.objects.create_user(
            email="bob@example.com", password="StrongPass123", name="Bob",
            hospital=self.hospital,
        )
        ok = self.client.post(
            turl("login"),
            {"email": "bob@example.com", "password": "StrongPass123"},
            format="json",
        )
        self.assertEqual(ok.status_code, status.HTTP_200_OK)
        self.assertIn("access", ok.data)
        self.assertEqual(ok.data["user"]["name"], "Bob")

        bad = self.client.post(
            turl("login"),
            {"email": "bob@example.com", "password": "wrong"},
            format="json",
        )
        self.assertEqual(bad.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_same_email_can_exist_at_two_hospitals(self):
        other = Hospital.objects.create(
            name="Other", slug="other-hospital",
            status=Hospital.Status.APPROVED, is_active=True,
        )
        User.objects.create_user(
            email="dup@example.com", password="StrongPass123", hospital=self.hospital
        )
        # Same email, different hospital — allowed.
        User.objects.create_user(
            email="dup@example.com", password="StrongPass123", hospital=other
        )
        self.assertEqual(User.objects.filter(email="dup@example.com").count(), 2)

    def test_login_is_scoped_to_hospital(self):
        # A user at another hospital cannot log in under the demo slug.
        other = Hospital.objects.create(
            name="Other", slug="other-hospital",
            status=Hospital.Status.APPROVED, is_active=True,
        )
        User.objects.create_user(
            email="carol@example.com", password="StrongPass123", hospital=other
        )
        resp = self.client.post(
            turl("login"),
            {"email": "carol@example.com", "password": "StrongPass123"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_profile_requires_auth(self):
        resp = self.client.get(turl("profile"))
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_profile_get_and_update(self):
        user = User.objects.create_user(
            email="carol@example.com", password="StrongPass123", name="Carol",
            hospital=self.hospital,
        )
        self.client.force_authenticate(user=user)

        get = self.client.get(turl("profile"))
        self.assertEqual(get.status_code, status.HTTP_200_OK)
        self.assertEqual(get.data["email"], "carol@example.com")

        patch = self.client.patch(
            turl("profile"),
            {"phone": "+1-212-555-0000", "address_line1": "1 Main St"},
            format="json",
        )
        self.assertEqual(patch.status_code, status.HTTP_200_OK)
        self.assertEqual(patch.data["phone"], "+1-212-555-0000")
        self.assertEqual(patch.data["address"]["line1"], "1 Main St")
