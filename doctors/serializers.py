"""Serializers for specialities and doctors."""

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers

from .models import Doctor, Speciality

User = get_user_model()


class SpecialitySerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()

    class Meta:
        model = Speciality
        fields = ["id", "name", "slug", "image"]

    def get_image(self, obj):
        return _absolute_media_url(obj.image, self.context.get("request"))


class DoctorSerializer(serializers.ModelSerializer):
    """Read representation — the shape the frontend consumes."""

    name = serializers.CharField(source="user.name", read_only=True)
    speciality = serializers.CharField(source="speciality.name", read_only=True)
    speciality_slug = serializers.CharField(source="speciality.slug", read_only=True)
    address = serializers.SerializerMethodField()
    image = serializers.SerializerMethodField()

    class Meta:
        model = Doctor
        fields = [
            "id",
            "name",
            "image",
            "speciality",
            "speciality_slug",
            "degree",
            "experience",
            "about",
            "fees",
            "available",
            "address",
        ]

    def get_address(self, obj):
        return {"line1": obj.address_line1, "line2": obj.address_line2}

    def get_image(self, obj):
        if not obj.image:
            return None
        request = self.context.get("request")
        url = obj.image.url
        return request.build_absolute_uri(url) if request else url


class DoctorWriteSerializer(serializers.ModelSerializer):
    """
    Admin create/update. On create, also provisions the doctor's User account
    (email + password + name). On update, the linked account's name can be
    changed; email/password are managed separately.
    """

    email = serializers.EmailField(write_only=True, required=False)
    password = serializers.CharField(
        write_only=True, required=False, validators=[validate_password]
    )
    name = serializers.CharField(required=False)

    class Meta:
        model = Doctor
        fields = [
            "id",
            "email",
            "password",
            "name",
            "speciality",
            "image",
            "degree",
            "experience",
            "about",
            "fees",
            "address_line1",
            "address_line2",
            "available",
        ]

    def validate(self, attrs):
        if self.instance is None:  # create
            missing = [f for f in ("email", "password", "name") if not attrs.get(f)]
            if missing:
                raise serializers.ValidationError(
                    {f: "This field is required when creating a doctor." for f in missing}
                )
            if User.objects.filter(email=attrs["email"]).exists():
                raise serializers.ValidationError(
                    {"email": "A user with this email already exists."}
                )
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        email = validated_data.pop("email")
        password = validated_data.pop("password")
        name = validated_data.pop("name")
        hospital = validated_data.get("hospital")  # injected by the view
        # The doctor's login account belongs to the same tenant.
        user = User.objects.create_user(
            email=email,
            password=password,
            name=name,
            role=User.Role.DOCTOR,
            hospital=hospital,
        )
        return Doctor.objects.create(user=user, **validated_data)

    @transaction.atomic
    def update(self, instance, validated_data):
        validated_data.pop("email", None)
        validated_data.pop("password", None)
        name = validated_data.pop("name", None)
        if name is not None:
            instance.user.name = name
            instance.user.save(update_fields=["name"])
        return super().update(instance, validated_data)

    def to_representation(self, instance):
        return DoctorSerializer(instance, context=self.context).data


class AvailabilitySerializer(serializers.ModelSerializer):
    """Toggle a doctor's own availability."""

    class Meta:
        model = Doctor
        fields = ["available"]


def _absolute_media_url(path_or_url, request):
    """Return an absolute URL for a stored media path (or pass through a URL)."""
    if not path_or_url:
        return None
    if path_or_url.startswith("http://") or path_or_url.startswith("https://"):
        return path_or_url
    from django.conf import settings

    url = path_or_url
    if not url.startswith("/"):
        url = f"{settings.MEDIA_URL}{url}"
    return request.build_absolute_uri(url) if request else url
