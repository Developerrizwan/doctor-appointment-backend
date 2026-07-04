"""Serializers for authentication and the patient/user profile."""

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

User = get_user_model()


class AddressSerializer(serializers.Serializer):
    """Nested address shape matching the frontend `address {line1, line2}`."""

    line1 = serializers.CharField(
        source="address_line1", allow_blank=True, required=False
    )
    line2 = serializers.CharField(
        source="address_line2", allow_blank=True, required=False
    )


class UserSerializer(serializers.ModelSerializer):
    """Public representation of a user, returned everywhere a user is needed."""

    address = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "name",
            "email",
            "role",
            "phone",
            "gender",
            "dob",
            "address",
            "image",
        ]
        read_only_fields = ["id", "email", "role"]

    def get_address(self, obj):
        return {"line1": obj.address_line1, "line2": obj.address_line2}


class RegisterSerializer(serializers.ModelSerializer):
    """Patient self-registration."""

    password = serializers.CharField(
        write_only=True, validators=[validate_password], style={"input_type": "password"}
    )

    class Meta:
        model = User
        fields = ["name", "email", "password"]

    def validate_email(self, value):
        # Enforce per-hospital uniqueness with a clean message (the DB constraint
        # is the backstop).
        tenant = self.context["request"].tenant
        if User.objects.filter(hospital=tenant, email=value).exists():
            raise serializers.ValidationError(
                "An account with this email already exists at this hospital."
            )
        return value

    def create(self, validated_data):
        # Register as a patient scoped to the hospital in the URL.
        return User.objects.create_user(
            email=validated_data["email"],
            password=validated_data["password"],
            name=validated_data.get("name", ""),
            role=User.Role.PATIENT,
            hospital=self.context["request"].tenant,
        )


class ProfileUpdateSerializer(serializers.ModelSerializer):
    """
    Update the authenticated user's profile, including an image upload.

    Accepts flat address fields (`address_line1` / `address_line2`) sent as
    multipart form data. Email and role are immutable here.
    """

    class Meta:
        model = User
        fields = [
            "name",
            "phone",
            "gender",
            "dob",
            "address_line1",
            "address_line2",
            "image",
        ]

    def to_representation(self, instance):
        # Return the full public shape after an update.
        return UserSerializer(instance, context=self.context).data


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    """
    Tenant-scoped login: authenticate (hospital, email, password) rather than by
    globally-unique email, then return the tokens plus the user object.
    """

    username_field = User.USERNAME_FIELD

    def validate(self, attrs):
        tenant = self.context["request"].tenant
        email = attrs.get("email")
        password = attrs.get("password")

        user = None
        if tenant is not None:
            user = User.objects.filter(hospital=tenant, email=email).first()

        if user is None or not user.is_active or not user.check_password(password):
            raise AuthenticationFailed(
                "No active account found with the given credentials",
                code="no_active_account",
            )

        self.user = user
        refresh = self.get_token(user)
        return {
            "refresh": str(refresh),
            "access": str(refresh.access_token),
            "user": UserSerializer(user, context=self.context).data,
        }
