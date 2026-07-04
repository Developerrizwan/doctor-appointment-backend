"""Serializers for the platform-owner control plane and public self-signup."""

import re

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import RESERVED_SLUGS, Hospital

User = get_user_model()

_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def slug_status(value):
    """Return (available: bool, message: str) for a desired hospital slug."""
    v = (value or "").lower().strip()
    if not v:
        return False, "Enter a slug."
    if len(v) < 3:
        return False, "Use at least 3 characters."
    if not _SLUG_RE.match(v):
        return False, "Use lowercase letters, numbers, and hyphens only."
    if v in RESERVED_SLUGS:
        return False, "This name is reserved."
    if Hospital.objects.filter(slug__iexact=v).exists():
        return False, "This slug is already taken."
    return True, "Available"


class HospitalSerializer(serializers.ModelSerializer):
    """Full hospital representation returned to the platform owner."""

    class Meta:
        model = Hospital
        fields = [
            "id", "public_id", "name", "slug", "custom_domain", "description",
            "contact_email", "contact_phone", "address_line1", "address_line2",
            "city", "country", "timezone", "status", "is_active", "plan",
            "created_at", "approved_at",
        ]
        read_only_fields = [
            "id", "public_id", "status", "is_active", "created_at", "approved_at",
        ]


class HospitalCreateSerializer(serializers.ModelSerializer):
    """Create a new (pending) hospital tenant."""

    class Meta:
        model = Hospital
        fields = [
            "name", "slug", "custom_domain", "description", "contact_email",
            "contact_phone", "address_line1", "address_line2", "city",
            "country", "timezone", "plan",
        ]

    def validate_slug(self, value):
        value = value.lower().strip()
        if value in RESERVED_SLUGS:
            raise serializers.ValidationError("This slug is reserved.")
        if Hospital.objects.filter(slug__iexact=value).exists():
            raise serializers.ValidationError(
                "A hospital with this slug already exists."
            )
        return value

    def to_representation(self, instance):
        return HospitalSerializer(instance, context=self.context).data


class HospitalAdminCreateSerializer(serializers.Serializer):
    """Onboard a hospital's first admin account."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, validators=[validate_password])
    name = serializers.CharField()


class PublicHospitalSignupSerializer(serializers.Serializer):
    """
    Public self-signup: create a PENDING/inactive hospital on the chosen plan
    plus its first hospital admin. The hospital is NOT live until the platform
    owner approves it, and the admin is NOT logged in here.
    """

    # Hospital
    name = serializers.CharField(max_length=200)
    slug = serializers.CharField(max_length=120)
    plan = serializers.ChoiceField(
        choices=Hospital.Plan.choices, default=Hospital.Plan.FREE
    )
    contact_email = serializers.EmailField(required=False, allow_blank=True)
    contact_phone = serializers.CharField(
        max_length=30, required=False, allow_blank=True
    )

    # First admin
    admin_name = serializers.CharField(max_length=150)
    admin_email = serializers.EmailField()
    admin_password = serializers.CharField(
        write_only=True, validators=[validate_password]
    )

    def validate_slug(self, value):
        ok, message = slug_status(value)
        if not ok:
            raise serializers.ValidationError(message)
        return value.lower().strip()

    def create(self, validated_data):
        hospital = Hospital.objects.create(
            name=validated_data["name"],
            slug=validated_data["slug"],
            plan=validated_data["plan"],
            contact_email=validated_data.get("contact_email", ""),
            contact_phone=validated_data.get("contact_phone", ""),
            status=Hospital.Status.PENDING,
            is_active=False,
        )
        admin = User.objects.create_user(
            email=validated_data["admin_email"],
            password=validated_data["admin_password"],
            name=validated_data["admin_name"],
            role=User.Role.ADMIN,
            hospital=hospital,
        )
        return {"hospital": hospital, "admin": admin}


class PlatformLoginSerializer(TokenObtainPairSerializer):
    """Tenant-less login for the platform owner (hospital IS NULL)."""

    username_field = "email"

    def validate(self, attrs):
        email = attrs.get("email")
        password = attrs.get("password")
        user = User.objects.filter(
            email=email,
            hospital__isnull=True,
            role=User.Role.PLATFORM_OWNER,
        ).first()
        if user is None or not user.is_active or not user.check_password(password):
            raise AuthenticationFailed(
                "No active platform account found with the given credentials",
                code="no_active_account",
            )
        self.user = user
        refresh = self.get_token(user)
        return {
            "refresh": str(refresh),
            "access": str(refresh.access_token),
            "user": {
                "id": user.id,
                "email": user.email,
                "name": user.name,
                "role": user.role,
            },
        }
